# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Map each kind of command failure to its exit status and reason.

Every case runs the installed command entry point on real capture files, with one
selected input changed so that the failure arises where it would in use.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from evidence_manifest_toolkit import canonicalize_json

from spike_log.cli.main import main
from tests.domain.simulation_capture_inputs import (
    LIMITS,
    CommandFiles,
    command_files,
    record,
    retained_capture,
)
from tests.domain.simulation_capture_inputs import (
    distribution as distribution,
)
from tests.domain.simulation_capture_inputs import (
    installed as installed,
)


def _record_command(files: CommandFiles, output: Path) -> list[str]:
    """Return the record invocation over the written capture files."""
    return [
        "record",
        str(files.observation),
        *files.bounds(),
        "--plan",
        str(files.plan),
        "--receipt",
        str(files.receipt),
        "--selection",
        str(files.selection),
        "--registry",
        str(files.registry),
        "--objects",
        str(files.objects),
        "--output",
        str(output),
        "--principal",
        "local",
    ]


def _verify_command(files: CommandFiles) -> list[str]:
    """Return the verify invocation over the recorded capture."""
    return [
        "verify",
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


def _finding(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    """Return the only finding of a refused command."""
    stdout, stderr = capsys.readouterr()
    assert not stdout
    report = json.loads(stderr)
    assert report["status"] == "refused"
    (finding,) = report["findings"]
    assert isinstance(finding, dict)
    return finding


def test_a_capture_beyond_the_reference_limit_exits_as_a_resource_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Report a capture whose object closure exceeds the selected reference count."""
    files = command_files(retained_capture(), tmp_path)
    files.limits.write_text(json.dumps(asdict(replace(LIMITS, max_reference_count=4))))
    assert main(_record_command(files, tmp_path / "recorded")) == 5
    assert _finding(capsys)["reason"] == "limit_exceeded"


def test_a_changed_observation_exits_as_a_native_integrity_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Report observation bytes that differ from the selected capture window."""
    files = command_files(retained_capture(), tmp_path)
    with files.observation.open("ab") as stream:
        stream.write(b" ")
    assert main(_record_command(files, tmp_path / "recorded")) == 4
    assert _finding(capsys)["reason"] == "native_integrity"


def test_an_unreadable_selection_exits_as_an_invalid_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Pass the Toolkit's reason for a selection that is not JSON through as input refusal."""
    files = command_files(retained_capture(), tmp_path)
    files.selection.write_bytes(b"{")
    assert main(_record_command(files, tmp_path / "recorded")) == 2
    finding = _finding(capsys)
    assert finding["reason"] not in ("invalid_input", "limit_exceeded")
    assert not (tmp_path / "recorded").exists()


def test_an_output_in_a_missing_directory_exits_as_a_local_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Report a destination whose parent directory does not exist."""
    files = command_files(retained_capture(), tmp_path)
    assert main(_record_command(files, tmp_path / "absent" / "recorded")) == 5
    assert _finding(capsys)["reason"] == "local_io_failed"


def test_an_output_in_a_read_only_directory_exits_as_a_local_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Report a destination the process may not create."""
    files = command_files(retained_capture(), tmp_path)
    locked = tmp_path / "locked"
    locked.mkdir(mode=0o500)
    try:
        assert main(_record_command(files, locked / "recorded")) == 5
    finally:
        locked.chmod(0o700)
    assert _finding(capsys)["reason"] == "local_io_failed"
    assert not (locked / "recorded").exists()


def test_a_manifest_whose_payload_is_not_stored_exits_as_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report a store that lacks the recording the manifest names."""
    capture = retained_capture()
    files = command_files(capture, tmp_path)
    record(capture, tmp_path)
    assert main(_verify_command(files)) == 3
    assert _finding(capsys)["reason"] == "reference_unavailable"


def test_a_manifest_outside_its_schema_exits_as_a_toolkit_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report the Toolkit's refusal of a manifest that breaks the manifest schema."""
    capture = retained_capture()
    files = command_files(capture, tmp_path)
    record(capture, tmp_path)
    recording = (tmp_path / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(recording).hexdigest()).write_bytes(recording)
    path = tmp_path / "recorded" / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["producer"] = "SPIKE-LOG"
    path.write_bytes(canonicalize_json(json.dumps(manifest).encode(), limits=LIMITS))
    assert main(_verify_command(files)) == 4
    finding = _finding(capsys)
    assert finding["reason"] not in ("native_integrity", "wire_integrity")
