# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Replay and slice a retained DVS recording under Toolkit's own self-bound launch."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from evidence_manifest_toolkit import BlobRef, reference_bytes
from evidence_manifest_toolkit.offline import OfflineStore

from spike_log.cli.main import main
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.replay import open_timed_replay
from spike_log.container.selection_wire import decode_selection
from spike_log.container.slice_plan import SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID, container_schema_bytes
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, CommonLaunch, common_launch
from tests.domain.dvs_recording_inputs import EVENTS, STREAM, derived_recording, dvs_recording
from tests.domain.signed_report_inputs import ordinary_report
from tests.domain.simulation_capture_inputs import (
    WIRE,
    CommandFiles,
    Document,
    Edit,
    mapping,
    reference,
    registry_document,
)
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


def _sources(files: CommandFiles, launch: CommonLaunch | None) -> list[str]:
    """Return the source, context and any launch arguments every command shares."""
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
        *(() if launch is None else launch.arguments()),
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


def _plan(files: CommandFiles, path: Path, start: int, stop: int) -> Path:
    """Write a plan that keeps the DVS stream between the selected ticks."""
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
        start,
        stop,
        (STREAM,),
        BlobRef.from_mapping(json.loads(manifest.read_bytes())["environment_ref"]),
    )
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    return path


def _slice(files: CommandFiles, launch: CommonLaunch, plan: Path, output: Path) -> list[str]:
    """Return a slice invocation of the selected plan."""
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
        "65536",
        "--principal",
        "local",
    ]


def test_a_dvs_slice_keeps_its_window_and_geometry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Publish the events between ticks 115 and 135 with the original sensor geometry."""
    files, launch = _launched(tmp_path)
    path = _plan(files, tmp_path / "plan.json", 115, 135)
    assert main(_slice(files, launch, path, tmp_path / "sliced")) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    result = json.loads(stdout)["result"]
    kept = [event for event in EVENTS if 115 <= event.tick < 135]
    assert result["recording"]["events"] == str(len(kept))
    assert result["recording"]["header"]["geometry"] == {"width": "7", "height": "3"}


def _verified_derivative(
    work: Path,
    *,
    statement: str | None = None,
    parent_manifest: bytes | None = None,
    typed_parent: bool = True,
    plan_bytes: bytes | None = None,
    parent_objects: Path | None = None,
) -> tuple[CommandFiles, CommonLaunch]:
    """Write a structural derivative and one launcher's declaration over its own manifest."""
    (work / "original").mkdir()
    original = dvs_recording(work / "original")
    if parent_objects is not None:
        for path in parent_objects.iterdir():
            (original.objects / path.name).write_bytes(path.read_bytes())
    (work / "derived").mkdir()
    derived = derived_recording(
        original,
        work / "derived",
        statement=statement,
        parent_manifest=parent_manifest,
        typed_parent=typed_parent,
        plan_bytes=plan_bytes,
    )
    (work / "launch").mkdir()
    launch = common_launch(derived, work / "derived" / "manifest.json", work / "launch")
    return derived, launch


