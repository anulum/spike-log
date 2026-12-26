# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Hold the payload codecs and the container to their properties over generated recordings."""

from __future__ import annotations

import base64
import hashlib
import json
import struct
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final

import pytest
from evidence_manifest_toolkit import EmtError, Limits, canonicalize_json
from hypothesis import given, settings
from hypothesis import strategies as st

from spike_log import (
    DvsEvent,
    DvsGeometry,
    LogicalEvent,
    decode_dvs_columns,
    decode_logical_records,
    encode_dvs_columns,
    encode_logical_records,
)
from spike_log.container.framing import Chunk, Preamble, WireLimits
from spike_log.container.native import (
    DvsSelection,
    LogicalSelection,
    NativeSelection,
    verify_native,
)
from spike_log.container.writer import WrittenContainer, write_container
from spike_log.container_digests import Encoding
from spike_log.dvs_columns import DeclaredOrder, PolarityConvention

_LIMITS: Final = Limits(1 << 20, 1 << 20, 1 << 22, 64, 32, 64)
_WIRE: Final = WireLimits(1 << 20, 1 << 18, 1 << 16, 64, 1 << 12)
_ORDERS: Final[tuple[DeclaredOrder, ...]] = ("per_stream_nondecreasing", "explicit_unsorted")
_POLARITIES: Final[dict[PolarityConvention, tuple[int, int]]] = {
    "minus_plus": (-1, 1),
    "zero_one": (0, 1),
}
_TICKS: Final = st.integers(-(1 << 63), (1 << 63) - 1)
_STREAMS: Final = st.integers(0, (1 << 16) - 1)

type DvsCase = tuple[tuple[DvsEvent, ...], DvsGeometry, int, PolarityConvention, DeclaredOrder]
type LogicalCase = tuple[tuple[LogicalEvent, ...], tuple[int, ...]]


@st.composite
def _dvs_cases(draw: st.DrawFn) -> DvsCase:
    """Draw a sensor, one stream and its events in the declared order."""
    geometry = DvsGeometry(draw(st.integers(1, 1 << 16)), draw(st.integers(1, 1 << 16)))
    polarity = draw(st.sampled_from(tuple(_POLARITIES)))
    order = draw(st.sampled_from(_ORDERS))
    stream = draw(_STREAMS)
    ticks = draw(st.lists(_TICKS, min_size=1, max_size=12))
    if order == "per_stream_nondecreasing":
        ticks.sort()
    events = tuple(
        DvsEvent(
            tick,
            draw(st.integers(0, geometry.width - 1)),
            draw(st.integers(0, geometry.height - 1)),
            draw(st.sampled_from(_POLARITIES[polarity])),
            stream,
        )
        for tick in ticks
    )
    return events, geometry, stream, polarity, order


@st.composite
def _logical_cases(draw: st.DrawFn) -> LogicalCase:
    """Draw a complete unit inventory and occurrences of some of its units."""
    units = tuple(
        draw(st.lists(st.integers(0, (1 << 64) - 1), min_size=1, max_size=6, unique=True))
    )
    events = st.builds(LogicalEvent, _TICKS, st.sampled_from(units))
    return tuple(draw(st.lists(events, min_size=1, max_size=12))), units


def _encode_dvs(case: DvsCase) -> bytes:
    """Encode the events of one drawn sensor stream."""
    events, geometry, stream, polarity, order = case
    return encode_dvs_columns(
        events,
        geometry=geometry,
        stream_id=stream,
        polarity=polarity,
        declared_order=order,
        max_events=_WIRE.max_events,
        max_payload_bytes=_WIRE.max_payload_bytes,
    )


def _decode_dvs(payload: bytes, case: DvsCase) -> tuple[DvsEvent, ...]:
    """Decode a payload in the context of one drawn sensor stream."""
    events, geometry, stream, polarity, order = case
    return decode_dvs_columns(
        payload,
        event_count=len(events),
        geometry=geometry,
        stream_id=stream,
        polarity=polarity,
        declared_order=order,
        max_events=_WIRE.max_events,
        max_payload_bytes=_WIRE.max_payload_bytes,
    )


def _encode_logical(case: LogicalCase) -> bytes:
    """Encode the occurrences of one drawn unit inventory."""
    events, units = case
    return encode_logical_records(
        events,
        unit_ids=units,
        max_events=_WIRE.max_events,
        max_payload_bytes=_WIRE.max_payload_bytes,
        max_units=len(units),
    )


