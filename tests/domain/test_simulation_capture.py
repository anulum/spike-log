# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Qualify retained simulator captures through the plan, receipt and observer checks.

Each case changes one retained document of an otherwise complete capture, so the
refusal comes from the check that owns the changed field.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from evidence_manifest_toolkit import Limits
from evidence_manifest_toolkit.offline import OfflineStore

from spike_log import DvsGeometry
from spike_log.container.capture_window import CaptureProjection
from spike_log.container.framing import WireLimits
from spike_log.container.limits import ResourceLimit
from spike_log.container.native import DvsSelection, LogicalSelection, NativeSelection
from spike_log.container.record_artefacts import _RecordingObjects
from spike_log.container.sim_capture import Capture, prepare_capture
from spike_log.logical_records import LogicalEvent
from tests.domain.simulation_capture_inputs import (
    LAYOUTS,
    LIMITS,
    WIRE,
    Document,
    Edit,
    Layout,
    RetainedCapture,
    reference,
    retained_capture,
)

_NEURON_EVENTS = (
    LogicalEvent(120, 3),
    LogicalEvent(140, 3),
    LogicalEvent(140, 11),
    LogicalEvent(150, 11),
)
_CHANNEL_EVENTS = (LogicalEvent(120, 0), LogicalEvent(140, 0), LogicalEvent(150, 0))


def _prepare(
    capture: RetainedCapture,
    store: Path,
    *,
    limits: Limits = LIMITS,
    budget: WireLimits = WIRE,
    observation: bytes | None = None,
    selection: NativeSelection | None = None,
) -> Capture:
    """Qualify the retained files against an offline store of their objects."""
    with OfflineStore(capture.store(store)) as resolver:
        return prepare_capture(
            capture.observation if observation is None else observation,
            capture.plan,
            capture.receipt,
            selection=capture.selection if selection is None else selection,
            resolver=resolver,
            limits=limits,
            budget=budget,
        )


def _walk(document: Document, path: tuple[str | int, ...]) -> Any:
    """Return the value at one complete path."""
    value: Any = document
    for step in path:
        value = value[step]
    return value


def _set(*path: str | int, value: object) -> Edit:
    """Replace the value at one path."""

    def edit(document: Document) -> None:
        """Write the selected value."""
        _walk(document, path[:-1])[path[-1]] = value

    return edit


def _copy(source: tuple[str | int, ...], destination: tuple[str | int, ...]) -> Edit:
    """Replace one value with a copy of another value of the same document."""

    def edit(document: Document) -> None:
        """Copy the selected value."""
        _walk(document, destination[:-1])[destination[-1]] = dict(_walk(document, source))

    return edit


def _pop(*path: str | int) -> Edit:
    """Remove the last member of the array at one path."""

    def edit(document: Document) -> None:
        """Shorten the selected array."""
        _walk(document, path).pop()

    return edit


def _append(*path: str | int, value: object) -> Edit:
    """Add one member to the array at one path."""

    def edit(document: Document) -> None:
        """Lengthen the selected array."""
        _walk(document, path).append(value)

    return edit


def _reverse(*path: str | int) -> Edit:
    """Reverse the array at one path."""

    def edit(document: Document) -> None:
        """Reorder the selected array."""
        _walk(document, path).reverse()

    return edit


@pytest.mark.parametrize(
    ("layout", "expected"),
    [
        ("neuron_by_step_matrix", _NEURON_EVENTS),
        ("step_by_neuron_matrix", _NEURON_EVENTS),
        ("binary_channel", _CHANNEL_EVENTS),
    ],
)
def test_each_layout_yields_its_original_occurrences(
    tmp_path: Path, layout: Layout, expected: tuple[LogicalEvent, ...]
) -> None:
    """Decode every observed position, keeping equal-tick occurrences in source order."""
    capture = retained_capture(layout)
    prepared = _prepare(capture, tmp_path / "objects")
    assert prepared.events == expected == capture.events
    assert prepared.window == capture.selection.capture_window
    stream = capture.selection.streams[0]
    assert isinstance(stream, LogicalSelection) and prepared.units == stream.unit_ids
    assert prepared.chunk_limit == 2


