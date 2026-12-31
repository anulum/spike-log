# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Hold the lane for newer interpreters to the other locks and to its own refusals."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

from check_interpreter_ranges import excluding
from local_scaffold.bindings import PACKAGE_PYTHON_RANGE
from local_scaffold.bootstrap_bindings import PYTHON_VERSION
from local_scaffold.workflow_inventory import WORKFLOW_POLICY
from tests.conftest import CHILD_SECONDS, SOURCE, require_native, source_python

_PIN: Final = re.compile(
    r"^([A-Za-z0-9][\w.-]*)==(\S+) \\\n((?:    --hash=sha256:[0-9a-f]{64}.*\n)+)", re.MULTILINE
)
_LANE: Final = "requirements-interpreters.txt"
_TOOLKIT: Final = "evidence-manifest-toolkit"
_NEWER: Final = (
    SOURCE / ".tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin/python3.14"
)


def _pins(name: str) -> dict[str, tuple[str, set[str]]]:
    """Return the version and the digests of every package of a lock."""
    text = (SOURCE / name).read_text(encoding="utf-8")
    found = {
        match[1].lower(): (match[2], set(re.findall(r"[0-9a-f]{64}", match[3])))
        for match in _PIN.finditer(text)
    }
    assert len(found) == len(re.findall(r"^[A-Za-z0-9][\w.-]*==", text, re.MULTILINE))
    return found


def _newer() -> Path:
    """Return the prepared interpreter of the next minor version."""
    return require_native(_NEWER, "run `make prepare-major-interpreter-fixture` first")


def _make(target: str, *variables: str, root: Path = SOURCE) -> subprocess.CompletedProcess[bytes]:
    """Run one make target of a checkout; pip finds the prepared wheels and uses no network."""
    return subprocess.run(
        ["make", "--no-print-directory", target, *variables],
        cwd=root,
        env=os.environ
        | {"PIP_NO_INDEX": "1", "PIP_FIND_LINKS": str(SOURCE / ".tool-cache/environment-inputs")},
        capture_output=True,
        check=False,
        timeout=CHILD_SECONDS,
    )


def test_the_lock_holds_the_runtime_packages_and_repeats_the_development_versions() -> None:
    """The lane differs from the development lock in the files alone; the toolkit is no part of it."""
    lane, development = _pins(_LANE), _pins("requirements-dev.txt")
    assert set(_pins("requirements-runtime.txt")) - set(lane) == {_TOOLKIT}
    assert {"hypothesis", "poetry-core", "pytest", "pytest-xdist"} < set(lane)
    assert {name: version for name, (version, _) in lane.items()} == {
        name: development[name][0] for name in lane
    }


def test_the_lock_contains_the_file_whose_origin_and_licence_are_on_record() -> None:
    """Every package of the lane is a recorded one: the recorded file is one of its files."""
    records = json.loads((SOURCE / "dependency-provenance.json").read_bytes())["packages"]
    recorded = {record["name"].lower(): record["source_artifact"]["sha256"] for record in records}
    lane = _pins(_LANE)
    assert [name for name, (_, files) in lane.items() if recorded[name] not in files] == []


def test_a_compiled_package_offers_files_for_more_than_one_interpreter() -> None:
    """The development lock selects one file for each package; the lane needs those of all."""
    lane, development = _pins(_LANE), _pins("requirements-dev.txt")
    for name in ("coverage", "pyyaml", "rpds-py"):
        assert len(development[name][1]) == 1
        assert len(lane[name][1]) > 1


@pytest.mark.parametrize("target", ["interpreter-environment", "interpreter-tests"])
def test_the_lane_never_uses_an_interpreter_that_nobody_named(target: str) -> None:
    """Without a named interpreter the target ends before it creates or runs anything."""
    result = _make(target, "INTERPRETER=")
    assert result.returncode == 2
    assert result.stdout == b'test -n ""\n'


