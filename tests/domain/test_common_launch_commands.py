# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Verify, replay and slice a recorded capture under Toolkit's own self-bound launch.

Every command reads the real recording, its sealed manifest and the store, and starts the
unsigned launch in process. The host's timesyncd reply is the only time source the launch
reads; the report is eligible on the consistency of those records alone and is never current.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import cast

import evidence_manifest_toolkit
import pytest
from evidence_manifest_toolkit import BlobRef, reference_bytes

import spike_log
from spike_log.cli.main import main
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE
from spike_log.container.schedule import DeliveryRequest, ReplayMode
from spike_log.container.slice_plan import LogicalChannels, SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.conftest import CHILD_SECONDS, poll_until, source_python, stop
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, CommonLaunch, common_launch
from tests.domain.simulation_capture_inputs import (
    CommandFiles,
    Document,
    Layout,
    RetainedCapture,
    command_files,
    record,
    registry_document,
    retained_capture,
)
from tests.domain.simulation_capture_inputs import (
    distribution as distribution,
)
from tests.domain.simulation_capture_inputs import (
    installed as installed,
)


def _launched(
    work: Path,
    layout: Layout = "neuron_by_step_matrix",
    *,
    check: str = "pass",
    registry: Document | None = None,
) -> tuple[RetainedCapture, CommandFiles, CommonLaunch]:
    """Record one capture, store its recording and write one launcher's declaration."""
    work.mkdir(exist_ok=True)
    capture = retained_capture(layout)
    files = command_files(capture, work)
    record(capture, work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    if registry is not None:
        files.registry.write_text(json.dumps(registry), encoding="utf-8")
    (work / "launch").mkdir()
    launch = common_launch(files, work / "recorded" / "manifest.json", work / "launch", check=check)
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
    """Wait for each modelled offset within the selected budget and acknowledge every event."""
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


def _container_ref(data: bytes) -> BlobRef:
    """Return the raw container reference of recording bytes."""
    return reference_bytes(
        data,
        media_type=CONTAINER_MEDIA_TYPE,
        digest_basis="raw_bytes",
        schema_id=CONTAINER_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )


def _plan(
    capture: RetainedCapture,
    files: CommandFiles,
    path: Path,
    *,
    streams: tuple[int, ...] = (0,),
    channels: tuple[LogicalChannels, ...] = (),
    parent: BlobRef | None = None,
) -> SlicePlan:
    """Write a plan that keeps the selected streams between ticks 120 and 150."""
    recording = files.work / "recorded" / "recording.slog"
    manifest = json.loads((files.work / "recorded" / "manifest.json").read_bytes())
    manifest_ref = reference_bytes(
        (files.work / "recorded" / "manifest.json").read_bytes(),
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=manifest["schema_id"],
        limits=LAUNCH_LIMITS,
    )
    environment = BlobRef.from_mapping(json.loads(capture.selection.preamble.environment_ref))
    plan = SlicePlan(
        _container_ref(recording.read_bytes()) if parent is None else parent,
        manifest_ref,
        120,
        150,
        streams,
        environment,
        channels,
    )
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    return plan


def _slice(
    files: CommandFiles, launch: CommonLaunch, plan: Path, output: Path, *, spool: str = "65536"
) -> list[str]:
    """Return a slice invocation of the selected plan under explicit byte bounds."""
    return [
        "slice",
        *_sources(files, launch),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        "--plan",
        str(plan),
        "--max-spool-bytes",
        spool,
        "--principal",
        "local",
    ]


def test_slice_writes_the_planned_recording_and_its_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Publish the sliced recording with its own sealed manifest, plan and provenance."""
    capture, files, launch = _launched(tmp_path)
    plan = _plan(capture, files, tmp_path / "plan.json")
    output = tmp_path / "sliced"
    assert main(_slice(files, launch, tmp_path / "plan.json", output)) == 0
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


def test_a_refused_common_report_withholds_verification(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse the Common scope when every declared Clock check failed."""
    _, files, launch = _launched(tmp_path, check="fail")
    assert main(["verify", *_sources(files, launch)]) == 3
    assert _refusal(capsys)["reason"] == "common_unavailable"


def test_timed_replay_of_an_ordinal_capture_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse native timing for a capture whose source has no modelled-seconds timebase."""
    _, files, launch = _launched(tmp_path, "binary_channel")
    output = tmp_path / "delivered"
    timing = ("--mode", "native", "--max-schedule-ns", "1000000000000")
    assert main(_replay(files, launch, output, *timing)) == 2
    finding = _refusal(capsys)
    assert finding["detail"] == "timed delivery requires the selected modelled-seconds timebase"
    assert not output.exists()


def test_a_replay_beyond_its_scratch_budget_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse staging more records than the selected replay byte budget admits."""
    _, files, launch = _launched(tmp_path)
    arguments = _replay(
        files, launch, tmp_path / "delivered", "--mode", "immediate", "--max-schedule-ns", "0"
    )
    arguments[arguments.index("--max-replay-bytes") + 1] = "0"
    assert main(arguments) == 5
    assert _refusal(capsys)["reason"] == "limit_exceeded"


@pytest.mark.parametrize(
    ("change", "detail"),
    [
        ("parent", "slice plan does not identify the verified original"),
        ("stream", "slice selects an undeclared source stream"),
        ("channel", "slice selects an undeclared logical channel"),
    ],
)
def test_a_slice_plan_outside_the_verified_source_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str, change: str, detail: str
) -> None:
    """Refuse another parent, an undeclared stream or channel before any output."""
    capture, files, launch = _launched(tmp_path)
    path = tmp_path / "plan.json"
    if change == "parent":
        _plan(capture, files, path, parent=_container_ref(b"another recording"))
    elif change == "stream":
        _plan(capture, files, path, streams=(0, 7))
    else:
        _plan(capture, files, path, channels=(LogicalChannels(0, (1 << 40,)),))
    output = tmp_path / "sliced"
    assert main(_slice(files, launch, path, output)) == 2
    assert _refusal(capsys)["detail"] == detail
    assert not output.exists()


