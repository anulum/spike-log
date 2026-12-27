# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — packaged container schema validation

"""Expose the frozen container schema bytes and offline structural validation."""

from __future__ import annotations

import hashlib
import importlib.resources
import json
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Final, cast

from evidence_manifest_toolkit import Limits
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012, Schema

from .container_digests import _canonical_object

CONTAINER_SCHEMA_ID: Final = "spike_log.container.v1"
CONTAINER_SCHEMA_URI: Final = "urn:gotm:schema:spike_log.container.v1"
CONTAINER_SCHEMA_SHA256: Final = (
    "sha256:377eaf8ea8204f5f7875f3bf9b7ad4e69dbec1bca746281f7da713fed5b5876c"
)
_MANIFEST_SCHEMA_URI: Final = "urn:gotm:schema:evidence_manifest_toolkit.manifest.v1"
_MANIFEST_SCHEMA_SHA256: Final = (
    "sha256:06028ae6f76b8be9ef313827ed384bb9412e75b04fb33365d572c7e784282f9d"
)


@dataclass(frozen=True, slots=True)
class SchemaIssue:
    """Record one deterministic structural schema refusal without echoing input values.

    Attributes
    ----------
    pointer : str
        RFC 6901 JSON pointer locating the offending member, or the empty string at root.
    validator : str
        Draft 2020-12 keyword name from the fixed schema that refused the value.
    detail : str
        Fixed diagnostic text; untrusted received values are never echoed.
    """

    pointer: str
    validator: str
    detail: str


def _verified_resource_bytes(data: bytes, expected_digest: str, name: str) -> bytes:
    """Verify that packaged schema bytes match their fixed SHA-256 identity."""
    actual = "sha256:" + hashlib.sha256(data).hexdigest()
    if actual != expected_digest:
        raise ValueError(name + " digest does not match its fixed identity")
    return data


def _json_pointer(tokens: Iterable[str | int]) -> str:
    """Encode a jsonschema absolute path as a canonical RFC 6901 JSON pointer."""
    return "".join("/" + str(token).replace("~", "~0").replace("/", "~1") for token in tokens)


def container_schema_bytes() -> bytes:
    """Return the exact packaged ``spike_log.container.v1`` schema bytes.

    Returns
    -------
    bytes
        Exact verified UTF-8 Draft 2020-12 schema bytes bound to
        ``CONTAINER_SCHEMA_SHA256``.

    Raises
    ------
    ValueError
        The packaged schema bytes do not match their fixed SHA-256 identity.
    """
    raw = (
        importlib.resources.files("spike_log")
        .joinpath("_schemas/spike_log.container.v1.schema.json")
        .read_bytes()
    )
    return _verified_resource_bytes(raw, CONTAINER_SCHEMA_SHA256, CONTAINER_SCHEMA_ID)


def _manifest_schema_bytes() -> bytes:
    """Read the installed Common manifest schema bytes for the pinned claims reference."""
    raw = (
        importlib.resources.files("evidence_manifest_toolkit")
        .joinpath("_schemas/manifest.json")
        .read_bytes()
    )
    return _verified_resource_bytes(
        raw, _MANIFEST_SCHEMA_SHA256, "evidence_manifest_toolkit.manifest.v1"
    )


def _exact_pattern(node: dict[str, Any]) -> dict[str, Any]:
    r"""Let the pattern of one decoded schema object end where the text ends.

    The schemas take their patterns from ECMA-262, where a last ``$`` is the end of the
    text. In Python it also matches before a final line feed; ``\Z`` does not.
    """
    pattern = node.get("pattern")
    if isinstance(pattern, str) and pattern.endswith("$"):
        node["pattern"] = pattern[:-1] + r"\Z"
    return node


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    """Construct the offline Draft 2020-12 validator bound only to pinned resources."""
    container_schema = cast(
        Schema, json.loads(container_schema_bytes(), object_hook=_exact_pattern)
    )
    manifest_schema = cast(Schema, json.loads(_manifest_schema_bytes(), object_hook=_exact_pattern))
    resources: Registry[Schema] = (
        Registry()
        .with_resource(
            _MANIFEST_SCHEMA_URI,
            Resource.from_contents(manifest_schema, default_specification=DRAFT202012),
        )
        .with_resource(
            CONTAINER_SCHEMA_URI,
            Resource.from_contents(container_schema, default_specification=DRAFT202012),
        )
    )
    return Draft202012Validator(container_schema, registry=resources)


def validate_container_schema(container_json: bytes, *, limits: Limits) -> tuple[SchemaIssue, ...]:
    """Validate strict container JSON bytes against the closed container schema.

    Parameters
    ----------
    container_json : bytes
        Complete immutable UTF-8 JSON object bounded by ``limits``.
    limits : Limits
        Explicit Common document, blob and parser resource bounds.

    Returns
    -------
    tuple[SchemaIssue, ...]
        Deterministic sorted structural schema issues. An empty tuple
        establishes closed Draft 2020-12 structural conformance only; it does
        not validate binary column payloads, container digest chains, raw
        index byte offsets, source codecs, detached signatures or claims.

    Raises
    ------
    ValueError
        The input is not a bounded immutable JSON object, or contains an
        integer or integral number outside the exact binary64 integer range.
    evidence_manifest_toolkit.EmtError
        Common strict JSON parsing, Unicode or resource admission fails, or
        binary64 rounding would change the value of a number.
    """
    canonical = _canonical_object(container_json, limits)
    document: object = json.loads(canonical)
    issues = [
        SchemaIssue(
            pointer=_json_pointer(error.absolute_path),
            validator=str(error.validator),
            detail="Input violates the packaged container schema.",
        )
        for error in _validator().iter_errors(document)
    ]
    issues.sort(key=lambda issue: (issue.pointer, issue.validator, issue.detail))
    return tuple(issues)