@pytest.mark.parametrize(
    "relative",
    [
        ".tool-cache",
        ".tool-cache/bootstrap-uv",
        ".tool-cache/bootstrap-uv/uv",
        ".tool-cache/interpreter-toolkit.lock",
    ],
)
def test_the_environment_is_never_built_through_a_link(tmp_path: Path, relative: str) -> None:
    """A link in the place of a written path ends the target before it reads a package."""
    root = tmp_path / "checkout"
    root.mkdir()
    shutil.copy(SOURCE / "Makefile", root)
    shutil.copytree(SOURCE / ".make", root / ".make")
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    (root / relative).symlink_to(outside)
    result = _make("interpreter-environment", f"INTERPRETER={sys.executable}", root=root)
    assert result.returncode == 2
    assert result.stdout.splitlines()[-1].replace(b'"', b"") == b"test ! -L " + relative.encode()
    assert list(outside.iterdir()) == []


def test_an_existing_environment_is_never_changed(tmp_path: Path) -> None:
    """The target builds a new environment and leaves whatever stands in its place."""
    result = _make(
        "interpreter-environment",
        f"INTERPRETER={sys.executable}",
        f"INTERPRETER_ENVIRONMENT={tmp_path}",
    )
    assert result.returncode == 2
    assert result.stdout.splitlines()[-1] == f'test ! -e "{tmp_path}"'.encode()
    assert list(tmp_path.iterdir()) == []


def _lane(directory: Path, *variables: str) -> subprocess.CompletedProcess[bytes]:
    """Build the environment of the lane for the development interpreter in a directory."""
    return _make(
        "interpreter-environment",
        f"INTERPRETER={sys.executable}",
        f"INTERPRETER_ENVIRONMENT={directory / 'environment'}",
        f"INTERPRETER_INPUTS={directory / 'inputs'}",
        f"UV_CACHE_DIR={SOURCE / '.tool-cache/uv-cache'}",
        *variables,
    )


def test_an_installer_with_other_bytes_never_runs(tmp_path: Path) -> None:
    """An executable in the place of the pinned uv is refused before it creates anything."""
    marker = tmp_path / "it-ran"
    other = tmp_path / "uv"
    other.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
    other.chmod(0o755)
    result = _lane(tmp_path, f"UV={other}")
    assert result.returncode == 2
    assert result.stdout.splitlines()[-1].endswith(b"sha256sum --check --status")
    assert not marker.exists()
    assert not (tmp_path / "environment").exists()


def test_the_lane_installs_both_packages_and_sets_no_range_aside(tmp_path: Path) -> None:
    """The whole target ends with the report that every installed package admits the interpreter."""
    result = _lane(tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.splitlines()[-1]) == {
        "python": PYTHON_VERSION,
        "set_aside": {},
    }
    program = "import evidence_manifest_toolkit as t, spike_log as s; print(t.__file__, s.__file__)"
    imported = subprocess.run(
        [str(tmp_path / "environment/bin/python"), "-B", "-I", "-c", program],
        capture_output=True,
        text=True,
        check=True,
        timeout=CHILD_SECONDS,
    )
    packages = tmp_path / "environment/lib/python3.13/site-packages"
    assert imported.stdout.split() == [
        str(packages / name / "__init__.py") for name in ("evidence_manifest_toolkit", "spike_log")
    ]


def test_the_tests_never_run_on_another_interpreter_than_the_named_one() -> None:
    """An environment of the development interpreter is refused for a newer one."""
    environment = Path(sys.prefix)
    result = _make(
        "interpreter-tests", f"INTERPRETER={_newer()}", f"INTERPRETER_ENVIRONMENT={environment}"
    )
    assert result.returncode == 2
    assert b"AssertionError: ('3.14.7 " in result.stderr
    assert b"-m pytest" not in result.stdout


