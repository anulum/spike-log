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
    "requirements-dev.in": "c5c78be700082dc921de110f56a01d5e3e7ecd5b0b4b70178123ff8b954bc423",
    "requirements-dev.txt": "cd80ea5a4bbc878a7be61e03af0dc843049e08e0c4eb00aa699b58541a1b87aa",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "a5a67d714b5fd53fb8e7b35e13c5189f7362a88fd42be67abdc0ca63291f4aee",
}
