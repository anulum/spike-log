# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — packaged container schema validation contracts

"""Exercise the packaged container schema bytes and offline Draft 2020-12 validator."""

from __future__ import annotations

import copy
import importlib.resources
import json
from typing import Any

import pytest
from Crypto.Hash import SHA256
from evidence_manifest_toolkit import ConfigurationError, InputRefused, Limits
from jsonschema import Draft202012Validator

from spike_log import (
    CONTAINER_SCHEMA_ID,
    CONTAINER_SCHEMA_SHA256,
    CONTAINER_SCHEMA_URI,
    SchemaIssue,
    container_schema_bytes,
    validate_container_schema,
)
from spike_log.container_schema import _json_pointer, _verified_resource_bytes

LIMITS = Limits(65536, 65536, 65536, 64, 16, 32)
EMPTY_DIGEST = "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ALT_DIGEST = "sha256:62a61b9268a59bed6329044ed6020a4d131f3d28d73bf28ca383771b68d65261"


def _audit_ref() -> dict[str, Any]:
    """Return a minimal structurally valid raw-byte audit reference."""
    return {
        "digest": EMPTY_DIGEST,
        "byte_length": "0",
        "media_type": "application/octet-stream",
        "digest_basis": "raw_bytes",
    }


def _architecture_claim() -> dict[str, Any]:
    """Return a minimal structurally valid architecture-only claim."""
    return {
        "claim_id": "architecture-vector",
        "statement": "Structural design example only; no runtime or physical qualification.",
        "scope": {
            "subject_digest": EMPTY_DIGEST,
            "input_class": "synthetic schema shape",
            "observation_window": "not an observation",
            "conditions_ref": _audit_ref(),
            "exclusions": ["Runtime and scientific qualification remain outside schema checks."],
        },
        "source_refs": [_audit_ref()],
        "origin": "architecture_only",
        "evidence_maturity": "architecture_only",
        "validation": {"status": "not_claimed"},
        "verdict": "not_evaluated",
        "limitations": ["Structural fixture only."],
    }


def _base_container() -> dict[str, Any]:
    """Build a minimal structurally valid empty DVS container document."""
    return {
        "schema_id": "spike_log.container.v1",
        "claims": [_architecture_claim()],
        "source_ref": _audit_ref(),
        "environment_ref": _audit_ref(),
        "header": {
            "format": "slog-json-columnar-v1",
            "timebase": {
                "ticks_per_second": "1",
                "origin_ticks": "0",
                "source_unit": "shape-only",
                "clock_identity": "shape-only",
                "clock_uncertainty": {
                    "state": "available",
                    "value": {"numerator": "1", "denominator": "1"},
                    "unit": "1",
                    "uncertainty": {"kind": "exact"},
                },
            },
            "geometry": {"width": "1", "height": "1"},
            "streams": [
                {
                    "stream_id": "0",
                    "kind": "dvs",
                    "polarity_convention": "minus_plus",
                    "source_codec": {
                        "name": "shape-only",
                        "version": "1",
                        "content_ref": _audit_ref(),
                    },
                }
            ],
            "declared_order": "per_stream_nondecreasing",
            "capture_lane": "simulation",
            "capture_provenance_ref": _audit_ref(),
            "run_plan_ref": _audit_ref(),
            "sliced_from": [],
        },
        "chunks": [],
        "index": [],
        "footer": {
            "chunk_count": "0",
            "event_count": "0",
            "chain_root": EMPTY_DIGEST,
            "index_digest": EMPTY_DIGEST,
            "seal_location": "detached_outer_C0_manifest",
            "recovery": "complete",
            "gaps": [],
        },
    }


def _encode(document: dict[str, Any]) -> bytes:
    """Serialise a fixture dictionary into strict UTF-8 JSON bytes."""
    return json.dumps(document, separators=(",", ":")).encode("utf-8")


def test_packaged_schema_bytes_match_independent_sha256_and_metaschema() -> None:
    """Packaged schema bytes match their fixed digest, identifiers and Draft 2020-12."""
    raw = container_schema_bytes()
    assert len(raw) == 19572
    assert "sha256:" + SHA256.new(raw).hexdigest() == CONTAINER_SCHEMA_SHA256
    schema = json.loads(raw)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"] == CONTAINER_SCHEMA_URI == "urn:gotm:schema:spike_log.container.v1"
    assert schema["properties"]["schema_id"]["const"] == CONTAINER_SCHEMA_ID
    assert schema["properties"]["claims"]["$ref"] == (
        "urn:gotm:schema:evidence_manifest_toolkit.manifest.v1#/properties/claims"
    )


