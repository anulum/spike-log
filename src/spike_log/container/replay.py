# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — bounded logical replay

"""Read timed records after native verification and detached Common binding."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from struct import Struct
from tempfile import TemporaryFile
from typing import IO

from evidence_manifest_toolkit import Limits, Resolver, SchemaRegistry, VerificationReport

from ..dvs_columns import DvsEvent
from ..logical_records import LogicalEvent
from .capture_window import CaptureWindow
from .framing import WireLimits
from .limits import ResourceLimit
from .manifest import (
    CommonReplayVerification,
    DetachedBinding,
    _bind_manifest,
    _check_replay_report,
)
from .native import NativeSelection, TimedEvent, _verify_native

_RECORD = Struct("<qQHHbHB")


@dataclass(frozen=True, slots=True)
class TimedRecord:
    """Represent one original timed occurrence in file order.

    Attributes
    ----------
    stream_id : int
        Original chunk stream identity, also retained for logical events.
    event : TimedEvent
        Original native DVS or logical event.
    """

    stream_id: int
    event: TimedEvent


@dataclass(frozen=True, slots=True)
class TimedReplay:
    """Own the binding and single-pass record stream for an open replay.

    Attributes
    ----------
    binding : DetachedBinding
        Native and Common integrity results for the exact source.
    records : Iterator of TimedRecord
        Verified ordered occurrences. Consume while the context is open.
    common_report : VerificationReport
        Original eligible Toolkit report bound to this recording and policy.
    capture_window : CaptureWindow or None
        Verified source-window metadata, when selected by the logical codec.
    header : bytes
        The earlier canonical header checked against the actual source.
    maximum_tick : int or None
        Highest decoded timed coordinate, or None for no timed records.
    source_selection : NativeSelection
        Earlier verified codec, geometry, inventory and ordering context.
    """

    binding: DetachedBinding
    records: Iterator[TimedRecord]
    common_report: VerificationReport
    capture_window: CaptureWindow | None
    header: bytes
    maximum_tick: int | None
    source_selection: NativeSelection


@dataclass(slots=True)
class _StagedRecords:
    """Hold a bounded private stream of verified native values."""

    file: IO[bytes]
    max_bytes: int
    maximum_tick: int | None = None

    def append(self, stream_id: int, events: tuple[TimedEvent, ...]) -> None:
        """Store a checked batch without reading from the original container again."""
        if self.file.tell() + _RECORD.size * len(events) > self.max_bytes:
            raise ResourceLimit("timed replay exceeds its scratch byte budget")
        for event in events:
            self.maximum_tick = (
                event.tick if self.maximum_tick is None else max(self.maximum_tick, event.tick)
            )
            if isinstance(event, DvsEvent):
                record = _RECORD.pack(event.tick, 0, event.x, event.y, event.polarity, stream_id, 1)
            else:
                record = _RECORD.pack(event.tick, event.unit_id, 0, 0, 0, stream_id, 0)
            self.file.write(record)

    def records(self, count: int) -> Iterator[TimedRecord]:
        """Visit the checked occurrences in their original order and multiplicity."""
        self.file.seek(0)
        for _ in range(count):
            tick, unit, x, y, polarity, stream_id, dvs = _RECORD.unpack(
                self.file.read(_RECORD.size)
            )
            event = DvsEvent(tick, x, y, polarity, stream_id) if dvs else LogicalEvent(tick, unit)
            yield TimedRecord(stream_id, event)


@contextmanager
def open_timed_replay(
    path: Path,
    manifest_json: bytes,
    *,
    selection: NativeSelection,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    max_replay_bytes: int,
    registry: SchemaRegistry,
    resolver: Resolver,
    common_verification: CommonReplayVerification,
    selection_source: bytes | None = None,
) -> Iterator[TimedReplay]:
    """Stage and expose the complete verified timed sequence for logical replay.

    Parameters
    ----------
    path : Path
        Original ordered container file, opened once by the native reader.
    manifest_json : bytes
        Separate Common declaration bound to the actual raw file identity.
    selection : NativeSelection
        Earlier selected preamble and interpretation.
    scratch : Path
        Existing owned directory for temporary index and record storage.
    limits : Limits
        Common document, object and reference closure bounds.
    budget : WireLimits
        Native file, index, chunk, payload and timed occurrence limits.
    max_replay_bytes : int
        Exact nonnegative maximum bytes for the timed-record spool.
    registry : SchemaRegistry
        Independently selected static registry.
    resolver : Resolver
        Offline resolver of the original Common objects, including the raw container.
    common_verification : CommonReplayVerification
        Require an eligible Toolkit report for the same manifest, registry,
        policy and raw payload before exposing any timed records.
    selection_source : bytes or None
        Exact selected file bytes when supplied by a file consumer.

    Yields
    ------
    TimedReplay
        Exact ordered native values after whole-file and Common binding checks.
        The context owns the spool and closes it on exit.

    Raises
    ------
    ValueError
        The replay quota, original framing, decoder context or exact binding disagrees.
    EmtError
        Toolkit refuses the detached Common source or cannot resolve a required object.
    OSError
        Native input or scratch acquisition fails.

    Notes
    -----
    This iterator has no timed delivery or external effects. Consumers
    independently require trust and domain admission for those operations.
    """
    if type(max_replay_bytes) is not int or max_replay_bytes < 0:
        raise ValueError("timed replay requires a nonnegative scratch byte budget")
    with TemporaryFile(mode="w+b", dir=scratch) as file:
        staged = _StagedRecords(file, max_replay_bytes)
        verified = _verify_native(
            path,
            selection=selection,
            scratch=scratch,
            limits=limits,
            budget=budget,
            stage_records=staged.append,
        )
        binding = _bind_manifest(
            verified,
            manifest_json,
            limits=limits,
            registry=registry,
            resolver=resolver,
        )
        report = _check_replay_report(
            binding,
            common_verification,
            registry,
            selection=selection,
            limits=limits,
            selection_source=selection_source,
            resolver=resolver,
        )
        yield TimedReplay(
            binding,
            staged.records(verified.event_count),
            report,
            selection.capture_window,
            selection.preamble.header,
            staged.maximum_tick,
            selection,
        )