_REFUSALS: list[tuple[Layout, str, Edit, str]] = [
    (
        "neuron_by_step_matrix",
        "plan",
        _set("plan_version", value="logical-spike-capture-plan.author-r1"),
        "unavailable simulator capture plan profile",
    ),
    ("neuron_by_step_matrix", "plan", _set("source", value=[]), "simulation source must be"),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("source", "source_mode", value="live_capture"),
        "unavailable simulator source adapter",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("source", "backend", value="native"),
        "unavailable simulator source adapter",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("source", "source_kind", value="event_list"),
        "unavailable simulator observation layout",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("population", "unit_ids", value="3"),
        "unit IDs must be an array",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("population", "unit_ids", 1, value="011"),
        "unit ID requires a canonical decimal string",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("population", "unit_ids", 1, value="12"),
        "plan differs from the original complete unit inventory",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("population", "unit_kind", value="binary_output_channel"),
        "plan differs from the original complete unit inventory",
    ),
    (
        "binary_channel",
        "plan",
        _set("population", "unit_kind", value="neuron"),
        "plan differs from the original complete unit inventory",
    ),
    (
        "neuron_by_step_matrix",
        "header",
        _set("capture_lane", value="file"),
        "the earlier header must identify the simulation capture lane",
    ),
    (
        "neuron_by_step_matrix",
        "header",
        _set("timebase", "clock_identity", value="another-clock"),
        "earlier capture plan identifies a different native timebase",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("time_mapping", "header_timebase_ref", "schema_id", value="spike_log.timebase"),
        "simulation inputs require untyped raw references",
    ),
    (
        "neuron_by_step_matrix",
        "timebase",
        _set("source_unit", value="modeled_ordinal_step"),
        "selected simulator time mapping differs from the original source",
    ),
    (
        "step_by_neuron_matrix",
        "timebase",
        _set("source_unit", value="modeled_time_step"),
        "selected simulator time mapping differs from the original source",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("time_mapping", "kind", value="ordinal_convention"),
        "selected simulator time mapping differs from the original source",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("time_mapping", "native_tick_origin", value="90"),
        "selected simulator time mapping differs from the original source",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("time_mapping", "ticks_per_source_step", value="0"),
        "selected simulator time mapping differs from the original source",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("window", "observation_phase", value="output_position"),
        "selected simulator observation window is invalid",
    ),
    (
        "binary_channel",
        "plan",
        _set("window", "observation_phase", value="after_update"),
        "selected simulator observation window is invalid",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("window", "start_step", value="7"),
        "selected simulator observation window is invalid",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("window", "start_step", value="-1"),
        "selected simulator observation window is invalid",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("source_before_matches", value=False),
        "source has no matching original input receipts",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("source", "input_refs", value=[]),
        "source has no matching original input receipts",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _pop("inputs"),
        "original input population differs from the source plan",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _reverse("source", "input_refs"),
        "original input population differs from the source plan",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("inputs", 0, "bytes", value=True),
        "original consumed input differs from the planned identity",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("inputs", 1, "bytes", value=1),
        "original consumed input differs from the planned identity",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("inputs", 0, "sha256", value="0" * 64),
        "original consumed input differs from the planned identity",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _copy(("source", "source_files_ref"), ("source", "environment_ref")),
        "original environment differs from the earlier selected header",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("window", "requests_ref", value="request 0"),
        "source reference must be an object",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _set("receipt_version", value="logical-spike-capture-receipt.author-r1"),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _set("outcome", value="interrupted"),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _set("completed_request_indices", value=["0", "1"]),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _set("observed_window", "stop_step", value="5"),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _copy(("raw_result_ref",), ("plan_ref",)),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "receipt",
        _copy(("plan_ref",), ("raw_result_ref",)),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _copy(("source", "source_files_ref"), ("codec_ref",)),
        "source receipt does not complete the exact earlier capture",
    ),
    (
        "neuron_by_step_matrix",
        "law",
        _set("selection", value="one modelled step"),
        "source reference must be an object",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("chunk_record_limit", value="0"),
        "recording limits widen the earlier capture scope",
    ),
    (
        "neuron_by_step_matrix",
        "plan",
        _set("chunk_record_limit", value="65536"),
        "recording limits widen the earlier capture scope",
    ),
    (
        "neuron_by_step_matrix",
        "limits",
        _set("chunk_record_limit", value=3),
        "recording limits widen the earlier capture scope",
    ),
    (
        "neuron_by_step_matrix",
        "limits",
        _set("max_events", value=WIRE.max_events - 1),
        "recording limits widen the earlier capture scope",
    ),
    (
        "neuron_by_step_matrix",
        "limits",
        _set("max_chunks", value=True),
        "recording limits widen the earlier capture scope",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("step", value=7),
        "the observer step is missing",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("step", value="execute-reservoir-esn"),
        "observer output differs from the selected simulation adapter",
    ),
    (
        "step_by_neuron_matrix",
        "raw",
        _set("step", value="execute-feedforward-lif"),
        "observer output differs from the selected simulation adapter",
    ),
    (
        "binary_channel",
        "raw",
        _set("step", value="execute-cordiv-2"),
        "observer output differs from the selected simulation adapter",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _pop("output", "spike_matrix_neuron_by_step"),
        "feedforward matrix differs from the complete unit inventory",
    ),
    (
        "neuron_by_step_matrix",
        "raw",
        _set("output", "spike_matrix_neuron_by_step", 0, 0, value=2),
        "observer matrices require integer bits",
    ),
    (
        "step_by_neuron_matrix",
        "raw",
        _set("output", "returned_complete_spike_states_step_by_neuron", 0, 0, value=True),
        "observer matrices require integer bits",
    ),
    (
        "step_by_neuron_matrix",
        "raw",
        _append("output", "returned_complete_spike_states_step_by_neuron", value=[0, 0]),
        "observed matrix differs from the selected window and inventory",
    ),
    (
        "step_by_neuron_matrix",
        "raw",
        _append("output", "returned_complete_spike_states_step_by_neuron", 0, value=0),
        "observed matrix differs from the selected window and inventory",
    ),
    (
        "binary_channel",
        "raw",
        _pop("output", "output_bits"),
        "observer output ends before the selected window closes",
    ),
    (
        "neuron_by_step_matrix",
        "observation",
        _set("event_count", value="5"),
        "observation digest or original source scope differs from the earlier record",
    ),
    (
        "neuron_by_step_matrix",
        "observation",
        _copy(("raw_result_ref",), ("plan_ref",)),
        "observation digest or original source scope differs from the earlier record",
    ),
    (
        "neuron_by_step_matrix",
        "observation",
        _copy(("plan_ref",), ("raw_result_ref",)),
        "observation digest or original source scope differs from the earlier record",
    ),
    (
        "neuron_by_step_matrix",
        "execute",
        _copy(("outputs", 0, "ref"), ("observer_ref",)),
        "observation digest or original source scope differs from the earlier record",
    ),
    (
        "neuron_by_step_matrix",
        "execute",
        _set("outputs", 0, "output_id", value="hidden"),
        "original Execute output does not bind the acquired source",
    ),
    (
        "neuron_by_step_matrix",
        "execute",
        _set("outputs", 0, "step", value="execute-feedforward-other"),
        "original Execute output does not bind the acquired source",
    ),
    (
        "neuron_by_step_matrix",
        "execute",
        _copy(("observer_ref",), ("outputs", 0, "ref")),
        "original Execute output does not bind the acquired source",
    ),
    (
        "neuron_by_step_matrix",
        "execute",
        _set("outputs", 0, "ordered_events", 2, "tick", value=141),
        "decoded events differ from the original Execute occurrence order",
    ),
    (
        "neuron_by_step_matrix",
        "observation",
        _set("ordered_records_sha256", value="sha256:" + "0" * 64),
        "decoded events differ from the earlier conversion observation",
    ),
]


