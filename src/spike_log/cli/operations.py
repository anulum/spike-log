# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — command operations

"""Join installed commands to the actual native and Common library operations."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
from importlib.util import find_spec
from pathlib import Path

from evidence_manifest_toolkit import SchemaRegistry, VerificationReport
from evidence_manifest_toolkit.offline import OfflineStore

from ..container.delivery import deliver_to_directory
from ..container.local_input import read_file
from ..container.manifest import (
    MANIFEST_SCHEMA_ID,
    CommonReplayVerification,
    _check_replay_report,
    _raw_payload_reference,
    validate_detached_binding,
    verification_scope,
)
from ..container.native import NativeSelection
from ..container.reader import WireInspection, inspect_wire
from ..container.replay import TimedReplay, open_timed_replay
from ..container.schedule import DeliveryRequest
from ..container.slice import write_slice
from ..container.slice_plan import read_slice_plan
from .inputs import (
    Bounds,
    read_plan,
    read_registry,
    read_selection,
    require_path,
    require_self_bound,
)
from .outcome import Rejected, Report, input_scope, integrity_scope, publication_scope


def wire_report(value: WireInspection) -> Report:
    """Report raw byte identity, checked counts and the captured original header."""
    return {
        "reference": dict(_raw_payload_reference(value).to_mapping()),
        "events": str(value.event_count),
        "chunks": str(value.chunk_count),
        "chain_root": value.chain_root,
        "index_digest": value.index_digest,
        "header": json.loads(value.header),
        "completeness": "complete",
    }


def inspect_recording(recording: Path, bounds: Bounds) -> Report:
    """Inspect the complete raw framing without asserting native or Common eligibility."""
    require_path(recording)
    with integrity_scope():
        actual = inspect_wire(
            recording, scratch=bounds.scratch, limits=bounds.limits, budget=bounds.wire
        )
    return {"scope": "wire", "recording": wire_report(actual), "current": "not_evaluated"}


@dataclass(frozen=True, slots=True)
class SourceFiles:
    """Keep the explicit source, context and optional real Common launch files."""

    recording: Path
    manifest: Path
    selection: Path
    registry: Path
    objects: Path
    limits: Path
    declaration: Path | None
    verification_request: Path | None

    def load(self, bounds: Bounds) -> tuple[NativeSelection, bytes, bytes, SchemaRegistry]:
        """Acquire earlier native configuration and the bounded detached declaration."""
        require_path(self.recording)
        require_path(self.objects)
        require_path(self.manifest)
        selected, selection_source = read_selection(self.selection, limits=bounds.limits)
        manifest = read_file(self.manifest, max_bytes=bounds.limits.max_json_bytes)
        registry = read_registry(self.registry, limits=bounds.limits)
        return selected, selection_source, manifest, registry

    def common(self) -> CommonReplayVerification | None:
        """Run Toolkit's actual in-process self-bound verification when requested."""
        selected = require_self_bound(self.declaration, self.verification_request)
        if selected is None:
            return None
        declaration, request = selected
        if find_spec("evidence_manifest_toolkit.self_bound") is None:
            raise Rejected(  # pragma: no cover
                3, "verification_unavailable", "the installed Toolkit has no self-bound launch"
            )
        from evidence_manifest_toolkit.self_bound import verify_self_bound

        report, launch = verify_self_bound(
            declaration=declaration,
            content=self.manifest,
            schema_id=MANIFEST_SCHEMA_ID,
            registry=self.registry,
            limits=self.limits,
            objects=self.objects,
            request=request,
        )
        return CommonReplayVerification(report, launch.policy.policy_ref)


def _required(report: VerificationReport | None, *, current: bool) -> None:
    """Withhold effects unless the requested verification scope was observed."""
    if report is None:
        if current:
            raise Rejected(
                3, "verification_unavailable", "current verification requires a Common launch"
            )
        return
    if report.integrity == "mismatched":
        raise Rejected(4, "common_integrity", "Common reported a mismatch")  # pragma: no cover
    if report.availability != "complete" or report.common_eligibility != "eligible":
        raise Rejected(3, "common_unavailable", "the selected Common scope was not admitted")
    if current and report.current_eligibility != "eligible":
        raise Rejected(
            3, "current_unavailable", "the selected Common report refused current eligibility"
        )


def _common_report(report: VerificationReport | None) -> Report:
    """Expose actual Common fields or the explicit absence of an evaluated scope."""
    if report is None:
        return {"common": "not_evaluated", "current": "not_evaluated"}
    return {
        "report": {
            "manifest": dict(report.content_ref.to_mapping()),
            **verification_scope(report),
            "structure": report.structure,
            "integrity": report.integrity,
            "availability": report.availability,
            "findings": [asdict(reason) for reason in report.reasons],
        }
    }


