# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — commands under an actual Common launch

"""Verify, replay and slice a recorded capture under Toolkit's own self-bound launch.

Every command reads the real recording, its sealed manifest and the store, and starts the
unsigned launch in process. The host's timesyncd reply is the only time source the launch
reads; the report is eligible on the consistency of those records alone and is never current.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from evidence_manifest_toolkit import BlobRef, reference_bytes

from spike_log.cli.main import main
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE
from spike_log.container.slice_plan import SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, CommonLaunch, common_launch
from tests.domain.simulation_capture_inputs import (
    CommandFiles,
    RetainedCapture,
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


def _launched(work: Path) -> tuple[RetainedCapture, CommandFiles, CommonLaunch]:
    """Record one capture, store its recording and write one launcher's declaration."""
    work.mkdir(exist_ok=True)
    capture = retained_capture()
    files = command_files(capture, work)
    record(capture, work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    (work / "launch").mkdir()
    launch = common_launch(files, work / "recorded" / "manifest.json", work / "launch")
    return capture, files, launch


def _sources(files: CommandFiles, launch: CommonLaunch) -> list[str]:
    """Return the source, context and launch arguments every command shares."""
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
        *launch.arguments(),
    ]


def _completed(capsys: pytest.CaptureFixture[str], operation: str) -> dict[str, object]:
    """Return the result of a completed command."""
    stdout, stderr = capsys.readouterr()
    assert not stderr
    report = json.loads(stdout)
    assert report["operation"] == operation and report["status"] == "completed"
    result = report["result"]
    assert isinstance(result, dict)
    return result


