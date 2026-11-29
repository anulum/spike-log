# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — installed recording operation

"""Acquire original simulator files for the installed record command."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

from evidence_manifest_toolkit.offline import OfflineStore

from ..container.local_input import read_file
from ..container.recording import CaptureFiles, record_simulation
from .inputs import Bounds, read_registry, read_selection, require_path
from .operations import wire_report
from .outcome import Rejected, Report, integrity_scope, publication_scope


def record_operation(
    observation: Path,
    plan: Path,
    receipt: Path,
    selection: Path,
    registry: Path,
    objects: Path,
    output: Path,
    *,
    principal: str,
    bounds: Bounds,
) -> Report:
    """Consume actual retained simulator output and report the complete new artifact."""
    if not principal.strip():
        raise Rejected(2, "invalid_input", "the recording principal is required")
    for path in (observation, plan, receipt, objects):
        require_path(path)
    earlier, _ = read_selection(selection, limits=bounds.limits)
    window = earlier.capture_window
    if window is None:
        raise Rejected(
            4,
            "native_integrity",
            "simulation recording requires the original selected logical window",
        )
    selected_registry = read_registry(registry, limits=bounds.limits)
    source = CaptureFiles(
        read_file(observation, max_bytes=bounds.limits.max_blob_bytes),
        read_file(plan, max_bytes=bounds.limits.max_blob_bytes),
        read_file(receipt, max_bytes=bounds.limits.max_blob_bytes),
    )
    with OfflineStore(objects) as resolver, integrity_scope(), publication_scope():
        result = record_simulation(
            source,
            output,
            selection=earlier,
            principal=principal,
            version=version("spike-log"),
            scratch=bounds.scratch,
            limits=bounds.limits,
            budget=bounds.wire,
            registry=selected_registry,
            resolver=resolver,
        )
    return {
        "scope": "retained_simulation",
        "recording": wire_report(result.binding.container),
        "manifest": dict(result.binding.manifest.content_ref.to_mapping()),
        "receipt": dict(result.receipt_ref.to_mapping()),
        "source": dict(window.raw_result_ref.to_mapping()),
        "output": str(output),
        "retrieved": result.retrieved,
        "current": "not_evaluated",
    }
