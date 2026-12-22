# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Prove why no input reaches the five guards that are excluded from coverage.

Each guard is kept in case the locked Toolkit's behaviour changes. A test here shows the
behaviour the guard relies on, so the exclusion ends when Toolkit stops guaranteeing it:
the coverage-debt page and the exclusion inventory name the test of every guard.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Context, Decimal
from pathlib import Path
from typing import Literal, get_type_hints

import pytest
from evidence_manifest_toolkit import (
    BlobRef,
    Digest,
    InputRefused,
    VerificationReport,
    canonicalize_json,
    reference_bytes,
)
from evidence_manifest_toolkit.offline import OfflineStore
from evidence_manifest_toolkit.self_bound import verify_self_bound

from spike_log.cli.main import main
from spike_log.container.manifest import (
    CONTAINER_MEDIA_TYPE,
    MANIFEST_SCHEMA_ID,
    CommonReplayVerification,
)
from spike_log.container.reader import inspect_wire
from spike_log.container.replay import open_timed_replay
from spike_log.container.slice import write_slice
from spike_log.container.slice_plan import SlicePlan
from spike_log.container_digests import header_digest
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from tests.domain.common_launch_inputs import LAUNCH_LIMITS, CommonLaunch, common_launch
from tests.domain.signed_report_inputs import ordinary_report
from tests.domain.simulation_capture_inputs import (
    WIRE,
    CommandFiles,
    RetainedCapture,
    command_files,
    record,
    registry,
    retained_capture,
)


def _launched(work: Path) -> tuple[RetainedCapture, CommandFiles, CommonLaunch]:
    """Record one capture, store its recording and write one launcher's declaration."""
    capture = retained_capture()
    files = command_files(capture, work)
    record(capture, work)
    data = (work / "recorded" / "recording.slog").read_bytes()
    (files.objects / hashlib.sha256(data).hexdigest()).write_bytes(data)
    (work / "launch").mkdir()
    return capture, files, common_launch(files, work / "recorded/manifest.json", work / "launch")


def _launch_report(files: CommandFiles, launch: CommonLaunch) -> CommonReplayVerification:
    """Run the self-bound launch and return its report with the policy it used."""
    report, request = verify_self_bound(
        declaration=launch.declaration,
        content=files.work / "recorded/manifest.json",
        schema_id=MANIFEST_SCHEMA_ID,
        registry=files.registry,
        limits=files.limits,
        objects=files.objects,
        request=launch.request,
    )
    return CommonReplayVerification(report, request.policy.policy_ref)


@pytest.mark.parametrize(
    "role", ["payload", "source", "environment", "conditions", "receipt", "codec"]
)
def test_a_corrupted_object_stops_the_launch_before_any_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], role: str
) -> None:
    """Show that Toolkit raises for every object a recording's manifest reaches.

    Replay starts the launch before it seals the manifest, so the launch is the first
    reader of the store. It binds the content's whole closure to its evaluation-time
    subject and raises the first mismatch there, so it never returns a mismatched report.
    """
    _, files, launch = _launched(tmp_path)
    manifest = json.loads((tmp_path / "recorded/manifest.json").read_bytes())
    recording = tmp_path / "recorded/recording.slog"
    wire = inspect_wire(recording, scratch=files.scratch, limits=LAUNCH_LIMITS, budget=WIRE)
    header = json.loads(wire.header)
    (claim,), (stream,) = manifest["claims"], header["streams"]
    selected = {
        "payload": manifest["payload_ref"],
        "source": manifest["source_ref"],
        "environment": manifest["environment_ref"],
        "conditions": claim["scope"]["conditions_ref"],
        "receipt": header["capture_provenance_ref"],
        "codec": stream["source_codec"]["content_ref"],
    }
    path = files.objects / selected[role]["digest"][7:]
    data = path.read_bytes()
    path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    output = tmp_path / "delivered"
    arguments = [
        "replay",
        str(recording),
        *files.bounds(),
        "--manifest",
        str(tmp_path / "recorded/manifest.json"),
        "--selection",
        str(files.selection),
        "--registry",
        str(files.registry),
        "--objects",
        str(files.objects),
        *launch.arguments(),
        "--output",
        str(output),
        "--max-replay-bytes",
        "65536",
        "--mode",
        "immediate",
        "--max-schedule-ns",
        "0",
    ]
    assert main(arguments) == 4
    stdout, stderr = capsys.readouterr()
    assert not stdout
    (finding,) = json.loads(stderr)["findings"]
    assert finding["reason"] == "reference_mismatch"
    assert not launch.request.exists() and not output.exists()


