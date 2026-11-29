# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — frozen environment input identities

"""Bind the complete proposed environment before any bootstrap mutation."""

from typing import Final

PYTHON_VERSION: Final = "3.13.18"
MAX_ARTIFACT_BYTES: Final = 20_000_000

SOURCE_PINS: Final = {
    "requirements-dev.in": "475e8f7028ac119b3ca8faeb2edf3e341e1e0f35fa2121101b56423f25d6ed0e",
    "requirements-dev.txt": "2b8d6fef98f02d47df5e5379a364e07a02703deaeaf8d98b1cf767988a9f1ae2",
    "requirements-runtime.txt": "e00b6a15a43de5920e307cc0ce2694fcf8f7ab642b0cd3ab2d00c0adb04f1db6",
    "dependency-provenance.json": "5265c470d87e3ea92ae5f829d835554f6b6a1acc6755692b0378c44c6e33463c",
}
