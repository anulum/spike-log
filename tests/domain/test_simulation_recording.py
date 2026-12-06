# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Record retained simulator captures and bind them to their detached manifests.

The registry holds the Toolkit manifest schema and the packaged container schema,
and the offline store holds every object the capture names, so each recording is
sealed through the same closure an external consumer repeats.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from importlib.metadata import version
from pathlib import Path

import pytest
from evidence_manifest_toolkit import canonicalize_json
from evidence_manifest_toolkit.offline import OfflineStore, decode_registry
from poetry.core.masonry.api import prepare_metadata_for_build_wheel

from spike_log.cli.main import main
from spike_log.container.capture_window import CaptureWindow
from spike_log.container.framing import Chunk
from spike_log.container.record_artifacts import _RecordingObjects
from spike_log.container.recording import CaptureFiles, RecordedCapture, record_simulation
from spike_log.container.selection_wire import selection_bytes
from spike_log.container.writer import write_container
from spike_log.container_schema import validate_container_schema
from spike_log.logical_records import LogicalEvent, encode_logical_records
from tests.conftest import SOURCE
from tests.domain.simulation_capture_inputs import (
    LAYOUTS,
    LIMITS,
    WIRE,
    Layout,
    RetainedCapture,
    mapping,
    reference,
    registry,
    registry_document,
    retained_capture,
)


def _record(capture: RetainedCapture, work: Path, *, principal: str = "local") -> RecordedCapture:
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


def _window(capture: RetainedCapture) -> CaptureWindow:
    """Return the capture window the selection names."""
    window = capture.selection.capture_window
    assert window is not None
    return window


@pytest.mark.parametrize("layout", LAYOUTS)
def test_each_layout_is_recorded_with_its_detached_manifest(tmp_path: Path, layout: Layout) -> None:
    """Write the container, the completed receipt and the sealed manifest last."""
    capture = retained_capture(layout)
    window = _window(capture)
    result = _record(capture, tmp_path)
    output = tmp_path / "recorded"
    assert not result.retrieved
    assert sorted(path.name for path in output.iterdir()) == [
        "manifest.json",
        "recorded.json",
        "recording.slog",
    ]
    recording = (output / "recording.slog").read_bytes()
    assert validate_container_schema(recording, limits=LIMITS) == ()
    container = result.binding.container
    assert container.raw_digest == "sha256:" + hashlib.sha256(recording).hexdigest()
    assert container.event_count == len(capture.events)
    assert container.chunk_count == 1 + (len(capture.events) + 1) // 2
    manifest_bytes = (output / "manifest.json").read_bytes()
    assert manifest_bytes == result.binding.manifest.canonical_content
    manifest = json.loads(manifest_bytes)
    assert manifest["payload_ref"]["digest"] == container.raw_digest
    assert manifest["source_ref"] == mapping(window.raw_result_ref)
    assert manifest["claims"] == json.loads(capture.selection.preamble.claims)
    assert manifest["producer"] == {"tool": "SPIKE-LOG", "version": "1.0.0", "principal": "local"}
    receipt_bytes = (output / "recorded.json").read_bytes()
    assert reference(receipt_bytes, "application/json") == result.receipt_ref
    receipt = json.loads(receipt_bytes)
    assert receipt["source"] == mapping(window.raw_result_ref)
    assert receipt["plan"] == mapping(window.plan_ref)
    assert receipt["original_completion"] == mapping(window.completion_receipt_ref)
    assert receipt["events"] == str(len(capture.events))
    assert receipt["recording"]["digest"] == container.raw_digest


def test_an_identical_retry_retrieves_the_completed_recording(tmp_path: Path) -> None:
    """Return the completed result of an identical request without writing again."""
    capture = retained_capture()
    first = _record(capture, tmp_path)
    output = tmp_path / "recorded"
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    second = _record(capture, tmp_path)
    assert second.retrieved
    assert second.receipt_ref == first.receipt_ref
    assert second.binding.manifest.content_ref == first.binding.manifest.content_ref
    assert {path.name: path.read_bytes() for path in output.iterdir()} == before


