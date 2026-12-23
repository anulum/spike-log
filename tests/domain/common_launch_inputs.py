# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Write what an unsigned launcher holds before Toolkit verifies a recording's manifest.

The launch is Toolkit's own in-process self-bound verification. Its declaration follows the
unsigned caller of the Toolkit's whole-workflow tests: a local operational base policy, method
rules whose qualification is unavailable, the unsigned signature exception for the manifest's
claims, and the launcher's Clock declarations. Those Clock numbers are declarations for
conditional arithmetic, never physical proof; the evaluation time is qualified only by the
consistency of the host's NTP records, which Toolkit reads itself.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import sys
import sysconfig
from dataclasses import asdict, dataclass
from fractions import Fraction
from importlib.resources import files
from pathlib import Path
from typing import Final

from evidence_manifest_toolkit import BlobRef, Limits, reference_bytes

from spike_log.container.manifest import MANIFEST_SCHEMA_ID
from tests.domain.host_clock import await_usable_reply
from tests.domain.simulation_capture_inputs import CommandFiles

LAUNCH_LIMITS: Final = Limits(1 << 20, 1 << 20, 1 << 24, 1024, 32, 64)
"""Bounds that admit Toolkit's own launch sources besides the recording's references."""

QUALIFIED_RATE: Final = Fraction(15, 1_000_000)
"""The declared drift rate under which every declared Clock check holds."""

CHECK_IDS: Final = (
    "whole_source_match",
    "controller_source_match",
    "synchronization_and_mapping",
    "proven_uncertainty_budget",
    "selected_class_authority_and_time",
    "acyclic_whole_target",
)
"""The six Clock checks a self-bound declaration states a result for."""

_RULE_NAMES: Final = (
    "accepted_ntp_configuration_ref",
    "acquisition_rule_ref",
    "monotonic_mapping_rule_ref",
    "independence_rule_ref",
    "daemon_field_mapping_rule_ref",
    "ntp_resolution_and_rotation_rule_ref",
    "automatic_reacceptance_rule_ref",
    "sample_mapping_and_quantization_rule_ref",
    "rate_source_ref",
    "calibration_source_ref",
    "adjustment_rule_ref",
    "rule_implementation_ref",
    "complete_authorization_obligations_ref",
    "assumptions_and_limitations_ref",
    "term_source_ref",
)

_CLOSURE: Final = (
    "All original independently selected when_present/common/control references; "
    "preserve all optional absence diagnostics."
)


@dataclass(frozen=True, slots=True)
class CommonLaunch:
    """Hold the two command options that select one Common launch.

    Attributes
    ----------
    declaration : Path
        The launcher's declaration.
    request : Path
        The request directory Toolkit publishes; it does not exist before the launch.
    """

    declaration: Path
    request: Path

    def arguments(self) -> list[str]:
        """Return the options that select this launch on a command line."""
        return ["--declaration", str(self.declaration), "--verification-request", str(self.request)]


