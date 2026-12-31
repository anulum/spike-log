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
MAX_ARTEFACT_BYTES: Final = 20_000_000

SOURCE_PINS: Final = {
    "requirements-dev.in": "f9d1d650c2a0e2988236ba6cdc9adfa13db50b934cace9b8bec512f82ff485f5",
    "requirements-dev.txt": "e06505a713ab73c62f13c7e1c672c0f4865292a6f334e1ea9f2ae4de36b90030",
    "requirements-runtime.txt": "5215b73cca584b142832bc4b34a16a9edc5de5ca558af4efd01318380ea9053d",
    "dependency-provenance.json": "62c804231052a2002edbc12dddecc20cd59e7a8f9fad42d3891c19be70c6e890",
}
