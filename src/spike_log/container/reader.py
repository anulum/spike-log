# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — ordered wire inspection

"""Read a complete ordered container and check its raw framing and integrity."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryFile
from typing import IO, Any

from evidence_manifest_toolkit import Limits

from ..container_digests import fold_chain, header_digest, metadata_chunk_digest, timed_chunk_digest
from ..container_schema import CONTAINER_SCHEMA_ID
from .cursor import WireCursor, WireError
from .framing import Chunk, Preamble, WireLimits, canonical_row

_CHUNK_FIELDS = frozenset(
    {
        "sequence",
        "stream_id",
        "event_count",
        "first_tick",
        "last_tick",
        "encoding",
        "column_bytes_base64url",
        "chunk_digest",
        "previous_chunk_digest",
    }
)


@dataclass(frozen=True, slots=True)
class WireInspection:
    """Hold final framing results from the consumed raw bytes.

    Attributes
    ----------
    byte_length, event_count, chunk_count : int
        Exact counts independently checked against the footer.
    index_digest, chain_root : str
        Integrity identities recomputed from actual members in file order.
    raw_digest : str
        SHA-256 of the entire ordered file for detached reference comparison.
    header : bytes
        Canonical original header captured in the same verified traversal.
    """

    byte_length: int
    event_count: int
    chunk_count: int
    index_digest: str
    chain_root: str
    raw_digest: str
    header: bytes


def _decimal(value: Any, cursor: WireCursor) -> int:
    """Decode a canonical decimal field before native width validation."""
    if not isinstance(value, str) or len(value) > 20:
        raise cursor.fail("invalid chunk integer")
    if re.fullmatch(r"0|-?[1-9][0-9]*", value) is None:
        raise cursor.fail("noncanonical chunk integer")
    return int(value)


def _payload(text: Any, cursor: WireCursor, maximum: int) -> bytes:
    """Bound decoding and require exact unpadded Base64URL."""
    if not isinstance(text, str):
        raise cursor.fail("invalid chunk payload")
    if len(text) > (4 * maximum + 2) // 3:
        raise cursor.fail("chunk exceeds its decoded byte budget", resource_limit=True)
    # Base64URL has neither character. Python 3.15 still decodes both, and warns that it will stop.
    if "+" in text or "/" in text:
        raise cursor.fail("noncanonical chunk payload")
    try:
        data = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, binascii.Error):
        raise cursor.fail("invalid chunk payload encoding") from None
    spelling = base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")
    if spelling != text:
        raise cursor.fail("noncanonical chunk payload")
    return data


def _chunk(
    cursor: WireCursor, sequence: int, previous: str, maximum: int
) -> tuple[bytes, str, Chunk]:
    """Check one chunk and record its actual offset and byte length in the index."""
    start = cursor.tell()
    raw = cursor.value(b"{")
    chunk = json.loads(raw)
    if chunk.keys() != _CHUNK_FIELDS:
        raise cursor.fail("invalid chunk members")
    if chunk["sequence"] != str(sequence) or chunk["previous_chunk_digest"] != previous:
        raise cursor.fail("chunk sequence or predecessor differs")
    count = _decimal(chunk["event_count"], cursor)
    stream = _decimal(chunk["stream_id"], cursor)
    payload = _payload(chunk["column_bytes_base64url"], cursor, maximum)
    encoding = chunk["encoding"]
    first, last = chunk["first_tick"], chunk["last_tick"]
    if count == 0:
        if encoding != "source_side_stream_bytes" or first is not None or last is not None:
            raise cursor.fail("metadata chunk needs auxiliary payload and null bounds")
        first_tick = last_tick = None
        digest = metadata_chunk_digest(sequence, stream, payload, max_payload_bytes=maximum)
    else:
        if encoding not in ("canonical_event_columns_le_v1", "source_side_stream_bytes"):
            raise cursor.fail("unknown chunk encoding")
        first_tick, last_tick = _decimal(first, cursor), _decimal(last, cursor)
        digest = timed_chunk_digest(
            sequence,
            stream,
            count,
            first_tick,
            last_tick,
            encoding,
            payload,
            max_payload_bytes=maximum,
        )
    if digest != chunk["chunk_digest"]:
        raise cursor.fail("chunk digest differs")
    row = canonical_row(
        {
            "sequence": str(sequence),
            "event_count": str(count),
            "first_tick": first,
            "last_tick": last,
            "byte_offset": str(start),
            "byte_length": str(len(raw)),
        }
    )
    return (
        row,
        fold_chain(previous, digest),
        Chunk(stream, count, first_tick, last_tick, encoding, payload),
    )


def _read_index(cursor: WireCursor, expected: IO[bytes]) -> str:
    """Check actual index rows against the spooled raw observations."""
    cursor.require(b',"index":[')
    expected.seek(0)
    digest = hashlib.sha256(b"slog.index.v1\0[")
    for index, line in enumerate(expected):
        if index:
            cursor.require(b",")
            digest.update(b",")
        actual = cursor.value(b"{")
        if actual != line.removesuffix(b"\n"):
            raise cursor.fail("container index row differs")
        digest.update(actual)
    cursor.require(b"]")
    digest.update(b"]")
    return "sha256:" + digest.hexdigest()


def _inspect(
    cursor: WireCursor,
    index: IO[bytes],
    limits: Limits,
    budget: WireLimits,
    expected: Preamble | None,
    check_chunk: Callable[[Chunk], None] | None,
) -> WireInspection:
    """Traverse the received file's actual grammar and compare all integrity values."""
    cursor.require(b'{"schema_id":' + json.dumps(CONTAINER_SCHEMA_ID).encode())
    for name, opening in (
        ("claims", b"["),
        ("source_ref", b"{"),
        ("environment_ref", b"{"),
        ("header", b"{"),
    ):
        cursor.require(b',"' + name.encode("ascii") + b'":')
        member = cursor.value(opening)
        if expected is not None and member != getattr(expected, name):
            raise cursor.fail("container preamble differs from the earlier selection")
    header = member
    chain = header_digest(header, limits=limits)
    cursor.require(b',"chunks":[')
    count = events = 0
    if not cursor.at(b"]"):
        while True:
            if count >= budget.max_chunks:
                raise cursor.fail("container chunk count exceeds its budget", resource_limit=True)
            row, chain, chunk = _chunk(cursor, count, chain, budget.max_payload_bytes)
            if index.tell() + len(row) + 2 > budget.max_index_bytes:
                raise cursor.fail("container index exceeds its byte budget", resource_limit=True)
            index.write(row + b"\n")
            count += 1
            events += chunk.event_count
            if events > budget.max_events:
                raise cursor.fail("container event total exceeds its budget", resource_limit=True)
            if check_chunk is not None:
                check_chunk(chunk)
            if not cursor.at(b","):
                break
            cursor.require(b",")
    cursor.require(b"]")
    identity = _read_index(cursor, index)
    cursor.require(b',"footer":')
    footer = json.loads(cursor.value(b"{"))
    expected_footer = {
        "chunk_count": str(count),
        "event_count": str(events),
        "chain_root": chain,
        "index_digest": identity,
        "seal_location": "detached_outer_C0_manifest",
        "recovery": "complete",
        "gaps": [],
    }
    if footer != expected_footer:
        raise cursor.fail("container footer differs")
    cursor.require(b"}")
    cursor.finish()
    return WireInspection(
        cursor.tell(), events, count, identity, chain, cursor.raw_digest(), header
    )


