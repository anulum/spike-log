# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — retained simulated observations

"""Decode supported recorded simulator outputs into their original logical events."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from evidence_manifest_toolkit import BlobRef, Limits, Resolver, canonicalize_json

from ..logical_records import LogicalEvent
from .limits import ResourceLimit

type Document = dict[str, object]


def mapping(value: object, role: str) -> Document:
    """Require a JSON object before inspecting source-owned fields."""
    if not isinstance(value, dict):
        raise ValueError(f"{role} must be an object")
    return cast(Document, value)


def sequence(value: object, role: str) -> list[object]:
    """Keep the complete ordered arrays of the original observer."""
    if not isinstance(value, list):
        raise ValueError(f"{role} must be an array")
    return cast(list[object], value)


def decimal(value: object, role: str) -> int:
    """Decode one exact original signed or unsigned integer lexeme."""
    if not isinstance(value, str) or len(value) > 20 or not re.fullmatch(r"0|-?[1-9][0-9]*", value):
        raise ValueError(f"{role} requires a canonical decimal string")
    return int(value)


def reference(value: object) -> BlobRef:
    """Interpret the existing opaque raw source reference."""
    ref = BlobRef.from_mapping(mapping(value, "source reference"))
    if ref.digest_basis != "raw_bytes" or ref.schema_id is not None:
        raise ValueError("simulation inputs require untyped raw references")
    return ref


def match_bytes(raw: bytes, ref: BlobRef) -> None:
    """Prove the exact length and digest before interpreting an acquired input."""
    if str(len(raw)) != ref.byte_length or "sha256:" + sha256(raw).hexdigest() != ref.digest:
        raise ValueError("observed bytes differ from an earlier source reference")


def acquire(ref: BlobRef, resolver: Resolver, limits: Limits) -> bytes:
    """Read and validate one original reference under the explicit object limit."""
    raw = resolver.resolve(ref, max_bytes=limits.max_blob_bytes)
    if len(raw) > limits.max_blob_bytes:
        raise ResourceLimit("captured source object exceeds the selected byte limit")
    match_bytes(raw, ref)
    return raw


def document(data: bytes, limits: Limits, role: str) -> Document:
    """Validate the entire JSON input and preserve exact native numeric types."""
    canonicalize_json(data, limits=limits)
    return mapping(json.loads(data), role)


@dataclass(frozen=True, slots=True)
class Observation:
    """Select the observed matrix interpretation and exact earlier tick mapping."""

    kind: str
    phase: str
    units: tuple[int, ...]
    start: int
    stop: int
    step_origin: int
    tick_origin: int
    ticks_per_step: int


def _bit(value: object) -> bool:
    """Refuse nonbinary entries, including Boolean aliases."""
    if not isinstance(value, int) or type(value) is bool or value not in (0, 1):
        raise ValueError("observer matrices require integer bits")
    return value == 1


def _rows(raw: Document, scope: Observation) -> Iterator[list[object]]:
    """Choose the original observer orientation from its selected plan and step."""
    output = mapping(raw.get("output"), "observer output")
    step = raw.get("step")
    if not isinstance(step, str):
        raise ValueError("the observer step is missing")
    if scope.kind == "neuron_by_step_matrix" and step.startswith("execute-feedforward-"):
        columns = sequence(output.get("spike_matrix_neuron_by_step"), "feedforward matrix")
        if len(columns) != len(scope.units):
            raise ValueError("feedforward matrix differs from the complete unit inventory")
        for row in zip(*(sequence(value, "feedforward unit") for value in columns), strict=True):
            yield list(row)
    elif scope.kind == "step_by_neuron_matrix" and step.startswith("execute-reservoir-"):
        values = sequence(
            output.get("returned_complete_spike_states_step_by_neuron"), "reservoir matrix"
        )
        yield from (sequence(row, "observed step") for row in values)
    elif scope.kind == "binary_channel" and step == "execute-cordiv" and len(scope.units) == 1:
        for bit in sequence(output.get("output_bits"), "binary observation"):
            yield [bit]
    else:
        raise ValueError("observer output differs from the selected simulation adapter")


def events(raw: Document, scope: Observation, *, max_events: int) -> tuple[LogicalEvent, ...]:
    """Decode each original position and preserve every value and equal-tick occurrence."""
    output: list[LogicalEvent] = []
    observed_rows = 0
    for index, row in enumerate(_rows(raw, scope), start=scope.start):
        if index >= scope.stop or len(row) != len(scope.units):
            raise ValueError("observed matrix differs from the selected window and inventory")
        observed_rows += 1
        tick = scope.tick_origin + (index - scope.step_origin) * scope.ticks_per_step
        for unit, bit in zip(scope.units, row, strict=True):
            if _bit(bit):
                if len(output) >= max_events:
                    raise ResourceLimit("selected original observations exceed the event limit")
                output.append(LogicalEvent(tick, unit))
    if observed_rows != scope.stop - scope.start:
        raise ValueError("observer output ends before the selected window closes")
    return tuple(output)