def test_tampered_resource_bytes_fail_digest_verification() -> None:
    """Any packaged resource digest drift refuses before validator construction."""
    with pytest.raises(ValueError, match="digest"):
        _verified_resource_bytes(b"{}", CONTAINER_SCHEMA_SHA256, CONTAINER_SCHEMA_ID)


def test_valid_empty_timed_metadata_partial_and_measured_variants_accept() -> None:
    """All valid structural branches of the container and claim schemas pass offline."""
    empty_doc = _base_container()
    assert validate_container_schema(_encode(empty_doc), limits=LIMITS) == ()

    timed_doc = _base_container()
    timed_doc["header"]["timebase"]["clock_uncertainty"] = {
        "state": "unavailable",
        "reason": "synthetic fixture",
    }
    timed_doc["header"]["sliced_from"] = [{**_audit_ref(), "schema_id": CONTAINER_SCHEMA_ID}]
    timed_doc["chunks"] = [
        {
            "sequence": "0",
            "event_count": "2",
            "first_tick": "-3",
            "last_tick": "4",
            "column_bytes_base64url": "AQIDBA",
            "chunk_digest": ALT_DIGEST,
            "previous_chunk_digest": EMPTY_DIGEST,
            "encoding": "canonical_event_columns_le_v1",
            "stream_id": "0",
        }
    ]
    timed_doc["index"] = [
        {
            "sequence": "0",
            "byte_offset": "10",
            "byte_length": "120",
            "event_count": "2",
            "first_tick": "-3",
            "last_tick": "4",
        }
    ]
    timed_doc["footer"]["chunk_count"] = "1"
    timed_doc["footer"]["event_count"] = "2"
    assert validate_container_schema(_encode(timed_doc), limits=LIMITS) == ()

    metadata_doc = _base_container()
    metadata_doc["header"]["geometry"] = None
    metadata_doc["header"]["streams"][0]["kind"] = "ext"
    metadata_doc["header"]["streams"][0]["polarity_convention"] = "not_applicable"
    metadata_doc["header"]["timebase"]["clock_uncertainty"] = {
        "state": "available",
        "value": {"numerator": "1", "denominator": "1000"},
        "unit": "s",
        "uncertainty": {
            "kind": "interval",
            "lower": {"numerator": "0", "denominator": "1"},
            "upper": {"numerator": "2", "denominator": "1000"},
            "confidence": {"numerator": "95", "denominator": "100"},
            "method": "shape-only",
            "protocol_ref": _audit_ref(),
        },
    }
    metadata_doc["chunks"] = [
        {
            "sequence": "0",
            "event_count": "0",
            "first_tick": None,
            "last_tick": None,
            "column_bytes_base64url": "bWV0YWRhdGE",
            "chunk_digest": ALT_DIGEST,
            "previous_chunk_digest": None,
            "encoding": "source_side_stream_bytes",
            "stream_id": "0",
        }
    ]
    metadata_doc["index"] = [
        {
            "sequence": "0",
            "byte_offset": "0",
            "byte_length": "1",
            "event_count": "0",
            "first_tick": None,
            "last_tick": None,
        }
    ]
    metadata_doc["footer"]["chunk_count"] = "1"
    metadata_doc["footer"]["recovery"] = "partial"
    metadata_doc["footer"]["gaps"] = [{"first_tick": "-10", "last_tick_exclusive": "5"}]
    assert validate_container_schema(_encode(metadata_doc), limits=LIMITS) == ()

    measured_doc = _base_container()
    measured_doc["claims"] = [
        {
            **_architecture_claim(),
            "origin": "measured",
            "evidence_maturity": "validated",
            "validation": {
                "status": "independently_reproduced",
                "record_ref": _audit_ref(),
                "runner_id": "independent-runner-1",
                "independent_of_producer": True,
            },
            "verdict": "pass",
            "measurement": {
                "target_ref": _audit_ref(),
                "instrument_ref": _audit_ref(),
                "acceptance_record_ref": _audit_ref(),
                "uncertainty_record_ref": _audit_ref(),
            },
        }
    ]
    assert validate_container_schema(_encode(measured_doc), limits=LIMITS) == ()


