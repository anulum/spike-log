# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Print which installed packages declare a Python range that excludes the running interpreter.

The lane for newer interpreters names the packages whose range it sets aside. The check refuses
a list that differs from what is installed: neither a package that nobody named nor one whose
range admits the interpreter by now stays unseen.
"""

from __future__ import annotations

import json
import platform
import sys
from importlib.metadata import distributions

from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name


def excluding(version: str) -> dict[str, str]:
    """Return the declared range of every installed package that excludes a version.

    Parameters
    ----------
    version : str
        The full version of an interpreter.

    Returns
    -------
    dict[str, str]
        The range by the normalised name of the package, in the order of the names.
    """
    declared = {
        canonicalize_name(package.name): package.metadata.get("Requires-Python")
        for package in distributions()
    }
    return {
        name: python
        for name, python in sorted(declared.items())
        if python is not None and version not in SpecifierSet(python)
    }


def main(named: list[str]) -> int:
    """Compare the named packages with the installed ones and print their ranges.

    Parameters
    ----------
    named : list[str]
        The normalised names of the packages whose range was set aside.

    Returns
    -------
    int
        0 when exactly the named packages exclude the running interpreter, otherwise 2.
    """
    version = platform.python_version()
    found = excluding(version)
    if sorted(found) != sorted(named):
        print(
            f"check_interpreter_ranges: Python {version} is outside the declared range of "
            f"{sorted(found)}, but the list names {sorted(named)}",
            file=sys.stderr,
        )
        return 2
    print(json.dumps({"python": version, "set_aside": found}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
