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
    "requirements-dev.txt": "9637c5d8cce34db7489b24a1aa2ffe2b2ce8e3de52ba7a07837bcf4326233d4a",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "0b6da0b482bffd5adb90afd6c58e3885dd24ed4e056d8a50916d0497fe415109",
}
