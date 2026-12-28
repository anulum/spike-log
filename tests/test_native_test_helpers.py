# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance
"""Exercise the shared helpers that stop, await and require native test children."""

import os
import select
import signal
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

from tests.conftest import (
    CHILD_SECONDS,
    SOURCE,
    close_descriptor,
    poll_until,
    require_native,
    restore,
    stop,
    traced_calls,
)

SLEEPER = [sys.executable, "-c", "import time; time.sleep(60)"]
"""A control child that runs until it is killed."""
INTERLEAVED = b"""\
1982373 execve("/bin/sh", ["/bin/sh"], 0x7fffab3c7d98 /* 48 vars */) = 0
1982375 execve("/usr/bin/true", ["/usr/bin/true"], 0x56749e762e88 /* 48 vars */ <unfinished ...>
1982374 execve("/usr/bin/git", ["/usr/bin/git"], 0x56749e762e88 /* 48 vars */ <unfinished ...>
1982375 <... execve resumed>)           = 0
1982375 +++ exited with 0 +++
1982374 <... execve resumed>)           = 0
1982373 wait4(-1,  <unfinished ...>
1982380 <... read resumed>"", 1)            = 0
"""
"""Lines in the form of strace 6.8, shortened: two children start together, the last call runs."""
PADDED = b"""\
9874  execve("/usr/bin/true", ["/usr/bin/true"], 0x58bf7479ed18 /* 47 vars */ <unfinished ...>
7     +++ exited with 0 +++
9874  <... execve resumed>) = 0
9874  +++ exited with 0 +++
12345 +++ exited with 0 +++
"""
"""Lines in the form of strace 6.8: a process number takes at least five characters."""


def process_state(pid: int) -> str:
    """Return a live process's one-letter kernel state from /proc."""
    return (Path("/proc") / str(pid) / "stat").read_text().rsplit(") ", 1)[1].split()[0]


def test_stop_only_reaps_a_child_that_already_exited() -> None:
    """A child that has exited is reaped without a signal."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait(timeout=CHILD_SECONDS)
    stop(child)
    assert child.returncode == 0


def test_stop_kills_a_running_child() -> None:
    """A running child is killed and reaped."""
    child = subprocess.Popen(SLEEPER)
    stop(child)
    assert child.returncode == -signal.SIGKILL


def test_stop_kills_the_whole_process_group() -> None:
    """A child in its own session is killed together with the processes of its group."""
    # Both sleep longer than the limit below; otherwise an ordinary end would look like a kill.
    seconds = 5 * CHILD_SECONDS
    program = (
        "import subprocess, sys;"
        f"subprocess.Popen([sys.executable, '-c', 'import time; time.sleep({seconds})']);"
        "print('started', flush=True);"
        f"import time; time.sleep({seconds})"
    )
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb") as output:
        with os.fdopen(writer, "wb") as given:
            child = subprocess.Popen(
                [sys.executable, "-c", program], stdout=given, start_new_session=True
            )
        assert output.readline() == b"started\n"
        stop(child, group=True, timeout=None)
        assert child.returncode == -signal.SIGKILL
        # The grandchild holds the pipe too, so its end proves the whole group was killed.
        assert select.select([output], [], [], CHILD_SECONDS)[0] and output.read() == b""


def test_stop_closes_the_pipes_of_the_child() -> None:
    """No pipe of the child stays open, neither read to its end nor abandoned."""
    child = subprocess.Popen(SLEEPER, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stop(child)
    assert child.stdout is not None and child.stdout.closed
    assert child.stderr is not None and child.stderr.closed


def test_stop_continues_a_stopped_tracee_before_the_kill() -> None:
    """A stopped process named for resumption is continued before its controller is killed."""
    tracee = subprocess.Popen(SLEEPER)
    try:
        os.kill(tracee.pid, signal.SIGSTOP)
        poll_until(
            lambda: process_state(tracee.pid) == "T",
            "The tracee did not stop.",
            seconds=CHILD_SECONDS,
        )
        controller = subprocess.Popen(SLEEPER)
        stop(controller, resume=tracee.pid)
        assert controller.returncode == -signal.SIGKILL
        poll_until(
            lambda: process_state(tracee.pid) != "T",
            "The tracee was not continued.",
            seconds=CHILD_SECONDS,
        )
    finally:
        stop(tracee, resume=tracee.pid)


def test_stop_ignores_a_tracee_that_has_already_ended() -> None:
    """A process named for resumption that has already ended does not prevent the kill."""
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait(timeout=CHILD_SECONDS)
    controller = subprocess.Popen(SLEEPER)
    stop(controller, resume=ended.pid)
    assert controller.returncode == -signal.SIGKILL


def test_restore_leaves_the_original_when_nothing_is_held(tmp_path: Path) -> None:
    """Without a held original the current file stays as it is."""
    original = tmp_path / "original"
    original.write_bytes(b"current")
    restore(tmp_path / "held", original)
    assert original.read_bytes() == b"current"


def test_restore_moves_a_held_original_back(tmp_path: Path) -> None:
    """A held original returns to its own path."""
    held = tmp_path / "held"
    held.write_bytes(b"original")
    original = tmp_path / "original"
    restore(held, original)
    assert original.read_bytes() == b"original" and not held.exists()


def test_restore_replaces_what_took_the_original_place(tmp_path: Path) -> None:
    """A link the test put in the original's place is removed before the original returns."""
    held = tmp_path / "held"
    held.mkdir()
    (held / "kept").write_bytes(b"kept")
    original = tmp_path / "original"
    original.symlink_to(held, target_is_directory=True)
    restore(held, original, replace=True)
    assert not original.is_symlink() and (original / "kept").read_bytes() == b"kept"
    assert not held.exists()


