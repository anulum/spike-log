# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Check which replies of timesyncd end the wait before a launch and what a vain wait says."""

from __future__ import annotations

import re
import time

import pytest

from tests.domain.host_clock import (
    HostClockError,
    await_usable_reply,
    first_usable_reply,
    keep_waiting,
    reply_problem,
)

RECORDED = (
    "(uuuuittayttttbtt) 0 4 4 2 -25 7095 549 4 29 88 99 4 1797990793727829 "
    "1797990793745745 1797990793745844 1797990793760779 false 869 4257\n"
)
"""A usable reply as ``busctl`` printed it on 2026-12-23."""


def _with(position: int, token: str) -> str:
    """Return the recorded reply with one of its tokens replaced."""
    tokens = RECORDED.split()
    tokens[position] = token
    return " ".join(tokens) + "\n"


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        (RECORDED, None),
        ("", "timesyncd gives no reply of the known form"),
        (_with(0, "(uuuu)"), "timesyncd gives no reply of the known form"),
        (_with(18, "0"), "no reply has arrived yet"),
        (_with(17, "true"), "timesyncd ignored the last reply"),
        (_with(1, "2"), None),
        (_with(1, "3"), "the server's clock is not synchronised"),
        (_with(2, "3"), None),
        (_with(2, "2"), "the reply is not one of an NTP server"),
        (_with(3, "5"), "the reply is not one of an NTP server"),
        (_with(4, "1"), None),
        (_with(4, "15"), None),
        (_with(4, "0"), "the stratum is outside 1 to 15"),
        (_with(4, "16"), "the stratum is outside 1 to 15"),
        (_with(6, "32767999999"), None),
        (_with(6, "32768000000"), "the root delay is negative"),
        (_with(7, "65535999984"), None),
        (_with(7, "65535999985"), "the root dispersion is beyond its range"),
        (_with(13, "2085978495999999"), None),
        (_with(13, "2085978496000000"), "a time is beyond the present NTP era"),
        (_with(16, "2085978496000000"), "a time is beyond the present NTP era"),
    ],
)
def test_a_reply_is_usable_or_names_its_problem(reply: str, problem: str | None) -> None:
    """Name the condition under which Toolkit refuses a launch, at both sides of each bound."""
    assert reply_problem(reply) == problem


@pytest.mark.parametrize("waited", [0.0, 9.9, 10.0, 11.0])
def test_a_usable_reply_ends_the_wait_even_at_the_last_look(waited: float) -> None:
    """Use a reply whenever it comes, also when the limit has just passed."""
    assert not keep_waiting(RECORDED, waited, 10.0)


def test_an_ignored_reply_is_waited_out_until_the_limit() -> None:
    """Wait while time is left, then fail with the limit and the reason in plain words."""
    ignored = _with(17, "true")
    assert keep_waiting(ignored, 0.0, 2108.0)
    assert keep_waiting(ignored, 2107.9, 2108.0)
    sentence = (
        "The host had no usable NTP reply within 2108 seconds: timesyncd ignored the last reply."
    )
    with pytest.raises(HostClockError, match="^" + re.escape(sentence) + "$"):
        keep_waiting(ignored, 2108.0, 2108.0)


def test_the_wait_pauses_after_each_ignored_reply_and_returns_the_first_usable_one() -> None:
    """Look again after a pause, and leave the replies behind the usable one unread."""
    ignored, later = _with(17, "true"), _with(18, "870")
    replies = iter([ignored, ignored, RECORDED, later])
    started = time.monotonic()
    assert first_usable_reply(replies, limit=60.0, pause=0.05) == RECORDED
    assert time.monotonic() - started >= 0.1
    assert next(replies) == later


def test_a_wait_without_a_usable_reply_ends_at_its_limit() -> None:
    """Stop at the first look after the limit instead of waiting for ever."""
    replies = iter([_with(18, "0")] * 3)
    with pytest.raises(HostClockError, match="within 0 seconds: no reply has arrived yet"):
        first_usable_reply(replies, limit=0.0, pause=0.05)
    assert len(list(replies)) == 2


def test_the_wait_returns_a_usable_reply_of_this_host() -> None:
    """Read the host's own timesyncd, as a launch does right afterwards."""
    assert reply_problem(await_usable_reply()) is None
