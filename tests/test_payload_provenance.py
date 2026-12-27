# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Exercise actual payload ownership and typed-package admission through the CLI."""

import re
import subprocess
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from local_scaffold import documentation, provenance
from local_scaffold.identity import accepted_years
from local_scaffold.reports import Report
from tests.conftest import CHILD_SECONDS, SOURCE, payload, snapshots, source_python

_LAST_OF_2026 = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
_FIRST_OF_2027 = datetime(2027, 1, 1, tzinfo=UTC)
_NOTICES = ("src/spike_log/dvs_columns.py", "src/spike_log/py.typed.license", "docs/index.md")
_NOTE = "vendor/provenance-inputs/registry/ast-serialize.json.license"


def run_provenance(root: Path) -> subprocess.CompletedProcess[bytes]:
    """Run the real source gate as a measured owned child."""
    return subprocess.run(
        source_python(
            "-B",
            str(SOURCE / "tools/check_source_provenance.py"),
            "--root",
            str(root),
            "--json",
        ),
        cwd=SOURCE,
        capture_output=True,
        timeout=CHILD_SECONDS,
    )


def test_all_actual_project_headers_and_empty_typed_marker_pass(root: Path) -> None:
    """Accept the real module purposes and REUSE records without rewriting them."""
    before = snapshots(root)
    payload(run_provenance(root), 0)
    assert snapshots(root) == before


@pytest.mark.parametrize(
    ("name", "old", "new", "reason"),
    [
        ("src/spike_log/dvs_columns.py", "SPIKE-LOG —", "OTHER —", "wrong-notice"),
        ("src/spike_log/dvs_columns.py", "Concepts 1996", "Concepts 1997", "wrong-notice"),
        ("src/spike_log/dvs_columns.py", "AGPL-3.0-or-later", "MIT", "conflicting-spdx"),
        (
            "src/spike_log/dvs_columns.py",
            "canonical DVS event columns",
            "source and configuration provenance",
            "wrong-notice",
        ),
        (
            "src/spike_log/py.typed.license",
            "native payload API and typing",
            "unknown purpose",
            "wrong-notice",
        ),
        ("src/spike_log/py.typed.license", "AGPL-3.0-or-later", "MIT", "conflicting-spdx"),
        (
            "src/spike_log/py.typed.license",
            r"SPDX-FileCopyrightText: 1996-20\d\d Miroslav Šotek <protoscience@anulum\.li> \(concepts\)",
            "",
            "copyright-record",
        ),
        (
            "src/spike_log/py.typed.license",
            r"SPDX-FileCopyrightText: 2020-20\d\d Miroslav Šotek <protoscience@anulum\.li> \(code\)",
            "",
            "copyright-record",
        ),
    ],
)
def test_exact_project_ownership_is_still_required(
    root: Path, name: str, old: str, new: str, reason: str
) -> None:
    """Refuse changed owner, licence, module purpose or typed copyright records."""
    source = root / name
    original = source.read_text()
    changed, count = re.subn(old, new, original)
    assert count
    source.write_text(changed)
    report = payload(run_provenance(root), 2)
    reasons = report["reasons"]
    assert isinstance(reasons, list)
    assert any(isinstance(r, dict) and r["code"] == "source_provenance." + reason for r in reasons)


@pytest.mark.parametrize("fault", ["body", "sidecar"])
def test_typed_marker_is_exact_and_has_its_own_notice(root: Path, fault: str) -> None:
    """Reject a nonempty PEP561 marker or a missing adjacent ownership notice."""
    if fault == "body":
        (root / "src/spike_log/py.typed").write_bytes(b"partial\n")
    else:
        (root / "src/spike_log/py.typed.license").unlink()
    report = payload(run_provenance(root), 2)
    reasons = report["reasons"]
    assert isinstance(reasons, list)
    assert any(
        isinstance(r, dict)
        and r["code"] == "source_provenance.wrong-notice"
        and r["location"] == "src/spike_log/py.typed"
        for r in reasons
    )


def test_unknown_paths_do_not_inherit_known_module_purposes(root: Path) -> None:
    """A copied descriptive module header cannot authorise a different path."""
    (root / "src/spike_log/received.py").write_bytes(
        (root / "src/spike_log/dvs_columns.py").read_bytes()
    )
    report = payload(run_provenance(root), 2)
    reasons = report["reasons"]
    assert isinstance(reasons, list)
    assert any(
        isinstance(r, dict)
        and r["code"] == "source_provenance.wrong-notice"
        and r["location"] == "src/spike_log/received.py"
        for r in reasons
    )