def _decode_logical(payload: bytes, case: LogicalCase) -> tuple[LogicalEvent, ...]:
    """Decode a payload in the context of one drawn unit inventory."""
    events, units = case
    return decode_logical_records(
        payload,
        event_count=len(events),
        unit_ids=units,
        max_events=_WIRE.max_events,
        max_payload_bytes=_WIRE.max_payload_bytes,
        max_units=len(units),
    )


def _changed(data: bytes, place: int, difference: int) -> bytes:
    """Return the bytes with one of them changed."""
    position = place % len(data)
    return data[:position] + bytes([data[position] ^ difference]) + data[position + 1 :]


_PLACES: Final = st.integers(0, (1 << 20) - 1)
_DIFFERENCES: Final = st.integers(1, 255)


@given(_dvs_cases())
def test_a_dvs_payload_returns_every_event_in_order(case: DvsCase) -> None:
    """Decode the exact events back, 15 bytes for each, with ties and repeats."""
    payload = _encode_dvs(case)
    assert len(payload) == 15 * len(case[0])
    assert _decode_dvs(payload, case) == case[0]


@given(_dvs_cases(), _PLACES, _DIFFERENCES)
def test_a_changed_dvs_payload_is_refused_or_read_as_other_events(
    case: DvsCase, place: int, difference: int
) -> None:
    """Never read two different payloads as the same events."""
    payload = _changed(_encode_dvs(case), place, difference)
    try:
        events = _decode_dvs(payload, case)
    except ValueError:
        return
    assert events != case[0]
    assert _encode_dvs((events, *case[1:])) == payload


@given(_dvs_cases())
def test_descending_ticks_are_refused_only_where_the_order_forbids_them(case: DvsCase) -> None:
    """Hold a payload to the declared order without sorting its events."""
    events, geometry, stream, polarity, _ = case
    payload = _encode_dvs((events, geometry, stream, polarity, "explicit_unsorted"))
    ordered: DvsCase = (events, geometry, stream, polarity, "per_stream_nondecreasing")
    if all(first.tick <= second.tick for first, second in pairwise(events)):
        assert _decode_dvs(payload, ordered) == events
    else:
        with pytest.raises(ValueError, match="nondecreasing order"):
            _decode_dvs(payload, ordered)


@given(_logical_cases())
def test_a_logical_payload_returns_every_occurrence_in_order(case: LogicalCase) -> None:
    """Decode the exact occurrences back, 16 bytes for each, with ties and repeats."""
    payload = _encode_logical(case)
    assert len(payload) == 16 * len(case[0])
    assert _decode_logical(payload, case) == case[0]


@given(_logical_cases(), _PLACES, _DIFFERENCES)
def test_a_changed_logical_payload_is_refused_or_read_as_other_occurrences(
    case: LogicalCase, place: int, difference: int
) -> None:
    """Never read two different payloads as the same occurrences."""
    payload = _changed(_encode_logical(case), place, difference)
    try:
        events = _decode_logical(payload, case)
    except ValueError:
        return
    assert events != case[0]
    assert _encode_logical((events, case[1])) == payload


def _batches[Event: (DvsEvent, LogicalEvent)](
    draw: st.DrawFn,
    events: tuple[Event, ...],
    stream: int,
    encoding: Encoding,
    encode: Callable[[tuple[Event, ...]], bytes],
) -> list[Chunk]:
    """Cut the events of one stream into consecutive batches at drawn places."""
    parts = [[events[0]]]
    for event in events[1:]:
        if draw(st.booleans()):
            parts.append([])
        parts[-1].append(event)
    return [
        Chunk(
            stream,
            len(part),
            min(event.tick for event in part),
            max(event.tick for event in part),
            encoding,
            encode(tuple(part)),
        )
        for part in parts
    ]


def _canonical(value: object) -> bytes:
    """Write one value with the Common canonicaliser."""
    return canonicalize_json(json.dumps(value).encode(), limits=_LIMITS)


type Recording = tuple[NativeSelection, tuple[Chunk, ...]]


