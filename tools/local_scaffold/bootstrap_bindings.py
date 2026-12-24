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
    "requirements-dev.in": "d12330009cd82616d6ef62797ab244d835ecbe876ba0c7fa3890af5a2edefce4",
    "requirements-dev.txt": "f4d288e1465408041fd47a0b252c198f90d309adcdd7374e13dc484e9efac4bb",
    "requirements-runtime.txt": "b001a262a7b87273fbfad552b9651301f1ccc343856f5cd9eeea45e37d404d77",
    "dependency-provenance.json": "05901587175963636feb591dc4c59a8dcc9b5190dc293257193320ecfd83e2d4",
}
