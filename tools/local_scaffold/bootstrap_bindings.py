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
    "requirements-dev.txt": "f1e0033b41b0d71a4802ec6c5616ce5b091d0fca35b03cdf7f793683c4c90627",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "b19df56e71642fec9b43ad0b554bf0dc94bf3ec41c7dbadd6a1dfd55eb523b2c",
}
