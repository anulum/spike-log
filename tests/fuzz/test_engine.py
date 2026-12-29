# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Run targets under the coverage-guided engine that ``make fuzz`` starts."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from tests.conftest import CHILD_SECONDS, SOURCE, source_python
from tests.fuzz.engine import main

ENGINE = SOURCE / ".tool-cache/atheris/atheris-3.1.0"


def _fuzz(target: str, directory: Path, *options: str) -> subprocess.CompletedProcess[bytes]:
    """Run one target with the files of the run below a directory."""
    places = (SOURCE / "src", SOURCE / "tools", ENGINE)
    return subprocess.run(
        source_python("-m", "tests.fuzz.engine", target, str(directory), *options),
        cwd=SOURCE,
        env=os.environ | {"PYTHONPATH": os.pathsep.join(map(str, places))},
        check=False,
        capture_output=True,
        timeout=CHILD_SECONDS,
    )


def test_the_engine_finds_inputs_that_reach_new_branches(tmp_path: Path) -> None:
    """A bounded run ends without a finding and keeps the inputs that led further."""
    result = _fuzz("selection", tmp_path, "-atheris_runs=400")
    assert result.returncode == 0, result.stderr
    kept = {
        place: len(list((tmp_path / place / "selection").iterdir()))
        for place in ("corpus", "findings", "seeds")
    }
    assert kept["corpus"] > 0
    assert (kept["findings"], kept["seeds"]) == (0, 2)


def test_a_failing_input_is_kept_and_can_be_read_alone(tmp_path: Path) -> None:
    """A run over its memory limit fails and names its input, which passes with more memory."""
    stopped = _fuzz("wire", tmp_path, "-rss_limit_mb=1")
    assert stopped.returncode != 0
    (finding,) = (tmp_path / "findings/wire").iterdir()
    alone = _fuzz("wire", tmp_path, str(finding))
    assert alone.returncode == 0, alone.stderr


def test_a_named_input_is_read_in_place_of_the_first_inputs(tmp_path: Path) -> None:
    """The engine reads the named file once and adds nothing to the inputs of a later run."""
    named = tmp_path / "input"
    named.write_bytes(b"no selection")
    result = _fuzz("selection", tmp_path, "-atheris_runs=1", str(named))
    assert result.returncode == 0, result.stderr
    assert f"Running: {named}".encode() in result.stderr
    assert list((tmp_path / "corpus/selection").iterdir()) == []


def test_without_the_unpacked_engine_nothing_is_written(tmp_path: Path) -> None:
    """The locked environment holds no engine, and the run ends before it makes a directory."""
    with pytest.raises(ModuleNotFoundError, match="No module named 'atheris'"):
        main(["selection", str(tmp_path)])
    assert list(tmp_path.iterdir()) == []
