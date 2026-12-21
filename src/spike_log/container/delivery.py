# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — local timed delivery

"""Observe actual replay writes using the local monotonic clock."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import IO, Literal

from .capture_window import CaptureWindow
from .manifest import verification_scope
from .replay import TimedReplay
from .schedule import DeliveryRequest, ReplayMode, schedule_replay

_CLOCK = "time.monotonic_ns"


@dataclass(frozen=True, slots=True)
class LocalDeliveryReceipt:
    """Describe actual output accepted by the local file consumer.

    Attributes
    ----------
    source_digest, manifest_digest, output_digest : str
        Exact SHA-256 identities of the container, manifest and flushed event file.
    mode : ReplayMode
        The requested delivery mode.
    time_scale_numerator, time_scale_denominator : int
        Exact selected duration multiplier.
    capture_window : CaptureWindow or None
        Verified original capture-window bindings, if supplied by the source.
    clock : str
        Clock used to observe local deadlines and delivery completion.
    start_ns : int
        Initial reading of that clock.
    acknowledged : int
        Number of events whose complete write was confirmed by flush.
    authenticity : Literal["unsigned"]
        The delivered event file carries no signature from this operation.
    source_verification : dict
        Actual source report status and its exact registry and policy references.
    """

    source_digest: str
    manifest_digest: str
    output_digest: str
    mode: ReplayMode
    time_scale_numerator: int
    time_scale_denominator: int
    capture_window: CaptureWindow | None
    clock: str
    start_ns: int
    acknowledged: int
    authenticity: Literal["unsigned"]
    source_verification: dict[str, object]


class LocalDeliveryInterrupted(RuntimeError):
    """Expose the known prefix and uncertainty of an incomplete local delivery."""

    def __init__(self, acknowledged: int) -> None:
        """Keep the number of fully flushed event writes."""
        super().__init__(f"local replay interrupted after {acknowledged} acknowledged events")
        self.acknowledged = acknowledged


def _line(value: object) -> bytes:
    """Serialize one complete event or receipt line."""
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode() + b"\n"


def _flush_line(stream: IO[bytes], data: bytes) -> None:
    """Confirm the full write and flush at the actual local file boundary."""
    stream.write(data)
    stream.flush()


def _wait_until(deadline_ns: int) -> None:
    """Wait until a monotonic absolute deadline, retaining an already late event."""
    while (left := deadline_ns - time.monotonic_ns()) > 0:
        time.sleep(min(left / 1_000_000_000, 1.0))


def deliver_to_directory(
    replay: TimedReplay,
    output: Path,
    *,
    request: DeliveryRequest,
) -> LocalDeliveryReceipt:
    """Deliver all verified native events to a fresh local output directory.

    Parameters
    ----------
    replay : TimedReplay
        Verified single-use event stream, initialized at its first record.
    output : Path
        Absent directory name owned by this invocation. The event stream and
        per-event timing observations are separate files below it.
    request : DeliveryRequest
        Selected mode and explicit limit for planned waits.

    Returns
    -------
    LocalDeliveryReceipt
        Measured local write count and identities. The receipt file appears
        after the output and observation streams close successfully.

    Raises
    ------
    ValueError
        This source cannot supply the requested interpretation or wait budget.
    OSError
        The output directory cannot be created exclusively.
    LocalDeliveryInterrupted
        Delivery did not complete. The possible incomplete final event is
        retained. The directory cannot be reopened as a new delivery.

    Notes
    -----
    This is a software file consumer. A local flush records operating-system
    acceptance of bytes and does not establish physical timing or persistence.
    """
    schedule = schedule_replay(replay, request)
    source = replay.binding.container
    acknowledged = 0
    digest = hashlib.sha256()
    output.mkdir()
    try:
        with (
            (output / "events.jsonl").open("xb") as events,
            (output / "observations.jsonl").open("xb") as observations,
        ):
            start_ns = time.monotonic_ns()
            for ordinal, record in enumerate(replay.records):
                planned_ns = schedule.offset_ns(record.event.tick)
                deadline_ns = start_ns + planned_ns
                data = _line(
                    {
                        "authenticity": "unsigned",
                        "ordinal": ordinal,
                        "record": asdict(record),
                    }
                )
                _wait_until(deadline_ns)
                _flush_line(events, data)
                observed_ns = time.monotonic_ns()
                acknowledged += 1
                digest.update(data)
                _flush_line(
                    observations,
                    _line(
                        {
                            "authenticity": "unsigned",
                            "ordinal": ordinal,
                            "requested_offset_ns": planned_ns,
                            "acknowledged_ns": observed_ns,
                            "jitter_ns": observed_ns - deadline_ns,
                        }
                    ),
                )
        if acknowledged != source.event_count:
            raise LocalDeliveryInterrupted(acknowledged)  # pragma: no cover
        report = replay.common_report
        receipt = LocalDeliveryReceipt(
            source_digest=source.raw_digest,
            manifest_digest=replay.binding.manifest.content_ref.digest,
            output_digest="sha256:" + digest.hexdigest(),
            mode=request.mode,
            time_scale_numerator=request.time_scale.numerator,
            time_scale_denominator=request.time_scale.denominator,
            capture_window=replay.capture_window,
            clock=_CLOCK,
            start_ns=start_ns,
            acknowledged=acknowledged,
            authenticity="unsigned",
            source_verification=verification_scope(report),
        )
        pending = output / "receipt.pending"
        with pending.open("xb") as completed:
            _flush_line(completed, _line(asdict(receipt)))
        pending.replace(output / "receipt.json")
    except (OSError, KeyboardInterrupt) as error:
        raise LocalDeliveryInterrupted(acknowledged) from error
    return receipt
