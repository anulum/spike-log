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
    "requirements-dev.in": "e5ccb4f38ce5109cd6a6fc905fe4126c76bf30c1ba79e3ad49b781ab58d6b9a9",
    "requirements-dev.txt": "8b4b80b6447f71e05e0af48edf1a06b2306456797525c25efa3176c8455a443b",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "27137f8af7141f6e644a62d6e9439cde83a5412e55e728738f945a9eb82c7b12",
}
