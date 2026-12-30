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
    "requirements-dev.in": "8a16084c1c5ca60f21fa4b578979ec726c15d69f2d004c6f6af83f2e6123d499",
    "requirements-dev.txt": "3c413755ac4e645f3a0112407fb4b1a858de3b5d95b5f4db79d744e7d7a24f89",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "fa47eac27d0099bf113c971f79fa1abc3d95578e2b083a0261096cf6df2da4f1",
}