@pytest.mark.parametrize(
    ("route", "authenticity", "eligibility"),
    [
        ("launch", "unsigned", "eligible"),
        ("unsigned", "unsigned", "refused"),
        ("signed", "trusted", "eligible"),
    ],
)
def test_no_report_over_a_manifest_is_current_or_evaluated_by_a_domain(
    tmp_path: Path, route: str, authenticity: str, eligibility: str
) -> None:
    """Show that Toolkit refuses current use of every manifest and evaluates no domain.

    It requires a domain verifier for each content of the manifest schema, which refuses
    current eligibility whatever the signature state, and its report type has one verdict.
    """
    _, files, launch = _launched(tmp_path)
    if route == "launch":
        report = _launch_report(files, launch).report
    else:
        content = (tmp_path / "recorded/manifest.json").read_bytes()
        report = ordinary_report(content, files.objects, signed=route == "signed")[1].report
    assert (report.authenticity, report.common_eligibility) == (authenticity, eligibility)
    assert report.evaluation_mode == "current"
    assert report.current_eligibility == "refused"
    assert "domain_verifier_required" in {reason.code for reason in report.reasons}
    assert report.domain_verdict == "not_evaluated"
    assert get_type_hints(VerificationReport)["domain_verdict"] == Literal["not_evaluated"]


class _DigestRequests:
    """Serve a caller's store and keep every request that names a digest alone."""

    def __init__(self, store: OfflineStore) -> None:
        """Select the store that answers."""
        self.store = store
        self.digests: list[Digest] = []

    def resolve(self, reference: BlobRef, *, max_bytes: int) -> bytes:
        """Answer a full reference from the store."""
        return self.store.resolve(reference, max_bytes=max_bytes)

    def resolve_digest(self, digest: Digest, *, max_bytes: int) -> bytes:
        """Keep the digest and answer it from the store."""
        self.digests.append(digest)
        return self.store.resolve_digest(digest, max_bytes=max_bytes)


def test_sealing_a_slice_asks_the_source_only_by_full_reference(tmp_path: Path) -> None:
    """Show that a slice is replayed, written and sealed without one digest-only request.

    Toolkit names a digest alone only to acquire the authority behind a signature, and a
    slice is sealed without a signer.
    """
    capture, files, launch = _launched(tmp_path)
    verification = _launch_report(files, launch)
    recording = tmp_path / "recorded/recording.slog"
    manifest = (tmp_path / "recorded/manifest.json").read_bytes()
    parent = reference_bytes(
        recording.read_bytes(),
        media_type=CONTAINER_MEDIA_TYPE,
        digest_basis="raw_bytes",
        schema_id=CONTAINER_SCHEMA_ID,
        limits=LAUNCH_LIMITS,
    )
    environment = BlobRef.from_mapping(json.loads(capture.selection.preamble.environment_ref))
    plan = SlicePlan(parent, verification.report.content_ref, 120, 150, (0,), environment)
    path = tmp_path / "plan.json"
    path.write_bytes(plan.canonical_bytes(limits=LAUNCH_LIMITS))
    with OfflineStore(files.objects) as store:
        source = _DigestRequests(store)
        with open_timed_replay(
            recording,
            manifest,
            selection=capture.selection,
            scratch=files.scratch,
            limits=LAUNCH_LIMITS,
            budget=WIRE,
            max_replay_bytes=65536,
            registry=registry(),
            resolver=source,
            common_verification=verification,
        ) as replay:
            result = write_slice(
                replay,
                tmp_path / "sliced",
                plan=plan,
                plan_path=path,
                principal="local",
                version="0",
                scratch=files.scratch,
                limits=LAUNCH_LIMITS,
                budget=WIRE,
                max_spool_bytes=65536,
                registry=registry(),
                resolver=source,
            )
        assert result.binding.container.event_count > 0
        assert source.digests == []
        source.resolve_digest(parent.digest, max_bytes=65536)
        assert source.digests == [parent.digest]


@pytest.mark.parametrize(
    "value",
    [
        5e-324,
        2.2250738585072014e-308,
        1e-6,
        0.1,
        1.5,
        1e15,
        2251799813685248.5,
        1.7976931348623157e308,
    ],
)
def test_toolkit_refuses_every_number_that_rounding_would_change(value: float) -> None:
    """Show that Toolkit takes a number's shortest spelling and refuses both decimals beside it.

    The two neighbours round to the same binary64 value, so nothing but their exact decimal
    value tells them apart. A number beyond the decimal range is refused the same way.
    """
    shortest = Decimal(repr(value))
    beside = Context(prec=40, Emin=-9999, Emax=9999)
    changed = [str(beside.next_plus(shortest)), str(beside.next_minus(shortest))]
    assert [float(token) for token in changed] == [value, value]
    assert canonicalize_json(f"[{value!r}]".encode(), limits=LAUNCH_LIMITS)
    for token in (*changed, "1e-9999999999999999999"):
        with pytest.raises(InputRefused) as refusal:
            header_digest(f'{{"x":{token}}}'.encode(), limits=LAUNCH_LIMITS)
        assert refusal.value.reason.code == "unsupported_canonical_number"
