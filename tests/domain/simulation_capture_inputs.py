# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Assemble complete retained simulator captures from canonical source documents.

Every document is written with the Common canonicaliser, and every reference is the
raw identity of the exact bytes it names. An edit changes one document before its
identity is computed, so every later document binds the changed bytes.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Any, Final, Literal

import pytest
from evidence_manifest_toolkit import BlobRef, Limits, SchemaRegistry, canonicalize_json
from evidence_manifest_toolkit.offline import OfflineStore, decode_registry
from poetry.core.masonry.api import prepare_metadata_for_build_wheel

from spike_log.container.capture_window import CaptureWindow
from spike_log.container.framing import Preamble, WireLimits
from spike_log.container.manifest import MANIFEST_SCHEMA_ID
from spike_log.container.native import LogicalSelection, NativeSelection
from spike_log.container.recording import CaptureFiles, RecordedCapture, record_simulation
from spike_log.container.selection_wire import selection_bytes
from spike_log.container_schema import CONTAINER_SCHEMA_ID, container_schema_bytes
from spike_log.logical_records import LogicalEvent
from tests.conftest import SOURCE

type Layout = Literal["neuron_by_step_matrix", "step_by_neuron_matrix", "binary_channel"]
type Document = dict[str, Any]
type Edit = Callable[[Document], None]

LIMITS: Final = Limits(65536, 65536, 1 << 20, 64, 16, 24)
WIRE: Final = WireLimits(65536, 8192, 4096, 16, 64)
LAYOUTS: Final[tuple[Layout, ...]] = (
    "neuron_by_step_matrix",
    "step_by_neuron_matrix",
    "binary_channel",
)

_JSON: Final = "application/json"
_OCTETS: Final = "application/octet-stream"
_START: Final = 2
_STEP_ORIGIN: Final = 0
_TICK_ORIGIN: Final = 100
_TICKS_PER_STEP: Final = 10
_CHUNK_RECORDS: Final = 2
_NEURONS: Final = (3, 11)
_NEURON_ROWS: Final = ((1, 0), (0, 0), (1, 1), (0, 1))
_CHANNEL_ROWS: Final = ((1,), (0,), (1,), (1,))


@dataclass(frozen=True, slots=True)
class _Profile:
    """Name the observer step, unit kind, phase and clock of one source layout."""

    step: str
    unit_kind: str
    phase: str
    clock: str
    source_unit: str


_PROFILES: Final[dict[Layout, _Profile]] = {
    "neuron_by_step_matrix": _Profile(
        "execute-feedforward-lif", "neuron", "after_update", "modeled_seconds", "modeled_time_step"
    ),
    "step_by_neuron_matrix": _Profile(
        "execute-reservoir-esn",
        "neuron",
        "after_update",
        "ordinal_convention",
        "modeled_ordinal_step",
    ),
    "binary_channel": _Profile(
        "execute-cordiv",
        "binary_output_channel",
        "output_position",
        "ordinal_convention",
        "modeled_ordinal_step",
    ),
}


def reference(data: bytes, media_type: str = _OCTETS) -> BlobRef:
    """Return the raw identity of exact bytes."""
    return BlobRef(
        "sha256:" + hashlib.sha256(data).hexdigest(), str(len(data)), media_type, "raw_bytes"
    )


def canonical(value: object) -> bytes:
    """Write one value with the Common canonicaliser."""
    return canonicalize_json(json.dumps(value).encode(), limits=LIMITS)


def mapping(ref: BlobRef) -> dict[str, str]:
    """Return a fresh wire mapping of one reference."""
    return dict(ref.to_mapping())


