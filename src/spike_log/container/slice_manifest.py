# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — slice manifest

"""Bind native slice execution and lineage through the existing Common manifest."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from evidence_manifest_toolkit import BlobRef, Digest, Limits, Resolver, SchemaRegistry

from .manifest import MANIFEST_SCHEMA_ID, DetachedBinding, _bind_manifest
from .reader import WireInspection
from .slice_plan import SlicePlan


@dataclass(frozen=True, slots=True)
class _SliceObjects:
    """Expose the exact new files while requiring existing sources from the caller."""

    source: Resolver
    local: dict[Digest, Path]
    parent_manifest: tuple[Digest, bytes]

    def resolve(self, reference: BlobRef, *, max_bytes: int) -> bytes:
        """Keep full reference metadata for material belonging to the source."""
        if reference.digest in self.local or reference.digest == self.parent_manifest[0]:
            return self.resolve_digest(reference.digest, max_bytes=max_bytes)
        return self.source.resolve(reference, max_bytes=max_bytes)

    def resolve_digest(self, digest: Digest, *, max_bytes: int) -> bytes:
        """Supply local bytes under Toolkit's unchanged per-object cap."""
        if digest == self.parent_manifest[0]:
            return self.parent_manifest[1][: max_bytes + 1]
        path = self.local.get(digest)
        if path is None:
            return self.source.resolve_digest(digest, max_bytes=max_bytes)  # pragma: no cover
        with path.open("rb") as file:
            return file.read(max_bytes + 1)


def seal_slice(
    verified: WireInspection,
    payload: BlobRef,
    plan: SlicePlan,
    principal: str,
    version: str,
    selection_ref: BlobRef,
    claim: dict[str, object],
    local: dict[Digest, Path],
    original_manifest: bytes,
    registry: SchemaRegistry,
    resolver: Resolver,
    limits: Limits,
) -> DetachedBinding:
    """Construct the exact detached output and require complete Common reference closure."""
    manifest = {
        "schema_id": MANIFEST_SCHEMA_ID,
        "producer": {"tool": "SPIKE-LOG", "version": version, "principal": principal},
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "canonical_profile": "rfc8785-jcs-v1",
        "payload_ref": dict(payload.to_mapping()),
        "source_ref": dict(selection_ref.to_mapping()),
        "environment_ref": dict(plan.environment_ref.to_mapping()),
        "claims": [claim],
        "derived_from": [dict(plan.parent_manifest.to_mapping())],
    }
    objects = _SliceObjects(resolver, local, (plan.parent_manifest.digest, original_manifest))
    return _bind_manifest(
        verified, json.dumps(manifest).encode(), limits=limits, registry=registry, resolver=objects
    )