def _stored(value: object, objects: Path) -> BlobRef:
    """Keep one JSON source in the store under the digest of its exact bytes."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return _kept(raw, objects, "application/json")


def _kept(raw: bytes, objects: Path, media_type: str) -> BlobRef:
    """Keep raw source bytes in the store under their own digest."""
    digest = hashlib.sha256(raw).hexdigest()
    (objects / digest).write_bytes(raw)
    return BlobRef("sha256:" + digest, str(len(raw)), media_type, "raw_bytes")


def _method_rules(semantic_law: BlobRef, objects: Path) -> dict[str, object]:
    """Store the unsigned identity and validation rules with unavailable qualification."""
    law = dict(semantic_law.to_mapping())
    package = files("evidence_manifest_toolkit")
    implementation = _kept(
        package.joinpath("_native_rule_bindings.py").read_bytes(), objects, "text/x-python"
    )
    environment = _stored(
        {
            "python_implementation": sys.implementation.name,
            "python_version": sys.version,
            "python_cache_tag": sys.implementation.cache_tag,
            "python_executable": sys.executable,
            "python_soabi": sysconfig.get_config_var("SOABI"),
            "libc_reported_version": os.confstr("CS_GNU_LIBC_VERSION"),
            "uname": list(os.uname()),
            "byte_order": sys.byteorder,
            "long_bits": str(ctypes.sizeof(ctypes.c_long) * 8),
            "pointer_bits": str(ctypes.sizeof(ctypes.c_void_p) * 8),
        },
        objects,
    )
    qualification = _stored(
        {
            "qualification": "unavailable",
            "limitations": "Unqualified method declaration. No implementation, identity, "
            "key possession, Clock, custody, native execution or comparison is accepted.",
        },
        objects,
    )
    common: dict[str, object] = {
        "method_version": "1",
        "implementation_ref": dict(implementation.to_mapping()),
        "implementation_environment_ref": dict(environment.to_mapping()),
        "implementation_qualification_ref": dict(qualification.to_mapping()),
        "semantic_law_ref": law,
    }
    contract = _kept(
        package.joinpath("_schemas", "native_launch_source.json").read_bytes(),
        objects,
        "application/schema+json",
    )
    installed = _kept(
        package.joinpath("_native_launch_implementation.json").read_bytes(),
        objects,
        "application/json",
    )
    launcher = _stored(
        common
        | {
            "implementation_ref": dict(installed.to_mapping()),
            "record_contract_ref": dict(contract.to_mapping()),
            "vendor_source": "binding_declaration_with_optional_launcher_or_client_consistency",
            "key_source": "separate_raw_key_and_possession_method_only",
        },
        objects,
    )
    possession = _stored(
        common
        | {
            "challenge_issuer_rule_ref": law,
            "receiver_method_ref": law,
            "possession_scope": "seat_account",
        },
        objects,
    )
    execution = _stored(
        common
        | {
            "whole_request_selection_ref": law,
            "executor_method_ref": law,
            "output_seal_method_ref": law,
            "release_method_ref": law,
            "permitted_nonuse_classes": ["procedural_nonuse"],
        },
        objects,
    )
    comparison = _stored(
        common
        | {
            "comparison_algorithm_ref": law,
            "whole_comparison_parameters_ref": law,
            "outcome_mapping_ref": law,
        },
        objects,
    )
    identity = _stored(
        {
            "format_version": "emt-seat-identity-rule-source-r1",
            "custody_class": "unsigned_declared",
            "permitted_identity_classes": ["declared_by_launcher_under_the_seat_account"],
            "launcher_or_observer_procedure_ref": dict(launcher.to_mapping()),
            "client_catalogue_source_ref": None,
            "actual_key_possession_rule_ref": dict(possession.to_mapping()),
            "vendor_comparison_rule": "exact_accepted_vendor_identity_no_alias_or_case_repair",
            "key_comparison_rule": "actual_public_key_identity_equality_refuses_when_required",
            "required_claim_limitations_rule_ref": law,
        },
        objects,
    )
    validation = _stored(
        {
            "format_version": "emt-independent-validation-rule-source-r1",
            "profile_class": "unsigned_declared",
            "permitted_record_classes": ["unsigned_declared_reproduction"],
            "whole_subject_and_parent_reconstruction_rule_ref": law,
            "independent_identity_policy_ref": dict(identity.to_mapping()),
            "run_and_seal_before_comparison_procedure_ref": dict(execution.to_mapping()),
            "comparison_rule_ref": dict(comparison.to_mapping()),
            "required_nonuse_classes": ["procedural_nonuse"],
            "required_time_binding_rule_ref": law,
            "native_or_foreign_authorization_rule_ref": law,
            "exact_claim_limitations_and_report_mapping_ref": law,
        },
        objects,
    )
    return {
        "identity_rule_ref": dict(identity.to_mapping()),
        "validation_rule_ref": dict(validation.to_mapping()),
        "foreign_rule_ref": None,
        "independent_foreign_trust_ref": None,
    }


def _base_policy(claim_ids: list[str], principal: str, objects: Path) -> BlobRef:
    """Store the local operational base policy for the manifest's claims."""
    return _stored(
        {
            "namespace": "OWNER_LOCAL_VERIFICATION_POLICY_V1",
            "required_claim_ids": claim_ids,
            "required_purposes": ["evidence"],
            "required_principal": principal,
            "required_role": "spike_log_recording",
            "required_segment": "spike_log",
            "required_closure": _CLOSURE,
            "time_rule": "Explicit caller UTC under original half-open snapshot/certificate "
            "windows; independently qualified evaluation-time source required.",
            "root_and_key_rule": "Existing independently owner-approved local bootstrap/current "
            "configuration; no artifact approval or root provisioning.",
            "required_evaluation_time_qualification": {
                "requirement": "independent previously accepted clock/time-selection method and "
                "full source/capture/controller identity",
                "clock_qualification_ref": None,
                "actual_qualification": "unavailable",
                "caller_utc_string_is_qualification": False,
                "source_contract": "Existing selected common8 UTC/time qualification boundary; "
                "this explicit prospective policy extension needs affected selection and adds no "
                "TrustContext field.",
            },
        },
        objects,
    )