def test_a_channel_filter_keeps_only_its_units(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Keep the events of the selected units and drop every other unit's events."""
    capture, files, launch = _launched(tmp_path)
    everything = _plan(capture, files, tmp_path / "all.json")
    assert main(_slice(files, launch, tmp_path / "all.json", tmp_path / "all")) == 0
    complete = _completed(capsys, "slice")["recording"]
    assert isinstance(complete, dict)
    selection = json.loads((tmp_path / "all" / "selection.json").read_bytes())
    (stream,) = selection["streams"]
    first = int(stream["unit_ids"][0])
    (tmp_path / "second").mkdir()
    _, files, launch = _launched(tmp_path / "second")
    _plan(
        capture,
        files,
        tmp_path / "one.json",
        channels=(LogicalChannels(everything.stream_ids[0], (first,)),),
    )
    assert main(_slice(files, launch, tmp_path / "one.json", tmp_path / "one")) == 0
    filtered = _completed(capsys, "slice")["recording"]
    assert isinstance(filtered, dict)
    assert 0 < int(filtered["events"]) < int(complete["events"])


def test_a_slice_beyond_its_spool_budget_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Refuse a selection whose records exceed the selected spool bytes."""
    capture, files, launch = _launched(tmp_path)
    _plan(capture, files, tmp_path / "plan.json")
    arguments = _slice(files, launch, tmp_path / "plan.json", tmp_path / "sliced", spool="0")
    assert main(arguments) == 5
    assert _refusal(capsys)["reason"] == "limit_exceeded"


@pytest.mark.parametrize(
    ("mode", "budget", "scale", "message"),
    [
        ("paused", 0, Fraction(1), "unknown replay delivery mode"),
        ("native", -1, Fraction(1), "replay schedule needs a nonnegative nanosecond budget"),
        ("scaled", 0, Fraction(0), "replay duration scale must be a positive exact fraction"),
        ("native", 0, Fraction(2), "only scaled replay accepts a duration multiplier"),
    ],
)
def test_a_delivery_request_refuses_an_inexact_selection(
    mode: str, budget: int, scale: Fraction, message: str
) -> None:
    """Refuse an unknown mode, a negative budget and an invalid or misplaced multiplier."""
    with pytest.raises(ValueError, match=message):
        DeliveryRequest(cast(ReplayMode, mode), budget, scale)


def _sliced(work: Path) -> tuple[CommandFiles, Path]:
    """Slice one recorded capture and store every output and its parent manifest."""
    capture, files, launch = _launched(work)
    _plan(capture, files, work / "plan.json")
    output = work / "sliced"
    assert main(_slice(files, launch, work / "plan.json", output)) == 0
    for data in (
        *(path.read_bytes() for path in output.iterdir()),
        (work / "recorded" / "manifest.json").read_bytes(),
    ):
        (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    return files, output


def _slice_sources(
    files: CommandFiles, output: Path, launch: CommonLaunch, selection: Path | None = None
) -> list[str]:
    """Return verification arguments that select the sliced recording and its manifest."""
    return [
        str(output / "recording.slog"),
        *files.bounds(),
        "--manifest",
        str(output / "manifest.json"),
        "--selection",
        str(output / "selection.json" if selection is None else selection),
        "--registry",
        str(files.registry),
        "--objects",
        str(files.objects),
        *launch.arguments(),
    ]


def test_a_slice_verifies_under_its_own_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Admit the slice's structural claim, parent, plan and emitted selection."""
    files, output = _sliced(tmp_path)
    capsys.readouterr()
    (tmp_path / "slice-launch").mkdir()
    launch = common_launch(files, output / "manifest.json", tmp_path / "slice-launch")
    assert main(["verify", *_slice_sources(files, output, launch)]) == 0
    result = _completed(capsys, "verify")
    assert result["scope"] == "common"
    report = result["report"]
    assert isinstance(report, dict)
    assert (report["common"], report["integrity"]) == ("eligible", "matched")


@pytest.mark.parametrize(
    ("change", "detail"),
    [
        ("parents", "unsigned slice requires one parent and one structural claim"),
        ("source", "unsigned slice selection differs from the sealed source reference"),
        ("selection", "unsigned slice selection differs from its exact emitted bytes"),
    ],
)
def test_a_changed_slice_is_refused_after_the_launch(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    installed: str,
    change: str,
    detail: str,
) -> None:
    """Refuse a changed lineage, sealed source or selection that the launch admits."""
    files, output = _sliced(tmp_path)
    capsys.readouterr()
    manifest = json.loads((output / "manifest.json").read_bytes())
    selection = None
    if change == "parents":
        manifest["derived_from"] = manifest["derived_from"] * 2
    elif change == "source":
        manifest["source_ref"] = manifest["environment_ref"]
    else:
        selection = tmp_path / "reformatted-selection.json"
        document = json.loads((output / "selection.json").read_bytes())
        selection.write_text(json.dumps(document, indent=1), encoding="utf-8")
    (output / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (tmp_path / "slice-launch").mkdir()
    launch = common_launch(files, output / "manifest.json", tmp_path / "slice-launch")
    assert main(["verify", *_slice_sources(files, output, launch, selection)]) == 4
    finding = _refusal(capsys)
    assert finding["detail"] == detail


_COMMAND = "import sys\nfrom spike_log.cli.main import main\nraise SystemExit(main(sys.argv[1:]))\n"
_PACKAGES = str(Path(spike_log.__file__).parents[1])
"""The directory that this process imports the package from; its children do the same."""


def test_an_interrupted_timed_replay_reports_its_acknowledged_prefix(tmp_path: Path) -> None:
    """Report the interruption of a scaled delivery that is waiting for its first event.

    The first event is due 20 ms after the origin. The scale delays it to two minutes, so that a
    loaded machine interrupts the wait and not a later write; the whole schedule takes five minutes.
    """
    _, files, launch = _launched(tmp_path)
    output = tmp_path / "delivered"
    timing = ("--mode", "scaled", "--max-schedule-ns", str(600 * 10**9), "--time-scale", "6000")
    environment = os.environ | {"PYTHONPATH": _PACKAGES}
    process = subprocess.Popen(
        source_python("-c", _COMMAND, *_replay(files, launch, output, *timing)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    try:
        poll_until(
            lambda: (output / "events.jsonl").exists(),
            "the delivery did not open its event stream",
            seconds=CHILD_SECONDS,
            interval=0.05,
        )
        process.send_signal(signal.SIGINT)
        stdout, stderr = process.communicate(timeout=CHILD_SECONDS)
    finally:
        stop(process)
    assert process.returncode == 5 and not stdout
    report = json.loads(stderr)
    (finding,) = report["findings"]
    assert finding["reason"] == "delivery_interrupted"
    assert finding["detail"] == "local replay interrupted after 0 acknowledged events"
    assert not (output / "receipt.json").exists()


def test_a_slice_beyond_its_event_budget_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Refuse a selection with more events than the wire limits admit in one slice."""
    capture, files, launch = _launched(tmp_path)
    wire = json.loads(files.wire.read_bytes())
    wire["max_events"] = 1
    files.wire.write_text(json.dumps(wire), encoding="ascii")
    _plan(capture, files, tmp_path / "plan.json")
    assert main(_slice(files, launch, tmp_path / "plan.json", tmp_path / "sliced")) == 5
    finding = _refusal(capsys)
    assert finding["reason"] == "limit_exceeded"


def _payload_named_twice(document: Document) -> None:
    """Add a second reference path to the manifest's payload under another identifier."""
    (manifest, _) = document["entries"]
    paths = manifest["reference_paths"]
    (payload,) = [path for path in paths if path["path_id"] == "payload_ref"]
    paths.append(payload | {"path_id": "payload_ref-again"})


def test_a_registry_that_names_the_payload_twice_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a report that observes the payload twice, before any output."""
    _, files, launch = _launched(tmp_path, registry=registry_document(_payload_named_twice))
    output = tmp_path / "delivered"
    arguments = _replay(files, launch, output, "--mode", "immediate", "--max-schedule-ns", "0")
    assert main(arguments) == 4
    finding = _refusal(capsys)
    assert finding["detail"] == "Toolkit report does not bind the required raw replay payload"
    assert not output.exists()


def test_a_toolkit_without_the_self_bound_launch_is_refused(tmp_path: Path) -> None:
    """Refuse a selected launch when the installed Toolkit lacks the module that starts it."""
    _, files, launch = _launched(tmp_path)
    installed_toolkit = Path(evidence_manifest_toolkit.__file__).parent
    other = tmp_path / "other-installation"
    shutil.copytree(
        installed_toolkit,
        other / installed_toolkit.name,
        ignore=shutil.ignore_patterns("self_bound.py", "__pycache__"),
    )
    environment = os.environ | {"PYTHONPATH": os.pathsep.join([str(other), _PACKAGES])}
    result = subprocess.run(
        source_python("-c", _COMMAND, "verify", *_sources(files, launch)),
        capture_output=True,
        env=environment,
        check=False,
        timeout=CHILD_SECONDS,
    )
    assert result.returncode == 3 and not result.stdout
    (finding,) = json.loads(result.stderr)["findings"]
    assert finding["reason"] == "verification_unavailable"
    assert finding["detail"] == "the installed Toolkit has no self-bound launch"
    assert not launch.request.exists()