def test_close_descriptor_closes_a_pipe_end_still_held() -> None:
    """A held pipe end is closed, so the reader sees end of file."""
    reader, writer = os.pipe()
    try:
        close_descriptor(writer)
        assert os.read(reader, 1) == b""
    finally:
        os.close(reader)


def test_close_descriptor_skips_a_pipe_end_already_cleared() -> None:
    """A descriptor the test already closed and cleared is left alone."""
    close_descriptor(None)


def test_poll_until_returns_once_the_step_completes() -> None:
    """The step is repeated until it reports completion."""
    calls: list[int] = []

    def third_call() -> bool:
        """Complete on the third observation."""
        calls.append(len(calls))
        return len(calls) == 3

    poll_until(third_call, "The step never completed.", seconds=CHILD_SECONDS)
    assert calls == [0, 1, 2]


def test_poll_until_fails_with_its_message_at_the_deadline() -> None:
    """A step that never completes fails with the stated message."""
    with pytest.raises(AssertionError, match="^The awaited native event was not observed[.]$"):
        poll_until(lambda: False, "The awaited native event was not observed.", seconds=0.05)


def test_require_native_returns_a_present_fixture(tmp_path: Path) -> None:
    """A present fixture is returned unchanged."""
    fixture = tmp_path / "native-tool"
    fixture.write_bytes(b"")
    assert require_native(fixture, "The fixture is unavailable.") == fixture


def test_require_native_ends_the_run_for_an_absent_fixture(tmp_path: Path) -> None:
    """An absent fixture ends the whole run with exit 3 and the stated reason."""
    with pytest.raises(pytest.exit.Exception) as ended:
        require_native(tmp_path / "absent-tool", "Required native fixture is unavailable.")
    assert ended.value.returncode == 3
    assert ended.value.msg == "Required native fixture is unavailable."


def test_traced_calls_join_what_another_process_interrupted(tmp_path: Path) -> None:
    """A call that strace split has its result on its own line; one that still runs has none."""
    trace = tmp_path / "interleaved.trace"
    assert traced_calls(trace) == []
    trace.write_bytes(INTERLEAVED)
    lines = traced_calls(trace)
    assert [line.split()[0] for line in lines] == [
        b"1982373",
        b"1982375",
        b"1982374",
        b"1982375",
        b"1982373",
        b"1982380",
    ]
    assert lines[1].endswith(b"/* 48 vars */)           = 0")
    assert b'"/usr/bin/git"' in lines[2] and lines[2].endswith(b"/* 48 vars */)           = 0")
    assert lines[3] == b"1982375 +++ exited with 0 +++"
    assert lines[4] == b"1982373 wait4(-1,  <unfinished ...>"
    assert lines[5] == b'1982380 <... read resumed>"", 1)            = 0'


def test_traced_calls_write_one_space_behind_a_short_process_number(tmp_path: Path) -> None:
    """Strace fills a number of fewer than five digits up; the lines read the same on every machine."""
    trace = tmp_path / "padded.trace"
    trace.write_bytes(PADDED)
    assert traced_calls(trace) == [
        b'9874 execve("/usr/bin/true", ["/usr/bin/true"], 0x58bf7479ed18 /* 47 vars */) = 0',
        b"7 +++ exited with 0 +++",
        b"9874 +++ exited with 0 +++",
        b"12345 +++ exited with 0 +++",
    ]


@pytest.mark.parametrize("category", [UserWarning, DeprecationWarning, ResourceWarning])
def test_a_warning_fails_the_test_that_causes_it(category: type[Warning]) -> None:
    """A deprecated call or a file left open is an error here, not a line at the end."""
    with pytest.raises(category, match="planted"):
        warnings.warn("planted", category, stacklevel=1)


CHILD_HANDLER = "import signal;print(signal.getsignal(signal.SIGINT) is signal.default_int_handler)"


def test_a_child_starts_with_the_default_interrupt_handler() -> None:
    """A child of a test can be interrupted, whatever the caller of the suite does with the signal."""
    child = subprocess.run(
        [sys.executable, "-I", "-c", CHILD_HANDLER],
        capture_output=True,
        check=True,
        timeout=CHILD_SECONDS,
    )
    assert child.stdout == b"True\n"


@pytest.mark.parametrize("option", ["--default-signal=INT", "--ignore-signal=INT"])
def test_the_suite_does_not_pass_on_an_ignored_interrupt(option: str, tmp_path: Path) -> None:
    """A shell starts a background command with SIGINT ignored; the interruption tests still run."""
    name = test_a_child_starts_with_the_default_interrupt_handler.__name__
    suite = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    nested = subprocess.run(
        ["env", option, *suite, f"--basetemp={tmp_path / 'nested'}", f"{Path(__file__)}::{name}"],
        cwd=SOURCE,
        capture_output=True,
        check=False,
        timeout=CHILD_SECONDS,
    )
    assert nested.returncode == 0, (nested.stdout, nested.stderr)