@pytest.mark.parametrize(("layout", "role", "edit", "message"), _REFUSALS)
def test_a_changed_retained_document_is_refused(
    tmp_path: Path, layout: Layout, role: str, edit: Edit, message: str
) -> None:
    """Refuse a capture whose changed document no longer agrees with its earlier record."""
    capture = retained_capture(layout, edits={role: edit})
    with pytest.raises(ValueError, match=re.escape(message)):
        _prepare(capture, tmp_path / "objects")


def test_an_execute_output_naming_the_population_twice_is_refused(tmp_path: Path) -> None:
    """Require exactly one original Execute output for the planned population."""

    def repeat(document: Document) -> None:
        """Name the planned population in a second output."""
        document["outputs"].append(dict(document["outputs"][0]))

    capture = retained_capture(edits={"execute": repeat})
    with pytest.raises(ValueError, match="original Execute output does not bind"):
        _prepare(capture, tmp_path / "objects")


def test_a_binary_channel_needs_exactly_one_unit(tmp_path: Path) -> None:
    """Refuse a binary output observer over a population of two channels."""
    capture = retained_capture(
        "binary_channel", edits={"plan": _set("population", "unit_ids", value=["0", "1"])}
    )
    selection = replace(capture.selection, streams=(LogicalSelection(0, (0, 1), 2),))
    with pytest.raises(ValueError, match="observer output differs from the selected simulation"):
        _prepare(capture, tmp_path / "objects", selection=selection)