def _with_end_years(text: str, concepts: int, code: int) -> str:
    """Give the concepts and code lines and records of one text the named end years."""
    for start, year in (("1996", concepts), ("2020", code)):
        text, count = re.subn(rf"({start}[–-])20\d\d\b", rf"\g<1>{year}", text)
        assert count
    return text


@pytest.mark.parametrize("name", _NOTICES)
@pytest.mark.parametrize(
    ("now", "year", "accepted"),
    [
        (_LAST_OF_2026, 2026, True),
        (_LAST_OF_2026, 2027, False),
        (_FIRST_OF_2027, 2025, False),
        (_FIRST_OF_2027, 2026, True),
        (_FIRST_OF_2027, 2027, True),
        (_FIRST_OF_2027, 2028, False),
    ],
)
def test_end_year_runs_from_2026_to_the_current_utc_year(
    name: str, now: datetime, year: int, accepted: bool
) -> None:
    """Accept an unchanged 2026 notice and one of the running year on both sides of a new year."""
    report = Report("source_provenance")
    text = _with_end_years((SOURCE / name).read_text(encoding="utf-8"), year, year)
    provenance.header_check(name, text, report, accepted_years(now))
    assert (report.reasons == []) is accepted


@pytest.mark.parametrize("name", _NOTICES)
def test_both_lines_of_a_notice_carry_the_same_end_year(name: str) -> None:
    """Refuse a notice of which only one line was brought to the new year."""
    report = Report("source_provenance")
    text = _with_end_years((SOURCE / name).read_text(encoding="utf-8"), 2027, 2026)
    provenance.header_check(name, text, report, accepted_years(_FIRST_OF_2027))
    assert [reason["location"] for reason in report.reasons] == [name]


def test_end_years_are_counted_in_utc() -> None:
    """Leave out the new year while it has begun in one zone only."""
    early = datetime(2027, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1)))
    assert list(accepted_years(early)) == [2026]
    assert list(accepted_years(early + timedelta(hours=1))) == [2026, 2027]


@pytest.mark.parametrize(
    ("now", "accepted"),
    [(_FIRST_OF_2027, True), (_LAST_OF_2026, False)],
    ids=["begun", "not-begun"],
)
def test_attributions_of_the_new_year_pass_once_it_has_begun(
    root: Path, now: datetime, accepted: bool
) -> None:
    """Check three kinds of attribution of 2027 through both whole checks at a given time."""
    names = ("dependency-provenance.json.license", "docs/index.md", _NOTE, _NOTICES[1])
    for name in names:
        path = root / name
        path.write_text(_with_end_years(path.read_text(encoding="utf-8"), 2027, 2027))
    source, pages = Report("source_provenance"), Report("documentation")
    provenance.verify(root, source, now=now)
    documentation.verify(root, pages, now=now)
    assert {reason["location"] for reason in source.reasons} == (set() if accepted else set(names))
    assert [reason["location"] for reason in pages.reasons] == ([] if accepted else [names[1]])


def test_attribution_records_carry_the_end_year_of_their_notice(root: Path) -> None:
    """Refuse the records of 2026 under notices of 2027, for JSON and the typing marker."""
    names = ("dependency-provenance.json.license", _NOTICES[1])
    for name in names:
        text = _with_end_years((root / name).read_text(encoding="utf-8"), 2027, 2027)
        (root / name).write_text(text.replace("-2027 ", "-2026 "), encoding="utf-8")
    report = Report("source_provenance")
    provenance.verify(root, report, now=_FIRST_OF_2027)
    found = {(reason["code"], reason["location"]) for reason in report.reasons}
    assert found == {("source_provenance.copyright-record", name) for name in names}


def test_the_public_command_reads_the_clock(root: Path) -> None:
    """Accept the running year without a given time and refuse the year after it."""
    path = root / _NOTICES[0]
    text = path.read_text(encoding="utf-8")
    year = datetime.now(UTC).year
    path.write_text(_with_end_years(text, year, year), encoding="utf-8")
    payload(run_provenance(root), 0)
    path.write_text(_with_end_years(text, year + 1, year + 1), encoding="utf-8")
    payload(run_provenance(root), 2)
