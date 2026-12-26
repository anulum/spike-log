# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Sign a recording's manifest and obtain Toolkit's trusted report over it.

The commands of this package only start the unsigned launch. A library caller can hand the
replay the report of a signed manifest, which Toolkit verifies with the signature provider
that is part of its locked dependencies. The whole authority chain is made here: a new root
key signs a certificate for a new signer key and the trust snapshot that names it, and
Toolkit's own sealing signs the manifest. The keys exist only while a test runs.

The policy is written in Toolkit's non-operational fixture namespace, the only one that needs
no qualified evaluation time, so the evaluation time is a fixed instant inside the windows.
"""

from __future__ import annotations

import base64
import hashlib
import json
from importlib.resources import files
from pathlib import Path
from typing import Final

from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa
from evidence_manifest_toolkit import (
    BlobRef,
    SchemaRegistry,
    SigningRequest,
    TrustContext,
    Utc,
    VerificationPolicy,
    canonicalize_json,
    reference_bytes,
    seal,
    verify,
)
from evidence_manifest_toolkit.offline import OfflineStore, decode_registry

from spike_log.container.manifest import MANIFEST_SCHEMA_ID, CommonReplayVerification
from tests.domain.common_launch_inputs import LAUNCH_LIMITS
from tests.domain.simulation_capture_inputs import Document, registry_document

_PREFIX: Final = "evidence_manifest_toolkit."
_PROFILE: Final = _PREFIX + "jcs_sha256_ed25519.v1"
_ISSUED: Final = "2026-10-03T00:00:00Z"
_EVALUATED: Final = "2026-10-03T12:00:00Z"
_EXPIRES: Final = "2026-10-04T00:00:00Z"

_CONTROL_PATHS: Final[dict[str, tuple[tuple[str | None, ...], ...]]] = {
    "group_certificate": (),
    "registry_snapshot": (
        ("entries", None, "schema_ref"),
        ("entries", None, "schema_dependencies", None, "schema_ref"),
        ("entries", None, "domain_verifier_ref"),
        ("entries", None, "domain_qualification_ref"),
    ),
    "signed_statement": (),
    "trust_snapshot": (
        ("group_certificate_refs", None),
        ("revocations", None, "compromise_time_bounds_ref"),
        ("registry_ref",),
        ("previous_snapshot_ref",),
    ),
}

_POLICY: Final[Document] = {
    "namespace": "PROSPECTIVE_PUBLISHED_RFC_FIXTURE_ONLY_NOT_OPERATIONAL",
    "required_purposes": ["evidence"],
    "required_principal": "published-public-test-vector-only",
    "required_role": "author_input_fixture",
    "required_segment": "evidence_manifest_toolkit",
    "required_closure": "All original independently selected when_present/common/control "
    "references; preserve all optional absence diagnostics.",
    "time_rule": "Explicit fixture point2026-10-03T12:00:00Z under original half-open "
    "snapshot/certificate windows, never actual trusted current clock.",
    "root_and_key_rule": "Prior independent acceptance of the exact published fixture "
    "root/control namespace is a required future premise; these inputs do not authenticate "
    "operational keys or enroll hardware.",
    "actual_accepted_configuration": False,
    "source_chain_ref": {
        "path": "custody/owner-acceptance/owner_acceptance_profiles_2026-10-02T234358Z/"
        "common8_fixture_local_signed_chain_design_2026-10-07/candidate10/baseline/"
        "complete_fixture_chain_input.author.json",
        "byte_length": 20249,
        "sha256": "95669327edd16c45b63efbf270a44cfacfd6f2a66cd399909e623a3f266f1f52",
    },
}


class _Key:
    """Hold one Ed25519 key of the chain and sign as Toolkit's signer interface asks."""

    def __init__(self) -> None:
        """Make a new key that is never written anywhere."""
        self._key = ECC.generate(curve="Ed25519")

    @property
    def public_key(self) -> bytes:
        """Return the raw 32-byte public key."""
        return self._key.public_key().export_key(format="raw")

    def sign(self, message: bytes) -> bytes:
        """Return the raw 64-byte RFC 8032 signature of the exact message."""
        return eddsa.new(self._key, "rfc8032").sign(message)

    @property
    def identity(self) -> str:
        """Return the key identifier Toolkit derives from the public key."""
        return "ed25519:" + hashlib.sha256(self.public_key).hexdigest()


