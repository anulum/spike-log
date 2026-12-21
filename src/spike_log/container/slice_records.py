# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — selected record batches

"""Select original native occurrences and encode bounded output batches."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import batched, groupby
from struct import Struct
from typing import IO, cast

from ..dvs_columns import DeclaredOrder, DvsEvent, encode_dvs_columns
from ..logical_records import LogicalEvent, encode_logical_records
from .framing import Chunk, WireLimits
from .limits import ResourceLimit
from .native import DvsSelection, LogicalSelection, NativeStream
from .replay import TimedRecord, TimedReplay, _StagedRecords
from .slice_plan import SlicePlan

_ORIGINAL_ORDINAL = Struct("<Q")


def selected_streams(replay: TimedReplay, plan: SlicePlan) -> tuple[NativeStream, ...]:
    """Require every selected stream and logical unit in the earlier inventory."""
    earlier = {stream.stream_id: stream for stream in replay.source_selection.streams}
    if not earlier.keys() >= set(plan.stream_ids):
        raise ValueError("slice selects an undeclared source stream")
    for row in plan.channels:
        source = earlier[row.stream_id]
        if not isinstance(source, LogicalSelection) or not set(source.unit_ids) >= set(
            row.unit_ids
        ):
            raise ValueError("slice selects an undeclared logical channel")
    return tuple(earlier[stream] for stream in plan.stream_ids)


def spool_selection(
    replay: TimedReplay,
    plan: SlicePlan,
    kept: _StagedRecords,
    ordinal_output: IO[bytes],
    max_events: int,
) -> int:
    """Keep the selected values and write each original ordinal in output order."""
    streams = set(plan.stream_ids)
    units = {row.stream_id: frozenset(row.unit_ids) for row in plan.channels}
    total = selected = 0
    for ordinal, row in enumerate(replay.records):
        total += 1
        if row.stream_id not in streams or not plan.start_tick <= row.event.tick < plan.stop_tick:
            continue
        allowed = units.get(row.stream_id)
        event = row.event
        if allowed is not None and (
            not isinstance(event, LogicalEvent) or event.unit_id not in allowed
        ):
            continue
        if selected >= max_events:
            raise ResourceLimit("slice exceeds its selected event budget")  # pragma: no cover
        kept.append(row.stream_id, (event,))
        ordinal_output.write(_ORIGINAL_ORDINAL.pack(ordinal))
        selected += 1
    if total != replay.binding.container.event_count:
        raise ValueError(  # pragma: no cover
            "slice source did not start at the first original occurrence"
        )
    return selected


def encode_selected(
    records: Iterator[TimedRecord],
    streams: tuple[NativeStream, ...],
    order: DeclaredOrder,
    budget: WireLimits,
) -> Iterator[Chunk]:
    """Render bounded adjacent groups in the same interleaved source order."""
    decoders = {stream.stream_id: stream for stream in streams}
    width = max(1, min(4096, budget.max_payload_bytes // 16))
    for stream_id, rows in groupby(records, key=lambda item: item.stream_id):
        stream = decoders[stream_id]
        for batch in batched(rows, width, strict=False):
            least = min(row.event.tick for row in batch)
            greatest = max(row.event.tick for row in batch)
            if isinstance(stream, DvsSelection):
                dvs = cast(tuple[DvsEvent, ...], tuple(row.event for row in batch))
                body = encode_dvs_columns(
                    dvs,
                    geometry=stream.geometry,
                    stream_id=stream_id,
                    polarity=stream.polarity,
                    declared_order=order,
                    max_events=budget.max_events,
                    max_payload_bytes=budget.max_payload_bytes,
                )
                yield Chunk(
                    stream_id, len(dvs), least, greatest, "canonical_event_columns_le_v1", body
                )
            else:
                logical = cast(tuple[LogicalEvent, ...], tuple(row.event for row in batch))
                body = encode_logical_records(
                    logical,
                    unit_ids=stream.unit_ids,
                    max_units=stream.max_units,
                    max_events=budget.max_events,
                    max_payload_bytes=budget.max_payload_bytes,
                )
                yield Chunk(
                    stream_id, len(logical), least, greatest, "source_side_stream_bytes", body
                )
