# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — native selection round trips

"""Reacquire the emitted selection in the same reader used by the installed commands."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Final, cast

import pytest
from evidence_manifest_toolkit import BlobRef, InputRefused, Limits, canonicalize_json

from spike_log import DvsEvent, DvsGeometry, encode_dvs_columns
from spike_log.container.capture_window import CaptureProjection, CaptureWindow
from spike_log.container.framing import Chunk, Preamble, WireLimits
from spike_log.container.native import (
    DvsSelection,
    LogicalSelection,
    NativeSelection,
    verify_native,
)
from spike_log.container.selection_wire import decode_selection, selection_bytes
from spike_log.container.writer import write_container
from spike_log.logical_records import LogicalEvent, encode_logical_records

_LIMITS = Limits(8192, 8192, 32768, 64, 16, 24)
_WIRE = WireLimits(8192, 4096, 2048, 8, 8)
_ORDER: Final = "per_stream_nondecreasing"


def _raw_reference(value: bytes) -> BlobRef:
    """Compute the exact raw identity of a selected carrier input."""
    return BlobRef(
        "sha256:" + hashlib.sha256(value).hexdigest(),
        str(len(value)),
        "application/octet-stream",
        "raw_bytes",
    )


def _preamble(header: dict[str, object], *, source: bytes = b"{}") -> Preamble:
    """Supply canonical native header fields with a non-ASCII earlier claim."""
    return Preamble(
        '[{"label":"café µs"}]'.encode(),
        source,
        b"{}",
        canonicalize_json(json.dumps(header).encode(), limits=_LIMITS),
    )


def _verified_counts(
    work: Path, selection: NativeSelection, chunks: tuple[Chunk, ...]
) -> tuple[int, int]:
    """Read the persisted context and verify actual native container bytes with it."""
    context = work / "selection.json"
    context.write_bytes(selection_bytes(selection, limits=_LIMITS))
    decoded = decode_selection(context.read_bytes(), limits=_LIMITS)
    assert decoded == selection
    path = work / "recording.slog"
    write_container(
        path, preamble=selection.preamble, chunks=chunks, scratch=work, limits=_LIMITS, budget=_WIRE
    )
    checked = verify_native(path, selection=decoded, scratch=work, limits=_LIMITS, budget=_WIRE)
    assert checked.raw_digest == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    return checked.event_count, checked.chunk_count


def test_dvs_selection_reads_the_original_geometry_and_polarity(tmp_path: Path) -> None:
    """Decode actual ordered, signed-polarity DVS events from the emitted codec context."""
    geometry = DvsGeometry(7, 3)
    earlier = DvsSelection(5, geometry, "minus_plus")
    preamble = _preamble(
        {
            "declared_order": _ORDER,
            "streams": [{"source_codec": {"name": "DVS canonical columns", "version": "1"}}],
        }
    )
    selection = NativeSelection(preamble, (earlier,), _ORDER)
    source = (DvsEvent(-1, 6, 2, -1, 5), DvsEvent(-1, 6, 2, 1, 5))
    encoded = encode_dvs_columns(
        source,
        geometry=geometry,
        stream_id=5,
        polarity="minus_plus",
        declared_order=_ORDER,
        max_events=2,
        max_payload_bytes=64,
    )
    chunk = Chunk(5, 2, -1, -1, "canonical_event_columns_le_v1", encoded)
    assert _verified_counts(tmp_path, selection, (chunk,)) == (2, 1)


def test_logical_selection_preserves_the_projection_and_wide_bound(tmp_path: Path) -> None:
    """Reacquire the real logical carrier, exact decimal IDs and unrounded resource limit."""
    population = (7, (1 << 64) - 1)
    maximum = (1 << 72) + 1
    original = (LogicalEvent(0, 7), LogicalEvent(1, population[1]), LogicalEvent(2, 7))
    original_bytes = encode_logical_records(
        original, unit_ids=population, max_units=maximum, max_events=3, max_payload_bytes=48
    )
    raw_result = _raw_reference(original_bytes)
    window = CaptureWindow(
        _raw_reference(b"little-endian logical codec"),
        _raw_reference(b"original 0..2 capture"),
        raw_result,
        _raw_reference(b"original completion"),
        3,
    )
    source = original[1:]
    projected = encode_logical_records(
        source, unit_ids=population, max_units=maximum, max_events=2, max_payload_bytes=32
    )
    projection = CaptureProjection(
        _raw_reference(original_bytes),
        _raw_reference(b"select ticks 1 and 2"),
        _raw_reference(b"selected original positions 1 and 2"),
        2,
    )
    preamble = _preamble(
        {
            "declared_order": _ORDER,
            "geometry": None,
            "streams": [window.stream_declaration()],
            "sliced_from": [dict(projection.parent_ref.to_mapping())],
            "run_plan_ref": dict(projection.plan_ref.to_mapping()),
            "capture_provenance_ref": dict(projection.provenance_ref.to_mapping()),
        },
        source=canonicalize_json(
            json.dumps(dict(raw_result.to_mapping())).encode(), limits=_LIMITS
        ),
    )
    earlier = LogicalSelection(0, population, maximum)
    selection = NativeSelection(preamble, (earlier,), _ORDER, window, projection)
    timed = Chunk(0, 2, 1, 2, "source_side_stream_bytes", projected)
    assert _verified_counts(
        tmp_path, selection, (window.metadata_chunk(limits=_LIMITS), timed)
    ) == (
        2,
        2,
    )
    wire = json.loads((tmp_path / "selection.json").read_bytes())
    assert wire["streams"][0]["max_units"] == str(maximum)
    assert wire["streams"][0]["unit_ids"] == ["7", str(population[1])]


@pytest.mark.parametrize(
    ("bound", "written"),
    [
        (2, b'"max_units":2,'),
        ((1 << 53) - 1, b'"max_units":9007199254740991,'),
        (1 << 53, b'"max_units":"9007199254740992",'),
        ((1 << 53) + 1, b'"max_units":"9007199254740993",'),
    ],
)
def test_a_bound_is_a_number_only_where_binary64_holds_every_integer(
    bound: int, written: bytes
) -> None:
    """Write an ordinary bound as before and a wider one in decimal, and read both back."""
    earlier = LogicalSelection(0, (7,), bound)
    selection = NativeSelection(_preamble({"declared_order": _ORDER}), (earlier,), _ORDER)
    encoded = selection_bytes(selection, limits=_LIMITS)
    assert written in encoded
    assert decode_selection(encoded, limits=_LIMITS) == selection


@pytest.mark.parametrize("bound", [0, -1, True, 2.0])
def test_a_bound_that_admits_no_unit_is_refused_when_written_and_read(bound: int | float) -> None:
    """Refuse a bound below one, and a number of another type, before it reaches a file."""
    selection = NativeSelection(
        _preamble({"declared_order": _ORDER}), (LogicalSelection(0, (7,), 1),), _ORDER
    )
    refused = replace(selection, streams=(LogicalSelection(0, (7,), cast(int, bound)),))
    with pytest.raises(ValueError, match="max_units must be a"):
        selection_bytes(refused, limits=_LIMITS)
    document = json.loads(selection_bytes(selection, limits=_LIMITS))
    document["streams"][0]["max_units"] = bound
    with pytest.raises(ValueError, match="max_units must be a"):
        decode_selection(json.dumps(document).encode(), limits=_LIMITS)


def test_selection_output_refuses_nonfinite_values_and_selected_byte_overflow() -> None:
    """Fail before returning bytes for a nonfinite input or output outside the budget."""
    earlier = _preamble({"declared_order": _ORDER, "streams": []})
    selection = NativeSelection(earlier, (), _ORDER)
    with pytest.raises(ValueError, match="JSON compliant"):
        selection_bytes(
            replace(selection, preamble=replace(earlier, header=b'{"value":NaN}')), limits=_LIMITS
        )
    with pytest.raises(InputRefused) as failure:
        selection_bytes(selection, limits=replace(_LIMITS, max_json_bytes=16))
    assert failure.value.reason.code == "limit_exceeded"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"unsupported": True}, "native selection requires exactly"),
        (
            {"preamble": {"claims": [], "source_ref": {}, "environment_ref": {}, "header": []}},
            "header must select",
        ),
        ({"streams": {}}, "streams must be an array"),
        ({"streams": [1]}, "selects DVS or logical interpretation"),
        ({"streams": [{"kind": "unknown"}]}, "selects DVS or logical interpretation"),
        (
            {
                "streams": [
                    {"kind": "dvs", "stream_id": 5, "width": 8, "height": 4, "polarity": "on_off"}
                ]
            },
            "requires a known polarity",
        ),
        (
            {
                "streams": [
                    {
                        "kind": "dvs",
                        "stream_id": True,
                        "width": 8,
                        "height": 4,
                        "polarity": "zero_one",
                    }
                ]
            },
            "stream_id must be an integer",
        ),
        (
            {"streams": [{"kind": "logical", "stream_id": 0, "unit_ids": ["01"], "max_units": 2}]},
            "unit ID must be a canonical decimal string",
        ),
        (
            {"streams": [{"kind": "logical", "stream_id": 0, "unit_ids": ["1"], "max_units": "2"}]},
            "max_units must be an integer, or in decimal above 9007199254740991",
        ),
        (
            {
                "streams": [
                    {
                        "kind": "logical",
                        "stream_id": 0,
                        "unit_ids": ["1"],
                        "max_units": "9007199254740991",
                    }
                ]
            },
            "max_units must be an integer, or in decimal above 9007199254740991",
        ),
        (
            {
                "streams": [
                    {
                        "kind": "logical",
                        "stream_id": 0,
                        "unit_ids": ["1"],
                        "max_units": "09007199254740992",
                    }
                ]
            },
            "max_units must be an integer, or in decimal above 9007199254740991",
        ),
        (
            {
                "streams": [
                    {
                        "kind": "logical",
                        "stream_id": 0,
                        "unit_ids": ["1"],
                        "max_units": "-9007199254740992",
                    }
                ]
            },
            "max_units must be an integer, or in decimal above 9007199254740991",
        ),
        (
            {"streams": [{"kind": "logical", "stream_id": 0, "unit_ids": ["1"], "max_units": 2.5}]},
            "max_units must be an integer$",
        ),
        (
            {
                "capture_projection": {
                    "parent_ref": "",
                    "plan_ref": {},
                    "provenance_ref": {},
                    "timed_event_count": "1",
                }
            },
            "exact source reference object",
        ),
    ],
)
def test_selection_reader_refuses_ambiguous_interpretations(
    changes: dict[str, object], message: str
) -> None:
    """Refuse malformed selector data before it can set native reader context."""
    base = selection_bytes(
        NativeSelection(_preamble({"declared_order": _ORDER}), (), _ORDER), limits=_LIMITS
    )
    document = json.loads(base)
    document.update(changes)
    with pytest.raises(ValueError, match=message):
        decode_selection(json.dumps(document).encode(), limits=_LIMITS)


def test_selection_reader_refuses_duplicate_members_and_selected_budget() -> None:
    """Apply Common JSON admission before interpreting earlier native settings."""
    with pytest.raises(InputRefused):
        decode_selection(b'{"streams":[],"streams":[]}', limits=_LIMITS)
    encoded = selection_bytes(
        NativeSelection(_preamble({"declared_order": _ORDER}), (), _ORDER), limits=_LIMITS
    )
    with pytest.raises(InputRefused) as failure:
        decode_selection(encoded, limits=replace(_LIMITS, max_json_bytes=len(encoded) - 1))
    assert failure.value.reason.code == "limit_exceeded"
