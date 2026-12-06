# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Exercise the owned child-process command builder without an active measurement."""

import sys

from tests.conftest import traced_command


def test_unmeasured_child_runs_its_arguments_unchanged() -> None:
    """Without an active measurement the child runs exactly the requested command."""
    arguments = ("-I", "-B", "-c", "pass")
    assert traced_command(sys.executable, arguments, None) == [sys.executable, *arguments]
