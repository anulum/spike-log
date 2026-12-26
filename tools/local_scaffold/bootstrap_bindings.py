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
    "requirements-dev.in": "174026987abe09283dbbf948c1e37ae56c9b039b0bd70f72fbe0513b03e2d27c",
    "requirements-dev.txt": "dc097e96652c2667ea8da1a3eb0d75ed92363eed5801308872aac5e39bc60a17",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "15492727c163b100738f84d3ca2f5c8018bcc2cbdb629bb33d8651d112f61063",
}
