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
    "requirements-dev.in": "e5ccb4f38ce5109cd6a6fc905fe4126c76bf30c1ba79e3ad49b781ab58d6b9a9",
    "requirements-dev.txt": "94148f1219e53d5040667813e7de59ac7b5795c7a47959841d2fc9727ea39d09",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "b9dad01902f24a2db1137083aecbde56027a1f32aa32276c47b0ce1a5dab7c95",
}
