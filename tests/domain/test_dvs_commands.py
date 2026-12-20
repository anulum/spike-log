# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — DVS commands under an actual Common launch

"""Replay and slice a retained DVS recording under Toolkit's own self-bound launch."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evidence_manifest_toolkit import BlobRef, reference_bytes

from spike_log.cli.main import main
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.slice_plan import SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, CommonLaunch, common_launch
from tests.domain.dvs_recording_inputs import EVENTS, STREAM, dvs_recording
from tests.domain.simulation_capture_inputs import CommandFiles
from tests.domain.simulation_capture_inputs import (
    distribution as distribution,
)
from tests.domain.simulation_capture_inputs import (
    installed as installed,
)


def _launched(work: Path, *, origin_ticks: str = "100") -> tuple[CommandFiles, CommonLaunch]:
    """Write the DVS recording and one launcher's declaration over its manifest."""
    files = dvs_recording(work, origin_ticks=origin_ticks)
    (work / "launch").mkdir()
    return files, common_launch(files, work / "manifest.json", work / "launch")


def _sources(files: CommandFiles, launch: CommonLaunch) -> list[str]:
    """Return the source, context and launch arguments every command shares."""
    return [
        str(files.work / "recording.slog"),
        *files.bounds(),
        "--manifest",
        str(files.work / "manifest.json"),
        "--selection",
        str(files.selection),
        "--registry",
        str(files.registry),
        "--objects",
        str(files.objects),
        *launch.arguments(),
    ]


def _replay(files: CommandFiles, launch: CommonLaunch, output: Path) -> list[str]:
    """Return a native replay invocation of the DVS recording."""
    return [
        "replay",
        *_sources(files, launch),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        "--mode",
        "native",
        "--max-schedule-ns",
        "1000000000",
    ]


def test_native_replay_delivers_every_dvs_event(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Deliver each DVS event with its coordinates and polarity in recorded order."""
    files, launch = _launched(tmp_path)
    output = tmp_path / "delivered"
    assert main(_replay(files, launch, output)) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    receipt = json.loads(stdout)["result"]["receipt"]
    assert (receipt["mode"], receipt["acknowledged"]) == ("native", len(EVENTS))
    delivered = [
        json.loads(line)["record"]["event"]
        for line in (output / "events.jsonl").read_bytes().splitlines()
    ]
    assert [(row["tick"], row["x"], row["y"], row["polarity"]) for row in delivered] == [
        (event.tick, event.x, event.y, event.polarity) for event in EVENTS
    ]


@pytest.mark.parametrize(
    ("origin", "detail"),
    [
        ("9" * 21, "invalid replay timebase coordinate"),
        ("9" * 20, "replay timebase coordinate is outside its wire range"),
    ],
)
def test_a_timebase_origin_beyond_the_wire_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], origin: str, detail: str
) -> None:
    """Refuse timed delivery from a schema-valid origin the wire coordinate cannot hold."""
    files, launch = _launched(tmp_path, origin_ticks=origin)
    output = tmp_path / "delivered"
    assert main(_replay(files, launch, output)) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == detail
    assert not output.exists()


def test_a_dvs_slice_keeps_its_window_and_geometry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Publish the events between ticks 115 and 135 with the original sensor geometry."""
    files, launch = _launched(tmp_path)
    recording = files.work / "recording.slog"
    manifest = files.work / "manifest.json"
    plan = SlicePlan(
        reference_bytes(
            recording.read_bytes(),
            media_type=CONTAINER_MEDIA_TYPE,
            digest_basis="raw_bytes",
            schema_id=CONTAINER_SCHEMA_ID,
            limits=LAUNCH_LIMITS,
        ),
        reference_bytes(
            manifest.read_bytes(),
            media_type="application/json",
            digest_basis="jcs_content",
            schema_id=MANIFEST_SCHEMA_ID,
            limits=LAUNCH_LIMITS,
        ),
        115,
        135,
        (STREAM,),
        BlobRef.from_mapping(json.loads(manifest.read_bytes())["environment_ref"]),
    )
    path = tmp_path / "plan.json"
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    output = tmp_path / "sliced"
    arguments = [
        "slice",
        *_sources(files, launch),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        "--plan",
        str(path),
        "--max-spool-bytes",
        "65536",
        "--principal",
        "local",
    ]
    assert main(arguments) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    result = json.loads(stdout)["result"]
    kept = [event for event in EVENTS if 115 <= event.tick < 135]
    assert result["recording"]["events"] == str(len(kept))
    assert result["recording"]["header"]["geometry"] == {"width": "7", "height": "3"}
