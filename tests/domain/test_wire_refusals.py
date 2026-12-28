# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Refuse changed or oversized recordings at the byte where the wire check stops.

Each case starts from a complete recording of a retained capture and changes one
chunk member, index row, footer member or budget, so the refusal comes from the
check that reads the changed bytes.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from spike_log.container.cursor import WireError
from spike_log.container.framing import WireLimits
from spike_log.container.native import verify_native
from spike_log.container.reader import WireInspection, inspect_wire
from tests.domain.simulation_capture_inputs import LIMITS, WIRE, record, retained_capture


@pytest.fixture(scope="module")
def original(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    """Return the bytes of one complete recording."""
    work = tmp_path_factory.mktemp("recorded")
    record(retained_capture(), work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    assert data.isascii()
    return data


def _compact(value: object) -> bytes:
    """Write a member as the canonical container bytes of its kind."""
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("ascii")


def _with_chunk(data: bytes, sequence: int, field: str, value: object) -> bytes:
    """Replace one member of one chunk, keeping every other byte."""
    text = data.decode("ascii")
    position = text.index('"chunks":[') + len('"chunks":[')
    decoder = json.JSONDecoder()
    for _ in range(sequence):
        _, position = decoder.raw_decode(text, position)
        position += 1
    chunk: dict[str, Any]
    chunk, end = decoder.raw_decode(text, position)
    assert _compact(chunk) == data[position:end]
    chunk[field] = value
    return data[:position] + _compact(chunk) + data[end:]


def _after(data: bytes, marker: bytes, old: bytes, new: bytes) -> bytes:
    """Replace the first occurrence of ``old`` after ``marker``."""
    start = data.index(marker)
    assert old in data[start:]
    return data[:start] + data[start:].replace(old, new, 1)


def _inspect(
    data: bytes, work: Path, *, budget: WireLimits = WIRE, limits: Any = LIMITS
) -> WireInspection:
    """Inspect the bytes as a recording file."""
    path = work / "recording.slog"
    path.write_bytes(data)
    return inspect_wire(path, scratch=work, limits=limits, budget=budget)


def test_the_original_recording_is_admitted(tmp_path: Path, original: bytes) -> None:
    """Admit the unchanged recording with its three chunks and four events."""
    inspected = _inspect(original, tmp_path)
    assert (inspected.chunk_count, inspected.event_count) == (3, 4)
    assert inspected.byte_length == len(original)


@pytest.mark.parametrize(
    ("sequence", "field", "value", "reason"),
    [
        (1, "event_count", 2, "invalid chunk integer"),
        (1, "event_count", "1" * 21, "invalid chunk integer"),
        (1, "event_count", "02", "noncanonical chunk integer"),
        (1, "column_bytes_base64url", 7, "invalid chunk payload"),
        (1, "column_bytes_base64url", "A", "invalid chunk payload encoding"),
        (1, "column_bytes_base64url", "AB", "noncanonical chunk payload"),
        (1, "column_bytes_base64url", "AA+A", "noncanonical chunk payload"),
        (1, "column_bytes_base64url", "AA/A", "noncanonical chunk payload"),
        (1, "column_bytes_base64url", "AAAA", "chunk digest differs"),
        (1, "first_tick", "121", "chunk digest differs"),
        (1, "unselected", "member", "invalid chunk members"),
        (1, "sequence", "5", "chunk sequence or predecessor differs"),
        (1, "previous_chunk_digest", "sha256:" + "0" * 64, "chunk sequence or predecessor differs"),
        (0, "first_tick", "1", "metadata chunk needs auxiliary payload and null bounds"),
        (0, "encoding", "canonical_event_columns_le_v1", "metadata chunk needs auxiliary"),
        (1, "encoding", "raw_columns", "unknown chunk encoding"),
    ],
)
def test_a_changed_chunk_member_is_refused(
    tmp_path: Path, original: bytes, sequence: int, field: str, value: object, reason: str
) -> None:
    """Stop at the chunk whose member no longer agrees with the framing rules."""
    with pytest.raises(WireError) as refusal:
        _inspect(_with_chunk(original, sequence, field, value), tmp_path)
    assert refusal.value.reason.startswith(reason)
    assert not refusal.value.resource_limit
    assert refusal.value.offset > original.index(b'"chunks":[')


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (
            lambda data: _after(data, b'"index":[', b'"sequence":"0"', b'"sequence":"9"'),
            "container index row differs",
        ),
        (
            lambda data: _after(data, b'"footer":', b'"complete"', b'"truncated"'),
            "container footer differs",
        ),
        (
            lambda data: _after(data, b'"footer":', b'"gaps":[]', b'"gaps":[ ]'),
            "container member is not canonical JSON",
        ),
        (
            lambda data: _after(data, b'"footer":', b'"gaps":[]', b'"gaps":[}'),
            "mismatched container member delimiter",
        ),
        (lambda data: data + b"\n", "bytes follow the container footer"),
        (lambda data: data[:-1], "container ended inside a value"),
        (
            lambda data: data[: data.index(b'"footer":') + 20],
            "container ended inside a value",
        ),
        (
            lambda data: data.replace(b'"spike_log.container.v1"', b'"spike_log.container.v2"', 1),
            "unexpected container framing",
        ),
    ],
)
def test_changed_framing_is_refused(
    tmp_path: Path, original: bytes, change: Any, reason: str
) -> None:
    """Stop where the index, footer or delimiters differ from the written container."""
    with pytest.raises(WireError) as refusal:
        _inspect(change(original), tmp_path)
    assert refusal.value.reason == reason
    assert not refusal.value.resource_limit