def verify_recording(source: SourceFiles, bounds: Bounds, *, current: bool) -> Report:
    """Verify exact native and detached closure plus any expressly selected Common scope."""
    selected, selection_source, manifest, registry = source.load(bounds)
    with OfflineStore(source.objects) as resolver:
        with integrity_scope():
            binding = validate_detached_binding(
                source.recording,
                manifest,
                selection=selected,
                scratch=bounds.scratch,
                limits=bounds.limits,
                budget=bounds.wire,
                registry=registry,
                resolver=resolver,
            )
        common = source.common()
        report = None if common is None else common.report
        _required(report, current=current)
        if common is not None:
            with integrity_scope():
                _check_replay_report(
                    binding,
                    common,
                    registry,
                    selection=selected,
                    limits=bounds.limits,
                    selection_source=selection_source,
                    resolver=resolver,
                )
    return {
        "scope": "native_and_detached" if report is None else "common",
        "recording": wire_report(binding.container),
        "manifest": dict(binding.manifest.content_ref.to_mapping()),
        **_common_report(report),
    }


@contextmanager
def _admitted_replay(
    source: SourceFiles,
    bounds: Bounds,
    *,
    current: bool,
    max_replay_bytes: int,
) -> Iterator[tuple[TimedReplay, SchemaRegistry, OfflineStore]]:
    """Open the exact same admitted source for an effectful replay or derivation."""
    selected, selection_source, manifest, registry = source.load(bounds)
    common = source.common()
    if common is None:
        raise Rejected(3, "verification_unavailable", "output requires an explicit Common launch")
    _required(common.report, current=current)
    with OfflineStore(source.objects) as resolver, ExitStack() as owners:
        with integrity_scope():
            replay = owners.enter_context(
                open_timed_replay(
                    source.recording,
                    manifest,
                    selection=selected,
                    scratch=bounds.scratch,
                    limits=bounds.limits,
                    budget=bounds.wire,
                    max_replay_bytes=max_replay_bytes,
                    registry=registry,
                    resolver=resolver,
                    common_verification=common,
                    selection_source=selection_source,
                )
            )
        yield replay, registry, resolver


def replay_recording(
    source: SourceFiles,
    bounds: Bounds,
    output: Path,
    request: DeliveryRequest,
    *,
    current: bool,
    max_replay_bytes: int,
) -> Report:
    """Write actual local acknowledgements under the explicit Common rule and schedule."""
    with (
        _admitted_replay(source, bounds, current=current, max_replay_bytes=max_replay_bytes) as (
            replay,
            _,
            _,
        ),
        input_scope(),
        publication_scope(),
    ):
        receipt = deliver_to_directory(replay, output, request=request)
    return {
        "scope": "local_delivery",
        "recording": wire_report(replay.binding.container),
        "output": str(output),
        "receipt": asdict(receipt),
        **_common_report(replay.common_report),
    }


def slice_recording(
    source: SourceFiles,
    bounds: Bounds,
    output: Path,
    plan_path: Path,
    *,
    current: bool,
    max_replay_bytes: int,
    max_spool_bytes: int,
    principal: str,
    version: str,
) -> Report:
    """Write the independently planned slice and return its exact new identities."""
    plan = read_plan(plan_path, limits=bounds.limits)
    with input_scope():
        read_slice_plan(plan_path, plan=plan, limits=bounds.limits)
    with (
        _admitted_replay(source, bounds, current=current, max_replay_bytes=max_replay_bytes) as (
            replay,
            registry,
            resolver,
        ),
        input_scope(),
        publication_scope(),
    ):
        result = write_slice(
            replay,
            output,
            plan=plan,
            plan_path=plan_path,
            principal=principal,
            version=version,
            scratch=bounds.scratch,
            limits=bounds.limits,
            budget=bounds.wire,
            max_spool_bytes=max_spool_bytes,
            registry=registry,
            resolver=resolver,
        )
    return {
        "scope": "slice",
        "parent": dict(plan.parent.to_mapping()),
        "recording": wire_report(result.binding.container),
        "manifest": dict(result.binding.manifest.content_ref.to_mapping()),
        "plan": dict(result.plan_ref.to_mapping()),
        "ordinals": dict(result.ordinals_ref.to_mapping()),
        "selection": dict(result.selection_ref.to_mapping()),
        "provenance": dict(result.provenance_ref.to_mapping()),
        "output": str(output),
        "authenticity": result.authenticity,
        "source_verification": _common_report(result.source_verification),
    }
