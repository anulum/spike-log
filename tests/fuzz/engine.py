# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Run one target under Atheris, whose inputs follow the branches that they reach.

Atheris is no package of the environment. ``make prepare-fuzz-engine`` unpacks it into the
tool cache, and ``make fuzz`` names that directory on the import path.
"""

from __future__ import annotations

import sys
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from shutil import rmtree


def main(arguments: list[str]) -> None:
    """Run a target until an option of the engine ends the run or an input fails.

    Parameters
    ----------
    arguments : list[str]
        The name of the target, the directory for the files of the run, then options of the
        engine. Inputs that reach new branches stay below ``corpus`` in the directory for a later
        run, and an input that fails stays below ``findings``. With the path of an input among
        the options, the target reads that input alone.
    """
    name, directory, *options = arguments
    engine = import_module("atheris")
    with engine.instrument_imports(include=["spike_log"]):
        targets = import_module("tests.fuzz.targets")
        seeds = import_module("tests.fuzz.seeds")
    places = {place: Path(directory, place, name) for place in ("corpus", "findings", "seeds")}
    for place in places.values():
        place.mkdir(parents=True, exist_ok=True)
    work = Path(directory, "work", name)
    rmtree(work, ignore_errors=True)
    (work / "seeds").mkdir(parents=True)
    for data in seeds.seeds(work / "seeds")[name]:
        (places["seeds"] / sha256(data).hexdigest()).write_bytes(data)
    (work / "target").mkdir()
    target = targets.targets(work / "target")[name]

    def run(data: bytes) -> None:
        """Hand one input to the target; the engine expects no result."""
        target(data)

    prefix = f"-artifact_prefix={places['findings']}/"
    if all(option.startswith("-") for option in options):
        options += [str(places["corpus"]), str(places["seeds"])]
    engine.Setup([sys.argv[0], prefix, *options], run)
    engine.Fuzz()


if __name__ == "__main__":
    main(sys.argv[1:])
