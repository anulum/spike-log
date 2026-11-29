# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — retained simulation bindings

"""Prove earlier simulator plan, input, completed receipt and ordered source values."""

from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from evidence_manifest_toolkit import Limits, Resolver, canonicalize_json

from ..logical_records import LogicalEvent
from .capture_window import CaptureWindow
from .framing import WireLimits
from .limits import ResourceLimit
from .native import LogicalSelection, NativeSelection
from .sim_observation import (
    Document,
    Observation,
    decimal,
    document,
    events,
    mapping,
    match_bytes,
    reference,
    sequence,
)
from .sim_plan import _inputs, _setup, _Sources


@dataclass(frozen=True, slots=True)
class Capture:
    """Keep the verified source window and bounded selected codec values."""

    window: CaptureWindow
    events: tuple[LogicalEvent, ...]
    units: tuple[int, ...]
    chunk_limit: int


def _selection(selection: NativeSelection) -> tuple[LogicalSelection, CaptureWindow]:
    """Require the source-selected full original logical window."""
    streams = selection.streams
    window = selection.capture_window
    if (
        window is None
        or selection.capture_projection is not None
        or selection.declared_order != "per_stream_nondecreasing"
        or len(streams) != 1
        or not isinstance(streams[0], LogicalSelection)
        or streams[0].stream_id != 0
    ):
        raise ValueError("simulation recording requires the original selected logical window")
    return streams[0], window


def _completion(
    plan: Document, receipt: Document, window: CaptureWindow, sources: _Sources, scope: Observation
) -> Document:
    """Verify closed original scope and acquire the earlier observation identity."""
    selected = {
        "start_step": str(scope.start),
        "stop_step": str(scope.stop),
        "observation_phase": scope.phase,
    }
    if (
        receipt.get("receipt_version") != "logical-spike-capture-receipt.author-r2"
        or receipt.get("outcome") != "completed"
        or receipt.get("completed_request_indices") != ["0"]
        or receipt.get("observed_window") != selected
        or reference(receipt.get("plan_ref")) != window.plan_ref
        or reference(receipt.get("raw_result_ref")) != window.raw_result_ref
        or reference(plan.get("codec_ref")) != window.codec_ref
    ):
        raise ValueError("source receipt does not complete the exact earlier capture")
    sources.get(window.codec_ref)
    return document(
        sources.named(receipt, "observation_ref"), sources.limits, "conversion observation"
    )


def _projection(
    data: tuple[LogicalEvent, ...],
    raw: Document,
    plan: Document,
    observation: Document,
    window: CaptureWindow,
    sources: _Sources,
    source: Document,
) -> None:
    """Compare decoded order with the earlier observer trace and committed occurrence identity."""
    count = len(data)
    original = document(
        sources.named(observation, "retained_execute_ref"), sources.limits, "original Execute"
    )
    name = mapping(plan.get("population"), "population").get("population_id")
    if (
        reference(observation.get("plan_ref")) != window.plan_ref
        or reference(observation.get("raw_result_ref")) != window.raw_result_ref
        or observation.get("event_count") != str(count)
        or count != window.timed_event_count
        or reference(original.get("observer_ref")) != reference(source.get("source_method_ref"))
    ):
        raise ValueError(
            "observation digest or original source scope differs from the earlier record"
        )
    candidates = (
        mapping(row, "Execute output")
        for row in sequence(original.get("outputs"), "Execute outputs")
    )
    selected = [row for row in candidates if row.get("output_id") == name]
    if (
        len(selected) != 1
        or selected[0].get("step") != raw.get("step")
        or reference(selected[0].get("ref")) != window.raw_result_ref
    ):
        raise ValueError("original Execute output does not bind the acquired source")
    occurrences = [
        {"ordinal": ordinal, "tick": row.tick, "neuron": row.unit_id}
        for ordinal, row in enumerate(data)
    ]
    original_order = canonicalize_json(
        json.dumps(selected[0].get("ordered_events")).encode(), limits=sources.limits
    )
    if original_order != canonicalize_json(json.dumps(occurrences).encode(), limits=sources.limits):
        raise ValueError("decoded events differ from the original Execute occurrence order")
    projection = canonicalize_json(
        json.dumps([[row.tick, row.unit_id] for row in data]).encode(), limits=sources.limits
    )
    if observation.get("ordered_records_sha256") != "sha256:" + sha256(projection).hexdigest():
        raise ValueError("decoded events differ from the earlier conversion observation")


def prepare_capture(
    raw: bytes,
    plan: bytes,
    receipt: bytes,
    *,
    selection: NativeSelection,
    resolver: Resolver,
    limits: Limits,
    budget: WireLimits,
) -> Capture:
    """Qualify the exact supplied original source files before creating any output."""
    stream, window = _selection(selection)
    acquired = {
        window.raw_result_ref: raw,
        window.plan_ref: plan,
        window.completion_receipt_ref: receipt,
    }
    if len(acquired) != 3:
        raise ValueError("capture plan, observation and receipt need distinct original identities")
    total = sum(map(len, acquired.values()))
    if len(acquired) > limits.max_reference_count or total > limits.max_total_reference_bytes:
        raise ResourceLimit("original capture inputs exceed their selected limits")
    sources = _Sources(resolver, limits, acquired, total)
    for ref, data in acquired.items():
        if len(data) > limits.max_blob_bytes:
            raise ResourceLimit("original capture input exceeds the selected byte limit")
        match_bytes(data, ref)
    earlier = document(plan, limits, "capture plan")
    source, scope = _setup(earlier, selection, stream, sources)
    capture = document(raw, limits, "raw simulation")
    _inputs(capture, source, mapping(earlier.get("window"), "capture window"), sources, selection)
    observed = _completion(
        earlier, document(receipt, limits, "completion receipt"), window, sources, scope
    )
    law = document(
        sources.named(mapping(earlier.get("time_mapping"), "time mapping"), "method_ref"),
        limits,
        "time method",
    )
    for key in ("selection", "correction"):
        sources.named(law, key)
    planned_limits = document(sources.named(earlier, "limits_ref"), limits, "plan limits")
    chunk_limit = decimal(earlier.get("chunk_record_limit"), "planned chunk limit")
    if (
        not 0 < chunk_limit <= 65535
        or planned_limits.get("chunk_record_limit") != chunk_limit
        or any(
            type(planned_limits.get(name)) is not int
            or cast(int, planned_limits[name]) < getattr(budget, name)
            for name in (
                "max_chunks",
                "max_events",
                "max_index_bytes",
                "max_output_bytes",
                "max_payload_bytes",
            )
        )
    ):
        raise ValueError("recording limits widen the earlier capture scope")
    decoded = events(capture, scope, max_events=budget.max_events)
    _projection(decoded, capture, earlier, observed, window, sources, source)
    return Capture(window, decoded, scope.units, chunk_limit)
