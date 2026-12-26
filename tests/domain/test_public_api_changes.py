# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Compare the public names with the newest release, whose commit the fixtures name."""

import io
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Final

import griffe
import pytest

SOURCE: Final = Path(__file__).resolve().parents[2]
_PIN: Final = re.compile(r"^RELEASED_(VERSION|COMMIT) := ([0-9a-f.]+)$", re.MULTILINE)
_HEADING: Final = re.compile(r"^## \[([^\]]+)\]", re.MULTILINE)


def _pin() -> dict[str, str]:
    """Read the version and the commit of the release from the make file."""
    return dict(_PIN.findall((SOURCE / ".make/fixtures.mk").read_text(encoding="utf-8")))


def _news() -> str:
    """Return the changelog above the section of the pinned release."""
    text = (SOURCE / "CHANGELOG.md").read_text(encoding="utf-8")
    news, heading, _ = text.partition(f"\n## [{_pin()['VERSION']}] - ")
    assert heading, "the changelog has no section for the pinned release"
    return news


def _breakages(old: Path, new: Path) -> dict[str, str]:
    """Map the path of each public name that changed incompatibly to an explanation."""
    before, after = (
        griffe.load("spike_log", search_paths=[path], allow_inspection=False) for path in (old, new)
    )
    return {
        change.obj.path: f"{change.obj.path}: {change.kind.value}"
        for change in griffe.find_breaking_changes(before, after)
    }


@pytest.fixture(scope="module")
def released(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Extract the package of the pinned release from the repository's own history."""
    archive = subprocess.run(
        ["git", "archive", _pin()["COMMIT"], "src/spike_log"],
        cwd=SOURCE,
        capture_output=True,
        check=False,
    )
    assert archive.returncode == 0, "run `make prepare-released-source` first"
    folder = tmp_path_factory.mktemp("released")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as members:
        members.extractall(folder, filter="data")
    return folder / "src"


def test_the_pinned_release_is_the_newest_one() -> None:
    """Only the commit that makes a release may still compare with the release before it."""
    news = _news()
    released = [version for version in _HEADING.findall(news) if version != "Unreleased"]
    unreleased = news.partition("\n## [Unreleased]\n")[2].partition("\n## [")[0].strip()
    allowed = 0 if unreleased else 1
    assert len(released) <= allowed, f"move the pin in .make/fixtures.mk to {released[0]}"


def test_an_incompatible_change_is_named_in_the_changelog(released: Path) -> None:
    """A removed name or a changed call stands with its full path above the last release."""
    found = _breakages(released, SOURCE / "src")
    assert [text for path, text in found.items() if f"`{path}`" not in _news()] == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("    max_payload_bytes: int,\n) -> bytes:", "    max_bytes: int,\n) -> bytes:", "encode"),
        ("def decode_dvs_columns(", "def read_dvs_columns(", "decode"),
        (
            "    max_payload_bytes: int,\n) -> bytes:",
            "    max_payload_bytes: int = 1,\n) -> bytes:",
            "",
        ),
    ],
    ids=["renamed argument", "renamed function", "added default"],
)
def test_the_comparison_finds_a_planted_change(
    released: Path, tmp_path: Path, old: str, new: str, expected: str
) -> None:
    """A renamed argument or function is found, and a new default is compatible."""
    shutil.copytree(released, tmp_path / "src")
    module = tmp_path / "src/spike_log/dvs_columns.py"
    text = module.read_text(encoding="utf-8")
    assert text.count(old) == 1
    module.write_text(text.replace(old, new), encoding="utf-8")
    paths = [f"spike_log.dvs_columns.{expected}_dvs_columns"] if expected else []
    assert list(_breakages(released, tmp_path / "src")) == paths