@pytest.mark.parametrize(
    ("mutation", "expected_pointer", "expected_validator"),
    [
        ("missing_schema_id", "", "required"),
        ("wrong_schema_id", "/schema_id", "const"),
        ("unknown_top_member", "", "additionalProperties"),
        ("bad_source_digest", "/source_ref/digest", "pattern"),
        ("noncanonical_byte_length", "/source_ref/byte_length", "pattern"),
        ("unknown_claim_origin", "/claims/0/origin", "enum"),
        ("architecture_positive_verdict", "/claims/0/verdict", "const"),
        ("independent_missing_fields", "/claims/0/validation", "required"),
        ("measured_missing_measurement", "/claims/0", "required"),
        ("non_measured_with_measurement", "/claims/0", "not"),
        ("empty_claims", "/claims", "minItems"),
        ("dvs_null_geometry", "/header/geometry", "type"),
        ("aps_null_geometry", "/header/geometry", "type"),
        ("ext_non_null_geometry", "/header/geometry", "type"),
        ("metadata_canonical_encoding", "/chunks/0/encoding", "const"),
        ("metadata_non_null_tick", "/chunks/0/first_tick", "type"),
        ("metadata_empty_payload", "/chunks/0/column_bytes_base64url", "minLength"),
        ("timed_null_tick", "/chunks/0/first_tick", "type"),
        ("metadata_index_non_null_tick", "/index/0/last_tick", "type"),
        ("timed_index_null_tick", "/index/0/last_tick", "type"),
        ("wrong_seal_location", "/footer/seal_location", "const"),
        ("wrong_header_format", "/header/format", "const"),
        ("padded_base64url", "/chunks/0/column_bytes_base64url", "pattern"),
    ],
)
def test_schema_refusals_isolate_every_contract_invariant(
    mutation: str, expected_pointer: str, expected_validator: str
) -> None:
    """Each single structural violation refuses with an exact pointer and validator."""
    doc = _base_container()
    sentinel = "private-received-sentinel-value"
    if mutation == "missing_schema_id":
        del doc["schema_id"]
    elif mutation == "wrong_schema_id":
        doc["schema_id"] = sentinel
    elif mutation == "unknown_top_member":
        doc["extra/field~1"] = sentinel
    elif mutation == "bad_source_digest":
        doc["source_ref"]["digest"] = "sha256:bad"
    elif mutation == "noncanonical_byte_length":
        doc["source_ref"]["byte_length"] = "00"
    elif mutation == "unknown_claim_origin":
        doc["claims"][0]["origin"] = "hardware_assumed"
    elif mutation == "architecture_positive_verdict":
        doc["claims"][0]["verdict"] = "pass"
    elif mutation == "independent_missing_fields":
        doc["claims"][0]["validation"] = {"status": "independently_reproduced"}
    elif mutation == "measured_missing_measurement":
        doc["claims"][0]["origin"] = "measured"
        doc["claims"][0]["evidence_maturity"] = "measured"
    elif mutation == "non_measured_with_measurement":
        doc["claims"][0]["measurement"] = {
            "target_ref": _audit_ref(),
            "instrument_ref": _audit_ref(),
            "acceptance_record_ref": _audit_ref(),
            "uncertainty_record_ref": _audit_ref(),
        }
    elif mutation == "empty_claims":
        doc["claims"] = []
    elif mutation == "dvs_null_geometry":
        doc["header"]["geometry"] = None
    elif mutation == "aps_null_geometry":
        doc["header"]["streams"][0]["kind"] = "aps"
        doc["header"]["geometry"] = None
    elif mutation == "ext_non_null_geometry":
        doc["header"]["streams"][0]["kind"] = "ext"
    elif mutation == "metadata_canonical_encoding":
        doc["chunks"] = [
            {
                "sequence": "0",
                "event_count": "0",
                "first_tick": None,
                "last_tick": None,
                "column_bytes_base64url": "bWV0YWRhdGE",
                "chunk_digest": ALT_DIGEST,
                "previous_chunk_digest": EMPTY_DIGEST,
                "encoding": "canonical_event_columns_le_v1",
                "stream_id": "0",
            }
        ]
    elif mutation == "metadata_non_null_tick":
        doc["chunks"] = [
            {
                "sequence": "0",
                "event_count": "0",
                "first_tick": "0",
                "last_tick": None,
                "column_bytes_base64url": "bWV0YWRhdGE",
                "chunk_digest": ALT_DIGEST,
                "previous_chunk_digest": EMPTY_DIGEST,
                "encoding": "source_side_stream_bytes",
                "stream_id": "0",
            }
        ]
    elif mutation == "metadata_empty_payload":
        doc["chunks"] = [
            {
                "sequence": "0",
                "event_count": "0",
                "first_tick": None,
                "last_tick": None,
                "column_bytes_base64url": "",
                "chunk_digest": ALT_DIGEST,
                "previous_chunk_digest": EMPTY_DIGEST,
                "encoding": "source_side_stream_bytes",
                "stream_id": "0",
            }
        ]
    elif mutation == "timed_null_tick":
        doc["chunks"] = [
            {
                "sequence": "0",
                "event_count": "2",
                "first_tick": None,
                "last_tick": "4",
                "column_bytes_base64url": "AQIDBA",
                "chunk_digest": ALT_DIGEST,
                "previous_chunk_digest": EMPTY_DIGEST,
                "encoding": "canonical_event_columns_le_v1",
                "stream_id": "0",
            }
        ]
    elif mutation == "metadata_index_non_null_tick":
        doc["index"] = [
            {
                "sequence": "0",
                "byte_offset": "0",
                "byte_length": "1",
                "event_count": "0",
                "first_tick": None,
                "last_tick": "0",
            }
        ]
    elif mutation == "timed_index_null_tick":
        doc["index"] = [
            {
                "sequence": "0",
                "byte_offset": "0",
                "byte_length": "1",
                "event_count": "2",
                "first_tick": "0",
                "last_tick": None,
            }
        ]
    elif mutation == "wrong_seal_location":
        doc["footer"]["seal_location"] = "embedded"
    elif mutation == "wrong_header_format":
        doc["header"]["format"] = "slog-json-v2"
    else:
        doc["chunks"] = [
            {
                "sequence": "0",
                "event_count": "1",
                "first_tick": "0",
                "last_tick": "0",
                "column_bytes_base64url": "AQID==",
                "chunk_digest": ALT_DIGEST,
                "previous_chunk_digest": EMPTY_DIGEST,
                "encoding": "source_side_stream_bytes",
                "stream_id": "0",
            }
        ]

    issues = validate_container_schema(_encode(doc), limits=LIMITS)
    assert issues
    assert all(isinstance(issue, SchemaIssue) for issue in issues)
    assert all(sentinel not in issue.detail for issue in issues)
    assert any(
        issue.pointer == expected_pointer and issue.validator == expected_validator
        for issue in issues
    )