def _signature_rule(
    content: bytes, content_ref: BlobRef, base: BlobRef, launcher: BlobRef, objects: Path
) -> BlobRef:
    """Store the unsigned exception that covers every claim of the manifest."""
    claims = json.loads(content)["claims"]
    identifiers = [claim["claim_id"] for claim in claims]
    records = [
        claim["validation"]["record_ref"]
        for claim in claims
        if claim["validation"].get("record_ref") is not None
    ]
    rule = {
        "method_id": "emt_signature_obligations_v1",
        "profile_class": "unsigned_declared",
        "whole_base_policy_ref": dict(base.to_mapping()),
        "whole_conditions_and_limitations_ref": dict(launcher.to_mapping()),
        "required_claim_ids": identifiers,
        "required_purposes": ["evidence"],
        "required_reference_paths": [],
        "unsigned_exception": {
            "content_ref": dict(content_ref.to_mapping()),
            "claim_ids": identifiers,
            "purposes": ["evidence"],
            "validation_record_refs": records,
        },
        "valid_from": "2020-01-01T00:00:00Z",
        "valid_until": "2030-01-01T00:00:00Z",
        "renewal_rule": "fresh_independent_rule_before_expiry_no_implicit_extension",
        "provenance_refs": [dict(base.to_mapping())],
    }
    return _kept(json.dumps(rule, separators=(",", ":")).encode(), objects, "application/json")


def common_launch(
    files: CommandFiles,
    manifest: Path,
    directory: Path,
    *,
    principal: str = "local",
    rate: Fraction = QUALIFIED_RATE,
    check: str = "pass",
) -> CommonLaunch:
    """Write one unsigned launcher's declaration for the manifest of a recording.

    It returns when the host has an NTP reply that a launch can use, so the caller launches next.

    Parameters
    ----------
    files : CommandFiles
        The command's inputs. Its limits file is replaced by ``LAUNCH_LIMITS`` and its store
        receives the manifest, the selected registry's schemas and every declared source.
    manifest : Path
        The detached manifest the launch verifies.
    directory : Path
        An existing directory that receives the declaration; the request is named there.
    principal : str
        The principal the base policy requires.
    rate : Fraction
        The declared drift rate.
    check : str
        The result declared for every Clock check.

    Returns
    -------
    CommonLaunch
        The declaration and the request directory the launch will publish.
    """
    files.limits.write_text(json.dumps(asdict(LAUNCH_LIMITS)), encoding="ascii")
    for entry in json.loads(files.registry.read_bytes())["entries"]:
        schema = base64.urlsafe_b64decode(entry["schema_bytes"] + "==")
        (files.objects / hashlib.sha256(schema).hexdigest()).write_bytes(schema)
    content = manifest.read_bytes()
    content_ref = reference_bytes(
        content,
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=MANIFEST_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )
    (files.objects / content_ref.digest[7:]).write_bytes(content)
    claim_ids = [claim["claim_id"] for claim in json.loads(content)["claims"]]
    base = _base_policy(claim_ids, principal, files.objects)
    launcher = _stored(
        {
            "provenance": "declared_by_launcher_under_the_seat_account",
            "qualified_rule": False,
            "statement": "Unqualified launcher declaration for conditional arithmetic only.",
        },
        files.objects,
    )
    named = dict(launcher.to_mapping())
    signature = _signature_rule(content, content_ref, base, launcher, files.objects)
    declaration = {
        "schema_id": "evidence_manifest_toolkit.self_bound_declaration.v1",
        "required_claim_ids": claim_ids,
        "required_purposes": ["evidence"],
        "base_policy_ref": dict(base.to_mapping()),
        "policy_rules": _method_rules(base, files.objects)
        | {
            "whole_conditions_and_limitations_ref": named,
            "signature_obligation_rule_ref": dict(signature.to_mapping()),
            "minimum_identity_class": "declared_by_launcher_under_the_seat_account",
            "allowed_nonuse_classes": ["procedural_nonuse"],
        },
        "clock": {
            "time_source": "workstation_system_clock_ntp",
            "drift_rate": {"numerator": str(rate.numerator), "denominator": str(rate.denominator)},
            "maximum_uncertainty_ns": "5000000000",
            "model_valid_from": "2020-01-01T00:00:00Z",
            "model_valid_until": "2030-01-01T00:00:00Z",
            "sample_bounds": {
                "accuracy_radius_ns": "1000000000",
                "mapping_ns": "1000",
                "quantization_ns": "1000",
                "source_encoding_ns": "6000",
                "post_exchange_adjustment_ns": "1000",
                "use_adjustment_ns": "1000",
            },
            "entry_bounds": {
                "acquisition_ns": "100000000",
                "mapping_ns": "1000",
                "quantization_ns": "1000",
                "adjustment_ns": "1000",
            },
            "rule_refs": dict.fromkeys(_RULE_NAMES, named),
            "provenance_refs": [named],
            "checks": [
                {
                    "check_id": name,
                    "result": check,
                    "evidence": (
                        [{"role": "annual_ntp_reply"}, {"role": "profile"}]
                        if name == "whole_source_match"
                        else [{"ref": named}]
                    ),
                }
                for name in CHECK_IDS
            ],
        },
    }
    path = directory / "declaration.json"
    path.write_text(json.dumps(declaration, sort_keys=True), encoding="ascii")
    await_usable_reply()
    return CommonLaunch(path, directory / "request")
