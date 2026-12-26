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
    "requirements-dev.in": "9ff93b34c050f2054f0cceb81dd0321d8db3db82baba03b1a7de432965ebdb8e",
    "requirements-dev.txt": "dc097e96652c2667ea8da1a3eb0d75ed92363eed5801308872aac5e39bc60a17",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "73b7277d5c4878022e5867aa2ced049e2def6c03432345ab0fc2b9eb1a3f5158",
}
