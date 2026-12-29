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
    "requirements-dev.in": "b5ec67e8b8f8049ea1e20981833358819fe9614a4039e3785817702993f52f4a",
    "requirements-dev.txt": "facd309a58fc2c59bbf6a9633f3f82eb44c75942011f3a667536879fdec4f349",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "c6213fb6c6a5f11b12fc3e8eed9bc494c3f2df39c32f35e518862994f2589953",
}