@dataclass(frozen=True, slots=True)
class RetainedCapture:
    """Hold the original observation, plan and receipt with every object they name.

    Attributes
    ----------
    observation, plan, receipt : bytes
        Exact retained observer output, earlier plan and completed receipt.
    selection : NativeSelection
        Earlier selected preamble, full population and capture window.
    objects : Mapping
        Every referenced object by its digest, including the three source files.
    events : tuple of LogicalEvent
        Timed occurrences the observer output holds, in their original order.
    """

    observation: bytes
    plan: bytes
    receipt: bytes
    selection: NativeSelection
    objects: Mapping[str, bytes]
    events: tuple[LogicalEvent, ...]

    def store(self, directory: Path) -> Path:
        """Write a flat offline store of every object, named by its digest."""
        directory.mkdir()
        for digest, data in self.objects.items():
            (directory / digest[7:]).write_bytes(data)
        return directory


def _output(layout: Layout, rows: tuple[tuple[int, ...], ...]) -> Document:
    """Write the observer output in the orientation of the selected layout."""
    if layout == "neuron_by_step_matrix":
        return {"spike_matrix_neuron_by_step": [list(column) for column in zip(*rows, strict=True)]}
    if layout == "step_by_neuron_matrix":
        return {"returned_complete_spike_states_step_by_neuron": [list(row) for row in rows]}
    return {"output_bits": [row[0] for row in rows]}


