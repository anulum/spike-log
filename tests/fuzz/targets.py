# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Read arbitrary bytes with each public reader and hold what it admits to its own meaning.

A target takes the bytes of one input. It returns False when the reader refuses them with an
exception that its documentation names, and lets every other exception pass, so an engine or
a test sees it. When the reader admits the bytes, the target writes the result again with the
package's own encoder, or computes it a second way, and compares the two. Then it returns
True.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory
from typing import Final

from evidence_manifest_toolkit import EmtError, Limits, canonicalize_json
from evidence_manifest_toolkit.offline import OfflineStore, decode_registry

from spike_log import (
    DvsGeometry,
    decode_dvs_columns,
    decode_logical_records,
    encode_dvs_columns,
    encode_logical_records,
    header_digest,
    index_digest,
    validate_container_schema,
)
from spike_log.container.framing import Chunk, Preamble
from spike_log.container.manifest import validate_detached_binding
from spike_log.container.reader import inspect_wire
from spike_log.container.selection_wire import decode_selection, selection_bytes
from spike_log.container.slice_plan import decode_slice_plan
from spike_log.container.writer import write_container
from spike_log.dvs_columns import DeclaredOrder, PolarityConvention
from tests.domain.common_launch_inputs import LAUNCH_LIMITS
from tests.domain.dvs_recording_inputs import dvs_recording
from tests.domain.simulation_capture_inputs import LIMITS, WIRE, CommandFiles, registry_document

type Target = Callable[[bytes], bool]

DVS_CONTEXT: Final = Struct("<HHHB")
"""Largest x and y, the stream and two choices, before the payload of a DVS input.

Bit 0 of the choices selects the polarity values 0 and 1, bit 1 the unsorted order.
"""

_WIDE: Final = Limits(1 << 20, 1 << 20, 1 << 20, 64, 16, 64)
"""Bounds of the comparisons, so that only a reader refuses an input for its size or depth."""


def _canonical(data: bytes) -> bytes:
    """Return the canonical form of one JSON document."""
    return canonicalize_json(data, limits=_WIDE)


def container_schema(data: bytes) -> bool:
    """Find the same schema issues in a document and in its canonical form.

    Parameters
    ----------
    data : bytes
        The document.

    Returns
    -------
    bool
        Whether the check admits the bytes as a bounded JSON object.
    """
    try:
        issues = validate_container_schema(data, limits=LIMITS)
    except (ValueError, EmtError):
        return False
    assert validate_container_schema(_canonical(data), limits=LIMITS) == issues
    return True


def header(data: bytes) -> bool:
    """Compare a header digest with the hash of its prefix and canonical form.

    Parameters
    ----------
    data : bytes
        The header.

    Returns
    -------
    bool
        Whether the reader admits the header.
    """
    try:
        digest = header_digest(data, limits=LIMITS)
    except (ValueError, EmtError):
        return False
    expected = hashlib.sha256(b"slog.header.v1\x00" + _canonical(data)).hexdigest()
    assert digest == "sha256:" + expected
    return True


def index(data: bytes) -> bool:
    """Compare an index digest with the hash of its prefix and the canonical array of its rows.

    Parameters
    ----------
    data : bytes
        The rows, one on each line. No bytes are an index without rows.

    Returns
    -------
    bool
        Whether the reader admits the rows.
    """
    rows = data.split(b"\n") if data else []
    try:
        digest = index_digest(
            rows, max_rows=WIRE.max_chunks, max_index_bytes=WIRE.max_index_bytes, limits=LIMITS
        )
    except (ValueError, EmtError):
        return False
    array = _canonical(b"[" + b",".join(rows) + b"]")
    assert digest == "sha256:" + hashlib.sha256(b"slog.index.v1\x00" + array).hexdigest()
    return True


def selection(data: bytes) -> bool:
    """Write an admitted selection again and compare the two documents.

    Parameters
    ----------
    data : bytes
        The selection document.

    Returns
    -------
    bool
        Whether the reader admits the document.
    """
    try:
        read = decode_selection(data, limits=LIMITS)
    except (ValueError, EmtError):
        return False
    assert _canonical(selection_bytes(read, limits=_WIDE)) == _canonical(data)
    return True


def slice_plan(data: bytes) -> bool:
    """Write an admitted slice plan again and compare the two documents.

    Parameters
    ----------
    data : bytes
        The plan document.

    Returns
    -------
    bool
        Whether the reader admits the document.
    """
    try:
        plan = decode_slice_plan(data, limits=LIMITS)
    except (ValueError, EmtError):
        return False
    assert plan.canonical_bytes(limits=_WIDE) == _canonical(data)
    return True