@pytest.fixture(scope="module")
def wheels(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Build the wheel of this package and name it beside the wheel of the released toolkit."""
    directory = tmp_path_factory.mktemp("wheel")
    program = (
        "import sys; from poetry.core.masonry.api import build_wheel; build_wheel(sys.argv[1])"
    )
    subprocess.run(
        [sys.executable, "-B", "-I", "-c", program, str(directory)],
        cwd=SOURCE,
        check=True,
        timeout=CHILD_SECONDS,
    )
    (built,) = directory.glob("*.whl")
    (toolkit,) = (SOURCE / "vendor/environment-inputs").glob("evidence_manifest_toolkit-*.whl")
    return {"spike-log": built, _TOOLKIT: toolkit}


@pytest.mark.parametrize("package", ["spike-log", _TOOLKIT])
def test_pip_accepts_both_packages_on_a_newer_interpreter(
    wheels: dict[str, Path], package: str
) -> None:
    """The declared range of either wheel admits the next minor version."""
    result = subprocess.run(
        [
            *(str(_newer()), "-I", "-m", "pip", "--disable-pip-version-check", "install"),
            *("--dry-run", "--no-deps", "--no-index", str(wheels[package])),
        ],
        cwd=SOURCE,
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_SECONDS,
    )
    assert (result.returncode, result.stderr) == (0, "")
    version = wheels[package].name.split("-")[1]
    assert result.stdout.splitlines()[-1] == f"Would install {package}-{version}"


def _distribution(directory: Path, name: str, declared: str | None) -> None:
    """Write the metadata that an installation leaves behind for a package."""
    record = directory / f"{name.replace('-', '_')}-1.dist-info"
    record.mkdir()
    lines = ["Metadata-Version: 2.4", f"Name: {name}", "Version: 1"]
    if declared is not None:
        lines.append(f"Requires-Python: {declared}")
    (record / "METADATA").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ranges(directory: Path, *named: str) -> subprocess.CompletedProcess[str]:
    """Check the environment of the tests, with the written packages added to it."""
    return subprocess.run(
        source_python("-B", str(SOURCE / "tools/check_interpreter_ranges.py"), *named),
        cwd=SOURCE,
        env=os.environ | {"PYTHONPATH": str(directory)},
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_SECONDS,
    )


def test_the_locked_environment_admits_every_tested_interpreter_and_no_later_one() -> None:
    """No package refuses an interpreter of the lane; the toolkit refuses the next minor version."""
    tested = WORKFLOW_POLICY["jobs"]["interpreters.yml/tests"]["interpreters"]
    assert [excluding(version) for version in (PYTHON_VERSION, *tested)] == [{}, {}, {}]
    assert excluding("3.16.0")[_TOOLKIT] == PACKAGE_PYTHON_RANGE


def test_the_ranges_that_were_set_aside_are_printed(tmp_path: Path) -> None:
    """The report names the interpreter and the declared range of every named package."""
    _distribution(tmp_path, "later-one", ">=3.14")
    _distribution(tmp_path, "earlier-one", "<3.13")
    _distribution(tmp_path, "present-one", ">=3.13")
    _distribution(tmp_path, "silent-one", None)
    result = _ranges(tmp_path, "later-one", "earlier-one")
    assert (result.returncode, result.stderr) == (0, "")
    assert json.loads(result.stdout) == {
        "python": PYTHON_VERSION,
        "set_aside": {"earlier-one": "<3.13", "later-one": ">=3.14"},
    }


@pytest.mark.parametrize(
    "named", [["later-one", _TOOLKIT], ["later-one", "absent-one"], []], ids=str
)
def test_a_list_that_does_not_fit_the_declared_ranges_is_refused(
    tmp_path: Path, named: list[str]
) -> None:
    """Refuse a named package that admits the interpreter or is absent, and one left unnamed."""
    _distribution(tmp_path, "later-one", ">=3.14")
    result = _ranges(tmp_path, *named)
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == (
        f"check_interpreter_ranges: Python {PYTHON_VERSION} is outside the declared range of "
        f"['later-one'], but the list names {sorted(named)}\n"
    )