def retained_capture(
    layout: Layout = "neuron_by_step_matrix", *, edits: Mapping[str, Edit] | None = None
) -> RetainedCapture:
    """Build one complete retained capture of four observed positions.

    Parameters
    ----------
    layout : Layout
        Observer orientation and population of the simulated source.
    edits : Mapping[str, Edit] | None
        Changes applied to the named document before its bytes are fixed. The roles
        are timebase, law, limits, raw, plan, execute, observation, receipt, header and claims
        (an object whose ``claims`` member is the inventory).

    Returns
    -------
    RetainedCapture
        Source files, selection and every referenced object.
    """
    selected = dict(edits or {})
    profile = _PROFILES[layout]
    units = (0,) if layout == "binary_channel" else _NEURONS
    rows = _CHANNEL_ROWS if layout == "binary_channel" else _NEURON_ROWS
    objects: dict[str, bytes] = {}

    def keep(data: bytes, media_type: str = _OCTETS) -> BlobRef:
        """Retain one object and return its raw identity."""
        ref = reference(data, media_type)
        objects[ref.digest] = data
        return ref

    def edited(role: str, value: Document) -> Document:
        """Apply the selected edit to one document."""
        edit = selected.get(role)
        if edit is not None:
            edit(value)
        return value

    def finish(role: str, value: Document) -> bytes:
        """Apply the selected edit, then fix the canonical bytes."""
        return canonical(edited(role, value))

    timebase: Document = {
        "ticks_per_second": "1000" if layout == "neuron_by_step_matrix" else "1",
        "origin_ticks": str(_TICK_ORIGIN),
        "source_unit": profile.source_unit,
        "clock_identity": "modelled-simulation-clock",
        "clock_uncertainty": {"state": "unavailable", "reason": "modelled time has no clock"},
    }
    timebase_ref = keep(finish("timebase", timebase), _JSON)
    configuration = keep(canonical({"network": "two-unit feedforward", "seed": "7"}), _JSON)
    stimulus = keep(b"stimulus positions 0..5")
    environment = keep(canonical({"backend": "python", "runtime": "cpython-3.13"}), _JSON)
    method = keep(b"observer: spike states after each update")
    files = keep(b"simulator source files")
    codec = keep(b"configuration codec: canonical JSON")
    history = keep(b"no prior runs")
    completion = keep(b"completion: every requested position observed")
    requests = keep(b"request 0: positions 2..5")
    logical_codec = keep(b"logical spike tick-neuron interleaved little-endian author-r2")
    law = keep(
        finish(
            "law",
            {
                "selection": mapping(keep(b"time law: one modelled step")),
                "correction": mapping(keep(b"time law correction: none")),
            },
        ),
        _JSON,
    )
    planned = keep(
        finish(
            "limits",
            {
                "chunk_record_limit": _CHUNK_RECORDS,
                "max_chunks": WIRE.max_chunks,
                "max_events": WIRE.max_events,
                "max_index_bytes": WIRE.max_index_bytes,
                "max_output_bytes": WIRE.max_output_bytes,
                "max_payload_bytes": WIRE.max_payload_bytes,
            },
        ),
        _JSON,
    )
    raw = finish(
        "raw",
        {
            "inputs": [
                {"bytes": int(ref.byte_length), "sha256": ref.digest[7:]}
                for ref in (configuration, stimulus)
            ],
            "source_before_matches": True,
            "step": profile.step,
            "output": _output(layout, rows),
        },
    )
    raw_ref = keep(raw, _JSON)
    stop = _START + len(rows)
    plan = finish(
        "plan",
        {
            "plan_version": "logical-spike-capture-plan.author-r2",
            "source": {
                "source_mode": "historical_raw_conversion",
                "backend": "python",
                "source_kind": layout,
                "input_refs": [mapping(configuration), mapping(stimulus)],
                "configuration_ref": mapping(configuration),
                "environment_ref": mapping(environment),
                "source_method_ref": mapping(method),
                "source_files_ref": mapping(files),
                "configuration_codec_ref": mapping(codec),
                "prior_run_history_ref": mapping(history),
            },
            "population": {
                "population_id": "output",
                "unit_ids": [str(unit) for unit in units],
                "unit_kind": profile.unit_kind,
            },
            "time_mapping": {
                "header_timebase_ref": mapping(timebase_ref),
                "kind": profile.clock,
                "native_tick_origin": str(_TICK_ORIGIN),
                "ticks_per_source_step": str(_TICKS_PER_STEP),
                "source_step_origin": str(_STEP_ORIGIN),
                "method_ref": mapping(law),
            },
            "window": {
                "start_step": str(_START),
                "stop_step": str(stop),
                "observation_phase": profile.phase,
                "completion_method_ref": mapping(completion),
                "requests_ref": mapping(requests),
            },
            "codec_ref": mapping(logical_codec),
            "limits_ref": mapping(planned),
            "chunk_record_limit": str(_CHUNK_RECORDS),
        },
    )
    plan_ref = keep(plan, _JSON)
    events = tuple(
        LogicalEvent(_TICK_ORIGIN + (position - _STEP_ORIGIN) * _TICKS_PER_STEP, unit)
        for position, row in enumerate(rows, start=_START)
        for unit, bit in zip(units, row, strict=True)
        if bit
    )
    execute = keep(
        finish(
            "execute",
            {
                "observer_ref": mapping(method),
                "outputs": [
                    {
                        "output_id": "output",
                        "step": profile.step,
                        "ref": mapping(raw_ref),
                        "ordered_events": [
                            {"ordinal": ordinal, "tick": event.tick, "neuron": event.unit_id}
                            for ordinal, event in enumerate(events)
                        ],
                    }
                ],
            },
        ),
        _JSON,
    )
    ordered = canonical([[event.tick, event.unit_id] for event in events])
    observation = keep(
        finish(
            "observation",
            {
                "plan_ref": mapping(plan_ref),
                "raw_result_ref": mapping(raw_ref),
                "event_count": str(len(events)),
                "retained_execute_ref": mapping(execute),
                "ordered_records_sha256": "sha256:" + hashlib.sha256(ordered).hexdigest(),
            },
        ),
        _JSON,
    )
    receipt = finish(
        "receipt",
        {
            "receipt_version": "logical-spike-capture-receipt.author-r2",
            "outcome": "completed",
            "completed_request_indices": ["0"],
            "observed_window": {
                "start_step": str(_START),
                "stop_step": str(stop),
                "observation_phase": profile.phase,
            },
            "plan_ref": mapping(plan_ref),
            "raw_result_ref": mapping(raw_ref),
            "observation_ref": mapping(observation),
        },
    )
    receipt_ref = keep(receipt, _JSON)
    window = CaptureWindow(logical_codec, plan_ref, raw_ref, receipt_ref, len(events))
    header = finish(
        "header",
        {
            "format": "slog-json-columnar-v1",
            "timebase": timebase,
            "geometry": None,
            "streams": [window.stream_declaration()],
            "declared_order": "per_stream_nondecreasing",
            "capture_lane": "simulation",
            "capture_provenance_ref": mapping(receipt_ref),
            "run_plan_ref": mapping(plan_ref),
            "sliced_from": [],
        },
    )
    inventory = edited(
        "claims",
        {
            "claims": [
                {
                    "claim_id": "retained-simulation",
                    "statement": "The recording holds every spike of the retained observer output.",
                    "scope": {
                        "subject_digest": raw_ref.digest,
                        "input_class": "retained_simulation",
                        "observation_window": "positions " + str(_START) + " to " + str(stop - 1),
                        "conditions_ref": mapping(plan_ref),
                        "exclusions": [],
                    },
                    "source_refs": [mapping(raw_ref)],
                    "origin": "simulated",
                    "evidence_maturity": "simulated",
                    "validation": {"status": "not_claimed"},
                    "verdict": "not_evaluated",
                    "limitations": ["modelled time only"],
                }
            ]
        },
    )
    preamble = Preamble(
        canonical(inventory["claims"]),
        canonical(mapping(raw_ref)),
        canonical(mapping(environment)),
        header,
    )
    selection = NativeSelection(
        preamble,
        (LogicalSelection(0, units, len(units)),),
        "per_stream_nondecreasing",
        window,
    )
    return RetainedCapture(raw, plan, receipt, selection, objects, events)