def test_a_structural_derivative_verifies_under_its_own_launch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Admit a derivative whose claim, parent manifest and plan match its derivation."""
    derived, launch = _verified_derivative(tmp_path)
    assert main(["verify", *_sources(derived, launch)]) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    report = json.loads(stdout)["result"]["report"]
    assert (report["common"], report["integrity"]) == ("eligible", "matched")


def _another_parent(tmp_path: Path) -> tuple[bytes, Path]:
    """Return the manifest of another recording and the store that holds its objects."""
    (tmp_path / "another").mkdir()
    another = dvs_recording(tmp_path / "another", origin_ticks="0")
    return (another.work / "manifest.json").read_bytes(), another.objects


@pytest.mark.parametrize(
    ("change", "detail"),
    [
        ("statement", "unsigned slice claim does not match its structural derivation"),
        ("parent", "unsigned slice parent manifest identifies a different recording"),
        ("plan", "unsigned slice requires its canonical input-only selection plan"),
    ],
)
def test_a_derivative_that_differs_from_its_derivation_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: str, detail: str
) -> None:
    """Refuse a changed structural claim, a parent of another recording or a reworded plan."""
    if change == "statement":
        derived, launch = _verified_derivative(tmp_path, statement="Another derivative.")
    elif change == "parent":
        manifest, objects = _another_parent(tmp_path)
        derived, launch = _verified_derivative(
            tmp_path, parent_manifest=manifest, parent_objects=objects
        )
    else:
        (tmp_path / "plan-source").mkdir()
        source = dvs_recording(tmp_path / "plan-source")
        plan = json.loads(_plan(source, tmp_path / "plan.json", 115, 135).read_bytes())
        derived, launch = _verified_derivative(
            tmp_path, plan_bytes=json.dumps(plan, indent=1).encode()
        )
    assert main(["verify", *_sources(derived, launch)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == detail


@pytest.mark.parametrize("parent", [b"[]", b"{}"])
def test_a_derivative_of_something_that_is_no_manifest_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], parent: bytes
) -> None:
    """Refuse a parent without a schema, whose form no earlier check has read."""
    derived, launch = _verified_derivative(tmp_path, parent_manifest=parent, typed_parent=False)
    assert main(["verify", *_sources(derived, launch)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "unsigned slice requires its canonical input-only selection plan"


def test_a_parent_that_names_the_manifest_schema_is_held_to_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a typed parent of another form without a launch: Toolkit applies its schema."""
    for name in ("original", "derived"):
        (tmp_path / name).mkdir()
    original = dvs_recording(tmp_path / "original")
    derived = derived_recording(original, tmp_path / "derived", parent_manifest=b"{}")
    assert main(["verify", *_sources(derived, None)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "Input violates its selected schema."
    assert finding["location"]["subject_digest"] == reference(b"{}").digest


def test_a_slice_of_a_header_that_declares_another_stream_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Refuse a slice when the header declares a stream the verified selection lacks."""
    files = dvs_recording(tmp_path, declared=(STREAM, STREAM + 1))
    (tmp_path / "launch").mkdir()
    launch = common_launch(files, tmp_path / "manifest.json", tmp_path / "launch")
    path = _plan(files, tmp_path / "plan.json", 115, 135)
    output = tmp_path / "sliced"
    assert main(_slice(files, launch, path, output)) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "slice source header differs from the verified codec inventory"


def _select_schema(container: Document, schema: Document) -> None:
    """Put another container schema into its registry entry."""
    data = json.dumps(schema).encode()
    container["schema_bytes"] = base64.urlsafe_b64encode(data).rstrip(b"=").decode()
    container["schema_ref"] = mapping(reference(data, container["media_type"]))


def _run_plan_optional(document: Document) -> None:
    """Replace the container schema with one that does not require the header's run plan."""
    (_, container) = document["entries"]
    schema = json.loads(container_schema_bytes())
    schema["properties"]["header"]["required"].remove("run_plan_ref")
    _select_schema(container, schema)


def _open_member(name: str) -> Edit:
    """Return a registry change that admits every value of one header member."""

    def change(document: Document) -> None:
        """Leave the member out of the container schema's rules and reference paths."""
        (_, container) = document["entries"]
        schema = json.loads(container_schema_bytes())
        schema["properties"]["header"]["properties"][name] = {}
        container["reference_paths"] = [
            path
            for path in container["reference_paths"]
            if {"kind": "member", "name": name} not in path["steps"]
        ]
        _select_schema(container, schema)

    return change


def test_a_header_stream_without_its_identifier_is_outside_the_packaged_schema(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse the recording at its packaged schema, before any command reads the identifier."""

    def nameless(header: Document) -> None:
        """Leave the identifier of the declared stream out."""
        del header["streams"][0]["stream_id"]

    files = dvs_recording(tmp_path, edit=nameless)
    assert main(["verify", *_sources(files, None)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "Input violates its selected schema."
    assert finding["location"]["pointer"] == "/header/streams/0"


@pytest.mark.parametrize("identifier", [{}, {"stream_id": [str(STREAM)]}])
def test_a_slice_of_a_stream_without_its_identifier_is_refused_under_a_laxer_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str, identifier: Document
) -> None:
    """Refuse a slice when the selected registry admits a stream that no text identifies."""

    def nameless(header: Document) -> None:
        """Replace the identifier of the declared stream."""
        del header["streams"][0]["stream_id"]
        header["streams"][0].update(identifier)

    files = dvs_recording(tmp_path, edit=nameless)
    files.registry.write_text(
        json.dumps(registry_document(_open_member("streams"))), encoding="utf-8"
    )
    (tmp_path / "launch").mkdir()
    launch = common_launch(files, tmp_path / "manifest.json", tmp_path / "launch")
    path = _plan(files, tmp_path / "plan.json", 115, 135)
    assert main(_slice(files, launch, path, tmp_path / "sliced")) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "slice source header differs from the verified codec inventory"


@pytest.mark.parametrize("parents", [1, {"recording": "original"}])
def test_a_derivative_whose_parents_are_no_array_is_refused_under_a_laxer_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], parents: object
) -> None:
    """Refuse a derivative when the selected registry admits any form of its lineage."""
    (tmp_path / "original").mkdir()
    original = dvs_recording(tmp_path / "original")
    (tmp_path / "derived").mkdir()
    derived = derived_recording(
        original, tmp_path / "derived", edit=lambda header: header.update(sliced_from=parents)
    )
    derived.registry.write_text(
        json.dumps(registry_document(_open_member("sliced_from"))), encoding="utf-8"
    )
    (tmp_path / "launch").mkdir()
    launch = common_launch(derived, tmp_path / "derived" / "manifest.json", tmp_path / "launch")
    assert main(["verify", *_sources(derived, launch)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "unsigned slice requires one parent and one structural claim"


@pytest.mark.parametrize("parents", [None, {}, "", 0, False])
def test_an_original_whose_parents_are_no_array_is_refused_under_a_laxer_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], parents: object
) -> None:
    """Refuse an original recording that gives an empty lineage in another form than an array."""
    files = dvs_recording(tmp_path, edit=lambda header: header.update(sliced_from=parents))
    files.registry.write_text(
        json.dumps(registry_document(_open_member("sliced_from"))), encoding="utf-8"
    )
    (tmp_path / "launch").mkdir()
    launch = common_launch(files, tmp_path / "manifest.json", tmp_path / "launch")
    assert main(["verify", *_sources(files, launch)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "unsigned slice requires one parent and one structural claim"


def test_an_original_with_an_empty_list_of_parents_is_admitted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Admit the empty array, which says the same as a header without the member."""
    files = dvs_recording(tmp_path, edit=lambda header: header.update(sliced_from=[]))
    files.registry.write_text(
        json.dumps(registry_document(_open_member("sliced_from"))), encoding="utf-8"
    )
    (tmp_path / "launch").mkdir()
    launch = common_launch(files, tmp_path / "manifest.json", tmp_path / "launch")
    assert main(["verify", *_sources(files, launch)]) == 0
    assert not capsys.readouterr().err


def test_a_derivative_without_its_plan_is_refused_under_a_laxer_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a derivative that names no plan when the selected registry admits its header.

    The registry is the caller's: another owner's container schema can leave the plan out.
    """
    (tmp_path / "original").mkdir()
    original = dvs_recording(tmp_path / "original")
    (tmp_path / "derived").mkdir()
    derived = derived_recording(original, tmp_path / "derived", run_plan=False)
    derived.registry.write_text(json.dumps(registry_document(_run_plan_optional)), encoding="utf-8")
    (tmp_path / "launch").mkdir()
    launch = common_launch(derived, tmp_path / "derived" / "manifest.json", tmp_path / "launch")
    assert main(["verify", *_sources(derived, launch)]) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["detail"] == "unsigned slice requires a run_plan_ref"


def test_a_signed_derivative_is_not_held_to_the_unsigned_claim(tmp_path: Path) -> None:
    """Replay a derivative whose own claim a trusted signature covers.

    The structural claim is what an unsigned derivative must state, because nothing else
    vouches for it. The same derivative without a signature is refused above.
    """
    (tmp_path / "original").mkdir()
    original = dvs_recording(tmp_path / "original")
    (tmp_path / "derived").mkdir()
    derived = derived_recording(original, tmp_path / "derived", statement="Another derivative.")
    manifest = (derived.work / "manifest.json").read_bytes()
    selected, trusted = ordinary_report(manifest, derived.objects)
    assert trusted.report.authenticity == "trusted"
    source = derived.selection.read_bytes()
    with (
        OfflineStore(derived.objects) as resolver,
        open_timed_replay(
            derived.work / "recording.slog",
            manifest,
            selection=decode_selection(source, limits=LAUNCH_LIMITS),
            scratch=derived.scratch,
            limits=LAUNCH_LIMITS,
            budget=WIRE,
            max_replay_bytes=65536,
            registry=selected,
            resolver=resolver,
            common_verification=trusted,
            selection_source=source,
        ) as replay,
    ):
        delivered = [record.event for record in replay.records]
    assert delivered == [event for event in EVENTS if 115 <= event.tick < 135]