@st.composite
def _recordings(draw: st.DrawFn, *, truthful: bool = True) -> Recording:
    """Draw a sensor stream and a logical stream whose batches alternate in a drawn order.

    A recording that is not truthful declares nondecreasing ticks whatever its events do.
    """
    events, geometry, stream, polarity, order = draw(_dvs_cases())
    occurrences, units = draw(_logical_cases())
    if truthful and order == "per_stream_nondecreasing":
        occurrences = tuple(sorted(occurrences, key=lambda event: event.tick))
    other = (stream + 1) % (1 << 16)
    waiting = [
        _batches(
            draw,
            events,
            stream,
            "canonical_event_columns_le_v1",
            lambda part: _encode_dvs((part, geometry, stream, polarity, order)),
        ),
        _batches(
            draw,
            occurrences,
            other,
            "source_side_stream_bytes",
            lambda part: _encode_logical((part, units)),
        ),
    ]
    chunks = []
    while any(waiting):
        chunks.append(draw(st.sampled_from([rest for rest in waiting if rest])).pop(0))
    declared: DeclaredOrder = order if truthful else "per_stream_nondecreasing"
    header = {
        "declared_order": declared,
        "streams": [{"source_codec": {"name": "generated", "version": "1"}}],
    }
    notes = st.fixed_dictionaries({"note": st.text(max_size=40)})
    claims, source, environment = draw(st.lists(notes, max_size=3)), draw(notes), draw(notes)
    selection = NativeSelection(
        Preamble(*map(_canonical, (claims, source, environment, header))),
        (DvsSelection(stream, geometry, polarity), LogicalSelection(other, units, len(units))),
        declared,
    )
    return selection, tuple(chunks)


def _ticks(chunks: tuple[Chunk, ...], stream: int) -> list[int]:
    """List the ticks of one stream in their file order, read straight from the payloads."""
    ticks: list[int] = []
    for chunk in chunks:
        if chunk.stream_id == stream:
            width = 8 if chunk.encoding == "canonical_event_columns_le_v1" else 16
            starts = range(0, width * chunk.event_count, width)
            ticks += [struct.unpack_from("<q", chunk.payload, start)[0] for start in starts]
    return ticks


def _write(work: Path, recording: Recording) -> tuple[Path, WrittenContainer]:
    """Write one drawn recording and return its file with the reported quantities."""
    selection, chunks = recording
    path = work / "recording.slog"
    written = write_container(
        path, preamble=selection.preamble, chunks=chunks, scratch=work, limits=_LIMITS, budget=_WIRE
    )
    return path, written


@settings(max_examples=25)
@given(recording=_recordings())
def test_a_container_keeps_every_batch(
    recording: Recording, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Read back the payloads in their order, with the quantities the writer reported."""
    selection, chunks = recording
    with TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as name:
        work = Path(name)
        path, written = _write(work, recording)
        data = path.read_bytes()
        read = verify_native(path, selection=selection, scratch=work, limits=_LIMITS, budget=_WIRE)
    stored = [row["column_bytes_base64url"] for row in json.loads(data)["chunks"]]
    assert [base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)) for text in stored] == [
        chunk.payload for chunk in chunks
    ]
    assert read.event_count == written.event_count == sum(chunk.event_count for chunk in chunks)
    assert read.chunk_count == written.chunk_count == len(chunks)
    assert read.byte_length == written.byte_length == len(data)
    assert (read.index_digest, read.chain_root) == (written.index_digest, written.chain_root)
    assert read.raw_digest == "sha256:" + hashlib.sha256(data).hexdigest()


@settings(max_examples=25)
@given(
    recording=_recordings(),
    changes=st.lists(st.tuples(_PLACES, _DIFFERENCES), min_size=8, max_size=16),
    ends=st.lists(_PLACES, min_size=4, max_size=8),
)
def test_a_changed_or_shortened_container_is_refused(
    recording: Recording,
    changes: list[tuple[int, int]],
    ends: list[int],
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Accept neither a file with one changed byte nor the beginning of a file."""
    with TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as name:
        work = Path(name)
        path, _ = _write(work, recording)
        data = path.read_bytes()
        others = [_changed(data, place, difference) for place, difference in changes]
        others += [data[: end % len(data)] for end in ends]
        for other in others:
            path.write_bytes(other)
            with pytest.raises((ValueError, EmtError)):
                verify_native(
                    path, selection=recording[0], scratch=work, limits=_LIMITS, budget=_WIRE
                )


@given(recording=_recordings(truthful=False))
def test_ticks_that_descend_between_batches_are_refused(
    recording: Recording, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Follow the declared order of each stream across its batches and across the other stream."""
    selection, chunks = recording
    ordered = all(
        _ticks(chunks, stream.stream_id) == sorted(_ticks(chunks, stream.stream_id))
        for stream in selection.streams
    )
    with TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as name:
        work = Path(name)
        path, written = _write(work, recording)
        if ordered:
            read = verify_native(
                path, selection=selection, scratch=work, limits=_LIMITS, budget=_WIRE
            )
            assert read.raw_digest == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            assert read.chain_root == written.chain_root
        else:
            with pytest.raises(ValueError, match=r"nondecreasing order|order descends"):
                verify_native(path, selection=selection, scratch=work, limits=_LIMITS, budget=_WIRE)
