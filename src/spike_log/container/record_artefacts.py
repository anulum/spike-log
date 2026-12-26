# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — verified recording receipts

"""Construct the local completed receipt and detached claim bindings."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from evidence_manifest_toolkit import (
    BlobRef,
    Digest,
    Limits,
    Resolver,
    SchemaRegistry,
    canonicalize_json,
)

from .framing import WireLimits
from .local_input import read_file
from .manifest import MANIFEST_SCHEMA_ID, _raw_payload_reference
from .native import NativeSelection
from .reader import WireInspection
from .sim_capture import Capture


@dataclass(frozen=True, slots=True)
class _RecordingObjects:
    """Serve explicitly bound local values while retaining the selected offline store."""

    resolver: Resolver
    values: dict[Digest, bytes]
    payload: BlobRef
    path: Path

    def resolve(self, reference: BlobRef, *, max_bytes: int) -> bytes:
        """Retain the complete original resolver argument for external objects."""
        if reference.digest in self.values or reference.digest == self.payload.digest:
            return self.resolve_digest(reference.digest, max_bytes=max_bytes)
        return self.resolver.resolve(reference, max_bytes=max_bytes)

    def resolve_digest(self, digest: Digest, *, max_bytes: int) -> bytes:
        """Read exact local bytes under the caller's bound or defer the original digest."""
        content = self.values.get(digest)
        if content is not None:
            return content[: max_bytes + 1]
        if digest == self.payload.digest:
            return read_file(self.path, max_bytes=max_bytes)
        return self.resolver.resolve_digest(digest, max_bytes=max_bytes)


def _json_bytes(value: object, limits: Limits) -> bytes:
    """Render one complete exact output closure record."""
    return canonicalize_json(json.dumps(value).encode(), limits=limits)


def _store_new(path: Path, content: bytes) -> None:
    """Preserve one new immutable result without opening an existing name."""
    with path.open("xb") as stream:
        stream.write(content)


def _receipt(
    native: WireInspection,
    data: Capture,
    selection: NativeSelection,
    *,
    principal: str,
    version: str,
    limits: Limits,
    budget: WireLimits,
    registry: SchemaRegistry,
) -> bytes:
    """Bind the request, original source and read-back outcome before sealing."""
    return _json_bytes(
        {
            "source": dict(data.window.raw_result_ref.to_mapping()),
            "plan": dict(data.window.plan_ref.to_mapping()),
            "original_completion": dict(data.window.completion_receipt_ref.to_mapping()),
            "registry": dict(registry.snapshot_ref.to_mapping()),
            "selected_header": "sha256:" + sha256(selection.preamble.header).hexdigest(),
            "limits": {key: str(value) for key, value in asdict(limits).items()},
            "wire_limits": {key: str(value) for key, value in asdict(budget).items()},
            "principal": principal,
            "version": version,
            "recording": dict(_raw_payload_reference(native).to_mapping()),
            "events": str(native.event_count),
            "chunks": str(native.chunk_count),
        },
        limits,
    )


def _manifest(
    payload: BlobRef,
    selection: NativeSelection,
    principal: str,
    version: str,
    timestamp: str,
) -> dict[str, object]:
    """Bind the exact original claim inventory to the observed raw recording."""
    return {
        "schema_id": MANIFEST_SCHEMA_ID,
        "producer": {"tool": "SPIKE-LOG", "version": version, "principal": principal},
        "created_at": timestamp,
        "canonical_profile": "rfc8785-jcs-v1",
        "payload_ref": dict(payload.to_mapping()),
        "source_ref": json.loads(selection.preamble.source_ref),
        "environment_ref": json.loads(selection.preamble.environment_ref),
        "claims": json.loads(selection.preamble.claims),
        "derived_from": [],
    }