def _refusal(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    """Return the only finding of a refused command."""
    stdout, stderr = capsys.readouterr()
    assert not stdout
    report = json.loads(stderr)
    assert report["status"] == "refused"
    (finding,) = report["findings"]
    assert isinstance(finding, dict)
    return finding


def test_verify_reports_the_common_scope_of_the_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report the eligible unsigned scope and keep the request the launch published."""
    capture, files, launch = _launched(tmp_path)
    assert main(["verify", *_sources(files, launch)]) == 0
    result = _completed(capsys, "verify")
    assert result["scope"] == "common"
    report = result["report"]
    assert isinstance(report, dict)
    assert (report["authenticity"], report["common"], report["current"]) == (
        "unsigned",
        "eligible",
        "refused",
    )
    assert (report["integrity"], report["availability"]) == ("matched", "complete")
    codes = [finding["code"] for finding in report["findings"]]
    assert codes[0] == "time_consistency_only"
    recording = result["recording"]
    assert isinstance(recording, dict)
    assert recording["events"] == str(len(capture.events))
    assert sorted(path.name for path in launch.request.iterdir()) == [
        "policy.json",
        "request.json",
        "trust.json",
    ]


def test_current_verification_refuses_a_report_that_is_not_current(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a current scope when the eligible report refused current eligibility."""
    _, files, launch = _launched(tmp_path)
    assert main(["verify", *_sources(files, launch), "--require-current"]) == 3
    assert _refusal(capsys)["reason"] == "current_unavailable"


def _replay(files: CommandFiles, launch: CommonLaunch, output: Path, *timing: str) -> list[str]:
    """Return a replay invocation with a byte bound and the selected timing."""
    return [
        "replay",
        *_sources(files, launch),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        *timing,
    ]


def test_immediate_replay_acknowledges_every_recorded_event(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Deliver every event at once and publish the receipt the result reports."""
    capture, files, launch = _launched(tmp_path)
    output = tmp_path / "delivered"
    arguments = _replay(files, launch, output, "--mode", "immediate", "--max-schedule-ns", "0")
    assert main(arguments) == 0
    result = _completed(capsys, "replay")
    assert result["scope"] == "local_delivery" and result["output"] == str(output)
    receipt = result["receipt"]
    assert isinstance(receipt, dict)
    assert receipt["mode"] == "immediate"
    assert receipt["acknowledged"] == len(capture.events)
    assert receipt["authenticity"] == "unsigned"
    assert sorted(path.name for path in output.iterdir()) == [
        "events.jsonl",
        "observations.jsonl",
        "receipt.json",
    ]
    delivered = (output / "events.jsonl").read_bytes().splitlines()
    assert len(delivered) == len(capture.events)
    assert (
        receipt["output_digest"]
        == "sha256:" + hashlib.sha256((output / "events.jsonl").read_bytes()).hexdigest()
    )


@pytest.mark.parametrize(
    "timing",
    [
        ("--mode", "native", "--max-schedule-ns", "1000000000000"),
        ("--mode", "scaled", "--max-schedule-ns", "1000000000", "--time-scale", "1/1000000"),
    ],
)
def test_timed_replay_delivers_within_its_schedule(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], timing: tuple[str, ...]
) -> None:
    """Wait for each modeled offset within the selected budget and acknowledge every event."""
    capture, files, launch = _launched(tmp_path)
    output = tmp_path / "delivered"
    assert main(_replay(files, launch, output, *timing)) == 0
    receipt = _completed(capsys, "replay")["receipt"]
    assert isinstance(receipt, dict)
    assert receipt["mode"] == timing[1]
    assert receipt["acknowledged"] == len(capture.events)


def test_a_wait_beyond_the_schedule_budget_is_refused_before_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a scaled replay whose last offset exceeds the budget and create nothing."""
    _, files, launch = _launched(tmp_path)
    output = tmp_path / "delivered"
    timing = ("--mode", "scaled", "--max-schedule-ns", "1000000", "--time-scale", "3/2")
    assert main(_replay(files, launch, output, *timing)) == 2
    finding = _refusal(capsys)
    assert finding["reason"] == "invalid_input"
    assert finding["detail"] == "requested replay wait exceeds its nanosecond budget"
    assert not output.exists()


def _plan(capture: RetainedCapture, files: CommandFiles, path: Path) -> SlicePlan:
    """Write the plan that keeps stream 0 between ticks 120 and 150 of the recording."""
    recording = files.work / "recorded" / "recording.slog"
    parent = reference_bytes(
        recording.read_bytes(),
        media_type=CONTAINER_MEDIA_TYPE,
        digest_basis="raw_bytes",
        schema_id=CONTAINER_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )
    manifest = json.loads((files.work / "recorded" / "manifest.json").read_bytes())
    manifest_ref = reference_bytes(
        (files.work / "recorded" / "manifest.json").read_bytes(),
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=manifest["schema_id"],
        limits=LAUNCH_LIMITS,
    )
    environment = BlobRef.from_mapping(json.loads(capture.selection.preamble.environment_ref))
    plan = SlicePlan(parent, manifest_ref, 120, 150, (0,), environment)
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    return plan


def test_slice_writes_the_planned_recording_and_its_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Publish the sliced recording with its own sealed manifest, plan and provenance."""
    capture, files, launch = _launched(tmp_path)
    plan = _plan(capture, files, tmp_path / "plan.json")
    output = tmp_path / "sliced"
    arguments = [
        "slice",
        *_sources(files, launch),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        "--plan",
        str(tmp_path / "plan.json"),
        "--max-spool-bytes",
        "65536",
        "--principal",
        "local",
    ]
    assert main(arguments) == 0
    result = _completed(capsys, "slice")
    assert result["scope"] == "slice" and result["authenticity"] == "unsigned"
    assert result["parent"] == dict(plan.parent.to_mapping())
    assert sorted(path.name for path in output.iterdir()) == [
        "manifest.json",
        "ordinals.u64le",
        "plan.json",
        "provenance.json",
        "recording.slog",
        "selection.json",
    ]
    recording = result["recording"]
    assert isinstance(recording, dict)
    assert (
        recording["reference"]["digest"]
        == "sha256:" + hashlib.sha256((output / "recording.slog").read_bytes()).hexdigest()
    )
    assert int(recording["events"]) < len(capture.events)
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert manifest["producer"]["version"] == installed
    assert manifest["derived_from"]
    source = result["source_verification"]
    assert isinstance(source, dict)
    assert source["report"]["common"] == "eligible"
