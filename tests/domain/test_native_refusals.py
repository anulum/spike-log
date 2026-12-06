# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Refuse native selections, chunks and budgets that disagree with the earlier source.

Containers are written by the package's own writer, so each refusal comes from the
native check, capture-window check or writer bound that owns the disagreeing value.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from evidence_manifest_toolkit import Limits

from spike_log import DvsEvent, DvsGeometry, encode_dvs_columns
from spike_log.container.capture_window import CaptureProjection
from spike_log.container.framing import Chunk, WireLimits, frame_chunk
from spike_log.container.limits import ResourceLimit
from spike_log.container.native import (
    DvsSelection,
    LogicalSelection,
    NativeSelection,
    NativeStream,
    verify_native,
)
from spike_log.container.writer import write_container
from spike_log.container_digests import Encoding
from spike_log.dvs_columns import DeclaredOrder
from spike_log.logical_records import LogicalEvent, encode_logical_records
from tests.domain.simulation_capture_inputs import (
    LIMITS,
    WIRE,
    RetainedCapture,
    mapping,
    reference,
    retained_capture,
)
from tests.domain.test_native_selection import _preamble

_UNITS = (3, 11)
_CODEC = {"source_codec": {"name": "logical test codec", "version": "1"}}


def _chunk(
    events: tuple[LogicalEvent, ...],
    *,
    stream: int = 0,
    bounds: tuple[int, int] | None = None,
    encoding: Encoding = "source_side_stream_bytes",
) -> Chunk:
    """Encode one logical batch with its actual or selected tick bounds."""
    body = encode_logical_records(
        events, unit_ids=_UNITS, max_units=len(_UNITS), max_events=8, max_payload_bytes=256
    )
    ticks = [event.tick for event in events]
    least, greatest = bounds or (min(ticks), max(ticks))
    return Chunk(stream, len(events), least, greatest, encoding, body)


def _selection(
    *streams: NativeStream,
    order: DeclaredOrder = "per_stream_nondecreasing",
    header_order: DeclaredOrder | None = None,
) -> NativeSelection:
    """Select streams under one declared order and an optionally different header order."""
    preamble = _preamble(
        {"declared_order": header_order or order, "streams": [_CODEC for _ in streams]}
    )
    return NativeSelection(preamble, streams, order)


def _write(work: Path, selection: NativeSelection, chunks: list[Chunk]) -> Path:
    """Write the chunks under the selection's preamble with the package writer."""
    path = work / "recording.slog"
    write_container(
        path, preamble=selection.preamble, chunks=chunks, scratch=work, limits=LIMITS, budget=WIRE
    )
    return path


def _verify(work: Path, selection: NativeSelection, path: Path) -> int:
    """Verify one file natively and return its event count."""
    return verify_native(
        path, selection=selection, scratch=work, limits=LIMITS, budget=WIRE
    ).event_count


_LOGICAL = LogicalSelection(0, _UNITS, len(_UNITS))
_UNSORTED: dict[str, Any] = {"declared_order": "sorted"}
_DVS_CHUNK = Chunk(
    0,
    2,
    1,
    2,
    "canonical_event_columns_le_v1",
    encode_dvs_columns(
        (DvsEvent(1, 0, 0, 1, 0), DvsEvent(2, 1, 1, -1, 0)),
        geometry=DvsGeometry(4, 4),
        stream_id=0,
        polarity="minus_plus",
        declared_order="per_stream_nondecreasing",
        max_events=2,
        max_payload_bytes=256,
    ),
)
_EVENTS = (LogicalEvent(1, 3), LogicalEvent(2, 11))


@pytest.mark.parametrize(
    ("selection", "message"),
    [
        (
            replace(_selection(_LOGICAL), **_UNSORTED),
            "unsupported selected stream order",
        ),
        (_selection(replace(_LOGICAL, stream_id=65536)), "must be a uint16 integer"),
        (_selection(replace(_LOGICAL, stream_id=True)), "must be a uint16 integer"),
        (_selection(_LOGICAL, _LOGICAL), "duplicate selected stream identity"),
        (
            _selection(_LOGICAL, header_order="explicit_unsorted"),
            "selected stream order differs from the earlier header",
        ),
    ],
)
def test_a_selection_is_checked_before_the_file_is_read(
    tmp_path: Path, selection: NativeSelection, message: str
) -> None:
    """Refuse the selected inventory and order before opening the container."""
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, selection, tmp_path / "absent.slog")


