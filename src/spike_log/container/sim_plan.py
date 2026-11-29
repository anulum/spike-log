# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — earlier simulator plan

"""Match the earlier simulator plan, complete scope and consumed input identities."""

from __future__ import annotations

import json
from dataclasses import dataclass

from evidence_manifest_toolkit import BlobRef, Limits, Resolver, canonicalize_json

from .limits import ResourceLimit
from .native import LogicalSelection, NativeSelection
from .sim_observation import (
    Document,
    Observation,
    acquire,
    decimal,
    document,
    mapping,
    reference,
    sequence,
)


@dataclass(slots=True)
class _Sources:
    """Acquire the earlier evidence tree within one finite object and total-byte budget."""

    resolver: Resolver
    limits: Limits
    objects: dict[BlobRef, bytes]
    total: int

    def get(self, ref: BlobRef) -> bytes:
        """Verify each exact opaque identity once and reuse unchanged bytes."""
        stored = self.objects.get(ref)
        if stored is not None:
            return stored
        if len(self.objects) >= self.limits.max_reference_count:
            raise ResourceLimit("capture reference count exceeds the selected limit")
        raw = acquire(ref, self.resolver, self.limits)
        self.total += len(raw)
        if self.total > self.limits.max_total_reference_bytes:
            raise ResourceLimit("capture source closure exceeds its total byte limit")
        self.objects[ref] = raw
        return raw

    def named(self, record: Document, field: str) -> bytes:
        """Acquire the exact reference in one earlier source role."""
        return self.get(reference(record.get(field)))


def _setup(
    plan: Document, selection: NativeSelection, stream: LogicalSelection, sources: _Sources
) -> tuple[Document, Observation]:
    """Validate source mode, original unit population, runtime and exact tick interpretation."""
    if plan.get("plan_version") != "logical-spike-capture-plan.author-r2":
        raise ValueError("unavailable simulator capture plan profile")
    source = mapping(plan.get("source"), "simulation source")
    kind = source.get("source_kind")
    if (
        source.get("source_mode") != "historical_raw_conversion"
        or source.get("backend") != "python"
    ):
        raise ValueError("unavailable simulator source adapter")
    if kind not in ("neuron_by_step_matrix", "step_by_neuron_matrix", "binary_channel"):
        raise ValueError("unavailable simulator observation layout")
    population = mapping(plan.get("population"), "unit population")
    units = tuple(decimal(v, "unit ID") for v in sequence(population.get("unit_ids"), "unit IDs"))
    expected_kind = "binary_output_channel" if kind == "binary_channel" else "neuron"
    if (
        units != stream.unit_ids
        or len(units) > stream.max_units
        or len(set(units)) != len(units)
        or population.get("unit_kind") != expected_kind
    ):
        raise ValueError("plan differs from the original complete unit inventory")
    header = document(selection.preamble.header, sources.limits, "earlier header")
    if header.get("capture_lane") != "simulation":
        raise ValueError("the earlier header must identify the simulation capture lane")
    header_timebase = mapping(header.get("timebase"), "earlier timebase")
    time = mapping(plan.get("time_mapping"), "time mapping")
    identity = reference(time.get("header_timebase_ref"))
    declared = canonicalize_json(json.dumps(header_timebase).encode(), limits=sources.limits)
    if sources.get(identity) != declared:
        raise ValueError("earlier capture plan identifies a different native timebase")
    clock_role = "modeled_seconds" if kind == "neuron_by_step_matrix" else "ordinal_convention"
    time_unit = "modeled_time_step" if kind == "neuron_by_step_matrix" else "modeled_ordinal_step"
    tick_origin = decimal(time.get("native_tick_origin"), "native origin")
    ticks_per_step = decimal(time.get("ticks_per_source_step"), "ticks per step")
    if (
        time.get("kind") != clock_role
        or header_timebase.get("source_unit") != time_unit
        or header_timebase.get("origin_ticks") != str(tick_origin)
        or ticks_per_step <= 0
    ):
        raise ValueError("selected simulator time mapping differs from the original source")
    window = mapping(plan.get("window"), "capture window")
    phase = "output_position" if kind == "binary_channel" else "after_update"
    start = decimal(window.get("start_step"), "start step")
    stop = decimal(window.get("stop_step"), "stop step")
    if window.get("observation_phase") != phase or not 0 <= start <= stop:
        raise ValueError("selected simulator observation window is invalid")
    return source, Observation(
        kind,
        phase,
        units,
        start,
        stop,
        decimal(time.get("source_step_origin"), "source origin"),
        tick_origin,
        ticks_per_step,
    )


def _inputs(
    raw: Document, source: Document, window: Document, sources: _Sources, selection: NativeSelection
) -> None:
    """Reconcile the actual consumed ordered source inputs and independently read their bytes."""
    before = sequence(raw.get("inputs"), "consumed input receipts")
    input_refs = tuple(
        reference(ref) for ref in sequence(source.get("input_refs"), "planned input references")
    )
    if raw.get("source_before_matches") is not True or not input_refs:
        raise ValueError("source has no matching original input receipts")
    if len(input_refs) != len(before) or input_refs[0] != reference(
        source.get("configuration_ref")
    ):
        raise ValueError("original input population differs from the source plan")
    for raw_input, planned in zip(before, input_refs, strict=True):
        consumed = mapping(raw_input, "consumed input")
        size = consumed.get("bytes")
        if (
            not isinstance(size, int)
            or type(size) is bool
            or str(size) != planned.byte_length
            or consumed.get("sha256") != planned.digest[7:]
        ):
            raise ValueError("original consumed input differs from the planned identity")
        sources.get(planned)
    environment = reference(source.get("environment_ref"))
    if environment != reference(
        document(selection.preamble.environment_ref, sources.limits, "environment")
    ):
        raise ValueError("original environment differs from the earlier selected header")
    for field in (
        "source_method_ref",
        "source_files_ref",
        "configuration_codec_ref",
        "prior_run_history_ref",
        "environment_ref",
    ):
        sources.named(source, field)
    for field in ("completion_method_ref", "requests_ref"):
        sources.named(window, field)
