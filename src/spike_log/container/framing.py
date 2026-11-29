# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — container framing

"""Represent and frame the admitted source batches supplied to the writer."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from ..container_digests import Encoding, metadata_chunk_digest, timed_chunk_digest

UINT64_MAX = (1 << 64) - 1


@dataclass(frozen=True, slots=True)
class Preamble:
    """Retain the four selected JSON members before the chunk stream.

    Attributes
    ----------
    claims, source_ref, environment_ref, header : bytes
        Independent selected objects validated by the source pipeline.
        The writer canonicalizes each member on the actual output path.
    """

    claims: bytes
    source_ref: bytes
    environment_ref: bytes
    header: bytes


@dataclass(frozen=True, slots=True)
class Chunk:
    """Carry one already decoded and admitted source batch in occurrence order.

    Attributes
    ----------
    stream_id : int
        Declared stream identity.
    event_count : int
        Exact logical timed population of this batch; metadata uses zero.
    first_tick, last_tick : int or None
        Actual extrema from the caller's selected source decoder. Both
        must be absent for metadata.
    encoding : Encoding
        Selected native payload encoding.
    payload : bytes
        Exact decoded binary or metadata payload.
    """

    stream_id: int
    event_count: int
    first_tick: int | None
    last_tick: int | None
    encoding: Encoding
    payload: bytes


@dataclass(frozen=True, slots=True)
class WireLimits:
    """Bound the complete output, index spool, decoded batch and chunk count.

    Attributes
    ----------
    max_output_bytes, max_index_bytes, max_payload_bytes, max_chunks : int
        Exact positive operation bounds. The index bound includes its delimiters.
    max_events : int
        Complete timed event budget. Zero permits an empty or metadata-only capture.
    """

    max_output_bytes: int
    max_index_bytes: int
    max_payload_bytes: int
    max_chunks: int
    max_events: int

    def __post_init__(self) -> None:
        """Validate the limits before any file can be created."""
        values = (
            self.max_output_bytes,
            self.max_index_bytes,
            self.max_payload_bytes,
            self.max_chunks,
        )
        if any(type(value) is not int or not 0 < value <= UINT64_MAX for value in values):
            raise ValueError("wire limits require positive uint64 integers")
        if type(self.max_events) is not int or not 0 <= self.max_events <= UINT64_MAX:
            raise ValueError("event budget requires a uint64 integer")
        if self.max_index_bytes < 2:
            raise ValueError("index delimiters exceed the index budget")


def canonical_row(value: dict[str, str | None]) -> bytes:
    """Encode generated ASCII-named string or null members in canonical order."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def frame_chunk(
    chunk: Chunk, sequence: int, previous: str, *, max_payload_bytes: int
) -> tuple[bytes, dict[str, str | None], str]:
    """Produce one canonical chunk and its index row before assigning the raw offset."""
    if type(chunk.event_count) is not int:
        raise ValueError("chunk event count requires an exact integer")
    first, last = chunk.first_tick, chunk.last_tick
    if chunk.event_count == 0:
        if first is not None or last is not None or chunk.encoding != "source_side_stream_bytes":
            raise ValueError("metadata requires auxiliary bytes and null tick bounds")
        digest = metadata_chunk_digest(
            sequence, chunk.stream_id, chunk.payload, max_payload_bytes=max_payload_bytes
        )
    else:
        if first is None or last is None:
            raise ValueError("a timed chunk needs both extrema")
        digest = timed_chunk_digest(
            sequence,
            chunk.stream_id,
            chunk.event_count,
            first,
            last,
            chunk.encoding,
            chunk.payload,
            max_payload_bytes=max_payload_bytes,
        )
    row = {
        "sequence": str(sequence),
        "event_count": str(chunk.event_count),
        "first_tick": None if first is None else str(first),
        "last_tick": None if last is None else str(last),
    }
    payload = base64.urlsafe_b64encode(chunk.payload).decode("ascii").rstrip("=")
    wire = dict(
        row,
        chunk_digest=digest,
        previous_chunk_digest=previous,
        stream_id=str(chunk.stream_id),
        encoding=chunk.encoding,
        column_bytes_base64url=payload,
    )
    return canonical_row(wire), row, digest
