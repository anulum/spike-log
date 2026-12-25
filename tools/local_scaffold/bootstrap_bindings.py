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
    "requirements-dev.in": "571782d3fba73f982a2a11b8d0fdbd0c84ade407713070823e5da4a3061d9514",
    "requirements-dev.txt": "810ee108049d86af45b0d0aa5f5e2384b574c7f7b6f33453b8d70f5072d5c45d",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "3d08e86a2fd9668c73bf0e7cd4847523e8d7c18d210ffe32240ba6fb3430ba6d",
}
