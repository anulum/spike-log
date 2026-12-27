# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Write retained file-lane DVS recordings with their detached manifests and context.

No command of this package records DVS events, so the recordings are written with the
package's own writer from retained events, as a file-lane producer would write them. Each
manifest names its recording and every object its claim and header refer to, and the store
holds each of them, so Toolkit seals and verifies it like any other manifest.

A derived recording declares a structural derivation of an original one: its header names
the original recording and an input-only plan, its single claim is the structural claim and
its manifest names the original manifest. A producer other than this package can write such
a recording with any claim, parent or plan, which is what the slice checks refuse.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Final

from evidence_manifest_toolkit import BlobRef, canonicalize_json, reference_bytes

from spike_log import DvsEvent, DvsGeometry, encode_dvs_columns
from spike_log.container.framing import Chunk, Preamble
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.native import DvsSelection, NativeSelection
from spike_log.container.selection_wire import selection_bytes
from spike_log.container.slice_plan import SlicePlan
from spike_log.container.structural_slice_claim import slice_claim
from spike_log.container.writer import write_container
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS
from tests.domain.simulation_capture_inputs import WIRE, CommandFiles, Edit, registry_document

STREAM: Final = 5
"""The DVS stream identifier of the retained recordings."""

EVENTS: Final = (
    DvsEvent(110, 1, 0, 1, STREAM),
    DvsEvent(120, 6, 2, -1, STREAM),
    DvsEvent(130, 3, 1, 1, STREAM),
    DvsEvent(140, 0, 0, -1, STREAM),
)
"""The four retained events of the original recording in their recorded order."""

_ORDER: Final = "per_stream_nondecreasing"
_GEOMETRY: Final = DvsGeometry(7, 3)


def _canonical(value: object) -> bytes:
    """Return the canonical JSON bytes the writer keeps for one preamble member."""
    return canonicalize_json(json.dumps(value).encode(), limits=LAUNCH_LIMITS)


def _keep(objects: Path, data: bytes, media_type: str = "application/json") -> BlobRef:
    """Store one object under its digest and return its raw reference."""
    digest = hashlib.sha256(data).hexdigest()
    (objects / digest).write_bytes(data)
    return BlobRef("sha256:" + digest, str(len(data)), media_type, "raw_bytes")


def _container_ref(data: bytes) -> BlobRef:
    """Return the raw container reference of recording bytes."""
    return BlobRef(
        "sha256:" + hashlib.sha256(data).hexdigest(),
        str(len(data)),
        CONTAINER_MEDIA_TYPE,
        "raw_bytes",
        CONTAINER_SCHEMA_ID,
    )


def _manifest_ref(data: bytes) -> BlobRef:
    """Return the canonical content reference of manifest bytes."""
    return reference_bytes(
        data,
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=MANIFEST_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )


def _write(
    work: Path,
    objects: Path,
    *,
    claims: list[dict[str, object]],
    events: tuple[DvsEvent, ...],
    origin_ticks: str,
    lineage: tuple[BlobRef, BlobRef, BlobRef] | None,
    declared: tuple[int, ...] = (STREAM,),
    run_plan: bool = True,
    edit: Edit | None = None,
) -> CommandFiles:
    """Write one recording, its manifest and the files a command selects.

    ``lineage`` holds the original recording, original manifest and plan of a derived
    recording. Its preamble keeps the original source, and its manifest's source reference
    is the emitted selection, as a slice's is.
    """
    (work / "scratch").mkdir()
    environment = _keep(objects, b'{"environment":"local"}')
    codec = _keep(objects, b"DVS canonical columns", "application/octet-stream")
    provenance = _keep(objects, b'{"provenance":"retained file capture"}')
    plan = _keep(objects, b'{"plan":"retained file capture"}') if lineage is None else lineage[2]
    header = {
        "capture_lane": "file",
        "capture_provenance_ref": dict(provenance.to_mapping()),
        "declared_order": _ORDER,
        "format": "slog-json-columnar-v1",
        "geometry": {"width": str(_GEOMETRY.width), "height": str(_GEOMETRY.height)},
        **({"run_plan_ref": dict(plan.to_mapping())} if run_plan else {}),
        "sliced_from": [] if lineage is None else [dict(lineage[0].to_mapping())],
        "streams": [
            {
                "stream_id": str(identifier),
                "kind": "dvs",
                "polarity_convention": "minus_plus",
                "source_codec": {
                    "name": "DVS canonical columns",
                    "version": "1",
                    "content_ref": dict(codec.to_mapping()),
                },
            }
            for identifier in declared
        ],
        "timebase": {
            "clock_identity": "modelled-simulation-clock",
            "clock_uncertainty": {"reason": "modelled time has no clock", "state": "unavailable"},
            "origin_ticks": origin_ticks,
            "source_unit": "modeled_time_step",
            "ticks_per_second": "1000",
        },
    }
    if edit is not None:
        edit(header)
    original_source = _keep(objects, b'{"capture":"retained DVS events"}')
    preamble = Preamble(
        _canonical(claims),
        _canonical(dict(original_source.to_mapping())),
        _canonical(dict(environment.to_mapping())),
        _canonical(header),
    )
    selection = NativeSelection(preamble, (DvsSelection(STREAM, _GEOMETRY, "minus_plus"),), _ORDER)
    emitted = selection_bytes(selection, limits=LAUNCH_LIMITS)
    source = original_source if lineage is None else _keep(objects, emitted)
    body = encode_dvs_columns(
        events,
        geometry=_GEOMETRY,
        stream_id=STREAM,
        polarity="minus_plus",
        declared_order=_ORDER,
        max_events=len(events),
        max_payload_bytes=WIRE.max_payload_bytes,
    )
    chunk = Chunk(
        STREAM, len(events), events[0].tick, events[-1].tick, "canonical_event_columns_le_v1", body
    )
    recording = work / "recording.slog"
    write_container(
        recording,
        preamble=preamble,
        chunks=(chunk,),
        scratch=work / "scratch",
        limits=LAUNCH_LIMITS,
        budget=WIRE,
    )
    data = recording.read_bytes()
    _keep(objects, data, CONTAINER_MEDIA_TYPE)
    manifest = {
        "canonical_profile": "rfc8785-jcs-v1",
        "claims": claims,
        "created_at": "2026-12-20T00:00:00Z",
        "derived_from": [] if lineage is None else [dict(lineage[1].to_mapping())],
        "environment_ref": dict(environment.to_mapping()),
        "payload_ref": dict(_container_ref(data).to_mapping()),
        "producer": {"principal": "local", "tool": "SPIKE-LOG", "version": "1.0.0"},
        "schema_id": MANIFEST_SCHEMA_ID,
        "source_ref": dict(source.to_mapping()),
    }
    (work / "manifest.json").write_bytes(_canonical(manifest))
    (work / "selection.json").write_bytes(emitted)
    (work / "registry.json").write_text(json.dumps(registry_document()), encoding="utf-8")
    (work / "limits.json").write_text(json.dumps(asdict(LAUNCH_LIMITS)), encoding="ascii")
    (work / "wire.json").write_text(json.dumps(asdict(WIRE)), encoding="ascii")
    unused = work / "unused"
    return CommandFiles(
        work,
        unused,
        unused,
        unused,
        work / "selection.json",
        work / "registry.json",
        work / "limits.json",
        work / "wire.json",
        objects,
        work / "scratch",
    )