def dvs_columns(data: bytes) -> bool:
    """Encode the decoded DVS events again and compare the two payloads.

    Parameters
    ----------
    data : bytes
        The context of the stream in the form of ``DVS_CONTEXT``, then the payload.

    Returns
    -------
    bool
        Whether the reader admits the payload in this context.
    """
    if len(data) < DVS_CONTEXT.size:
        return False
    x, y, stream, choices = DVS_CONTEXT.unpack_from(data)
    payload = data[DVS_CONTEXT.size :]
    geometry = DvsGeometry(x + 1, y + 1)
    polarity: PolarityConvention = "zero_one" if choices & 1 else "minus_plus"
    order: DeclaredOrder = "explicit_unsorted" if choices & 2 else "per_stream_nondecreasing"
    try:
        events = decode_dvs_columns(
            payload,
            event_count=len(payload) // 15,
            geometry=geometry,
            stream_id=stream,
            polarity=polarity,
            declared_order=order,
            max_events=WIRE.max_events,
            max_payload_bytes=WIRE.max_payload_bytes,
        )
    except ValueError:
        return False
    written = encode_dvs_columns(
        events,
        geometry=geometry,
        stream_id=stream,
        polarity=polarity,
        declared_order=order,
        max_events=WIRE.max_events,
        max_payload_bytes=WIRE.max_payload_bytes,
    )
    assert written == payload
    return True


def logical_records(data: bytes) -> bool:
    """Encode the decoded logical events again and compare the two payloads.

    Parameters
    ----------
    data : bytes
        One byte with the number of units, eight bytes for each unit, then the payload.

    Returns
    -------
    bool
        Whether the reader admits the payload with these units.
    """
    count = data[0] if data else 0
    if len(data) < 1 + 8 * count:
        return False
    units = Struct(f"<{count}Q").unpack_from(data, 1)
    payload = data[1 + 8 * count :]
    try:
        events = decode_logical_records(
            payload,
            event_count=len(payload) // 16,
            unit_ids=units,
            max_events=WIRE.max_events,
            max_payload_bytes=WIRE.max_payload_bytes,
            max_units=WIRE.max_events,
        )
    except ValueError:
        return False
    written = encode_logical_records(
        events,
        unit_ids=units,
        max_events=WIRE.max_events,
        max_payload_bytes=WIRE.max_payload_bytes,
        max_units=WIRE.max_events,
    )
    assert written == payload
    return True


def _tick(value: str | None) -> int | None:
    """Return one tick bound of a chunk, which metadata leaves out."""
    return None if value is None else int(value)


def wire(data: bytes, work: Path) -> bool:
    """Write an admitted recording again from its members and compare the two files.

    Parameters
    ----------
    data : bytes
        The complete file.
    work : Path
        An existing directory for the received file and the written one.

    Returns
    -------
    bool
        Whether the reader admits the file.
    """
    with TemporaryDirectory(dir=work) as name:
        received, written = Path(name, "received.slog"), Path(name, "written.slog")
        received.write_bytes(data)
        try:
            found = inspect_wire(received, scratch=Path(name), limits=LIMITS, budget=WIRE)
        except (ValueError, EmtError):
            return False
        document = json.loads(data)
        members = ("claims", "source_ref", "environment_ref", "header")
        preamble = Preamble(*(_canonical(json.dumps(document[key]).encode()) for key in members))
        chunks = [
            Chunk(
                int(row["stream_id"]),
                int(row["event_count"]),
                _tick(row["first_tick"]),
                _tick(row["last_tick"]),
                row["encoding"],
                base64.urlsafe_b64decode(row["column_bytes_base64url"] + "=="),
            )
            for row in document["chunks"]
        ]
        result = write_container(
            written, preamble=preamble, chunks=chunks, scratch=Path(name), limits=_WIDE, budget=WIRE
        )
        assert written.read_bytes() == data
    assert found.raw_digest == "sha256:" + hashlib.sha256(data).hexdigest()
    assert found.header == preamble.header
    assert (found.event_count, found.chunk_count) == (result.event_count, result.chunk_count)
    assert (found.index_digest, found.chain_root) == (result.index_digest, result.chain_root)
    return True


def manifest_binding(data: bytes, files: CommandFiles) -> bool:
    """Bind a manifest to a retained recording, and bind its canonical form with the same result.

    Parameters
    ----------
    data : bytes
        The detached manifest.
    files : CommandFiles
        The recording, its selection, its registry and the store of its objects.

    Returns
    -------
    bool
        Whether the reader binds the manifest to the recording.
    """
    bind = partial(
        validate_detached_binding,
        files.work / "recording.slog",
        selection=decode_selection(files.selection.read_bytes(), limits=LAUNCH_LIMITS),
        scratch=files.scratch,
        limits=LAUNCH_LIMITS,
        budget=WIRE,
        registry=decode_registry(registry_document(), limits=LAUNCH_LIMITS),
    )
    with OfflineStore(files.objects) as resolver:
        try:
            binding = bind(data, resolver=resolver)
        except (ValueError, EmtError):
            return False
        canonical = binding.manifest.canonical_content
        assert canonical == canonicalize_json(data, limits=LAUNCH_LIMITS)
        assert bind(canonical, resolver=resolver) == binding
    return True


def targets(work: Path) -> dict[str, Target]:
    """Return every target by its name.

    Parameters
    ----------
    work : Path
        An existing empty directory for the files of the targets that read files.

    Returns
    -------
    dict[str, Target]
        The targets.
    """
    return {
        "container-schema": container_schema,
        "dvs-columns": dvs_columns,
        "header-digest": header,
        "index-digest": index,
        "logical-records": logical_records,
        "manifest-binding": partial(manifest_binding, files=dvs_recording(work)),
        "selection": selection,
        "slice-plan": slice_plan,
        "wire": partial(wire, work=work),
    }