_SCHEMA: Final = "application/schema+json"
_CLAIM_PATHS: Final[tuple[tuple[str | None, ...], ...]] = (
    ("claims", None, "scope", "conditions_ref"),
    ("claims", None, "source_refs", None),
    ("claims", None, "validation", "record_ref"),
    ("claims", None, "measurement", "target_ref"),
    ("claims", None, "measurement", "instrument_ref"),
    ("claims", None, "measurement", "acceptance_record_ref"),
    ("claims", None, "measurement", "uncertainty_record_ref"),
)
_MANIFEST_PATHS: Final = (
    ("payload_ref",),
    ("source_ref",),
    ("environment_ref",),
    *_CLAIM_PATHS,
    ("derived_from", None),
)
_CONTAINER_PATHS: Final = (
    ("source_ref",),
    ("environment_ref",),
    ("header", "capture_provenance_ref"),
    ("header", "run_plan_ref"),
    ("header", "sliced_from", None),
    ("header", "streams", None, "source_codec", "content_ref"),
    *_CLAIM_PATHS,
)


def _entry(
    schema_id: str,
    owner: str,
    data: bytes,
    paths: tuple[tuple[str | None, ...], ...],
    semantics: str,
    role: str,
    dependencies: tuple[tuple[str, bytes], ...],
) -> Document:
    """Write one closed registry entry over exact schema bytes."""
    return {
        "schema_id": schema_id,
        "owner": owner,
        "schema_ref": mapping(reference(data, _SCHEMA)),
        "schema_bytes": base64.urlsafe_b64encode(data).rstrip(b"=").decode(),
        "media_type": _SCHEMA,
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
            for path in paths
        ],
        "common_semantics_id": semantics,
        "schema_role": role,
        "closure_profile_id": "evidence_manifest_toolkit.declared_refs.v1",
        "schema_dependencies": [
            {"uri": uri, "schema_ref": mapping(reference(source, _SCHEMA))}
            for uri, source in dependencies
        ],
        "domain_support": "not_required" if role == "common_evidence" else "required_unqualified",
        "domain_verifier_ref": None,
        "domain_qualification_ref": None,
    }