def dvs_recording(
    work: Path,
    *,
    origin_ticks: str = "100",
    declared: tuple[int, ...] = (STREAM,),
    edit: Edit | None = None,
) -> CommandFiles:
    """Write the original recording, its manifest, selection, registry, limits and store.

    Parameters
    ----------
    work : Path
        An existing empty directory owned by the test.
    origin_ticks : str
        The timebase origin the header declares, as its decimal string.
    declared : tuple[int, ...]
        The stream identifiers the header declares; only the DVS stream has events.
    edit : Edit | None
        A change of the header before the recording is written, as another producer writes it.

    Returns
    -------
    CommandFiles
        The command's inputs; ``recording.slog`` and ``manifest.json`` lie in ``work``.
    """
    objects = work / "objects"
    objects.mkdir()
    source = _keep(objects, b'{"capture":"retained DVS events"}')
    conditions = _keep(objects, b'{"conditions":"retained DVS window"}')
    claims: list[dict[str, object]] = [
        {
            "claim_id": "retained-dvs",
            "evidence_maturity": "simulated",
            "limitations": ["modelled time only"],
            "origin": "simulated",
            "scope": {
                "conditions_ref": dict(conditions.to_mapping()),
                "exclusions": [],
                "input_class": "retained_simulation",
                "observation_window": "ticks 110 to 140",
                "subject_digest": source.digest,
            },
            "source_refs": [dict(source.to_mapping())],
            "statement": "The recording holds every retained DVS event.",
            "validation": {"status": "not_claimed"},
            "verdict": "not_evaluated",
        }
    ]
    return _write(
        work,
        objects,
        claims=claims,
        events=EVENTS,
        origin_ticks=origin_ticks,
        lineage=None,
        declared=declared,
        edit=edit,
    )


def derived_recording(
    original: CommandFiles,
    work: Path,
    *,
    statement: str | None = None,
    parent_manifest: bytes | None = None,
    typed_parent: bool = True,
    plan_bytes: bytes | None = None,
    run_plan: bool = True,
    edit: Edit | None = None,
) -> CommandFiles:
    """Write a structural derivative of ``original`` that keeps its ticks 115 to 135.

    Parameters
    ----------
    original : CommandFiles
        The original recording's inputs; the derived recording shares its store.
    work : Path
        An existing empty directory owned by the test.
    statement : str | None
        A statement that replaces the structural claim's own in both claim arrays.
    parent_manifest : bytes | None
        Manifest bytes named as the parent instead of the original's manifest.
    typed_parent : bool
        Whether the derived manifest names the parent's schema. Without it Toolkit checks
        the parent's identity only and never its form.
    plan_bytes : bytes | None
        Plan bytes named in the header instead of the plan's canonical bytes.
    run_plan : bool
        Whether the header names the plan. The packaged container schema requires it.
    edit : Edit | None
        A change of the derived header before the recording is written.

    Returns
    -------
    CommandFiles
        The derived recording's inputs over the shared store.
    """
    objects = original.objects
    parent_recording = _container_ref((original.work / "recording.slog").read_bytes())
    manifest = (
        (original.work / "manifest.json").read_bytes()
        if parent_manifest is None
        else parent_manifest
    )
    parent = _manifest_ref(manifest)
    _keep(objects, manifest)
    (objects / parent.digest[7:]).write_bytes(manifest)
    environment = BlobRef.from_mapping(
        json.loads((original.work / "manifest.json").read_bytes())["environment_ref"]
    )
    plan = SlicePlan(parent_recording, parent, 115, 135, (STREAM,), environment)
    plan_ref = _keep(
        objects, plan.canonical_bytes(limits=LAUNCH_LIMITS) if plan_bytes is None else plan_bytes
    )
    named = parent if typed_parent else replace(parent, schema_id=None)
    claim = slice_claim(named, parent_recording, plan_ref)
    if statement is not None:
        claim["statement"] = statement
    kept = tuple(event for event in EVENTS if 115 <= event.tick < 135)
    return _write(
        work,
        objects,
        claims=[claim],
        events=kept,
        origin_ticks="100",
        lineage=(parent_recording, named, plan_ref),
        run_plan=run_plan,
        edit=edit,
    )