def inspect_wire(
    path: Path, *, scratch: Path, limits: Limits, budget: WireLimits
) -> WireInspection:
    """Verify the raw framing and integrity of a complete container file.

    This operation checks actual chunk bytes and positions against both
    index and footer. Schema and source qualification remain separate
    caller obligations. It acquires a single bounded JSON member at a time
    and spools the checked index to caller-owned temporary storage.

    Parameters
    ----------
    path : Path
        Regular file containing the original ordered raw bytes.
    scratch : Path
        Existing directory used for the bounded index spool.
    limits : Limits
        Common limits used to acquire and canonicalise individual members.
    budget : WireLimits
        Complete wire, decoded payload, index, chunk and event bounds.

    Returns
    -------
    WireInspection
        Counts and integrity identities after consuming the complete file.

    Raises
    ------
    ValueError
        Framing, counts, index, integrity or input bounds disagree.
    OSError
        Source or scratch acquisition failed.
    """
    return _read_path(path, scratch=scratch, limits=limits, budget=budget)


def _read_path(
    path: Path,
    *,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    expected: Preamble | None = None,
    check_chunk: Callable[[Chunk], None] | None = None,
) -> WireInspection:
    """Open a single raw stream and run its framing and optional native checks."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with open(descriptor, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("container must be a regular file")
        if info.st_size > budget.max_output_bytes:
            raise WireError("container exceeds its byte budget", 0, resource_limit=True)
        cursor = WireCursor(source, maximum=budget.max_output_bytes, limits=limits)
        with TemporaryFile(mode="w+b", dir=scratch) as index:
            return _inspect(cursor, index, limits, budget, expected, check_chunk)