@pytest.mark.parametrize(
    ("stream", "chunks", "message"),
    [
        (
            DvsSelection(0, DvsGeometry(4, 4), "minus_plus"),
            [_chunk(_EVENTS)],
            "selected DVS codec differs from the chunk encoding",
        ),
        (
            _LOGICAL,
            [_DVS_CHUNK],
            "selected logical codec differs from the chunk encoding",
        ),
        (
            _LOGICAL,
            [Chunk(0, 0, None, None, "source_side_stream_bytes", b"{}")],
            "metadata requires its selected auxiliary source decoder",
        ),
        (
            _LOGICAL,
            [_chunk(_EVENTS, stream=1)],
            "chunk stream is absent from the earlier source selection",
        ),
        (_LOGICAL, [_chunk(_EVENTS, bounds=(0, 2))], "decoded tick extrema differ"),
        (
            _LOGICAL,
            [_chunk((LogicalEvent(1, 3), LogicalEvent(3, 11), LogicalEvent(2, 3)))],
            "decoded event order descends within the selected stream",
        ),
        (
            _LOGICAL,
            [_chunk((LogicalEvent(5, 3),)), _chunk((LogicalEvent(4, 3),))],
            "decoded event order descends within the selected stream",
        ),
    ],
)
def test_a_chunk_that_disagrees_with_its_stream_is_refused(
    tmp_path: Path, stream: NativeStream, chunks: list[Chunk], message: str
) -> None:
    """Decode each batch only with its selected codec, bounds and order."""
    selection = _selection(stream)
    path = _write(tmp_path, selection, chunks)
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, selection, path)


def test_an_explicitly_unsorted_stream_keeps_its_order(tmp_path: Path) -> None:
    """Admit descending ticks when the earlier source declared no order."""
    selection = _selection(_LOGICAL, order="explicit_unsorted")
    chunks = [_chunk((LogicalEvent(5, 3), LogicalEvent(4, 11))), _chunk((LogicalEvent(1, 3),))]
    assert _verify(tmp_path, selection, _write(tmp_path, selection, chunks)) == 3


def _window_chunks(
    capture: RetainedCapture, batches: list[tuple[LogicalEvent, ...]]
) -> list[Chunk]:
    """Return the capture's metadata chunk followed by the given timed batches."""
    window = capture.selection.capture_window
    assert window is not None
    chunks = [window.metadata_chunk(limits=LIMITS)]
    for batch in batches:
        body = encode_logical_records(
            batch, unit_ids=_UNITS, max_units=len(_UNITS), max_events=8, max_payload_bytes=256
        )
        chunks.append(
            Chunk(0, len(batch), batch[0].tick, batch[-1].tick, "source_side_stream_bytes", body)
        )
    return chunks


_FIRST = (LogicalEvent(120, 3), LogicalEvent(140, 3))
_SECOND = (LogicalEvent(140, 11), LogicalEvent(150, 11))


@pytest.mark.parametrize(
    ("chunks", "message"),
    [
        (
            lambda capture: _window_chunks(capture, [_FIRST, _SECOND])[1:],
            "first chunk does not match",
        ),
        (
            lambda capture: _window_chunks(capture, [_FIRST])[:1] * 2,
            "capture window permits exactly one metadata chunk",
        ),
        (
            lambda capture: _window_chunks(capture, [_FIRST]),
            "complete capture does not match the selected capture window count",
        ),
    ],
)
def test_a_capture_window_needs_its_one_metadata_chunk_and_full_count(
    tmp_path: Path, chunks: Callable[[RetainedCapture], list[Chunk]], message: str
) -> None:
    """Require the metadata chunk first, once, and the complete timed count."""
    capture = retained_capture()
    path = _write(tmp_path, capture.selection, chunks(capture))
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, capture.selection, path)


def _with_header(capture: RetainedCapture, **members: object) -> NativeSelection:
    """Return the capture's selection with changed header members."""
    header = capture.selection.preamble.header
    changed = _preamble({**json.loads(header), **members}).header
    return replace(capture.selection, preamble=replace(capture.selection.preamble, header=changed))


