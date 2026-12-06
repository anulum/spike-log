# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Verify recorded captures and withhold effects that lack an explicit Common launch.

The offline store serves every object the manifest names, including the recording,
as an external consumer's store does.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from evidence_manifest_toolkit import BlobRef
from evidence_manifest_toolkit.offline import OfflineStore

from spike_log.cli.main import main
from spike_log.container.manifest import _raw_payload_reference, validate_detached_binding
from spike_log.container.recording import RecordedCapture
from spike_log.container.slice_plan import SlicePlan
from tests.domain.simulation_capture_inputs import (
    LIMITS,
    WIRE,
    CommandFiles,
    RetainedCapture,
    command_files,
    mapping,
    record,
    registry,
    retained_capture,
)
from tests.domain.simulation_capture_inputs import (
    distribution as distribution,
)
from tests.domain.simulation_capture_inputs import (
    installed as installed,
)


def _recorded(work: Path) -> tuple[RetainedCapture, CommandFiles, RecordedCapture]:
    """Record one capture and add the recording to the store its manifest names."""
    work.mkdir(exist_ok=True)
    capture = retained_capture()
    files = command_files(capture, work)
    result = record(capture, work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    return capture, files, result


def _sources(files: CommandFiles) -> list[str]:
    """Return the recording, manifest, selection, registry and store arguments."""
    return [
        str(files.work / "recorded" / "recording.slog"),
        *files.bounds(),
        "--manifest",
        str(files.work / "recorded" / "manifest.json"),
        "--selection",
        str(files.selection),
        "--registry",
        str(files.registry),
        "--objects",
        str(files.objects),
    ]


def _refusal(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    """Return the only finding of a refused command."""
    stdout, stderr = capsys.readouterr()
    assert not stdout
    report = json.loads(stderr)
    assert report["status"] == "refused"
    (finding,) = report["findings"]
    assert isinstance(finding, dict)
    return finding


def test_verify_reports_the_native_and_detached_binding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report the recording and its sealed manifest without a Common scope."""
    capture, files, result = _recorded(tmp_path)
    assert main(["verify", *_sources(files)]) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    report = json.loads(stdout)
    assert report["operation"] == "verify" and report["status"] == "completed"
    verified = report["result"]
    assert verified["scope"] == "native_and_detached"
    assert verified["common"] == verified["current"] == "not_evaluated"
    assert verified["manifest"] == mapping(result.binding.manifest.content_ref)
    assert verified["recording"]["events"] == str(len(capture.events))
    assert verified["recording"]["reference"]["digest"] == result.binding.container.raw_digest


def test_the_library_binding_matches_the_recorded_binding(tmp_path: Path) -> None:
    """Return the same native identity and sealed manifest the recording produced."""
    capture, files, result = _recorded(tmp_path)
    with OfflineStore(files.objects) as resolver:
        binding = validate_detached_binding(
            tmp_path / "recorded" / "recording.slog",
            (tmp_path / "recorded" / "manifest.json").read_bytes(),
            selection=capture.selection,
            scratch=files.scratch,
            limits=LIMITS,
            budget=WIRE,
            registry=registry(),
            resolver=resolver,
        )
    assert binding.container == result.binding.container
    assert binding.manifest.content_ref == result.binding.manifest.content_ref


def test_a_manifest_naming_another_recording_is_refused(tmp_path: Path) -> None:
    """Refuse a sealed manifest whose payload is a different recording."""
    capture, files, _ = _recorded(tmp_path / "first")
    other = retained_capture("binary_channel")
    (tmp_path / "second").mkdir()
    record(other, tmp_path / "second")
    other_recording = (tmp_path / "second" / "recorded" / "recording.slog").read_bytes()
    for data in (*other.objects.values(), other_recording):
        target = files.objects / hashlib.sha256(data).hexdigest()
        if not target.exists():
            target.write_bytes(data)
    with OfflineStore(files.objects) as resolver:
        with pytest.raises(ValueError, match="detached manifest payload differs"):
            validate_detached_binding(
                tmp_path / "first" / "recorded" / "recording.slog",
                (tmp_path / "second" / "recorded" / "manifest.json").read_bytes(),
                selection=capture.selection,
                scratch=files.scratch,
                limits=LIMITS,
                budget=WIRE,
                registry=registry(),
                resolver=resolver,
            )


def test_current_verification_requires_a_common_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a current scope that no Common launch was selected to establish."""
    _, files, _ = _recorded(tmp_path)
    assert main(["verify", *_sources(files), "--require-current"]) == 3
    assert _refusal(capsys)["reason"] == "verification_unavailable"


def test_a_declaration_needs_its_verification_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse one half of the Common launch context."""
    _, files, _ = _recorded(tmp_path)
    declaration = tmp_path / "declaration.json"
    declaration.write_text("{}")
    assert main(["verify", *_sources(files), "--declaration", str(declaration)]) == 2
    assert _refusal(capsys)["reason"] == "invalid_input"


def test_an_unavailable_declaration_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report a selected declaration that does not exist."""
    _, files, _ = _recorded(tmp_path)
    arguments = [
        "verify",
        *_sources(files),
        "--declaration",
        str(tmp_path / "absent.json"),
        "--verification-request",
        str(tmp_path / "request"),
    ]
    assert main(arguments) == 3
    assert _refusal(capsys)["reason"] == "file_unavailable"


def test_a_declaration_of_another_schema_is_refused_by_the_toolkit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Pass the Toolkit's refusal of a foreign declaration through unchanged."""
    _, files, _ = _recorded(tmp_path)
    declaration = tmp_path / "declaration.json"
    declaration.write_text(json.dumps({"schema_id": "another.declaration.v1"}))
    arguments = [
        "verify",
        *_sources(files),
        "--declaration",
        str(declaration),
        "--verification-request",
        str(tmp_path / "request"),
    ]
    assert main(arguments) == 2
    assert _refusal(capsys)["reason"] == "configuration_error"
    assert not (tmp_path / "request").exists()


def _replay(files: CommandFiles, output: Path, *extra: str) -> list[str]:
    """Return a replay invocation with explicit bounds and a selected time scale."""
    return [
        "replay",
        *_sources(files),
        "--output",
        str(output),
        "--max-replay-bytes",
        "4096",
        "--mode",
        "scaled",
        "--max-schedule-ns",
        "1000000",
        "--time-scale",
        "3/2",
        *extra,
    ]


def test_replay_requires_a_common_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Withhold delivery when no Common launch was selected."""
    _, files, _ = _recorded(tmp_path)
    output = tmp_path / "delivered"
    assert main(_replay(files, output)) == 3
    assert _refusal(capsys)["reason"] == "verification_unavailable"
    assert not output.exists()


def test_replay_needs_a_request_directory_apart_from_its_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a verification request that would be published into the output."""
    _, files, _ = _recorded(tmp_path)
    output = tmp_path / "delivered"
    declaration = tmp_path / "declaration.json"
    declaration.write_text("{}")
    arguments = _replay(
        files, output, "--declaration", str(declaration), "--verification-request", str(output)
    )
    assert main(arguments) == 2
    assert _refusal(capsys)["reason"] == "invalid_input"


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--max-replay-bytes", "01"),
        ("--max-schedule-ns", str(1 << 64)),
        ("--time-scale", "0"),
        ("--time-scale", "1/0"),
    ],
)
def test_replay_refuses_an_inexact_quantity(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], option: str, value: str
) -> None:
    """Accept only canonical unsigned quotas and positive exact time scales."""
    _, files, _ = _recorded(tmp_path)
    arguments = _replay(files, tmp_path / "delivered", option, value)
    assert main(arguments) == 2
    assert _refusal(capsys)["reason"] == "invalid_input"


def test_slice_requires_a_common_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Read and re-check the slice plan, then withhold the slice without a Common launch."""
    capture, files, result = _recorded(tmp_path)
    plan = SlicePlan(
        _raw_payload_reference(result.binding.container),
        result.binding.manifest.content_ref,
        120,
        150,
        (0,),
        BlobRef.from_mapping(json.loads(capture.selection.preamble.environment_ref)),
    )
    path = tmp_path / "plan.json"
    path.write_bytes(plan.canonical_bytes(limits=LIMITS))
    output = tmp_path / "sliced"
    arguments = [
        "slice",
        *_sources(files),
        "--output",
        str(output),
        "--max-replay-bytes",
        "4096",
        "--plan",
        str(path),
        "--max-spool-bytes",
        "4096",
        "--principal",
        "local",
    ]
    assert main(arguments) == 3
    assert _refusal(capsys)["reason"] == "verification_unavailable"
    assert not output.exists()