def registry_document(edit: Edit | None = None) -> Document:
    """Return the registry of the Toolkit manifest and the native container schemas.

    ``edit`` changes the manifest entry and the container entry, in that order, before the
    snapshot reference is computed, as another owner's registry would differ.
    """
    manifest = files("evidence_manifest_toolkit").joinpath("_schemas", "manifest.json").read_bytes()
    entries = [
        _entry(
            MANIFEST_SCHEMA_ID,
            "EVIDENCE-MANIFEST-TOOLKIT",
            manifest,
            _MANIFEST_PATHS,
            "evidence_manifest_toolkit.manifest_common.v1",
            "common_evidence",
            (),
        ),
        _entry(
            CONTAINER_SCHEMA_ID,
            "SPIKE-LOG",
            container_schema_bytes(),
            _CONTAINER_PATHS,
            "evidence_manifest_toolkit.claim_inventory_common.v1",
            "domain_evidence",
            ((json.loads(manifest)["$id"], manifest),),
        ),
    ]
    if edit is not None:
        edit({"entries": entries})
    return {"snapshot_ref": mapping(reference(canonical(entries), _JSON)), "entries": entries}


def registry() -> SchemaRegistry:
    """Decode the registry through the Toolkit's public configuration reader."""
    return decode_registry(registry_document(), limits=LIMITS)


def record(capture: RetainedCapture, work: Path, *, principal: str = "local") -> RecordedCapture:
    """Record the capture into ``work/recorded`` from an offline store of its objects."""
    objects = work / "objects"
    if not objects.exists():
        capture.store(objects)
    scratch = work / "scratch"
    scratch.mkdir(exist_ok=True)
    with OfflineStore(objects) as resolver:
        return record_simulation(
            CaptureFiles(capture.observation, capture.plan, capture.receipt),
            work / "recorded",
            selection=capture.selection,
            principal=principal,
            version="1.0.0",
            scratch=scratch,
            limits=LIMITS,
            budget=WIRE,
            registry=registry(),
            resolver=resolver,
        )


@dataclass(frozen=True, slots=True)
class CommandFiles:
    """Hold the files and directories one command invocation selects.

    Attributes
    ----------
    work : Path
        Directory that holds every other path.
    observation, plan, receipt, selection, registry, limits, wire : Path
        Source files and explicit configurations.
    objects, scratch : Path
        Offline store of the capture's objects and owned scratch directory.
    """

    work: Path
    observation: Path
    plan: Path
    receipt: Path
    selection: Path
    registry: Path
    limits: Path
    wire: Path
    objects: Path
    scratch: Path

    def bounds(self) -> list[str]:
        """Return the arguments selecting both limits and the scratch directory."""
        return [
            "--limits",
            str(self.limits),
            "--wire-limits",
            str(self.wire),
            "--scratch",
            str(self.scratch),
        ]


def command_files(capture: RetainedCapture, work: Path) -> CommandFiles:
    """Write every input a command selects for this capture into ``work``."""
    capture.store(work / "objects")
    (work / "scratch").mkdir()
    contents = {
        "observation.json": capture.observation,
        "plan.json": capture.plan,
        "receipt.json": capture.receipt,
        "selection.json": selection_bytes(capture.selection, limits=LIMITS),
        "registry.json": json.dumps(registry_document()).encode(),
        "limits.json": json.dumps(asdict(LIMITS)).encode(),
        "wire.json": json.dumps(asdict(WIRE)).encode(),
    }
    for name, data in contents.items():
        (work / name).write_bytes(data)
    return CommandFiles(
        work,
        work / "observation.json",
        work / "plan.json",
        work / "receipt.json",
        work / "selection.json",
        work / "registry.json",
        work / "limits.json",
        work / "wire.json",
        work / "objects",
        work / "scratch",
    )


@pytest.fixture(scope="module")
def distribution(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Write the project's distribution metadata with its own build backend."""
    directory = tmp_path_factory.mktemp("distribution")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(SOURCE)
        prepare_metadata_for_build_wheel(str(directory))
    return directory


@pytest.fixture
def installed(distribution: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Expose the metadata as an installation does and return the installed version."""
    monkeypatch.syspath_prepend(str(distribution))
    return version("spike-log")
