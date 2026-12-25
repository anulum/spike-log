# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Verify the test target and the preflight retain the complete maintained-source denominator."""

import json
import os
import shlex
import subprocess
from pathlib import Path

from local_scaffold.orchestration import configured_roles
from tests.conftest import CHILD_SECONDS, SOURCE


def test_targeted_run_retains_complete_coverage_scope(tmp_path: Path) -> None:
    """Pass one real schema test while refusing incomplete tools and tests coverage.

    The genuine Make target runs with only its selection and its temporary directory
    narrowed. The preflight role then reads the data of that run with its own command, in
    which only the data file differs, and refuses it against the same denominator.

    Parameters
    ----------
    tmp_path : Path
        Owned directory for the native report, coverage data and child test cache.
    """
    report_path = tmp_path / "native-coverage.json"
    data_path = tmp_path / "native-coverage-data"
    environment = os.environ.copy()
    environment["COVERAGE_FILE"] = str(data_path)
    environment["PYTHONWARNINGS"] = "always::ResourceWarning"
    environment["PYTEST_ADDOPTS"] = shlex.join(
        [
            "--cov-report=json:" + str(report_path),
            "--override-ini",
            "cache_dir=" + str(tmp_path / "child-pytest-cache"),
        ]
    )
    result = subprocess.run(
        [
            "make",
            "--no-print-directory",
            "test",
            "TEST_SELECTION=tests/test_repository_metadata.py::test_complete_genuine_schema_oracle",
            "TEST_BASETEMP=" + str(tmp_path / "child-tests"),
            "TEST_WORKERS=0",
        ],
        cwd=SOURCE,
        env=environment,
        capture_output=True,
        text=True,
        timeout=CHILD_SECONDS,
    )
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert "1 passed" in result.stdout, (result.stdout, result.stderr)
    assert "ResourceWarning:" not in result.stderr, result.stderr
    report = json.loads(report_path.read_bytes())
    expected_sources = {
        str(path.relative_to(SOURCE))
        for root in ("tools", "tests")
        for path in (SOURCE / root).rglob("*.py")
    }
    assert set(report["files"]) == expected_sources
    assert (
        sum(
            report["files"][path]["summary"]["missing_lines"]
            for path in expected_sources
            if path.startswith("tests/")
        )
        > 0
    )
    assert report["totals"]["percent_covered"] < 100

    role = next(
        item for item in configured_roles(SOURCE) if item.name == "infrastructure_tests_coverage"
    )
    command = list(role.command)
    command[command.index("--data-file") + 1] = str(data_path)
    recorded = subprocess.run(
        command, cwd=SOURCE, capture_output=True, text=True, timeout=CHILD_SECONDS
    )
    assert recorded.returncode == 2, (recorded.stdout, recorded.stderr)
    assert "is less than fail-under=100" in recorded.stdout, (recorded.stdout, recorded.stderr)
    reported = {line.split()[0] for line in recorded.stdout.splitlines() if line.strip()}
    assert expected_sources <= reported
