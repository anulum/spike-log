# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Pytest plugin that records one CI shard's executed modules and their durations.

Loaded with ``-p ci_shard_timings``. When ``SPIKE_LOG_SHARD_REPORT`` names a file, the
controlling process sums the setup, call and teardown time of every reported test
per module and writes ``{"schema", "durations"}`` there at the end of the session.
Under pytest-xdist the workers stay silent; the controller receives every report.
The report is scheduling evidence for ``ci_test_shards.py record``; it selects nothing.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

REPORT_ENVIRONMENT = "SPIKE_LOG_SHARD_REPORT"
"""Environment variable naming the report destination."""

REPORT_SCHEMA = "spike_log.ci-shard-report.v1"
"""Schema identifier of the report, read by ``ci_test_shards.py record``."""


class ShardTimings:
    """Accumulate test durations per module and write them at session end."""

    def __init__(self, destination: Path) -> None:
        """Create an empty record bound to one destination.

        Parameters
        ----------
        destination : Path
            Report file written when the session finishes.
        """
        self.destination = destination
        self.seconds: dict[str, float] = {}

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Add one phase's duration to its module.

        Parameters
        ----------
        report : pytest.TestReport
            Setup, call or teardown report of one test.
        """
        module = report.nodeid.split("::", 1)[0]
        self.seconds[module] = self.seconds.get(module, 0.0) + report.duration

    def pytest_sessionfinish(self) -> None:
        """Write the executed modules and their summed seconds."""
        self.destination.parent.mkdir(parents=True, exist_ok=True)
        durations = {name: round(value, 3) for name, value in sorted(self.seconds.items())}
        self.destination.write_text(
            json.dumps({"schema": REPORT_SCHEMA, "durations": durations}, indent=2) + "\n",
            encoding="utf-8",
        )


def pytest_configure(config: pytest.Config) -> None:
    """Register the recorder in the controlling process when a destination is set.

    Parameters
    ----------
    config : pytest.Config
        The session configuration; xdist workers carry ``workerinput``.
    """
    destination = os.environ.get(REPORT_ENVIRONMENT)
    if destination and not hasattr(config, "workerinput"):
        config.pluginmanager.register(ShardTimings(Path(destination)), "spike-log-shard-timings")