def test_capture_window_bindings_are_checked_before_reading(tmp_path: Path) -> None:
    """Refuse a header, stream or window that disagrees with the selected capture."""
    capture = retained_capture()
    window = capture.selection.capture_window
    assert window is not None
    other = mapping(reference(b"another plan"))
    cases: list[tuple[NativeSelection, str]] = [
        (_with_header(capture, run_plan_ref=other), "capture window bindings disagree"),
        (_with_header(capture, streams={}), "capture requires a declared stream inventory"),
        (
            replace(capture.selection, streams=(replace(_LOGICAL, stream_id=1),)),
            "capture window requires the selected logical stream zero",
        ),
        (
            replace(
                capture.selection,
                capture_projection=CaptureProjection(
                    window.raw_result_ref, window.plan_ref, window.completion_receipt_ref, 1
                ),
            ),
            "capture projection disagrees with the source lineage or count",
        ),
        (
            replace(capture.selection, capture_window=None),
            "logical capture requires the selected capture window",
        ),
        (
            replace(
                _with_header(capture, streams=[{"stream_id": "0"}]),
                capture_window=None,
            ),
            "logical capture requires a declared stream codec",
        ),
        (
            replace(
                capture.selection,
                capture_window=None,
                capture_projection=CaptureProjection(
                    window.raw_result_ref, window.plan_ref, window.completion_receipt_ref, 1
                ),
            ),
            "capture projection requires the selected original capture window",
        ),
    ]
    for selection, message in cases:
        with pytest.raises(ValueError, match=message):
            _verify(tmp_path, selection, tmp_path / "absent.slog")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"timed_event_count": -1}, "capture window count must be an unsigned 64-bit integer"),
        ({"timed_event_count": True}, "capture window count must be an unsigned 64-bit integer"),
        (
            {"codec_ref": replace(reference(b"codec"), schema_id="spike_log.codec")},
            "capture window requires untyped raw references",
        ),
    ],
)
def test_a_capture_window_holds_a_count_and_raw_references(
    change: dict[str, Any], message: str
) -> None:
    """Refuse an invalid count or a typed reference in the window carrier."""
    window = retained_capture().selection.capture_window
    assert window is not None
    with pytest.raises(ValueError, match=message):
        replace(window, **change)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_chunks": 0}, "wire limits require positive uint64 integers"),
        ({"max_output_bytes": True}, "wire limits require positive uint64 integers"),
        ({"max_events": -1}, "event budget requires a uint64 integer"),
        ({"max_index_bytes": 1}, "index delimiters exceed the index budget"),
    ],
)
def test_wire_limits_are_exact_unsigned_bounds(change: dict[str, Any], message: str) -> None:
    """Refuse a limit that is not an exact unsigned bound before any file exists."""
    with pytest.raises(ValueError, match=message):
        replace(WIRE, **change)


@pytest.mark.parametrize(
    ("chunk", "message"),
    [
        (replace(_chunk(_EVENTS), event_count=True), "chunk event count requires an exact integer"),
        (
            Chunk(0, 0, 1, None, "source_side_stream_bytes", b"{}"),
            "metadata requires auxiliary bytes and null tick bounds",
        ),
        (replace(_chunk(_EVENTS), last_tick=None), "a timed chunk needs both extrema"),
    ],
)
def test_a_chunk_is_framed_only_with_exact_bounds(chunk: Chunk, message: str) -> None:
    """Refuse a chunk whose count or tick bounds do not match its kind."""
    with pytest.raises(ValueError, match=message):
        frame_chunk(chunk, 0, "sha256:" + "0" * 64, max_payload_bytes=256)


@pytest.mark.parametrize(
    ("budget", "limits", "message"),
    [
        (replace(WIRE, max_output_bytes=64), LIMITS, "container output exceeds its byte budget"),
        (replace(WIRE, max_chunks=1), LIMITS, "container chunk count exceeds its budget"),
        (WIRE, replace(LIMITS, max_json_bytes=200), "container chunk exceeds its JSON byte budget"),
        (replace(WIRE, max_index_bytes=100), LIMITS, "container index exceeds its byte budget"),
        (replace(WIRE, max_events=2), LIMITS, "container event total exceeds its budget"),
    ],
)
def test_the_writer_stops_at_each_budget(
    tmp_path: Path, budget: WireLimits, limits: Limits, message: str
) -> None:
    """Refuse a container beyond its budget and leave no output behind."""
    selection = _selection(_LOGICAL)
    chunks = [_chunk(_EVENTS), _chunk((LogicalEvent(3, 3),))]
    path = tmp_path / "recording.slog"
    with pytest.raises(ResourceLimit, match=message):
        write_container(
            path,
            preamble=selection.preamble,
            chunks=chunks,
            scratch=tmp_path,
            limits=limits,
            budget=budget,
        )
    assert not path.exists()
    assert [entry.name for entry in tmp_path.iterdir()] == []
