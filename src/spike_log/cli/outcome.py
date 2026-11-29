# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — command outcomes

"""Represent an operation refusal with its observed stage and exit code."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from evidence_manifest_toolkit import ConfigurationError, EmtError, InputRefused, StorageError

from ..container.cursor import WireError
from ..container.limits import ResourceLimit

type Report = dict[str, object]


class Rejected(RuntimeError):
    """Carry one reason and the command exit status."""

    def __init__(
        self, status: int, reason: str, detail: str, location: Report | None = None
    ) -> None:
        """Preserve a caller-safe diagnostic without inferring an unobserved identity."""
        super().__init__(detail)
        self.status = status
        self.reason = reason
        self.location = location

    def finding(self) -> Report:
        """Render the known reason, with location only when measured."""
        finding: Report = {"reason": self.reason, "detail": str(self)}
        if self.location is not None:
            finding["location"] = self.location
        return finding


@contextmanager
def input_scope() -> Iterator[None]:
    """Classify invalid selections before opening or changing a recording."""
    try:
        yield
    except ResourceLimit as error:
        raise Rejected(5, "limit_exceeded", str(error)) from error
    except InputRefused as error:
        if error.reason.code == "limit_exceeded":
            raise
        raise Rejected(2, error.reason.code, error.reason.detail) from error
    except ValueError as error:
        raise Rejected(2, "invalid_input", str(error)) from error


@contextmanager
def integrity_scope() -> Iterator[None]:
    """Classify native source failures at the verified acquisition boundary."""
    try:
        yield
    except WireError as error:
        raise Rejected(
            5 if error.resource_limit else 4,
            "limit_exceeded" if error.resource_limit else "wire_integrity",
            error.reason,
            {"byte_offset": error.offset},
        ) from error
    except ResourceLimit as error:
        raise Rejected(5, "limit_exceeded", str(error)) from error
    except ValueError as error:
        raise Rejected(4, "native_integrity", str(error)) from error


def toolkit_rejection(error: EmtError) -> Rejected:
    """Keep Toolkit reasons and translate their scope to Spike Log exits."""
    reason = error.reason
    match reason.code:
        case "reference_unavailable" | "policy_unavailable" | "signer_unavailable":
            status = 3
        case "limit_exceeded":
            status = 5
        case _ if isinstance(error, StorageError):
            status = 5
        case _ if isinstance(error, ConfigurationError):
            status = 2
        case _:
            status = 4
    return Rejected(
        status,
        reason.code,
        reason.detail,
        {
            "pointer": reason.pointer,
            "subject_digest": reason.subject_digest,
            "claim_id": reason.claim_id,
        },
    )


@contextmanager
def publication_scope() -> Iterator[None]:
    """Keep missing destination directories in the execution failure category."""
    try:
        yield
    except FileNotFoundError as error:
        raise Rejected(
            5, "local_io_failed", "the output destination could not be opened"
        ) from error
