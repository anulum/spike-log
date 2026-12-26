# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — simulator record publication

"""Publish one complete native recording of a retained simulator capture."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from itertools import batched
from pathlib import Path

from evidence_manifest_toolkit import (
    BlobRef,
    Limits,
    Resolver,
    SchemaRegistry,
)

from ..logical_records import encode_logical_records
from .framing import Chunk, WireLimits
from .local_input import read_file
from .manifest import DetachedBinding, _bind_manifest, _raw_payload_reference
from .native import NativeSelection, TimedEvent, _verify_native
from .record_artefacts import _json_bytes, _manifest, _receipt, _RecordingObjects, _store_new
from .sim_capture import Capture, prepare_capture
from .sim_observation import document
from .writer import write_container


@dataclass(frozen=True, slots=True)
class RecordedCapture:
    """Return actual native and detached identities and the completed local receipt."""

    binding: DetachedBinding
    receipt_ref: BlobRef
    retrieved: bool


@dataclass(frozen=True, slots=True)
class CaptureFiles:
    """Hold the original bounded observation, immutable plan and prior completion bytes."""

    observation: bytes
    plan: bytes
    completion: bytes


def _chunks(data: Capture, limits: Limits, budget: WireLimits) -> Iterator[Chunk]:
    """Carry the earlier capture-window metadata and contiguous original timed batches."""
    yield data.window.metadata_chunk(limits=limits)
    for batch in batched(data.events, data.chunk_limit, strict=False):
        body = encode_logical_records(
            batch,
            unit_ids=data.units,
            max_units=len(data.units),
            max_events=budget.max_events,
            max_payload_bytes=budget.max_payload_bytes,
        )
        yield Chunk(
            0,
            len(batch),
            batch[0].tick,
            batch[-1].tick,
            "source_side_stream_bytes",
            body,
        )


def record_simulation(
    source: CaptureFiles,
    output: Path,
    *,
    selection: NativeSelection,
    principal: str,
    version: str,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    registry: SchemaRegistry,
    resolver: Resolver,
) -> RecordedCapture:
    """Check the original plan and receipt, then commit a complete simulated recording.

    Parameters
    ----------
    source : CaptureFiles
        Exact existing original observation, earlier plan and completed receipt bytes.
    output : Path
        New output directory or the completed output of an identical request.
    selection : NativeSelection
        Independently selected original logical window, preamble and full population.
    principal : str
        Producer identity.
    version : str
        Installed conversion version.
    scratch : Path
        Existing caller-owned directory for bounded index storage.
    limits : Limits
        Explicit Common acquisition and output limits.
    budget : WireLimits
        Explicit native acquisition and output limits.
    registry : SchemaRegistry
        Selected offline registry for native and Common reference closure.
    resolver : Resolver
        Caller-selected offline store of all additional source references.

    Returns
    -------
    RecordedCapture
        Verified local result and exact completed receipt reference. The detached
        manifest is the last completion marker. An identical retry retrieves it.

    Raises
    ------
    ValueError
        The exact original inputs, selected scope or existing result differs.
    EmtError
        Required source material or native Common reference closure refuses.
    OSError
        The local output cannot be read or exclusively published.
    """
    data = prepare_capture(
        source.observation,
        source.plan,
        source.completion,
        selection=selection,
        resolver=resolver,
        limits=limits,
        budget=budget,
    )
    retrieved = False
    try:
        output.mkdir()
    except FileExistsError:
        if output.is_symlink() or not output.is_dir() or not (output / "manifest.json").is_file():
            raise ValueError("existing destination has no complete recording") from None
        retrieved = True
    path = output / "recording.slog"
    if not retrieved:
        write_container(
            path,
            preamble=selection.preamble,
            chunks=_chunks(data, limits, budget),
            scratch=scratch,
            limits=limits,
            budget=budget,
        )
    consumed = 0

    def compare(_stream: int, events: tuple[TimedEvent, ...]) -> None:
        """Match every persisted native event against the earlier derived original order."""
        nonlocal consumed
        start = consumed
        consumed += len(events)
        if events != data.events[start : start + data.chunk_limit]:
            raise ValueError(
                "persisted recording differs from the verified original occurrence order"
            )

    native = _verify_native(
        path,
        selection=selection,
        scratch=scratch,
        limits=limits,
        budget=budget,
        stage_records=compare,
    )
    recorded = _receipt(
        native,
        data,
        selection,
        principal=principal,
        version=version,
        limits=limits,
        budget=budget,
        registry=registry,
    )
    receipt_ref = BlobRef(
        "sha256:" + sha256(recorded).hexdigest(),
        str(len(recorded)),
        "application/json",
        "raw_bytes",
    )
    receipt_path = output / "recorded.json"
    manifest_path = output / "manifest.json"
    prior = None
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if retrieved:
        if (
            not receipt_path.is_file()
            or read_file(receipt_path, max_bytes=limits.max_json_bytes) != recorded
        ):
            raise ValueError(
                "existing recording has a different request or invalid completed receipt"
            )
        prior = read_file(manifest_path, max_bytes=limits.max_json_bytes)
        created = document(prior, limits, "existing manifest").get("created_at")
        if not isinstance(created, str):
            raise ValueError("existing recording manifest has no original creation time")
        timestamp = created
    payload = _raw_payload_reference(native)
    declaration = _json_bytes(_manifest(payload, selection, principal, version, timestamp), limits)
    if prior is not None and prior != declaration:
        raise ValueError("existing manifest differs from the exact completed recording")
    local = {
        data.window.raw_result_ref.digest: source.observation,
        data.window.plan_ref.digest: source.plan,
        data.window.completion_receipt_ref.digest: source.completion,
    }
    binding = _bind_manifest(
        native,
        declaration,
        limits=limits,
        registry=registry,
        resolver=_RecordingObjects(resolver, local, payload, path),
    )
    if not retrieved:
        _store_new(receipt_path, recorded)
        staged = output / "manifest.pending"
        _store_new(staged, binding.manifest.canonical_content)
        staged.replace(manifest_path)
    return RecordedCapture(binding, receipt_ref, retrieved)
