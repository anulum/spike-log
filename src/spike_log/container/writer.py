# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — bounded container output

"""Publish the ordered raw wire bytes of a complete admitted capture."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryFile
from typing import IO

from evidence_manifest_toolkit import Limits, canonicalize_json

from ..container_digests import fold_chain, header_digest, index_digest
from ..container_schema import CONTAINER_SCHEMA_ID
from .framing import Chunk, Preamble, WireLimits, canonical_row, frame_chunk
from .limits import ResourceLimit


@dataclass(frozen=True, slots=True)
class WrittenContainer:
    """Report the quantities observed during the actual write.

    Attributes
    ----------
    byte_length, event_count, chunk_count : int
        Length and complete output counts.
    index_digest, chain_root : str
        Exact domain-separated output identities.
    """

    byte_length: int
    event_count: int
    chunk_count: int
    index_digest: str
    chain_root: str


def _write(output: IO[bytes], data: bytes, maximum: int) -> None:
    """Account for each physical output byte before writing."""
    if output.tell() + len(data) > maximum:
        raise ResourceLimit("container output exceeds its byte budget")
    output.write(data)


def _rows(spool: IO[bytes]) -> Iterator[bytes]:
    """Read the spooled index in order without acquiring the complete index at once."""
    spool.seek(0)
    for line in spool:
        yield line.removesuffix(b"\n")


def _emit(
    output: IO[bytes],
    spool: IO[bytes],
    preamble: Preamble,
    chunks: Iterable[Chunk],
    limits: Limits,
    budget: WireLimits,
) -> WrittenContainer:
    """Write preamble, chunks, exact raw index and complete footer in their required order."""
    maximum = budget.max_output_bytes
    chain = header_digest(preamble.header, limits=limits)
    header = canonicalize_json(preamble.header, limits=limits)
    _write(output, b'{"schema_id":' + json.dumps(CONTAINER_SCHEMA_ID).encode(), maximum)
    for name, data in (
        ("claims", preamble.claims),
        ("source_ref", preamble.source_ref),
        ("environment_ref", preamble.environment_ref),
    ):
        _write(output, b',"' + name.encode() + b'":', maximum)
        _write(output, canonicalize_json(data, limits=limits), maximum)
    _write(output, b',"header":' + header + b',"chunks":[', maximum)
    count = events = 0
    for chunk in chunks:
        if count >= budget.max_chunks:
            raise ResourceLimit("container chunk count exceeds its budget")
        body, row, digest = frame_chunk(
            chunk, count, chain, max_payload_bytes=budget.max_payload_bytes
        )
        if count:
            _write(output, b",", maximum)
        if len(body) > limits.max_json_bytes:
            raise ResourceLimit("container chunk exceeds its JSON byte budget")
        row.update(byte_length=str(len(body)), byte_offset=str(output.tell()))
        encoded_row = canonical_row(row)
        if spool.tell() + len(encoded_row) + 2 > budget.max_index_bytes:
            raise ResourceLimit("container index exceeds its byte budget")
        events += chunk.event_count
        if events > budget.max_events:
            raise ResourceLimit("container event total exceeds its budget")
        _write(output, body, maximum)
        spool.write(encoded_row + b"\n")
        chain = fold_chain(chain, digest)
        count += 1
    index_identity = index_digest(
        _rows(spool),
        max_rows=budget.max_chunks,
        max_index_bytes=budget.max_index_bytes,
        limits=limits,
    )
    _write(output, b'],"index":[', maximum)
    for index, row_bytes in enumerate(_rows(spool)):
        if index:
            _write(output, b",", maximum)
        _write(output, row_bytes, maximum)
    footer = {
        "event_count": str(events),
        "chunk_count": str(count),
        "chain_root": chain,
        "index_digest": index_identity,
        "seal_location": "detached_outer_C0_manifest",
        "recovery": "complete",
        "gaps": [],
    }
    raw_footer = json.dumps(footer, sort_keys=True, separators=(",", ":")).encode()
    _write(output, b'],"footer":' + raw_footer + b"}", maximum)
    return WrittenContainer(output.tell(), events, count, index_identity, chain)


def write_container(
    destination: Path,
    *,
    preamble: Preamble,
    chunks: Iterable[Chunk],
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
) -> WrittenContainer:
    """Publish the raw container of an already admitted complete capture.

    This framing operation consumes prevalidated source batches in their
    original occurrence order. The caller owns and validates the earlier
    plan, stream catalogue, raw reference closure and source semantics.

    Parameters
    ----------
    destination : Path
        Absent name in the caller's output directory.
    preamble : Preamble
        Selected header and other validated pre-stream members.
    chunks : Iterable of Chunk
        Single-pass source batches with actual counts and bounds.
    scratch : Path
        Caller-owned directory for the bounded index spool.
    limits : Limits
        Common bounds for canonical JSON and hash components.
    budget : WireLimits
        Bounds on raw output, index size, one payload, chunks and timed events.

    Returns
    -------
    WrittenContainer
        Exact output size, counts and integrity identifiers.

    Raises
    ------
    ValueError
        A chunk or rendering budget refuses.
    OSError
        Writing, publication or durability failed. If publication completed
        before directory synchronization failed, the complete file is kept.
    """
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w+b", prefix=".spike-log-", dir=destination.parent, delete=False
        ) as file:
            temporary = Path(file.name)
            with TemporaryFile(mode="w+b", dir=scratch) as spool:
                written = _emit(file.file, spool, preamble, chunks, limits, budget)
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary, destination, follow_symlinks=False)
        temporary.unlink()
        temporary = None
        parent = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
        return written
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
