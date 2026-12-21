# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Open, deliver and slice a verified replay through the library under a real launch.

The library accepts the Toolkit result its caller obtained, so a caller can hand it the
result of another manifest or a refused result; the replay refuses both. Delivery into a
directory the process cannot write is a real operating-system refusal.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest
from evidence_manifest_toolkit import BlobRef, reference_bytes
from evidence_manifest_toolkit.offline import OfflineStore
from evidence_manifest_toolkit.self_bound import verify_self_bound

from spike_log.container.delivery import LocalDeliveryInterrupted, deliver_to_directory
from spike_log.container.manifest import (
    CONTAINER_MEDIA_TYPE,
    MANIFEST_SCHEMA_ID,
    CommonReplayVerification,
)
from spike_log.container.replay import TimedReplay, open_timed_replay
from spike_log.container.schedule import DeliveryRequest
from spike_log.container.slice import write_slice
from spike_log.container.slice_plan import SlicePlan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, common_launch
from tests.domain.simulation_capture_inputs import (
    WIRE,
    CommandFiles,
    RetainedCapture,
    command_files,
    record,
    registry,
    retained_capture,
)


def _verified(
    work: Path, *, check: str = "pass"
) -> tuple[RetainedCapture, CommandFiles, CommonReplayVerification]:
    """Record one capture and run one real launch over its manifest."""
    work.mkdir(exist_ok=True)
    capture = retained_capture()
    files = command_files(capture, work)
    record(capture, work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    (work / "launch").mkdir()
    manifest = work / "recorded" / "manifest.json"
    launch = common_launch(files, manifest, work / "launch", check=check)
    report, request = verify_self_bound(
        declaration=launch.declaration,
        content=manifest,
        schema_id=MANIFEST_SCHEMA_ID,
        registry=files.registry,
        limits=files.limits,
        objects=files.objects,
        request=launch.request,
    )
    return capture, files, CommonReplayVerification(report, request.policy.policy_ref)


@contextmanager
def _replay(
    capture: RetainedCapture,
    files: CommandFiles,
    verification: CommonReplayVerification,
    *,
    max_replay_bytes: int = 65536,
) -> Iterator[TimedReplay]:
    """Open the recorded capture under the selected Toolkit result."""
    with (
        OfflineStore(files.objects) as resolver,
        open_timed_replay(
            files.work / "recorded" / "recording.slog",
            (files.work / "recorded" / "manifest.json").read_bytes(),
            selection=capture.selection,
            scratch=files.scratch,
            limits=LAUNCH_LIMITS,
            budget=WIRE,
            max_replay_bytes=max_replay_bytes,
            registry=registry(),
            resolver=resolver,
            common_verification=verification,
            selection_source=files.selection.read_bytes(),
        ) as replay,
    ):
        yield replay


def test_a_result_for_another_manifest_is_refused(tmp_path: Path) -> None:
    """Refuse a replay whose Toolkit result names a different manifest."""
    capture, files, _ = _verified(tmp_path / "first")
    _, _, other = _verified(tmp_path / "second")
    with (
        ExitStack() as stack,
        pytest.raises(ValueError, match="different manifest, registry or policy"),
    ):
        stack.enter_context(_replay(capture, files, other))


def test_a_refused_result_does_not_open_the_replay(tmp_path: Path) -> None:
    """Refuse a replay whose Toolkit result is not eligible for the Common read."""
    capture, files, refused = _verified(tmp_path, check="fail")
    assert refused.report.common_eligibility == "refused"
    with (
        ExitStack() as stack,
        pytest.raises(ValueError, match="does not allow the selected Common read"),
    ):
        stack.enter_context(_replay(capture, files, refused))


def test_a_negative_replay_budget_is_refused(tmp_path: Path) -> None:
    """Refuse a negative scratch byte budget before staging any record."""
    capture, files, verification = _verified(tmp_path)
    with ExitStack() as stack, pytest.raises(ValueError, match="nonnegative scratch byte budget"):
        stack.enter_context(_replay(capture, files, verification, max_replay_bytes=-1))


def test_delivery_into_an_unwritable_directory_is_interrupted(tmp_path: Path) -> None:
    """Report an interrupted delivery when the fresh output admits no event file."""
    capture, files, verification = _verified(tmp_path)
    output = tmp_path / "delivered"
    with _replay(capture, files, verification) as replay:
        previous = os.umask(0o222)
        try:
            with pytest.raises(LocalDeliveryInterrupted) as interrupted:
                deliver_to_directory(replay, output, request=DeliveryRequest("immediate", 0))
        finally:
            os.umask(previous)
    assert interrupted.value.acknowledged == 0
    assert str(interrupted.value) == "local replay interrupted after 0 acknowledged events"
    assert output.is_dir() and not any(output.iterdir())


def test_a_negative_spool_limit_is_refused_before_output(tmp_path: Path) -> None:
    """Refuse a negative record spool limit before the slice creates its output."""
    capture, files, verification = _verified(tmp_path)
    recording = files.work / "recorded" / "recording.slog"
    plan = SlicePlan(
        reference_bytes(
            recording.read_bytes(),
            media_type=CONTAINER_MEDIA_TYPE,
            digest_basis="raw_bytes",
            schema_id=CONTAINER_SCHEMA_ID,
            limits=LAUNCH_LIMITS,
        ),
        verification.report.content_ref,
        120,
        150,
        (0,),
        BlobRef.from_mapping(json.loads(capture.selection.preamble.environment_ref)),
    )
    path = tmp_path / "plan.json"
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    output = tmp_path / "sliced"
    with _replay(capture, files, verification) as replay, OfflineStore(files.objects) as store:
        with pytest.raises(ValueError, match="nonnegative selected record spool limit"):
            write_slice(
                replay,
                output,
                plan=plan,
                plan_path=path,
                principal="local",
                version="0",
                scratch=files.scratch,
                limits=LAUNCH_LIMITS,
                budget=WIRE,
                max_spool_bytes=-1,
                registry=registry(),
                resolver=store,
            )
    assert not output.exists()
