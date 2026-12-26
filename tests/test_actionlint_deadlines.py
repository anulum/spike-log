# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Exercise actual adapter cleanup deadlines and producer-open interruption."""

import subprocess
from pathlib import Path

import pytest

from local_scaffold.dependencies import native_tool
from tests.conftest import CHILD_SECONDS, SOURCE, snapshots, source_python, traced_lines
from tests.test_atomic_publication import actual_strace as actual_strace

#: Seconds that the check may take in all. Git and Actionlint have to end within them on a busy
#: machine as well; the delay of one second more then uses them up in the cleanup.
BUDGET_SECONDS = 40


@pytest.mark.parametrize("stage,call", [("setup-reaping", "kill"), ("view-cleanup", "unlinkat")])
def test_actual_inclusive_adapter_cleanup(
    root: Path, tmp_path: Path, actual_strace: Path, stage: str, call: str
) -> None:
    """Native successful children cannot erase an expired inclusive adapter budget."""
    before = snapshots(root)
    trace = tmp_path / (stage + ".native-trace")
    program = """import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from local_scaffold.actionlint_view import analyse
from local_scaffold.reports import Fault
try:
    analyse(Path(sys.argv[2]),float(sys.argv[3]))
except Fault as fault:
    print(fault.code)
    sys.exit(fault.exit_code)
raise AssertionError('Actual delayed cleanup exceeded the inclusive deadline')
"""
    argv = [
        str(actual_strace),
        "-f",
        "--kill-on-exit",
        "--seccomp-bpf",
        "-s",
        "4096",
        "-o",
        str(trace),
        "-e",
        "trace=kill,unlinkat,execve,exit_group",
        "-e",
        f"inject={call}:delay_enter={BUDGET_SECONDS + 1}s:when=1",
        *source_python("-B", "-c", program, str(SOURCE / "tools"), str(root), str(BUDGET_SECONDS)),
    ]
    result = subprocess.run(argv, cwd=SOURCE, capture_output=True, timeout=CHILD_SECONDS)
    assert result.returncode == 3 and result.stdout == b"tool_timeout\n", (
        result.stdout,
        result.stderr,
    )
    assert not result.stderr
    raw = trace.read_bytes()
    assert b"DELAYED" in raw and b"exit_group(0)" in raw
    if stage == "view-cleanup":
        lines = traced_lines(trace)
        producer = str(native_tool("actionlint"))
        executions = [line for line in lines if "execve(" in line and producer in line]
        assert len(executions) == 1
        pid = executions[0].split()[0]
        assert any(line.split() == [pid, "+++", "exited", "with", "0", "+++"] for line in lines)
    assert not list((root / ".tool-cache").glob("actionlint-view-*"))
    assert snapshots(root) == before


def test_actual_fixed_main_interrupt_at_producer_open(actual_strace: Path, tmp_path: Path) -> None:
    """Deliver real SIGTERM at the fixed producer's kernel open and retain its trace."""
    producer = native_tool("actionlint")
    trace = tmp_path / "producer-open.native-trace"
    program = """import sys
sys.path.insert(0,sys.argv[1])
from local_scaffold.actionlint_view import main
sys.exit(main())
"""
    argv = [
        str(actual_strace),
        "-f",
        "--kill-on-exit",
        "-yy",
        "-s",
        "4096",
        "-o",
        str(trace),
        "-P",
        str(producer.parent),
        "-e",
        "trace=openat",
        "-e",
        "inject=openat:signal=SIGTERM:when=1",
        *source_python("-B", "-c", program, str(SOURCE / "tools")),
    ]
    workflows = SOURCE / ".github/workflows"
    before = {path.name: path.read_bytes() for path in workflows.iterdir()}
    result = subprocess.run(argv, cwd=SOURCE, capture_output=True, timeout=CHILD_SECONDS)
    assert result.returncode == 3 and not result.stdout and result.stderr == b"interrupted\n"
    lines = traced_lines(trace)
    opens = [line for line in lines if "openat(" in line]
    assert len(opens) == 1
    assert f'<{producer.parent}>, "{producer.name}"' in opens[0]
    pid = opens[0].split()[0]
    assert "O_NOFOLLOW" in opens[0] and "O_CLOEXEC" in opens[0]
    assert any(
        line.startswith(pid + " ") and "SIGTERM" in line and "SI_KERNEL" in line for line in lines
    )
    assert any(line.split() == [pid, "+++", "exited", "with", "3", "+++"] for line in lines)
    assert {path.name: path.read_bytes() for path in workflows.iterdir()} == before
