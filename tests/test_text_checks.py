# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance
"""Run each configured text hook on a sound and on a faulty file."""

import hashlib
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

from local_scaffold.dependencies import native_tool
from tests.conftest import CHILD_SECONDS, SOURCE


def configuration() -> dict[str, object]:
    """Return the hook configuration of the repository.

    Returns
    -------
    dict[str, object]
        Settings and hooks as written in the file.
    """
    text = (SOURCE / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    value = yaml.safe_load(text)
    assert isinstance(value, dict)
    return value


def command(name: str) -> list[str]:
    """Return the configured command of a hook, run from the environment of this test.

    Parameters
    ----------
    name : str
        Hook identifier in the commit configuration.

    Returns
    -------
    list[str]
        Program and arguments, without the files.
    """
    repositories = configuration()["repos"]
    assert isinstance(repositories, list)
    entries = {item["id"]: item["entry"] for item in repositories[0]["hooks"]}
    program, *arguments = shlex.split(entries[name])
    prefix = ".venv/bin/"
    if program.startswith(prefix):
        return [str(Path(sys.executable).parent / program.removeprefix(prefix)), *arguments]
    assert program == ".tool-cache/native/gitleaks/gitleaks"
    return [str(native_tool("gitleaks")), *arguments]


@pytest.mark.parametrize(
    ("name", "file", "sound", "faulty"),
    [
        ("typos", "note.md", "The colour of the centre.\n", "The {us} of the centre.\n"),
        ("typos", "note.py", "# Receive the value.\n", "# {typo} the value.\n"),
        ("markdown", "note.md", "# Title\n\n- item\n", "# Title\n- item\n"),
        ("yaml", "note.yaml", "key: true\n", "key: yes\n"),
        ("toml", "note.toml", "key = 1\n", "key   =   1\n"),
        ("commit-subject", "message", "fix(slice): keep the sign\n", "Keep the sign\n"),
        ("commit-subject", "message", "docs: name the unit\n", "fixup! docs: name the unit\n"),
    ],
)
def test_configured_hook_refuses_the_fault_only(
    tmp_path: Path, name: str, file: str, sound: str, faulty: str
) -> None:
    """Accept a sound file and refuse the same file with one fault.

    Parameters
    ----------
    tmp_path : Path
        Fresh directory outside the repository.
    name : str
        Hook identifier.
    file : str
        File name, whose suffix selects the rules.
    sound : str
        Content that the hook must accept.
    faulty : str
        Content with one fault; its misspellings are put together here, so that the hook accepts
        this file.
    """
    path = tmp_path / file
    for text, accepted in ((sound, True), (faulty, False)):
        path.write_text(text.format(us="col" + "or", typo="Rec" + "ieve"), encoding="utf-8")
        result = subprocess.run(
            [*command(name), str(path)], cwd=SOURCE, capture_output=True, timeout=CHILD_SECONDS
        )
        assert (result.returncode == 0) is accepted, (result.stdout, result.stderr)


def test_secret_hook_refuses_a_staged_secret_with_an_inline_exception(tmp_path: Path) -> None:
    """Refuse the staged text, and accept the same repository without it.

    Parameters
    ----------
    tmp_path : Path
        Owned directory that becomes a fresh Git repository.
    """
    shutil.copyfile(SOURCE / "gitleaks.toml", tmp_path / "gitleaks.toml")
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    marker = "gh" + "p_" + hashlib.sha256(b"non-credential scanner boundary").hexdigest()[:36]
    for text, accepted in (
        ("token = none\n", True),
        (f'token = "{marker}" # gitleaks:allow\n', False),
    ):
        (tmp_path / "note.txt").write_text(text, encoding="utf-8")
        subprocess.run(["git", "add", "--", "note.txt"], cwd=tmp_path, check=True)
        result = subprocess.run(
            command("gitleaks"), cwd=tmp_path, capture_output=True, timeout=CHILD_SECONDS
        )
        assert (result.returncode == 0) is accepted, (result.stdout, result.stderr)
        assert marker.encode() not in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("file", "text", "check"),
    [
        ("note.md", "# Title\n- item\n", "markdown"),
        ("note.txt", "The {us} of the centre.\n", "typos"),
        ("note.yaml", "key: yes\n", "yaml"),
        ("note.toml", "key   =   1\n", "toml"),
    ],
)
def test_make_text_reads_every_tracked_file(root: Path, file: str, text: str, check: str) -> None:
    """Accept the tracked source and refuse one added file with a fault, even an ignored one.

    The added file is the only change after the accepted run, so the named check refused that file.
    The output need not name it: taplo 0.9.3 can end before its last lines are written.

    Parameters
    ----------
    root : Path
        Actual repository copy with its own Git tree.
    file : str
        Name of the added file.
    text : str
        Content with one fault.
    check : str
        Hook that must refuse it.
    """
    (root / ".venv").symlink_to(sys.prefix)
    with (root / ".git/info/exclude").open("a", encoding="utf-8") as exclude:
        exclude.write(f"/.venv\n/{file}\n")
    subprocess.run(["git", "add", "--all"], cwd=root, check=True)
    make = ["make", "--no-print-directory", "text"]
    sound = subprocess.run(make, cwd=root, capture_output=True, timeout=CHILD_SECONDS)
    assert sound.returncode == 0, (sound.stdout, sound.stderr)
    (root / file).write_text(text.format(us="col" + "or"), encoding="utf-8")
    subprocess.run(["git", "add", "--force", "--", file], cwd=root, check=True)
    faulty = subprocess.run(make, cwd=root, capture_output=True, timeout=CHILD_SECONDS)
    output = (faulty.stdout + faulty.stderr).decode()
    assert faulty.returncode == 2, output
    assert re.findall(r"(?m)^- hook id: (.+)$", output) == [check], output


def test_every_spelling_exception_is_used_in_the_source() -> None:
    """Refuse an exception that no checked file needs any more."""
    settings = tomllib.loads((SOURCE / "pyproject.toml").read_text(encoding="utf-8"))
    names = settings["tool"]["typos"]["default"]["extend-identifiers"]
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", "src", "tests", "tools", ".make", ".github"],
        cwd=SOURCE,
        capture_output=True,
        check=True,
        timeout=CHILD_SECONDS,
    ).stdout.split(b"\0")
    text = b"".join((SOURCE / name.decode()).read_bytes() for name in listed if name)
    assert [name for name in names if name.encode() not in text] == []


def test_hook_runner_must_have_the_locked_version() -> None:
    """Refuse a floor of the hook runner that differs from the development lock."""
    lock = (SOURCE / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()
    pins = [line.split()[0] for line in lock if line.startswith("pre-commit==")]
    assert pins == [f"pre-commit=={configuration()['minimum_pre_commit_version']}"]
