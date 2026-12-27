# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — slice publication

"""Produce a new native and detached Common identity from an exact slice plan."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, replace
from hashlib import file_digest
from itertools import chain
from pathlib import Path
from tempfile import TemporaryFile
from typing import Literal

from evidence_manifest_toolkit import (
    BlobRef,
    Limits,
    Resolver,
    SchemaRegistry,
    VerificationReport,
    canonicalize_json,
    reference_bytes,
)

from .capture_window import CaptureProjection
from .framing import Chunk, Preamble, WireLimits
from .manifest import DetachedBinding, _raw_payload_reference, verification_scope
from .native import DvsSelection, NativeSelection, NativeStream, verify_native
from .replay import TimedReplay, _StagedRecords
from .selection_wire import selection_bytes
from .slice_manifest import seal_slice
from .slice_plan import SlicePlan, read_slice_plan
from .slice_records import encode_selected, selected_streams, spool_selection
from .structural_slice_claim import slice_claim
from .writer import write_container


@dataclass(frozen=True, slots=True)
class SliceResult:
    """Bind the completed output with the exact files that explain its lineage.

    Attributes
    ----------
    binding : DetachedBinding
        New native and detached Common construction result.
    selection : NativeSelection
        Earlier original codec context with the independently derived scope.
    plan_ref, ordinals_ref, provenance_ref : BlobRef
        Exact immutable plan, original ordinal map and provenance record.
    selection_ref : BlobRef
        Original bytes of the derived native selection accepted by the command reader.
    source_verification : VerificationReport
        Actual Common report for the original recording.
    authenticity : Literal["unsigned"]
        The emitted slice has no signature.
    """

    binding: DetachedBinding
    selection: NativeSelection
    plan_ref: BlobRef
    ordinals_ref: BlobRef
    provenance_ref: BlobRef
    selection_ref: BlobRef
    source_verification: VerificationReport
    authenticity: Literal["unsigned"] = "unsigned"


def _derived_selection(
    replay: TimedReplay,
    plan: SlicePlan,
    streams: tuple[NativeStream, ...],
    plan_ref: BlobRef,
    provenance_ref: BlobRef,
    count: int,
    claims: bytes,
    limits: Limits,
) -> NativeSelection:
    """Change only the derived inventory, evidence references and header geometry."""
    selected = replay.source_selection
    ids = {str(stream.stream_id) for stream in streams}
    header = json.loads(replay.header)
    source_inventory = header["streams"]
    source_ids = [row.get("stream_id") for row in source_inventory]
    verified_ids = [str(stream.stream_id) for stream in selected.streams]
    if len(source_ids) != len(verified_ids) or any(name not in source_ids for name in verified_ids):
        raise ValueError("slice source header differs from the verified codec inventory")
    header["streams"] = [row for row in source_inventory if row["stream_id"] in ids]
    if not any(isinstance(stream, DvsSelection) for stream in streams):
        header["geometry"] = None
    header["sliced_from"] = [dict(plan.parent.to_mapping())]
    header["run_plan_ref"] = dict(plan_ref.to_mapping())
    header["capture_provenance_ref"] = dict(provenance_ref.to_mapping())
    preamble = Preamble(
        claims,
        selected.preamble.source_ref,
        canonicalize_json(
            json.dumps(dict(plan.environment_ref.to_mapping())).encode(), limits=limits
        ),
        canonicalize_json(json.dumps(header).encode(), limits=limits),
    )
    projection = (
        None
        if selected.capture_window is None
        else CaptureProjection(plan.parent, plan_ref, provenance_ref, count)
    )
    return replace(selected, preamble=preamble, streams=streams, capture_projection=projection)


def _write_json(path: Path, content: bytes, limits: Limits) -> BlobRef:
    """Keep exact generated JSON in the new directory under a raw reference."""
    with path.open("xb") as file:
        file.write(content)
    return reference_bytes(
        content,
        media_type="application/json",
        digest_basis="raw_bytes",
        schema_id=None,
        limits=limits,
    )


def _source_chunks(
    staged: _StagedRecords,
    selection: NativeSelection,
    count: int,
    limits: Limits,
    budget: WireLimits,
) -> Iterator[Chunk]:
    """Restore the original required untimed metadata and the projected timed records."""
    window = selection.capture_window
    metadata = () if window is None else (window.metadata_chunk(limits=limits),)
    return chain(
        metadata,
        encode_selected(staged.records(count), selection.streams, selection.declared_order, budget),
    )


def write_slice(
    replay: TimedReplay,
    output: Path,
    *,
    plan: SlicePlan,
    plan_path: Path,
    principal: str,
    version: str,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    max_spool_bytes: int,
    registry: SchemaRegistry,
    resolver: Resolver,
) -> SliceResult:
    """Write and verify a new complete slice of an original verified recording.

    Parameters
    ----------
    replay : TimedReplay
        Open verified source at the first occurrence. Its codec data and
        detached reference closure have already been read.
    output : Path
        Absent result directory. A completed slice has a final manifest.json.
    plan : SlicePlan
        Independently chosen original source identities and selection.
    plan_path : Path
        Existing exact immutable plan bytes, created before output.
    principal : str
        Actual principal for the detached manifest.
    version : str
        Installed producer version for the detached manifest.
    scratch : Path
        Existing directory for the bounded selected-record and index spools.
    limits : Limits
        Toolkit JSON and exact reference closure limits.
    budget : WireLimits
        Native output, index, chunk and timed occurrence limits.
    max_spool_bytes : int
        Nonnegative byte limit for the selected timed record spool. The ordinal
        file uses eight bytes per selected record and shares the event bound.
    registry : SchemaRegistry
        Selected Toolkit schema registry for the new detached binding.
    resolver : Resolver
        Offline source of earlier required objects, including the original raw file.

    Returns
    -------
    SliceResult
        Complete new native and Common identities with the preserved lineage.
        The detached seal is a construction result. Trust and consumer authority
        require their own decisions.

    Raises
    ------
    ValueError
        A mismatch, unsupported projection or exceeded selected limit.
    EmtError
        Toolkit refuses the detached slice declaration or a required source reference.
    OSError
        The earlier plan or output files cannot be acquired. An incomplete
        output directory is retained without a final detached manifest.
    """
    plan_bytes = read_slice_plan(plan_path, plan=plan, limits=limits)
    parent = replay.binding
    if (
        plan.parent != _raw_payload_reference(parent.container)
        or plan.parent_manifest != parent.manifest.content_ref
    ):
        raise ValueError("slice plan does not identify the verified original")
    if type(max_spool_bytes) is not int or max_spool_bytes < 0:
        raise ValueError("slice requires a nonnegative selected record spool limit")
    streams = selected_streams(replay, plan)
    output.mkdir()
    with (
        TemporaryFile(mode="w+b", dir=scratch) as selected,
        (output / "ordinals.u64le").open("x+b") as ordinals,
    ):
        spool = _StagedRecords(selected, max_spool_bytes)
        count = spool_selection(replay, plan, spool, ordinals, budget.max_events)
        ordinals.seek(0)
        ordinals_ref = BlobRef(
            "sha256:" + file_digest(ordinals, "sha256").hexdigest(),
            str(count * 8),
            "application/octet-stream",
            "raw_bytes",
        )
        plan_ref = _write_json(output / "plan.json", plan_bytes, limits)
        evidence = {
            "parent": dict(plan.parent.to_mapping()),
            "parent_manifest": dict(plan.parent_manifest.to_mapping()),
            "plan": dict(plan_ref.to_mapping()),
            "original_ordinals": dict(ordinals_ref.to_mapping()),
            "source_occurrences": str(parent.container.event_count),
            "selected_occurrences": str(count),
            "authenticity": "unsigned",
            "source_verification": verification_scope(replay.common_report),
        }
        provenance_ref = _write_json(
            output / "provenance.json",
            canonicalize_json(json.dumps(evidence).encode(), limits=limits),
            limits,
        )
        claim = slice_claim(plan.parent_manifest, plan.parent, plan_ref)
        claims = canonicalize_json(json.dumps([claim]).encode(), limits=limits)
        selection = _derived_selection(
            replay, plan, streams, plan_ref, provenance_ref, count, claims, limits
        )
        path = output / "recording.slog"
        write_container(
            path,
            preamble=selection.preamble,
            chunks=_source_chunks(spool, selection, count, limits, budget),
            scratch=scratch,
            limits=limits,
            budget=budget,
        )
    verified = verify_native(
        path, selection=selection, scratch=scratch, limits=limits, budget=budget
    )
    payload = _raw_payload_reference(verified)
    selection_ref = _write_json(
        output / "selection.json", selection_bytes(selection, limits=limits), limits
    )
    local = {
        payload.digest: path,
        selection_ref.digest: output / "selection.json",
        plan_ref.digest: output / "plan.json",
        provenance_ref.digest: output / "provenance.json",
        ordinals_ref.digest: output / "ordinals.u64le",
    }
    binding = seal_slice(
        verified,
        payload,
        plan,
        principal,
        version,
        selection_ref,
        claim,
        local,
        parent.manifest.canonical_content,
        registry,
        resolver,
        limits,
    )
    pending = output / "manifest.pending"
    _write_json(pending, binding.manifest.canonical_content, limits)
    pending.replace(output / "manifest.json")
    return SliceResult(
        binding,
        selection,
        plan_ref,
        ordinals_ref,
        provenance_ref,
        selection_ref,
        replay.common_report,
    )