@pytest.mark.parametrize(
    ("budget", "reason"),
    [
        (replace(WIRE, max_chunks=2), "container chunk count exceeds its budget"),
        (replace(WIRE, max_index_bytes=200), "container index exceeds its byte budget"),
        (replace(WIRE, max_events=3), "container event total exceeds its budget"),
        (replace(WIRE, max_payload_bytes=100), "chunk exceeds its decoded byte budget"),
        (replace(WIRE, max_output_bytes=100), "container exceeds its byte budget"),
    ],
)
def test_a_recording_beyond_its_wire_budget_is_refused(
    tmp_path: Path, original: bytes, budget: WireLimits, reason: str
) -> None:
    """Report the exhausted budget as a resource refusal."""
    with pytest.raises(WireError) as refusal:
        _inspect(original, tmp_path, budget=budget)
    assert refusal.value.reason == reason
    assert refusal.value.resource_limit


@pytest.mark.parametrize(
    ("limits", "reason"),
    [
        (replace(LIMITS, max_json_bytes=64), "container member exceeds its JSON byte budget"),
        (replace(LIMITS, max_json_depth=3), "container member exceeds its JSON depth budget"),
    ],
)
def test_a_member_beyond_its_json_limits_is_refused(
    tmp_path: Path, original: bytes, limits: Any, reason: str
) -> None:
    """Stop reading a preamble member that exceeds the selected JSON limits."""
    with pytest.raises(WireError) as refusal:
        _inspect(original, tmp_path, limits=limits)
    assert refusal.value.reason == reason


def test_content_beyond_the_stated_size_is_refused(tmp_path: Path) -> None:
    """Bound reading by the budget even when the file's stated size is smaller."""
    status = Path("/proc/self/status")
    assert status.stat().st_size == 0
    with pytest.raises(WireError) as refusal:
        inspect_wire(
            status, scratch=tmp_path, limits=LIMITS, budget=replace(WIRE, max_output_bytes=8)
        )
    assert refusal.value.reason == "container exceeds its byte budget"
    assert refusal.value.resource_limit


def test_a_named_pipe_is_not_a_recording(tmp_path: Path) -> None:
    """Refuse a selected path that is not a regular file before reading it."""
    pipe = tmp_path / "recording.slog"
    os.mkfifo(pipe)
    with pytest.raises(ValueError, match="container must be a regular file"):
        inspect_wire(pipe, scratch=tmp_path, limits=LIMITS, budget=WIRE)


def test_an_escaped_quote_inside_a_member_is_read_whole(tmp_path: Path) -> None:
    """Read a string with an escaped quotation mark without ending the string early."""

    def quote(inventory: dict[str, Any]) -> None:
        """Quote one word of the claim statement."""
        inventory["claims"][0]["statement"] = 'Every spike of the "retained" observer output.'

    record(retained_capture(edits={"claims": quote}), tmp_path)
    data = (tmp_path / "recorded" / "recording.slog").read_bytes()
    assert b'\\"retained\\"' in data
    inspected = _inspect(data, tmp_path)
    assert (inspected.chunk_count, inspected.event_count) == (3, 4)


def test_a_recording_of_another_selection_is_refused(tmp_path: Path, original: bytes) -> None:
    """Compare every preamble member with the earlier selected one."""
    path = tmp_path / "recording.slog"
    path.write_bytes(original)
    other = retained_capture("step_by_neuron_matrix").selection
    with pytest.raises(WireError) as refusal:
        verify_native(path, selection=other, scratch=tmp_path, limits=LIMITS, budget=WIRE)
    assert refusal.value.reason == "container preamble differs from the earlier selection"
