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
    "requirements-dev.in": "dbcc9bfa87e4909c83c19320ae003917fecc327f8a75a81a9ef958d02829bd08",
    "requirements-dev.txt": "b85e9a5e28ca02cb663c99178dce27750d78c9e7ca812db3dae89a90d6a87015",
    "requirements-runtime.txt": "b001a262a7b87273fbfad552b9651301f1ccc343856f5cd9eeea45e37d404d77",
    "dependency-provenance.json": "623d7188a313d94f64cdbe8b65a4480a73924fe4e71ac17933d0a8cea7acb066",
}
