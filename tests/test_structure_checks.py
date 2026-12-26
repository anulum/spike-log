# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance
"""Run each structure check on the sound package and on a copy with one fault."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import CHILD_SECONDS, SOURCE


@pytest.fixture
def copied_package(tmp_path: Path) -> Path:
    """Copy the package, its settings and the make files.

    Parameters
    ----------
    tmp_path : Path
        Fresh directory outside the repository.

    Returns
    -------
    Path
        Root of the copy.
    """
    shutil.copytree(SOURCE / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(SOURCE / ".make", tmp_path / ".make")
    for name in ("tools", "tests"):
        (tmp_path / name).mkdir()
    for name in ("Makefile", "pyproject.toml"):
        shutil.copyfile(SOURCE / name, tmp_path / name)
    return tmp_path


def make(root: Path, target: str) -> subprocess.CompletedProcess[str]:
    """Run one make target in a root with the environment of this test.

    Parameters
    ----------
    root : Path
        Directory with the make files.
    target : str
        Name of the check.

    Returns
    -------
    subprocess.CompletedProcess[str]
        Exit status and both texts.
    """
    return subprocess.run(
        ["make", "--no-print-directory", target, "PYTHON=" + sys.executable],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=CHILD_SECONDS,
    )


@pytest.mark.parametrize(
    ("target", "file", "old", "new", "report"),
    [
        pytest.param(
            "import-layers",
            "container/limits.py",
            "\n\nclass ResourceLimit",
            "\nfrom .manifest import DetachedBinding as DetachedBinding\n\n\nclass ResourceLimit",
            "spike_log.container.limits is not allowed to import",
            id="a low module imports a high one",
        ),
        pytest.param(
            "import-layers",
            "container_digests.py",
            "\nimport json\n",
            "\nimport json\n\nfrom .cli import outcome as outcome\n",
            "spike_log.container_digests is not allowed to import spike_log.cli",
            id="a payload format imports the commands",
        ),
        pytest.param(
            "import-layers",
            "container/new_module.py",
            "",
            '"""A module that no layer names."""\n',
            "new_module",
            id="a module without a layer",
        ),
        pytest.param(
            "declared-dependencies",
            "container/limits.py",
            "\n\nclass ResourceLimit",
            "\nimport yaml as yaml\n\n\nclass ResourceLimit",
            "'yaml' imported but",
            id="an import that the package does not declare",
        ),
        pytest.param(
            "declared-dependencies",
            "container_schema.py",
            "from jsonschema import Draft202012Validator\n",
            "",
            "'jsonschema' defined as a dependency but not used",
            id="a declared dependency that nothing imports",
        ),
        pytest.param(
            "documented-signatures",
            "container_digests.py",
            "    chunk_digest : str\n",
            "    digest_of_chunk : str\n",
            "Arguments in the function signature but not in the docstring: [chunk_digest: str]",
            id="an argument that the docstring does not name",
        ),
        pytest.param(
            "documented-signatures",
            "container_digests.py",
            "    chunk_digest : str\n",
            "    chunk_digest : bytes\n",
            "type hints in these args do not match: chunk_digest",
            id="a documented type that is not the annotation",
        ),
    ],
)
def test_structure_check_refuses_the_fault_only(
    copied_package: Path, target: str, file: str, old: str, new: str, report: str
) -> None:
    """Accept the package as it stands and name the one fault that is planted.

    Parameters
    ----------
    copied_package : Path
        Copy that the check reads.
    target : str
        Make target of the check.
    file : str
        Changed file of the package.
    old : str
        Text that occurs once in it; empty for a new file.
    new : str
        Text in its place.
    report : str
        Words of the report that name the fault.
    """
    sound = make(copied_package, target)
    assert sound.returncode == 0, (sound.stdout, sound.stderr)
    path = copied_package / "src/spike_log" / file
    text = path.read_text(encoding="utf-8") if old else ""
    assert not old or text.count(old) == 1
    path.write_text(text.replace(old, new) if old else new, encoding="utf-8")
    faulty = make(copied_package, target)
    assert faulty.returncode != 0
    assert report in " ".join((faulty.stdout + faulty.stderr).split())


def test_dead_code_is_listed_and_not_refused(copied_package: Path) -> None:
    """Name a function that nothing uses and end without an error, unlike for a missing folder.

    Parameters
    ----------
    copied_package : Path
        Copy that the report reads.
    """
    added = "def nobody_calls_this() -> None:\n    pass\n"
    (copied_package / "tools/leftover.py").write_text(added, encoding="utf-8")
    listed = make(copied_package, "dead-code")
    assert listed.returncode == 0, (listed.stdout, listed.stderr)
    assert "unused function 'nobody_calls_this'" in listed.stdout
    shutil.rmtree(copied_package / "tools")
    assert make(copied_package, "dead-code").returncode != 0
