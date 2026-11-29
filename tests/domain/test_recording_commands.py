# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — command result regression tests

"""Exercise the command boundary over actual bounded recording and control bytes."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from types import FrameType

import pytest
from evidence_manifest_toolkit import Limits, reference_bytes

from spike_log.cli.main import main
from spike_log.container.framing import Preamble, WireLimits
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.slice_plan import SlicePlan, decode_slice_plan
from spike_log.container.writer import write_container
from spike_log.container_schema import CONTAINER_SCHEMA_ID


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Write actual complete empty framing plus its two explicit resource selections."""
    limits = Limits(4096, 4096, 16384, 32, 16, 16)
    wire = WireLimits(4096, 4096, 1024, 16, 16)
    common_path = tmp_path / "limits.json"
    common_path.write_text(json.dumps(asdict(limits)))
    wire_path = tmp_path / "wire.json"
    wire_path.write_text(json.dumps(asdict(wire)))
    recording = tmp_path / "recording.slog"
    write_container(
        recording,
        preamble=Preamble(b"[]", b"{}", b"{}", b'{"streams":[]}'),
        chunks=(),
        scratch=tmp_path,
        limits=limits,
        budget=wire,
    )
    return recording, common_path, wire_path


def arguments(inputs: tuple[Path, Path, Path]) -> list[str]:
    """Select the real generated file, both limits and an owned scratch directory."""
    recording, common, wire = inputs
    return [
        "inspect",
        str(recording),
        "--limits",
        str(common),
        "--wire-limits",
        str(wire),
        "--scratch",
        str(recording.parent),
    ]


def test_inspect_reports_same_raw_file(
    inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """Return verified framing and actual header values at the wire scope."""
    recording, _, _ = inputs
    assert main(arguments(inputs)) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    result = json.loads(stdout)
    assert result["operation"] == "inspect" and result["status"] == "completed"
    data = result["result"]
    assert data["scope"] == "wire" and data["current"] == "not_evaluated"
    frame = data["recording"]
    assert frame["events"] == frame["chunks"] == "0"
    assert frame["header"] == {"streams": []}
    assert (
        frame["reference"]["digest"]
        == "sha256:" + hashlib.sha256(recording.read_bytes()).hexdigest()
    )


@pytest.mark.parametrize(
    ("condition", "exit_status", "reason"),
    [
        ("missing", 3, "file_unavailable"),
        ("corrupt", 4, "wire_integrity"),
        ("budget", 5, "limit_exceeded"),
        ("boolean", 2, "invalid_input"),
    ],
)
def test_selected_input_refusal(
    inputs: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    condition: str,
    exit_status: int,
    reason: str,
) -> None:
    """Distinguish source absence, integrity, resource refusal and invalid declarations."""
    recording, common, wire = inputs
    if condition == "missing":
        recording = recording.with_name("absent.slog")
    elif condition == "corrupt":
        recording.write_bytes(b"[" + recording.read_bytes()[1:])
    else:
        selected = json.loads(wire.read_bytes())
        name, value = ("max_output_bytes", 1) if condition == "budget" else ("max_chunks", True)
        selected[name] = value
        wire.write_text(json.dumps(selected))
    assert main(arguments((recording, common, wire))) == exit_status
    stdout, stderr = capsys.readouterr()
    assert not stdout
    result = json.loads(stderr)
    assert result["operation"] == "inspect" and result["status"] == "refused"
    (finding,) = result["findings"]
    assert finding["reason"] == reason
    if condition == "corrupt":
        assert finding["location"]["byte_offset"] > 0


@pytest.mark.parametrize("declaration", ["extra", "boolean", "decimal", "zero"])
def test_common_limits_refuse_non_integer_or_extra_fields(
    inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str], declaration: str
) -> None:
    """Preserve strict positive-integer limits and the rejected field location."""
    recording, common, wire = inputs
    selected = json.loads(common.read_bytes())
    key = "max_blob_bytes"
    if declaration == "extra":
        selected["unselected"] = 4
    else:
        selected[key] = {"boolean": True, "decimal": 4.0, "zero": 0}[declaration]
    common.write_text(json.dumps(selected))
    assert main(arguments((recording, common, wire))) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == "configuration_error"
    assert finding["location"]["pointer"] == (
        "/limits" if declaration == "extra" else f"/limits/{key}"
    )


