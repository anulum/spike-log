# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — native payload verification

"""Verify decoded Spike Log records against an independently selected source."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

from evidence_manifest_toolkit import Limits, canonicalize_json

from ..dvs_columns import (
    DeclaredOrder,
    DvsEvent,
    DvsGeometry,
    PolarityConvention,
    decode_dvs_columns,
)
from ..logical_records import LogicalEvent, decode_logical_records
from .capture_window import CaptureProjection, CaptureWindow, _select_window
from .framing import Chunk, Preamble, WireLimits
from .reader import WireInspection, _read_path


@dataclass(frozen=True, slots=True)
class DvsSelection:
    """Declare one independently selected DVS stream.

    Attributes
    ----------
    stream_id : int
        Original uint16 source stream identity.
    geometry : DvsGeometry
        Earlier selected sensor extent.
    polarity : PolarityConvention
        Earlier selected numeric polarity convention.
    """

    stream_id: int
    geometry: DvsGeometry
    polarity: PolarityConvention


@dataclass(frozen=True, slots=True)
class LogicalSelection:
    """Declare one independently selected logical stream.

    Attributes
    ----------
    stream_id : int
        Original uint16 source stream identity.
    unit_ids : tuple of int
        Complete earlier source population, including silent units.
    max_units : int
        Maximum unit inventory size admitted for this source.
    """

    stream_id: int
    unit_ids: tuple[int, ...]
    max_units: int


type NativeStream = DvsSelection | LogicalSelection
type TimedEvent = DvsEvent | LogicalEvent


@dataclass(frozen=True, slots=True)
class NativeSelection:
    """Supply the exact canonical preamble and the earlier native interpretation.

    Attributes
    ----------
    preamble : Preamble
        Independently selected canonical claims, references and header bytes.
    streams : tuple of NativeStream
        Complete selection of supported timed source streams.
    declared_order : DeclaredOrder
        Earlier acquisition order policy. The reader does not sort records.
    capture_window : CaptureWindow or None
        Exact earlier selected source bindings for a logical capture window.
    capture_projection : CaptureProjection or None
        For a slice, the independently selected immediate parent, earlier
        derivation bindings and derived extent of the unchanged original window.
    """

    preamble: Preamble
    streams: tuple[NativeStream, ...]
    declared_order: DeclaredOrder
    capture_window: CaptureWindow | None = None
    capture_projection: CaptureProjection | None = None


def _selected_streams(selection: NativeSelection) -> dict[int, NativeStream]:
    """Check the complete selected inventory before opening the container."""
    if selection.declared_order not in ("per_stream_nondecreasing", "explicit_unsorted"):
        raise ValueError("unsupported selected stream order")
    resources: dict[int, NativeStream] = {}
    for stream in selection.streams:
        identity = stream.stream_id
        if type(identity) is not int or not 0 <= identity <= 65535:
            raise ValueError("selected stream identity must be a uint16 integer")
        if identity in resources:
            raise ValueError("duplicate selected stream identity")
        resources[identity] = stream
    return resources


@dataclass(slots=True)
class _NativeChecks:
    """Hold the bounded prior-order state for one file traversal."""

    streams: dict[int, NativeStream]
    order: DeclaredOrder
    budget: WireLimits
    last_tick: dict[int, int] = field(default_factory=dict, init=False)

    def _decode(self, chunk: Chunk, stream: NativeStream) -> tuple[TimedEvent, ...]:
        """Decode one batch only with its earlier declared stream codec."""
        if isinstance(stream, DvsSelection):
            if chunk.encoding != "canonical_event_columns_le_v1":
                raise ValueError("selected DVS codec differs from the chunk encoding")
            return decode_dvs_columns(
                chunk.payload,
                event_count=chunk.event_count,
                geometry=stream.geometry,
                stream_id=stream.stream_id,
                polarity=stream.polarity,
                declared_order=self.order,
                max_events=self.budget.max_events,
                max_payload_bytes=self.budget.max_payload_bytes,
            )
        if chunk.encoding != "source_side_stream_bytes":
            raise ValueError("selected logical codec differs from the chunk encoding")
        return decode_logical_records(
            chunk.payload,
            event_count=chunk.event_count,
            unit_ids=stream.unit_ids,
            max_events=self.budget.max_events,
            max_payload_bytes=self.budget.max_payload_bytes,
            max_units=stream.max_units,
        )

    def decode_checked(self, chunk: Chunk) -> tuple[TimedEvent, ...]:
        """Compare native tick extrema and preserve the declared order through stream switches."""
        if chunk.event_count == 0:
            raise ValueError("metadata requires its selected auxiliary source decoder")
        stream = self.streams.get(chunk.stream_id)
        if stream is None:
            raise ValueError("chunk stream is absent from the earlier source selection")
        events = self._decode(chunk, stream)
        least = min(event.tick for event in events)
        greatest = max(event.tick for event in events)
        if (least, greatest) != (chunk.first_tick, chunk.last_tick):
            raise ValueError("decoded tick extrema differ from the chunk bounds")
        if self.order == "per_stream_nondecreasing":
            first_tick = events[0].tick
            previous = self.last_tick.get(chunk.stream_id, first_tick)
            if previous > first_tick or any(a.tick > b.tick for a, b in pairwise(events)):
                raise ValueError("decoded event order descends within the selected stream")
            self.last_tick[chunk.stream_id] = events[-1].tick
        return events


def verify_native(
    path: Path, *, selection: NativeSelection, scratch: Path, limits: Limits, budget: WireLimits
) -> WireInspection:
    """Check complete raw framing and supported native timed records.

    Parameters
    ----------
    path : Path
        Original file whose identity is calculated from the consumed bytes.
    selection : NativeSelection
        Independently supplied canonical preamble and native source interpretation.
    scratch : Path
        Existing directory for the bounded index spool.
    limits : Limits
        Common limits for acquiring and canonicalizing individual members.
    budget : WireLimits
        Wire, payload, index, chunk and total event bounds.

    Returns
    -------
    WireInspection
        Complete framing and raw file identity after decoded checks succeed.

    Raises
    ------
    ValueError
        Framing, selected context, native records or declared order disagree,
        or an auxiliary source decoder is required.
    OSError
        Source or scratch acquisition failed.

    Notes
    -----
    Source admission and detached manifest checks require separate evidence.
    """
    return _verify_native(path, selection=selection, scratch=scratch, limits=limits, budget=budget)


def _verify_native(
    path: Path,
    *,
    selection: NativeSelection,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    stage_records: Callable[[int, tuple[TimedEvent, ...]], None] | None = None,
) -> WireInspection:
    """Traverse once with an optional private staging sink for decoded batches."""
    streams = _selected_streams(selection)
    header = json.loads(canonicalize_json(selection.preamble.header, limits=limits))
    if not isinstance(header, dict) or header.get("declared_order") != selection.declared_order:
        raise ValueError("selected stream order differs from the earlier header")
    capture = selection.capture_window
    window = _select_window(
        capture, selection.preamble, header, limits, selection.capture_projection
    )
    if capture is not None and not (
        len(streams) == 1 and isinstance(streams.get(0), LogicalSelection)
    ):
        raise ValueError("capture window requires the selected logical stream zero")
    checks = _NativeChecks(streams, selection.declared_order, budget)

    def check_chunk(chunk: Chunk) -> None:
        """Stage only decoded native records in their original file order."""
        if window is not None and window.consume(chunk):
            return
        records = checks.decode_checked(chunk)
        if stage_records is not None:
            stage_records(chunk.stream_id, records)

    verified = _read_path(
        path,
        scratch=scratch,
        limits=limits,
        budget=budget,
        expected=selection.preamble,
        check_chunk=check_chunk,
    )
    if window is not None:
        window.finish(verified.event_count)
    return verified
