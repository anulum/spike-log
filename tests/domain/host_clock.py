# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Wait for a usable NTP reply of the host before a test launches on it.

Toolkit reads the last reply of ``systemd-timesyncd`` itself. It rightly refuses a launch when the
host ignored that reply, and the next one comes a whole poll interval later, up to 34 minutes. A
test that launches in between would fail although nothing it checks is wrong. This module looks at
the same reply first and waits for the next one; the refusal itself stays Toolkit's.
"""

from __future__ import annotations

import itertools
import subprocess
import time
from collections.abc import Iterator
from typing import Final

from tests.conftest import CHILD_SECONDS

_GET_PROPERTY: Final = (
    "/usr/bin/busctl",
    "--system",
    "get-property",
    "org.freedesktop.timesync1",
    "/org/freedesktop/timesync1",
    "org.freedesktop.timesync1.Manager",
)
_REPLY_FORM: Final = "(uuuuittayttttbtt)"
_ERA_END_US: Final = 2_085_978_496_000_000
_MARGIN_SECONDS: Final = 60
_PAUSE_SECONDS: Final = 5


class HostClockError(Exception):
    """The host had no usable NTP reply within one poll interval."""


def reply_problem(reply: str) -> str | None:
    """Return why Toolkit refuses a launch on this reply, or None when it is usable.

    Parameters
    ----------
    reply : str
        The property ``NTPMessage`` as ``busctl`` prints it.

    Returns
    -------
    str or None
        The first condition of Toolkit's estimate that the reply does not meet.
    """
    tokens = reply.split()
    if len(tokens) != 20 or tokens[0] != _REPLY_FORM:
        return "timesyncd gives no reply of the known form"
    leap, version, mode, stratum = map(int, tokens[1:5])
    conditions = (
        (tokens[18] != "0", "no reply has arrived yet"),
        (tokens[17] == "false", "timesyncd ignored the last reply"),
        (leap <= 2, "the server's clock is not synchronised"),
        (version in (3, 4) and mode == 4, "the reply is not one of an NTP server"),
        (1 <= stratum < 16, "the stratum is outside 1 to 15"),
        (int(tokens[6]) < 32_768_000_000, "the root delay is negative"),
        (int(tokens[7]) <= 65_535_999_984, "the root dispersion is beyond its range"),
        (
            all(int(moment) < _ERA_END_US for moment in tokens[13:17]),
            "a time is beyond the present NTP era",
        ),
    )
    return next((problem for holds, problem in conditions if not holds), None)


def keep_waiting(reply: str, waited: float, limit: float) -> bool:
    """Decide whether to look again after this reply.

    Parameters
    ----------
    reply : str
        The last reply.
    waited : float
        Seconds since the first look.
    limit : float
        Seconds after which the wait is in vain.

    Returns
    -------
    bool
        False when the reply is usable, True while it is not and time is left.

    Raises
    ------
    HostClockError
        The reply is unusable and the limit has passed.
    """
    problem = reply_problem(reply)
    if problem is None:
        return False
    if waited >= limit:
        raise HostClockError(
            f"The host had no usable NTP reply within {limit:.0f} seconds: {problem}."
        )
    return True


def first_usable_reply(replies: Iterator[str], limit: float, pause: float) -> str:
    """Take replies one after another, with a pause between them, until one is usable.

    Parameters
    ----------
    replies : iterator of str
        The replies, read one at a time and only when they are needed.
    limit : float
        Seconds after which the wait is in vain.
    pause : float
        Seconds between two looks.

    Returns
    -------
    str
        The first usable reply.

    Raises
    ------
    HostClockError
        No usable reply came before the limit.
    """
    started = time.monotonic()
    while keep_waiting(reply := next(replies), time.monotonic() - started, limit):
        time.sleep(pause)
    return reply


def await_usable_reply() -> str:
    """Wait for a usable reply of this host, at most one of its poll intervals and a minute.

    Returns
    -------
    str
        The usable reply.

    Raises
    ------
    HostClockError
        No usable reply came in that time.
    """
    limit = int(_property("PollIntervalUSec").split()[1]) / 1_000_000 + _MARGIN_SECONDS
    replies = map(_property, itertools.repeat("NTPMessage"))
    return first_usable_reply(replies, limit, _PAUSE_SECONDS)


def _property(name: str) -> str:
    """Read one property of the host's timesyncd."""
    command = [*_GET_PROPERTY, name]
    return subprocess.run(
        command, capture_output=True, check=True, text=True, timeout=CHILD_SECONDS
    ).stdout