@pytest.mark.parametrize(
    ("kind", "reason"), [("directory", "storage_error"), ("oversized", "limit_exceeded")]
)
def test_common_limits_refuse_unreadable_or_oversized_input(
    inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str], kind: str, reason: str
) -> None:
    """Refuse a directory and an oversized actual file at the native input boundary."""
    recording, common, wire = inputs
    if kind == "directory":
        common = common.parent
    else:
        with common.open("r+b") as stream:
            stream.truncate((1 << 20) + 1)
    assert main(arguments((recording, common, wire))) == 5
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == reason


def test_common_limits_refuse_file_growth_after_inspection(
    inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """Grow the real file after its stat call and require a bounded refusal."""
    recording, common, wire = inputs
    profiled = False

    def grow_after_stat(frame: FrameType, event: str, function: object) -> None:
        """Extend only the selected control file after its actual descriptor was inspected."""
        nonlocal profiled
        if (
            event == "c_return"
            and function is os.fstat
            and frame.f_globals.get("__name__") == "spike_log.container.local_input"
        ):
            with common.open("ab") as stream:
                stream.truncate((1 << 20) + 1)
            profiled = True

    previous = sys.getprofile()
    sys.setprofile(grow_after_stat)
    try:
        result = main(arguments((recording, common, wire)))
    finally:
        sys.setprofile(previous)
    assert profiled and result == 5
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == "limit_exceeded"


def test_record_requires_actual_observation(
    inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse an unavailable simulator source before creating a result directory."""
    recording, common, wire = inputs
    source = recording.parent / "unavailable-observation.json"
    output = recording.parent / "not-created"
    assert (
        main(
            [
                "record",
                str(source),
                "--limits",
                str(common),
                "--wire-limits",
                str(wire),
                "--scratch",
                str(recording.parent),
                "--plan",
                str(recording),
                "--receipt",
                str(recording),
                "--selection",
                str(recording),
                "--registry",
                str(common),
                "--objects",
                str(recording.parent),
                "--output",
                str(output),
                "--principal",
                "local",
            ]
        )
        == 3
    )
    stdout, stderr = capsys.readouterr()
    assert not stdout and not output.exists()
    report = json.loads(stderr)
    assert report["operation"] == "record"
    assert report["findings"][0]["reason"] == "file_unavailable"


@pytest.mark.parametrize("unexpected", ("claims", "output_digest"))
def test_slice_refuses_output_material_in_its_input_plan(
    inputs: tuple[Path, Path, Path], unexpected: str
) -> None:
    """Reject later proof fields before the slice can open its selected source."""
    recording, common, wire = inputs
    scratch = recording.parent
    limits = Limits(4096, 4096, 16384, 32, 16, 16)
    parent = reference_bytes(
        recording.read_bytes(),
        media_type=CONTAINER_MEDIA_TYPE,
        digest_basis="raw_bytes",
        schema_id=CONTAINER_SCHEMA_ID,
        limits=limits,
    )
    description = scratch / "parent.json"
    description.write_bytes(b"{}")
    manifest = reference_bytes(
        description.read_bytes(),
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=MANIFEST_SCHEMA_ID,
        limits=limits,
    )
    environment = reference_bytes(
        common.read_bytes(),
        media_type="application/json",
        digest_basis="raw_bytes",
        schema_id=None,
        limits=limits,
    )
    plan = SlicePlan(parent, manifest, 0, 1, (0,), environment)
    document = json.loads(plan.canonical_bytes(limits=limits))
    document[unexpected] = [] if unexpected == "claims" else parent.digest
    selected = scratch / "input-plan.json"
    selected.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="slice plan requires exactly operation"):
        decode_slice_plan(selected.read_bytes(), limits=limits)