def test_a_population_beyond_the_selected_bound_is_refused(tmp_path: Path) -> None:
    """Refuse a planned population larger than the selection admits."""
    capture = retained_capture()
    selection = replace(capture.selection, streams=(LogicalSelection(0, (3, 11), 1),))
    with pytest.raises(ValueError, match="plan differs from the original complete unit inventory"):
        _prepare(capture, tmp_path / "objects", selection=selection)


def test_a_repeated_unit_is_refused(tmp_path: Path) -> None:
    """Refuse a population that names one unit twice."""
    capture = retained_capture(edits={"plan": _set("population", "unit_ids", value=["3", "3"])})
    selection = replace(capture.selection, streams=(LogicalSelection(0, (3, 3), 2),))
    with pytest.raises(ValueError, match="plan differs from the original complete unit inventory"):
        _prepare(capture, tmp_path / "objects", selection=selection)


def _selections(capture: RetainedCapture) -> list[NativeSelection]:
    """Return selections that do not select the original complete logical window."""
    selection = capture.selection
    window = selection.capture_window
    assert window is not None
    stream = selection.streams[0]
    return [
        replace(selection, capture_window=None),
        replace(
            selection,
            capture_projection=CaptureProjection(
                window.raw_result_ref, window.plan_ref, window.completion_receipt_ref, 1
            ),
        ),
        replace(selection, declared_order="explicit_unsorted"),
        replace(selection, streams=(stream, replace(stream, stream_id=1))),
        replace(selection, streams=(DvsSelection(0, DvsGeometry(2, 2), "minus_plus"),)),
        replace(selection, streams=(replace(stream, stream_id=1),)),
    ]


@pytest.mark.parametrize("index", range(6))
def test_a_selection_other_than_the_original_window_is_refused(tmp_path: Path, index: int) -> None:
    """Require the one complete logical stream of the original capture window."""
    capture = retained_capture()
    with pytest.raises(ValueError, match="requires the original selected logical window"):
        _prepare(capture, tmp_path / "objects", selection=_selections(capture)[index])


def test_the_three_source_files_need_distinct_identities(tmp_path: Path) -> None:
    """Refuse a window whose receipt identity repeats its plan identity."""
    capture = retained_capture()
    window = capture.selection.capture_window
    assert window is not None
    selection = replace(
        capture.selection, capture_window=replace(window, completion_receipt_ref=window.plan_ref)
    )
    with pytest.raises(ValueError, match="need distinct original identities"):
        _prepare(capture, tmp_path / "objects", selection=selection)


