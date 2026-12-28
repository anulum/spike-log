# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Make the first inputs of every target with the package's own encoders.

They come from the two retained recordings of the tests: events of a sensor, and spikes of a
simulator with their capture window. No input is stored in the repository, so the inputs
follow the format when it changes.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from struct import pack

from evidence_manifest_toolkit import BlobRef, reference_bytes

from spike_log.container.identities import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.native import DvsSelection, LogicalSelection, NativeSelection
from spike_log.container.selection_wire import decode_selection, selection_bytes
from spike_log.container.slice_plan import LogicalChannels, SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS
from tests.domain.dvs_recording_inputs import dvs_recording
from tests.domain.simulation_capture_inputs import record, retained_capture
from tests.fuzz.targets import DVS_CONTEXT


def _plan(recording: bytes, manifest: bytes, selection: NativeSelection) -> bytes:
    """Write a plan that keeps every stream and every logical unit of a recording."""
    parent = reference_bytes(
        recording,
        media_type=CONTAINER_MEDIA_TYPE,
        digest_basis="raw_bytes",
        schema_id=CONTAINER_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )
    parent_manifest = reference_bytes(
        manifest,
        media_type="application/json",
        digest_basis="jcs_content",
        schema_id=MANIFEST_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )
    plan = SlicePlan(
        parent,
        parent_manifest,
        0,
        1 << 63,
        tuple(stream.stream_id for stream in selection.streams),
        BlobRef.from_mapping(json.loads(manifest)["environment_ref"]),
        tuple(
            LogicalChannels(stream.stream_id, stream.unit_ids)
            for stream in selection.streams
            if isinstance(stream, LogicalSelection)
        ),
    )
    return plan.canonical_bytes(limits=LAUNCH_LIMITS)


def _payload(recording: bytes, selection: NativeSelection) -> tuple[str, bytes]:
    """Return the target of the last payload of a recording, and its input with its context."""
    row = json.loads(recording)["chunks"][-1]
    payload = base64.urlsafe_b64decode(row["column_bytes_base64url"] + "==")
    (stream,) = selection.streams
    if isinstance(stream, DvsSelection):
        geometry = stream.geometry
        context = DVS_CONTEXT.pack(geometry.width - 1, geometry.height - 1, stream.stream_id, 0)
        return "dvs-columns", context + payload
    units = stream.unit_ids
    return "logical-records", pack(f"<B{len(units)}Q", len(units), *units) + payload


def seeds(work: Path) -> dict[str, list[bytes]]:
    """Return the first inputs of every target.

    Parameters
    ----------
    work : Path
        An existing empty directory for the two recordings.

    Returns
    -------
    dict[str, list[bytes]]
        Inputs that the target of this name admits.
    """
    sensor = dvs_recording(work)
    capture = retained_capture()
    simulated = work / "simulated"
    simulated.mkdir()
    record(capture, simulated)
    found: dict[str, list[bytes]] = {}
    for directory, selection in (
        (sensor.work, decode_selection(sensor.selection.read_bytes(), limits=LAUNCH_LIMITS)),
        (simulated / "recorded", capture.selection),
    ):
        recording = (directory / "recording.slog").read_bytes()
        manifest = (directory / "manifest.json").read_bytes()
        rows = json.loads(recording)["index"]
        payload_target, payload = _payload(recording, selection)
        for target, data in (
            ("container-schema", recording),
            ("header-digest", selection.preamble.header),
            ("index-digest", b"\n".join(json.dumps(row).encode() for row in rows)),
            (payload_target, payload),
            ("selection", selection_bytes(selection, limits=LAUNCH_LIMITS)),
            ("slice-plan", _plan(recording, manifest, selection)),
            ("wire", recording),
        ):
            found.setdefault(target, []).append(data)
    found["manifest-binding"] = [(sensor.work / "manifest.json").read_bytes()]
    return found