def _encoded(data: bytes) -> str:
    """Return unpadded URL-safe base64 text."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class _Store:
    """Write canonical control documents into a store under their content digest."""

    def __init__(self, objects: Path) -> None:
        """Select the store directory."""
        self.objects = objects

    def keep(self, value: Document, schema: str | None = None) -> BlobRef:
        """Store one canonical document and return its content or raw reference."""
        data = canonicalize_json(json.dumps(value).encode(), limits=LAUNCH_LIMITS)
        reference = reference_bytes(
            data,
            media_type="application/json",
            digest_basis="raw_bytes" if schema is None else "jcs_content",
            schema_id=None if schema is None else _PREFIX + schema + ".v1",
            limits=LAUNCH_LIMITS,
        )
        (self.objects / reference.digest[7:]).write_bytes(data)
        return reference


def _mapping(reference: BlobRef) -> dict[str, str]:
    """Return a reference as its JSON members."""
    return dict(reference.to_mapping())


def _control_entry(name: str, objects: Path) -> Document:
    """Write one registry entry over a control schema of the installed Toolkit."""
    data = files("evidence_manifest_toolkit").joinpath("_schemas", name + ".json").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    (objects / digest).write_bytes(data)
    schema_ref = BlobRef("sha256:" + digest, str(len(data)), "application/schema+json", "raw_bytes")
    semantics = "common_json" if name == "registry_snapshot" else name + "_common"
    return {
        "schema_id": _PREFIX + name + ".v1",
        "owner": "EVIDENCE-MANIFEST-TOOLKIT",
        "schema_ref": _mapping(schema_ref),
        "schema_bytes": _encoded(data),
        "media_type": "application/schema+json",
        "digest_basis": "raw_bytes",
        "reference_paths": [
            {
                "path_id": "-".join(step or "each" for step in path),
                "steps": [
                    {"kind": "each"} if step is None else {"kind": "member", "name": step}
                    for step in path
                ],
                "absent": "schema_optional",
                "null": "schema_optional",
                "requirement": "when_present",
            }
            for path in _CONTROL_PATHS[name]
        ],
        "common_semantics_id": _PREFIX + semantics + ".v1",
        "schema_role": "common_evidence" if name == "signed_statement" else "common_control",
        "closure_profile_id": _PREFIX + "declared_refs.v1",
        "schema_dependencies": [],
        "domain_support": "not_required",
        "domain_verifier_ref": None,
        "domain_qualification_ref": None,
    }


def _root_envelope(root: _Key, bootstrap: BlobRef, content: BlobRef, purpose: str) -> bytes:
    """Sign one control document as the root, which Toolkit never issues itself."""
    scope = canonicalize_json(
        json.dumps({"content_digest": content.digest, "purpose": purpose}).encode(),
        limits=LAUNCH_LIMITS,
    )
    statement = {
        "schema_id": _PREFIX + "signed_statement.v1",
        "signature_context": "root_control",
        "profile_id": _PROFILE,
        "canonical_profile": "rfc8785-jcs-v1",
        "digest_algorithm": "sha256",
        "purpose": purpose,
        "claimed_signed_at": _ISSUED,
        "signer_key_id": root.identity,
        "bootstrap_policy_digest": bootstrap.digest,
        "content_schema_id": content.schema_id,
        "content_digest": content.digest,
        "content_byte_length": content.byte_length,
        "scope_digest": "sha256:" + hashlib.sha256(scope).hexdigest(),
    }
    message = canonicalize_json(json.dumps(statement).encode(), limits=LAUNCH_LIMITS)
    signature = root.sign(b"GOTM-EMT-ROOT-CONTROL-V1\n" + message)
    envelope = {"signature": _encoded(signature), "statement": statement}
    return canonicalize_json(json.dumps(envelope).encode(), limits=LAUNCH_LIMITS)


def ordinary_report(
    manifest: bytes, objects: Path, *, signed: bool = True
) -> tuple[SchemaRegistry, CommonReplayVerification]:
    """Return the registry and Toolkit's ordinary report over a manifest and its signature.

    Parameters
    ----------
    manifest : bytes
        The detached manifest to sign.
    objects : Path
        The store that holds every object the manifest names. It receives the control
        documents and schemas of the authority chain, never a key.
    signed : bool
        Whether the signature is handed to the verification; without it Toolkit reports
        the same manifest as unsigned and refuses it.

    Returns
    -------
    tuple[SchemaRegistry, CommonReplayVerification]
        The registry with the control schemas added, and the report with its policy.
    """
    store = _Store(objects)
    root, signer = _Key(), _Key()
    entries = registry_document()["entries"]
    for entry in entries:
        data = base64.urlsafe_b64decode(entry["schema_bytes"] + "==")
        (objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    entries += [_control_entry(name, objects) for name in _CONTROL_PATHS]
    snapshot: Document = {
        "schema_id": _PREFIX + "registry_snapshot.v1",
        "registry_revision": "1",
        "entries": sorted(entries, key=lambda entry: str(entry["schema_id"])),
    }
    registry_ref = store.keep(snapshot, "registry_snapshot")
    document: Document = {
        "snapshot_ref": _mapping(registry_ref),
        "entries": snapshot["entries"],
    }
    registry = decode_registry(document, limits=LAUNCH_LIMITS)
    bootstrap = store.keep(
        {
            "profile_id": _PROFILE,
            "canonical_profile": "rfc8785-jcs-v1",
            "root_key_id": root.identity,
            "root_public_key_base64url": _encoded(root.public_key),
            "schema_catalogue_ref": _mapping(registry_ref),
        }
    )
    certificate = store.keep(
        {
            "schema_id": _PREFIX + "group_certificate.v1",
            "group_id": "spike-log-signed-report",
            "serial": "1",
            "issuer_root_key_id": root.identity,
            "subject_key_id": signer.identity,
            "public_key_base64url": _encoded(signer.public_key),
            "principal": _POLICY["required_principal"],
            "roles": [_POLICY["required_role"]],
            "permitted_tool_segments": [_POLICY["required_segment"]],
            "allowed_purposes": ["evidence"],
            "not_before": _ISSUED,
            "not_after": _EXPIRES,
        },
        "group_certificate",
    )
    trusted = store.keep(
        {
            "schema_id": _PREFIX + "trust_snapshot.v1",
            "sequence": "1",
            "issued_at": _ISSUED,
            "expires_at": _EXPIRES,
            "issuer_root_key_id": root.identity,
            "accepted_profile_ids": [_PROFILE],
            "group_certificate_refs": [_mapping(certificate)],
            "registry_ref": _mapping(registry_ref),
            "revocations": [],
        },
        "trust_snapshot",
    )
    trust = TrustContext(
        bootstrap_policy_ref=bootstrap,
        current_snapshot_ref=trusted,
        accepted_sequence_floor="1",
        evaluation_mode="current",
        evaluation_time=Utc(_EVALUATED),
        control_envelopes=(
            _root_envelope(root, bootstrap, certificate, "group_certificate"),
            _root_envelope(root, bootstrap, trusted, "trust_snapshot"),
        ),
    )
    claim_ids = [claim["claim_id"] for claim in json.loads(manifest)["claims"]]
    fields: Document = {
        "schema_id": _PREFIX + "signed_statement.v1",
        "signature_context": "group_statement",
        "profile_id": _PROFILE,
        "canonical_profile": "rfc8785-jcs-v1",
        "digest_algorithm": "sha256",
        "purpose": "evidence",
        "claimed_signed_at": _ISSUED,
        "signer_key_id": signer.identity,
        "claim_ids": claim_ids,
        "group_certificate_digest": certificate.digest,
        "trust_snapshot_digest": trusted.digest,
    }
    policy = VerificationPolicy(
        store.keep(_POLICY | {"required_claim_ids": claim_ids}), tuple(claim_ids), ("evidence",)
    )
    with OfflineStore(objects) as resolver:
        sealed = seal(
            manifest,
            schema_id=MANIFEST_SCHEMA_ID,
            registry=registry,
            resolver=resolver,
            limits=LAUNCH_LIMITS,
            signing=SigningRequest(fields),
            signer=signer,
            trust=trust,
        )
        assert sealed.envelope_json is not None
        report = verify(
            manifest,
            schema_id=MANIFEST_SCHEMA_ID,
            envelopes=(sealed.envelope_json,) if signed else (),
            registry=registry,
            resolver=resolver,
            limits=LAUNCH_LIMITS,
            policy=policy,
            trust=trust,
        )
    return registry, CommonReplayVerification(report, policy.policy_ref)