def test_a_changed_observation_file_is_refused(tmp_path: Path) -> None:
    """Prove the observation bytes against the window before reading them."""
    capture = retained_capture()
    with pytest.raises(ValueError, match="observed bytes differ from an earlier source reference"):
        _prepare(capture, tmp_path / "objects", observation=capture.observation + b" ")


def _total(capture: RetainedCapture) -> int:
    """Return the size of the three source files."""
    return len(capture.observation) + len(capture.plan) + len(capture.receipt)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_reference_count": 2}, "original capture inputs exceed their selected limits"),
        ({"max_reference_count": 4}, "capture reference count exceeds the selected limit"),
        ("files", "original capture inputs exceed their selected limits"),
        ("closure", "capture source closure exceeds its total byte limit"),
        ("blob", "original capture input exceeds the selected byte limit"),
    ],
)
def test_capture_sources_stay_within_the_selected_limits(
    tmp_path: Path, change: dict[str, int] | str, message: str
) -> None:
    """Refuse a capture whose files or object closure exceed the selected limits."""
    capture = retained_capture()
    if isinstance(change, dict):
        limits = replace(LIMITS, **change)
    elif change == "files":
        limits = replace(LIMITS, max_total_reference_bytes=_total(capture) - 1)
    elif change == "closure":
        limits = replace(LIMITS, max_total_reference_bytes=_total(capture) + 1)
    else:
        limits = replace(LIMITS, max_blob_bytes=len(capture.plan) - 1)
    with pytest.raises(ResourceLimit, match=message):
        _prepare(capture, tmp_path / "objects", limits=limits)


def test_more_observed_events_than_the_budget_are_refused(tmp_path: Path) -> None:
    """Stop decoding when the observed occurrences exceed the selected event budget."""
    capture = retained_capture()
    with pytest.raises(ResourceLimit, match="exceed the event limit"):
        _prepare(capture, tmp_path / "objects", budget=replace(WIRE, max_events=3))


def test_an_object_answered_beyond_the_byte_limit_is_refused(tmp_path: Path) -> None:
    """Refuse an object whose resolver answer exceeds the per-object limit."""
    capture = retained_capture()
    plan = capture.plan
    method = reference(b"observer: spike states after each update")
    limits = replace(LIMITS, max_blob_bytes=len(plan))
    with OfflineStore(capture.store(tmp_path / "objects")) as store:
        resolver = _RecordingObjects(store, {method.digest: plan + b" "}, method, tmp_path)
        with pytest.raises(ResourceLimit, match="captured source object exceeds"):
            prepare_capture(
                capture.observation,
                plan,
                capture.receipt,
                selection=capture.selection,
                resolver=resolver,
                limits=limits,
                budget=WIRE,
            )


@pytest.mark.parametrize("layout", LAYOUTS)
def test_every_layout_binds_the_same_objects(layout: Layout) -> None:
    """Keep one stored object for each identity the capture names."""
    capture = retained_capture(layout)
    window = capture.selection.capture_window
    assert window is not None
    for ref in (window.plan_ref, window.raw_result_ref, window.completion_receipt_ref):
        assert ref.digest in capture.objects
    assert capture.objects[window.plan_ref.digest] == capture.plan


def test_an_identity_named_in_two_roles_is_charged_once(tmp_path: Path) -> None:
    """Acquire a repeated identity once and charge its bytes to the closure once."""
    capture = retained_capture(
        edits={"plan": _copy(("source", "source_files_ref"), ("source", "prior_run_history_ref"))}
    )
    unnamed = json.loads(retained_capture().plan)["source"]["prior_run_history_ref"]["digest"]
    closure = sum(len(data) for digest, data in capture.objects.items() if digest != unnamed)
    exact = replace(LIMITS, max_total_reference_bytes=closure)
    assert _prepare(capture, tmp_path / "exact", limits=exact).events == _NEURON_EVENTS
    short = replace(LIMITS, max_total_reference_bytes=closure - 1)
    with pytest.raises(ResourceLimit, match="closure exceeds its total byte limit"):
        _prepare(capture, tmp_path / "short", limits=short)