@pytest.mark.parametrize("kind", ["file", "empty", "symlink"])
def test_an_incomplete_destination_is_refused(tmp_path: Path, kind: str) -> None:
    """Refuse a destination that is not the directory of a completed recording."""
    capture = retained_capture()
    output = tmp_path / "recorded"
    if kind == "file":
        output.write_bytes(b"")
    elif kind == "empty":
        output.mkdir()
    else:
        (tmp_path / "elsewhere").mkdir()
        _record(capture, tmp_path / "elsewhere")
        output.symlink_to(tmp_path / "elsewhere" / "recorded")
    with pytest.raises(ValueError, match="existing destination has no complete recording"):
        _record(capture, tmp_path)


def test_a_retry_with_another_request_is_refused(tmp_path: Path) -> None:
    """Refuse a retry whose completed receipt would differ from the stored one."""
    capture = retained_capture()
    _record(capture, tmp_path)
    with pytest.raises(ValueError, match="different request or invalid completed receipt"):
        _record(capture, tmp_path, principal="another")


def test_a_retry_without_the_completed_receipt_is_refused(tmp_path: Path) -> None:
    """Refuse a completed directory that lost its receipt."""
    capture = retained_capture()
    _record(capture, tmp_path)
    (tmp_path / "recorded" / "recorded.json").unlink()
    with pytest.raises(ValueError, match="different request or invalid completed receipt"):
        _record(capture, tmp_path)


def _rewrite_manifest(output: Path, field: str, value: object) -> None:
    """Replace one member of the stored manifest with canonical bytes."""
    path = output / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest[field] = value
    path.write_bytes(canonicalize_json(json.dumps(manifest).encode(), limits=LIMITS))


def test_a_manifest_without_its_creation_time_is_refused(tmp_path: Path) -> None:
    """Keep the original creation time of a completed manifest or refuse it."""
    capture = retained_capture()
    _record(capture, tmp_path)
    _rewrite_manifest(tmp_path / "recorded", "created_at", 0)
    with pytest.raises(ValueError, match="manifest has no original creation time"):
        _record(capture, tmp_path)


def test_a_changed_manifest_is_refused(tmp_path: Path) -> None:
    """Refuse a stored manifest that differs from the completed declaration."""
    capture = retained_capture()
    _record(capture, tmp_path)
    _rewrite_manifest(
        tmp_path / "recorded",
        "producer",
        {"tool": "ANOTHER-TOOL", "version": "1.0.0", "principal": "local"},
    )
    with pytest.raises(ValueError, match="existing manifest differs from the exact completed"):
        _record(capture, tmp_path)


def test_a_reordered_stored_recording_is_refused(tmp_path: Path) -> None:
    """Compare every stored event with the original order on retrieval."""
    capture = retained_capture()
    _record(capture, tmp_path)
    window = _window(capture)
    units = (3, 11)
    batches = (
        (LogicalEvent(120, 3), LogicalEvent(140, 11)),
        (LogicalEvent(140, 3), LogicalEvent(150, 11)),
    )
    chunks = [window.metadata_chunk(limits=LIMITS)]
    for batch in batches:
        body = encode_logical_records(
            batch,
            unit_ids=units,
            max_units=len(units),
            max_events=WIRE.max_events,
            max_payload_bytes=WIRE.max_payload_bytes,
        )
        chunks.append(
            Chunk(0, len(batch), batch[0].tick, batch[-1].tick, "source_side_stream_bytes", body)
        )
    path = tmp_path / "recorded" / "recording.slog"
    path.unlink()
    write_container(
        path,
        preamble=capture.selection.preamble,
        chunks=chunks,
        scratch=tmp_path / "scratch",
        limits=LIMITS,
        budget=WIRE,
    )
    with pytest.raises(ValueError, match="persisted recording differs from the verified original"):
        _record(capture, tmp_path)


def test_a_registry_without_the_payload_path_is_refused(tmp_path: Path) -> None:
    """Require the manifest entry to resolve the payload position."""
    capture = retained_capture()
    document = registry_document()
    entry = document["entries"][0]
    entry["reference_paths"] = [
        path for path in entry["reference_paths"] if path["path_id"] != "payload_ref"
    ]
    selected = decode_registry(document, limits=LIMITS)
    capture.store(tmp_path / "objects")
    (tmp_path / "scratch").mkdir()
    with OfflineStore(tmp_path / "objects") as resolver:
        with pytest.raises(ValueError, match="must require the manifest payload reference"):
            record_simulation(
                CaptureFiles(capture.observation, capture.plan, capture.receipt),
                tmp_path / "recorded",
                selection=capture.selection,
                principal="local",
                version="1.0.0",
                scratch=tmp_path / "scratch",
                limits=LIMITS,
                budget=WIRE,
                registry=selected,
                resolver=resolver,
            )
    assert not (tmp_path / "recorded" / "manifest.json").exists()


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


