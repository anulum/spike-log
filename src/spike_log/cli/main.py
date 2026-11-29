# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — installed command entry

"""Expose narrowly typed native operations through the installed console command."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from typing import NoReturn

from evidence_manifest_toolkit import EmtError

from ..container.delivery import LocalDeliveryInterrupted
from ..container.schedule import DeliveryRequest
from .inputs import Bounds
from .operations import (
    SourceFiles,
    inspect_recording,
    replay_recording,
    slice_recording,
    verify_recording,
)
from .outcome import Rejected, Report, input_scope, toolkit_rejection
from .record import record_operation


class _Parser(argparse.ArgumentParser):
    """Render invalid invocation consistently with other command findings."""

    def error(self, message: str) -> NoReturn:
        """Report the parser's actual shape error and preserve exit 2."""
        raise Rejected(2, "invalid_input", message)


def _quota(raw: str) -> int:
    """Decode one explicit unsigned 64-bit command limit."""
    if not re.fullmatch(r"0|[1-9][0-9]{0,19}", raw) or int(raw) >= 1 << 64:
        raise argparse.ArgumentTypeError("provide an unsigned 64-bit integer")
    return int(raw)


def _fraction(raw: str) -> Fraction:
    """Parse an exact positive rational duration multiplier."""
    if not re.fullmatch(r"[1-9][0-9]{0,19}(/[1-9][0-9]{0,19})?", raw):
        raise argparse.ArgumentTypeError(
            "provide a positive exact integer or numerator/denominator"
        )
    return Fraction(raw)


def _arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Register each reachable operation with caller-selected source and resource limits."""
    parser = _Parser(
        prog="spike-log", description="Inspect, verify and transform native recordings."
    )
    commands = parser.add_subparsers(dest="operation", required=True)
    descriptions = {
        "record": "Write a source-bound complete recording from an earlier simulator capture.",
        "inspect": "Check ordered wire framing and report original metadata.",
        "verify": "Check native semantics, the detached manifest and any selected Common scope.",
        "replay": "Deliver an expressly admitted recording to a fresh local directory.",
        "slice": "Write a new recording under an immutable slice plan.",
    }
    for name, description in descriptions.items():
        command = commands.add_parser(name, help=description, description=description)
        command.add_argument("recording", type=Path)
        for key in ("limits", "wire-limits", "scratch"):
            command.add_argument("--" + key, type=Path, required=True)
        if name == "inspect":
            continue
        if name == "record":
            for key in ("plan", "receipt", "selection", "registry", "objects", "output"):
                command.add_argument("--" + key, type=Path, required=True)
            command.add_argument("--principal", required=True)
            continue
        for key in ("manifest", "selection", "registry", "objects"):
            command.add_argument("--" + key, type=Path, required=True)
        command.add_argument("--declaration", type=Path)
        command.add_argument("--verification-request", type=Path)
        command.add_argument("--require-current", action="store_true")
        if name in ("replay", "slice"):
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--max-replay-bytes", type=_quota, required=True)
        if name == "replay":
            command.add_argument("--mode", choices=("immediate", "native", "scaled"), required=True)
            command.add_argument("--max-schedule-ns", type=_quota, required=True)
            command.add_argument("--time-scale", type=_fraction, default=Fraction(1))
        if name == "slice":
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--max-spool-bytes", type=_quota, required=True)
            command.add_argument("--principal", required=True)
    return parser.parse_args(argv)


def _dispatch(args: argparse.Namespace) -> Report:
    """Invoke the owning installed operation after argument handling."""
    bounds = Bounds.read(args.limits, args.wire_limits, args.scratch)
    if args.operation == "record":
        return record_operation(
            args.recording,
            args.plan,
            args.receipt,
            args.selection,
            args.registry,
            args.objects,
            args.output,
            principal=args.principal,
            bounds=bounds,
        )
    if args.operation == "inspect":
        return inspect_recording(args.recording, bounds)
    source = SourceFiles(
        args.recording,
        args.manifest,
        args.selection,
        args.registry,
        args.objects,
        args.limits,
        args.declaration,
        args.verification_request,
    )
    common = args.require_current
    if args.operation == "verify":
        return verify_recording(source, bounds, current=common)
    if (
        args.verification_request is not None
        and args.verification_request.resolve() == args.output.resolve()
    ):
        raise Rejected(
            2, "invalid_input", "verification request and final output need distinct directories"
        )
    if args.operation == "replay":
        with input_scope():
            request = DeliveryRequest(args.mode, args.max_schedule_ns, args.time_scale)
        return replay_recording(
            source,
            bounds,
            args.output,
            request,
            current=common,
            max_replay_bytes=args.max_replay_bytes,
        )
    return slice_recording(
        source,
        bounds,
        args.output,
        args.plan,
        current=common,
        max_replay_bytes=args.max_replay_bytes,
        max_spool_bytes=args.max_spool_bytes,
        principal=args.principal,
        version=version("spike-log"),
    )


def _error(exc: Exception) -> Rejected:
    """Map concrete acquisition and publication failures without echoing received bytes."""
    match exc:
        case Rejected():
            return exc
        case EmtError():
            return toolkit_rejection(exc)
        case FileNotFoundError():
            return Rejected(
                3, "file_unavailable", "a selected local file or directory is unavailable"
            )
        case LocalDeliveryInterrupted():
            return Rejected(5, "delivery_interrupted", str(exc), {"acknowledged": exc.acknowledged})
        case _:
            return Rejected(5, "local_io_failed", "a selected local storage operation failed")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the console command and emit exactly one JSON result or refusal."""
    chosen = sys.argv[1:] if argv is None else argv
    operation: str | None = None
    try:
        args = _arguments(chosen)
        operation = args.operation
        result = _dispatch(args)
    except (Rejected, EmtError, OSError, LocalDeliveryInterrupted) as exc:
        failure = _error(exc)
        print(
            json.dumps(
                {"operation": operation, "status": "refused", "findings": [failure.finding()]},
                ensure_ascii=True,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return failure.status
    print(
        json.dumps(
            {"operation": operation, "status": "completed", "result": result},
            ensure_ascii=True,
            sort_keys=True,
        )
    )
    return 0
