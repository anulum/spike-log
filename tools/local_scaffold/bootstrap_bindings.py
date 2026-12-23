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
    "requirements-dev.txt": "3e76eabcfbf35a09fc166f561c1fe2bc6c7e6d300d4481ee3aa4fe44d368245d",
    "requirements-runtime.txt": "b001a262a7b87273fbfad552b9651301f1ccc343856f5cd9eeea45e37d404d77",
    "dependency-provenance.json": "f878ecdc367eada69c406140ac8ac13a9bcca34bae16cd79355c237be46f1b64",
}
