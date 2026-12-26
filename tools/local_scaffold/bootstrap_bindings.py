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
    "requirements-dev.in": "4dcd094d7d56257f45633258891dce3d86fcabd2cdd8a78a4720c02956e68ab3",
    "requirements-dev.txt": "b4e3b696de193ab16bdb2df4215fbdb3ea0bb37c7878f76289d8539f00481945",
    "requirements-runtime.txt": "d969125839eabde58045ef6eb11bcaaf7892092a2985486d0838daa103f56b59",
    "dependency-provenance.json": "fcfd96318e1d97ff3b0717dacb00def9f708cd2f2d92f6dc1ba9081eac973523",
}
