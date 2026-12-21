# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — detached manifest binding

"""Join a native container with its exact detached Common payload reference."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from evidence_manifest_toolkit import (
    BlobRef,
    Limits,
    Resolver,
    SchemaRegistry,
    SealResult,
    VerificationReport,
    seal,
)

from ..container_schema import CONTAINER_SCHEMA_ID
from .framing import WireLimits
from .native import NativeSelection, verify_native
from .reader import WireInspection
from .structural_slice_claim import require_unsigned_slice_claim

CONTAINER_MEDIA_TYPE = "application/vnd.gotm.slog+json"
MANIFEST_SCHEMA_ID = "evidence_manifest_toolkit.manifest.v1"


@dataclass(frozen=True, slots=True)
class DetachedBinding:
    """Keep native integrity results and the Common construction result.

    Attributes
    ----------
    container : WireInspection
        Decoded native integrity result, including the original ordered raw identity.
    manifest : SealResult
        Canonical Common manifest and its identity after required reference closure.
    """

    container: WireInspection
    manifest: SealResult


def _require_payload_path(registry: SchemaRegistry) -> None:
    """Require the caller's Common registry to resolve the actual payload position."""
    for entry in registry.entries:
        if entry.schema_id == MANIFEST_SCHEMA_ID and any(
            path.steps == ({"kind": "member", "name": "payload_ref"},)
            and path.requirement == "when_present"
            for path in entry.reference_paths
        ):
            return
    raise ValueError("selected Common registry must require the manifest payload reference")


def validate_detached_binding(
    path: Path,
    manifest_json: bytes,
    *,
    selection: NativeSelection,
    scratch: Path,
    limits: Limits,
    budget: WireLimits,
    registry: SchemaRegistry,
    resolver: Resolver,
) -> DetachedBinding:
    """Check native contents and the complete Common declaration of its payload.

    Parameters
    ----------
    path : Path
        Complete original ordered container file.
    manifest_json : bytes
        Original detached Common declaration.
    selection : NativeSelection
        Earlier selected canonical preamble and native interpretation.
    scratch : Path
        Existing directory for bounded native scratch.
    limits : Limits
        Common JSON and object closure limits. Toolkit resolution may acquire an
        entire referenced object under the selected per-object and cumulative caps.
    budget : WireLimits
        Native file, index, batch and timed event bounds.
    registry : SchemaRegistry
        Independently selected schema registry with the required manifest payload path.
    resolver : Resolver
        Caller-selected offline object source. It must serve the actual content named
        in the manifest, including the raw container.

    Returns
    -------
    DetachedBinding
        The exact native raw identity and the structurally sealed manifest.
        The Toolkit's seal operation checks closure and constructs canonical
        manifest bytes. Signature, trust and consumer decisions are separate.

    Raises
    ------
    ValueError
        The native file, registry payload path or complete payload identity differs.
    EmtError
        Toolkit refuses the Common source or cannot acquire a required object.
    OSError
        Native input or scratch acquisition fails.
    """
    verified = verify_native(
        path, selection=selection, scratch=scratch, limits=limits, budget=budget
    )
    return _bind_manifest(
        verified, manifest_json, limits=limits, registry=registry, resolver=resolver
    )


def _bind_manifest(
    verified: WireInspection,
    manifest_json: bytes,
    *,
    limits: Limits,
    registry: SchemaRegistry,
    resolver: Resolver,
) -> DetachedBinding:
    """Match Toolkit's required manifest payload with an already inspected source."""
    _require_payload_path(registry)
    manifest = seal(
        manifest_json,
        schema_id=MANIFEST_SCHEMA_ID,
        registry=registry,
        resolver=resolver,
        limits=limits,
    )
    payload = BlobRef.from_mapping(json.loads(manifest.canonical_content)["payload_ref"])
    expected = _raw_payload_reference(verified)
    if payload != expected:
        raise ValueError("detached manifest payload differs from the verified container")
    return DetachedBinding(verified, manifest)


def _raw_payload_reference(verified: WireInspection) -> BlobRef:
    """Express the actual complete ordered file identity in Toolkit's native type."""
    return BlobRef(
        verified.raw_digest,
        str(verified.byte_length),
        CONTAINER_MEDIA_TYPE,
        "raw_bytes",
        CONTAINER_SCHEMA_ID,
    )


@dataclass(frozen=True, slots=True)
class CommonReplayVerification:
    """Supply the actual Toolkit result and the independently expected policy.

    Attributes
    ----------
    report : VerificationReport
        Result returned by the selected Toolkit verifier. Its trust and
        domain fields remain visible to the external consumer.
    policy_ref : BlobRef
        Exact final policy identity of the independently selected invocation.
    """

    report: VerificationReport
    policy_ref: BlobRef


def verification_scope(report: VerificationReport) -> dict[str, object]:
    """Keep the observed source status and exact registry and policy identities."""
    return {
        "authenticity": report.authenticity,
        "common": report.common_eligibility,
        "current": report.current_eligibility,
        "domain": report.domain_verdict,
        "registry": dict(report.registry_ref.to_mapping()),
        "policy": dict(report.policy_ref.to_mapping()),
    }


def _check_replay_report(
    binding: DetachedBinding,
    verification: CommonReplayVerification,
    registry: SchemaRegistry,
    *,
    selection: NativeSelection,
    limits: Limits,
    selection_source: bytes | None,
    resolver: Resolver,
) -> VerificationReport:
    """Require one eligible Common result bound to every selected replay identity."""
    report = verification.report
    content = binding.manifest.content_ref
    if (report.content_ref, report.registry_ref, report.policy_ref) != (
        content,
        registry.snapshot_ref,
        verification.policy_ref,
    ):
        raise ValueError("Toolkit report identifies a different manifest, registry or policy")
    if (report.structure, report.integrity, report.availability, report.common_eligibility) != (
        "valid",
        "matched",
        "complete",
        "eligible",
    ):
        raise ValueError("Toolkit report does not allow the selected Common read")
    if report.authenticity == "unsigned":  # pragma: no branch
        if report.current_eligibility != "refused":
            raise ValueError("unsigned replay requires a refused current scope")  # pragma: no cover
        if report.domain_verdict != "not_evaluated":
            raise ValueError(  # pragma: no cover
                "unsigned replay requires an unevaluated domain scope"
            )
        require_unsigned_slice_claim(
            binding.container.header,
            binding.manifest.canonical_content,
            selection,
            limits,
            selection_source,
            resolver,
        )
    selected = [
        row
        for row in report.reference_observations
        if row.subject_digest == content.digest and row.pointer == "/payload_ref"
    ]
    expected = _raw_payload_reference(binding.container)
    if len(selected) != 1 or (selected[0].required, selected[0].outcome, selected[0].reference) != (
        True,
        "matched",
        expected,
    ):
        raise ValueError(  # pragma: no cover
            "Toolkit report does not bind the required raw replay payload"
        )
    return report