def _command(capture: RetainedCapture, work: Path, *, principal: str = "local") -> list[str]:
    """Write every selected command input and return the record invocation."""
    capture.store(work / "objects")
    (work / "scratch").mkdir()
    files = {
        "observation.json": capture.observation,
        "plan.json": capture.plan,
        "receipt.json": capture.receipt,
        "selection.json": selection_bytes(capture.selection, limits=LIMITS),
        "registry.json": json.dumps(registry_document()).encode(),
        "limits.json": json.dumps(asdict(LIMITS)).encode(),
        "wire.json": json.dumps(asdict(WIRE)).encode(),
    }
    for name, data in files.items():
        (work / name).write_bytes(data)
    return [
        "record",
        str(work / "observation.json"),
        "--limits",
        str(work / "limits.json"),
        "--wire-limits",
        str(work / "wire.json"),
        "--scratch",
        str(work / "scratch"),
        "--plan",
        str(work / "plan.json"),
        "--receipt",
        str(work / "receipt.json"),
        "--selection",
        str(work / "selection.json"),
        "--registry",
        str(work / "registry.json"),
        "--objects",
        str(work / "objects"),
        "--output",
        str(work / "recorded"),
        "--principal",
        principal,
    ]


def test_the_record_command_reports_the_completed_recording(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], installed: str
) -> None:
    """Report the recording, manifest, receipt and source identities of a new result."""
    capture = retained_capture()
    assert main(_command(capture, tmp_path)) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    report = json.loads(stdout)
    assert report["operation"] == "record" and report["status"] == "completed"
    result = report["result"]
    recording = (tmp_path / "recorded" / "recording.slog").read_bytes()
    assert result["scope"] == "retained_simulation"
    assert result["retrieved"] is False and result["current"] == "not_evaluated"
    assert result["recording"]["reference"]["digest"] == (
        "sha256:" + hashlib.sha256(recording).hexdigest()
    )
    assert result["recording"]["events"] == str(len(capture.events))
    assert result["source"] == mapping(_window(capture).raw_result_ref)
    receipt = (tmp_path / "recorded" / "recorded.json").read_bytes()
    assert result["receipt"] == mapping(reference(receipt, "application/json"))
    manifest = (tmp_path / "recorded" / "manifest.json").read_bytes()
    assert result["manifest"]["digest"] == "sha256:" + hashlib.sha256(manifest).hexdigest()
    assert json.loads(manifest)["producer"]["version"] == installed


def test_the_record_command_requires_a_principal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a blank recording principal before reading the capture."""
    assert main(_command(retained_capture(), tmp_path, principal=" ")) == 2
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == "invalid_input"
    assert not (tmp_path / "recorded").exists()


def test_the_record_command_requires_the_capture_window(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse a selection that names no original capture window."""
    capture = retained_capture()
    arguments = _command(capture, tmp_path)
    unbound = replace(capture.selection, capture_window=None)
    (tmp_path / "selection.json").write_bytes(selection_bytes(unbound, limits=LIMITS))
    assert main(arguments) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == "native_integrity"
    assert not (tmp_path / "recorded").exists()


def test_recording_objects_serve_local_values_the_payload_and_the_store(tmp_path: Path) -> None:
    """Serve bound local values and the payload file, and defer every other identity."""
    capture = retained_capture()
    digest, stored = next(iter(capture.objects.items()))
    payload_bytes = b"complete recording bytes"
    (tmp_path / "recording.slog").write_bytes(payload_bytes)
    payload = reference(payload_bytes)
    local = reference(b"local value")
    with OfflineStore(capture.store(tmp_path / "objects")) as store:
        objects = _RecordingObjects(
            store, {local.digest: b"local value"}, payload, tmp_path / "recording.slog"
        )
        assert objects.resolve(local, max_bytes=64) == b"local value"
        assert objects.resolve_digest(local.digest, max_bytes=4) == b"local"
        assert objects.resolve(payload, max_bytes=64) == payload_bytes
        assert objects.resolve_digest(payload.digest, max_bytes=64) == payload_bytes
        assert objects.resolve(reference(stored), max_bytes=len(stored)) == stored
        assert objects.resolve_digest(digest, max_bytes=len(stored)) == stored
