# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — unsigned slice claims

"""Bind unsigned slice claims to the exact parent, output and emitted selection."""

from __future__ import annotations

import json
from dataclasses import replace

from evidence_manifest_toolkit import BlobRef, Limits, Resolver, reference_bytes

from .native import NativeSelection
from .selection_wire import selection_bytes

_LIMITATION = (
    "authenticity=unsigned; Common eligible, current refused, domain not evaluated; "
    "not an accepted source, claim, qualification or release"
)


def _claim_fields(parent: BlobRef) -> dict[str, object]:
    """Build the fixed structural terms shared by the writer and reader."""
    return {
        "claim_id": "structure",
        "statement": f"Unsigned structural derivative of {parent.digest}.",
        "origin": "architecture_only",
        "evidence_maturity": "architecture_only",
        "validation": {"status": "not_claimed"},
        "verdict": "not_evaluated",
    }


def slice_claim(
    parent_manifest: BlobRef, parent_recording: BlobRef, plan: BlobRef
) -> dict[str, object]:
    """Bind the same non-result claim in the native and detached claim arrays."""
    raw_manifest = replace(parent_manifest, digest_basis="raw_bytes")
    return {
        **_claim_fields(raw_manifest),
        "scope": {
            "subject_digest": parent_recording.digest,
            "input_class": "structural derivative",
            "observation_window": "Selected source occurrences",
            "conditions_ref": dict(plan.to_mapping()),
            "exclusions": ["Scientific validity", "Operational admission"],
        },
        "source_refs": [dict(ref.to_mapping()) for ref in (raw_manifest, parent_recording, plan)],
        "limitations": [_LIMITATION],
    }


def require_unsigned_slice_claim(
    header: bytes,
    manifest: bytes,
    selection: NativeSelection,
    limits: Limits,
    selection_source: bytes | None,
    resolver: Resolver,
) -> None:
    """Refuse a changed structural claim or selection before releasing slice records."""
    lineage = json.loads(manifest)
    parents = lineage["derived_from"]
    native_header = json.loads(header)
    native_parents = native_header.get("sliced_from", [])
    if not parents and not native_parents:
        return
    if len(parents) != 1 or len(native_parents) != 1 or len(lineage["claims"]) != 1:
        raise ValueError("unsigned slice requires one parent and one structural claim")
    (claim,) = lineage["claims"]
    parent_manifest = BlobRef.from_mapping(parents[0])
    raw_manifest = replace(parent_manifest, digest_basis="raw_bytes")
    parent_recording = BlobRef.from_mapping(native_parents[0])
    expected = _claim_fields(raw_manifest)
    raw_plan_ref = native_header.get("run_plan_ref")
    if raw_plan_ref is None:
        raise ValueError("unsigned slice requires a run_plan_ref")
    plan_ref = BlobRef.from_mapping(raw_plan_ref)
    references = [dict(ref.to_mapping()) for ref in (raw_manifest, parent_recording, plan_ref)]
    if (
        any(claim[name] != value for name, value in expected.items())
        or claim["scope"]["subject_digest"] != parent_recording.digest
        or claim["source_refs"] != references
        or _LIMITATION not in claim["limitations"]
    ):
        raise ValueError("unsigned slice claim does not match its structural derivation")
    raw_parent = resolver.resolve(raw_manifest, max_bytes=limits.max_json_bytes)
    parent_document = json.loads(raw_parent)
    if BlobRef.from_mapping(parent_document["payload_ref"]) != parent_recording:
        raise ValueError("unsigned slice parent manifest identifies a different recording")
    _require_input_plan(
        plan_ref,
        parent_manifest,
        parent_recording,
        BlobRef.from_mapping(lineage["environment_ref"]),
        resolver,
        limits,
    )
    emitted = selection_bytes(selection, limits=limits)
    if selection_source is not None and selection_source != emitted:
        raise ValueError("unsigned slice selection differs from its exact emitted bytes")
    selected = reference_bytes(
        emitted,
        media_type="application/json",
        digest_basis="raw_bytes",
        schema_id=None,
        limits=limits,
    )
    if BlobRef.from_mapping(lineage["source_ref"]) != selected:
        raise ValueError("unsigned slice selection differs from the sealed source reference")


def _require_input_plan(
    reference: BlobRef,
    parent_manifest: BlobRef,
    parent_recording: BlobRef,
    environment: BlobRef,
    resolver: Resolver,
    limits: Limits,
) -> None:
    """Require the original input-only plan and its exact parent identities."""
    from .slice_plan import decode_slice_plan

    raw = resolver.resolve(reference, max_bytes=limits.max_json_bytes)
    plan = decode_slice_plan(raw, limits=limits)
    actual = reference_bytes(
        raw, media_type="application/json", digest_basis="raw_bytes", schema_id=None, limits=limits
    )
    if (
        reference != actual
        or raw != plan.canonical_bytes(limits=limits)
        or (plan.parent_manifest, plan.parent, plan.environment_ref)
        != (parent_manifest, parent_recording, environment)
    ):
        raise ValueError("unsigned slice requires its canonical input-only selection plan")
