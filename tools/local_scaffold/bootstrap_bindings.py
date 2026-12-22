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
    "requirements-dev.in": "0b25cc510dd5b9d4f67514087b3ead5317a5c9b9ec2833618bd9c0a9490013e3",
    "requirements-dev.txt": "f9d3359d74c5cf1fe270bc69c0d11eb91453bfd3826009bc636ee4e40953c16f",
    "requirements-runtime.txt": "b001a262a7b87273fbfad552b9651301f1ccc343856f5cd9eeea45e37d404d77",
    "dependency-provenance.json": "8007e5dc946a57feee95ed3088256d8765d14439c9979dc82afc34536080c4b7",
}
