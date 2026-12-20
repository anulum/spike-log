# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — retained DVS recording inputs

"""Write a retained file-lane DVS recording with its detached manifest and context.

No command of this package records DVS events, so the recording is written with the
package's own writer from four retained events, as a file-lane producer would write it.
The manifest names the recording and every object its claim and header refer to, and the
store holds each of them, so Toolkit seals and verifies it like any other manifest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Final

from evidence_manifest_toolkit import BlobRef, canonicalize_json

from spike_log import DvsEvent, DvsGeometry, encode_dvs_columns
from spike_log.container.framing import Chunk, Preamble
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.native import DvsSelection, NativeSelection
from spike_log.container.selection_wire import selection_bytes
from spike_log.container.writer import write_container
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS
from tests.domain.simulation_capture_inputs import WIRE, CommandFiles, registry_document

STREAM: Final = 5
"""The DVS stream identifier of the retained recording."""

EVENTS: Final = (
    DvsEvent(110, 1, 0, 1, STREAM),
    DvsEvent(120, 6, 2, -1, STREAM),
    DvsEvent(130, 3, 1, 1, STREAM),
    DvsEvent(140, 0, 0, -1, STREAM),
)
"""The four retained events in their recorded order."""

_ORDER: Final = "per_stream_nondecreasing"
_GEOMETRY: Final = DvsGeometry(7, 3)


def _canonical(value: object) -> bytes:
    """Return the canonical JSON bytes the writer keeps for one preamble member."""
    return canonicalize_json(json.dumps(value).encode(), limits=LAUNCH_LIMITS)


def dvs_recording(work: Path, *, origin_ticks: str = "100") -> CommandFiles:
    """Write the recording, its manifest, selection, registry, limits and store into ``work``.

    Parameters
    ----------
    work : Path
        An existing empty directory owned by the test.
    origin_ticks : str
        The timebase origin the header declares, as its decimal string.

    Returns
    -------
    CommandFiles
        The command's inputs; ``recording.slog`` and ``manifest.json`` lie in ``work``.
    """
    objects = work / "objects"
    objects.mkdir()
    (work / "scratch").mkdir()

    def keep(data: bytes, media_type: str = "application/json") -> BlobRef:
        """Store one object under its digest and return its raw reference."""
        digest = hashlib.sha256(data).hexdigest()
        (objects / digest).write_bytes(data)
        return BlobRef("sha256:" + digest, str(len(data)), media_type, "raw_bytes")

    source = keep(b'{"capture":"retained DVS events"}')
    environment = keep(b'{"environment":"local"}')
    conditions = keep(b'{"conditions":"retained DVS window"}')
    codec = keep(b"DVS canonical columns", "application/octet-stream")
    provenance = keep(b'{"provenance":"retained file capture"}')
    run_plan = keep(b'{"plan":"retained file capture"}')
    claims = [
        {
            "claim_id": "retained-dvs",
            "evidence_maturity": "simulated",
            "limitations": ["modeled time only"],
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
    header = {
        "capture_lane": "file",
        "capture_provenance_ref": dict(provenance.to_mapping()),
        "declared_order": _ORDER,
        "format": "slog-json-columnar-v1",
        "geometry": {"width": str(_GEOMETRY.width), "height": str(_GEOMETRY.height)},
        "run_plan_ref": dict(run_plan.to_mapping()),
        "sliced_from": [],
        "streams": [
            {
                "stream_id": str(STREAM),
                "kind": "dvs",
                "polarity_convention": "minus_plus",
                "source_codec": {
                    "name": "DVS canonical columns",
                    "version": "1",
                    "content_ref": dict(codec.to_mapping()),
                },
            }
        ],
        "timebase": {
            "clock_identity": "modeled-simulation-clock",
            "clock_uncertainty": {"reason": "modeled time has no clock", "state": "unavailable"},
            "origin_ticks": origin_ticks,
            "source_unit": "modeled_time_step",
            "ticks_per_second": "1000",
        },
    }
    preamble = Preamble(
        _canonical(claims),
        _canonical(dict(source.to_mapping())),
        _canonical(dict(environment.to_mapping())),
        _canonical(header),
    )
    body = encode_dvs_columns(
        EVENTS,
        geometry=_GEOMETRY,
        stream_id=STREAM,
        polarity="minus_plus",
        declared_order=_ORDER,
        max_events=len(EVENTS),
        max_payload_bytes=WIRE.max_payload_bytes,
    )
    chunk = Chunk(STREAM, len(EVENTS), 110, 140, "canonical_event_columns_le_v1", body)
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
    keep(data, CONTAINER_MEDIA_TYPE)
    payload = BlobRef(
        "sha256:" + hashlib.sha256(data).hexdigest(),
        str(len(data)),
        CONTAINER_MEDIA_TYPE,
        "raw_bytes",
        CONTAINER_SCHEMA_ID,
    )
    manifest = {
        "canonical_profile": "rfc8785-jcs-v1",
        "claims": claims,
        "created_at": "2026-12-20T00:00:00Z",
        "derived_from": [],
        "environment_ref": dict(environment.to_mapping()),
        "payload_ref": dict(payload.to_mapping()),
        "producer": {"principal": "local", "tool": "SPIKE-LOG", "version": "1.0.0"},
        "schema_id": MANIFEST_SCHEMA_ID,
        "source_ref": dict(source.to_mapping()),
    }
    (work / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    selection = NativeSelection(preamble, (DvsSelection(STREAM, _GEOMETRY, "minus_plus"),), _ORDER)
    (work / "selection.json").write_bytes(selection_bytes(selection, limits=LAUNCH_LIMITS))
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