@pytest.mark.parametrize(
    "pointer",
    [
        "/source_ref/digest",
        "/source_ref/byte_length",
        "/footer/event_count",
        "/claims/0/scope/subject_digest",
    ],
)
def test_a_text_that_ends_with_a_line_feed_is_refused(pointer: str) -> None:
    """A line feed after the end that a pattern states is refused in both packaged schemas."""
    doc = _base_container()
    *path, last = pointer[1:].split("/")
    node: Any = doc
    for token in path:
        node = node[int(token) if isinstance(node, list) else token]
    node[last] += "\n"
    issues = validate_container_schema(_encode(doc), limits=LIMITS)
    assert [(issue.pointer, issue.validator) for issue in issues] == [(pointer, "pattern")]


def test_every_packaged_pattern_states_one_end_as_its_last_character() -> None:
    """The validator reads a last ``$`` as the end of the text; no pattern has one elsewhere."""
    manifest = (
        importlib.resources.files("evidence_manifest_toolkit")
        .joinpath("_schemas/manifest.json")
        .read_bytes()
    )
    patterns: list[str] = []
    pending: list[object] = [json.loads(container_schema_bytes()), json.loads(manifest)]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            if isinstance(node.get("pattern"), str):
                patterns.append(node["pattern"])
            assert "patternProperties" not in node
            pending.extend(node.values())
        elif isinstance(node, list):
            pending.extend(node)
    assert patterns
    assert all(pattern.find("$") == len(pattern) - 1 for pattern in patterns)


