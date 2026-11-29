# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — bounded native file acquisition

"""Acquire complete selected regular files within an explicit byte limit."""

import os
import stat
from pathlib import Path

from evidence_manifest_toolkit import InputRefused, Reason, StorageError


def read_file(path: Path, *, max_bytes: int) -> bytes:
    """Read the inspected descriptor and refuse growth beyond the caller's byte limit."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise OSError("Selected input is not a regular file.")
            chunks: list[bytes] = []
            remaining = max_bytes
            if info.st_size > remaining:
                raise _limit_refusal()
            while chunk := os.read(descriptor, min(65536, remaining + 1)):
                remaining -= len(chunk)
                if remaining < 0:
                    raise _limit_refusal()
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            os.close(descriptor)
    except OSError:
        raise StorageError(
            Reason("storage_error", None, None, None, "Input could not be read.")
        ) from None


def _limit_refusal() -> InputRefused:
    """Keep the reason used by native CLI and resolver callers."""
    return InputRefused(Reason("limit_exceeded", None, None, None, "JSON input refused."))
