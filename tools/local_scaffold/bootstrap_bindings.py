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
    "requirements-dev.in": "554148906f04369a47072022c2eaed74c6e545aa2f254c75855dded98f1885b9",
    "requirements-dev.txt": "1b64513e1f4edfff53059d7fa6cb992e4840570cafd371fc0774cd3cc771e88a",
    "requirements-runtime.txt": "5215b73cca584b142832bc4b34a16a9edc5de5ca558af4efd01318380ea9053d",
    "dependency-provenance.json": "2254f365829c823c5295d1f986d721aec3c6d9585e976bfc5e2db0636e5a419d",
}