def test_pointer_escaping_and_deterministic_issue_ordering() -> None:
    """RFC 6901 escaping and deterministic ordering hold across repeated runs."""
    assert _json_pointer(()) == ""
    assert _json_pointer(("a/b", "c~d", 0)) == "/a~1b/c~0d/0"
    doc = copy.deepcopy(_base_container())
    doc["schema_id"] = "wrong"
    doc["header"]["format"] = "wrong"
    doc["source_ref"]["digest"] = "bad"
    raw = _encode(doc)
    first = validate_container_schema(raw, limits=LIMITS)
    second = validate_container_schema(raw, limits=LIMITS)
    assert first == second
    assert [issue.pointer for issue in first] == [
        "/header/format",
        "/schema_id",
        "/source_ref/digest",
    ]


@pytest.mark.parametrize(
    ("raw", "error"),
    [
        (b'{"x":1,"x":2}', InputRefused),
        (b'{"x":NaN}', InputRefused),
        (b'{"x":"\xff"}', InputRefused),
        (b'{"x":9007199254740992}', ValueError),
        (b'{"x":9007199254740992.0}', ValueError),
        (b'{"x":9007199254740993}', InputRefused),
        (b'{"x":9007199254740993.0}', InputRefused),
        (b'{"x":1e-400}', InputRefused),
        (b'{"x":0.10000000000000000001}', InputRefused),
        (b'{"x":1e-9999999999999999999}', InputRefused),
        (b'{"x":1e9999999999999999999}', InputRefused),
        (b"[]", ValueError),
        (b"null", ValueError),
        (bytearray(b"{}"), ValueError),
    ],
)
def test_strict_json_and_input_type_refusals(raw: bytes, error: type[Exception]) -> None:
    """Duplicate keys, nonfinite values, unsafe integers, numbers that rounding changes and non-objects refuse."""
    with pytest.raises(error):
        validate_container_schema(raw, limits=LIMITS)


def test_resource_and_configuration_bounds_are_enforced() -> None:
    """Blob ceilings and invalid Common limit configurations are refused."""
    raw = _encode(_base_container())
    with pytest.raises(ValueError):
        validate_container_schema(raw, limits=Limits(65536, 16, 65536, 64, 16, 32))
    with pytest.raises(ConfigurationError):
        validate_container_schema(raw, limits=Limits(True, 65536, 65536, 64, 16, 32))


def _iter_refs(node: object) -> list[str]:
    """Collect every ``$ref`` string present anywhere in a JSON Schema tree."""
    refs: list[str] = []
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            refs.append(ref)
        for value in node.values():
            refs.extend(_iter_refs(value))
    elif isinstance(node, list):
        for item in node:
            refs.extend(_iter_refs(item))
    return refs


def test_restoring_design_prefix_reproduces_reviewed_draft_digest() -> None:
    """Only the urn:gotm:design: -> urn:gotm:schema: prefix changed from the reviewed draft."""
    raw = container_schema_bytes()
    assert b"urn:gotm:design:" not in raw
    restored = raw.replace(b"urn:gotm:schema:", b"urn:gotm:design:")
    assert (
        SHA256.new(restored).hexdigest()
        == "83b0f464925551efe6d45870aa8b5875f2a0d5973ad941e26460a7852f5fa479"
    )


def test_every_external_ref_target_equals_pinned_dependency_id() -> None:
    """Every external $ref target URI matches the pinned manifest dependency's own $id."""
    container_schema = json.loads(container_schema_bytes())
    manifest_raw = (
        importlib.resources.files("evidence_manifest_toolkit")
        .joinpath("_schemas/manifest.json")
        .read_bytes()
    )
    manifest_schema = json.loads(manifest_raw)
    manifest_id = manifest_schema["$id"]
    assert manifest_id == "urn:gotm:schema:evidence_manifest_toolkit.manifest.v1"
    external_targets = [
        ref.split("#", 1)[0] for ref in _iter_refs(container_schema) if not ref.startswith("#")
    ]
    assert external_targets == [manifest_id]
