# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — exact replay scheduling

"""Calculate absolute signed offsets for a verified logical replay."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fractions import Fraction
from math import ceil
from typing import Literal

from .replay import TimedReplay

type ReplayMode = Literal["immediate", "native", "scaled"]

_NANOSECONDS = 1_000_000_000


@dataclass(frozen=True, slots=True)
class DeliveryRequest:
    """Select the timing of a finite local replay.

    Attributes
    ----------
    mode : ReplayMode
        Immediate, native modelled seconds or exact rational scaled time.
    max_schedule_ns : int
        Inclusive positive-offset limit before any output is opened.
    time_scale : Fraction
        Exact positive duration multiplier. Immediate and native require one.
    """

    mode: ReplayMode
    max_schedule_ns: int
    time_scale: Fraction = Fraction(1)

    def __post_init__(self) -> None:
        """Validate the selected mode and exact numeric inputs."""
        if self.mode not in ("immediate", "native", "scaled"):
            raise ValueError("unknown replay delivery mode")
        if type(self.max_schedule_ns) is not int or self.max_schedule_ns < 0:
            raise ValueError("replay schedule needs a nonnegative nanosecond budget")
        if type(self.time_scale) is not Fraction or self.time_scale <= 0:
            raise ValueError("replay duration scale must be a positive exact fraction")
        if self.mode != "scaled" and self.time_scale != 1:
            raise ValueError("only scaled replay accepts a duration multiplier other than one")


@dataclass(frozen=True, slots=True)
class ReplaySchedule:
    """Keep exact admitted model ticks and their conversion to nanoseconds.

    Attributes
    ----------
    origin_tick : int
        Selected original coordinate of modelled time zero.
    ns_per_tick : Fraction
        Exact nanosecond duration of one source tick.
    """

    origin_tick: int
    ns_per_tick: Fraction

    def offset_ns(self, tick: int) -> int:
        """Round the signed absolute target up to the next representable nanosecond."""
        return ceil((tick - self.origin_tick) * self.ns_per_tick)


def _coordinate(value: object, *, signed: bool) -> int:
    """Require the exact earlier decimal coordinate within its wire width."""
    if not isinstance(value, str) or len(value) > 20 or not re.fullmatch(r"0|-?[1-9][0-9]*", value):
        raise ValueError("invalid replay timebase coordinate")
    number = int(value)
    lower, upper = (-(1 << 63), (1 << 63) - 1) if signed else (1, (1 << 64) - 1)
    if not lower <= number <= upper:
        raise ValueError("replay timebase coordinate is outside its wire range")
    return number


def schedule_replay(replay: TimedReplay, request: DeliveryRequest) -> ReplaySchedule:
    """Build a schedule and check its maximum requested wait before delivery.

    Parameters
    ----------
    replay : TimedReplay
        The validated native replay and its earlier source header.
    request : DeliveryRequest
        Local delivery mode, exact multiplier and maximum requested span.

    Returns
    -------
    ReplaySchedule
        Ordered offset conversion. Negative offsets are already due at start.
        Ordinal-source captures can be replayed immediately.

    Raises
    ------
    ValueError
        The recorded timebase does not support the requested mode or the wait
        would exceed the selected budget.
    """
    if request.mode == "immediate":
        return ReplaySchedule(0, Fraction(0))
    timebase = json.loads(replay.header).get("timebase")
    if not isinstance(timebase, dict) or timebase.get("source_unit") != "modeled_time_step":
        raise ValueError("timed delivery requires the selected modelled-seconds timebase")
    origin = _coordinate(timebase.get("origin_ticks"), signed=True)
    rate = _coordinate(timebase.get("ticks_per_second"), signed=False)
    schedule = ReplaySchedule(origin, request.time_scale * Fraction(_NANOSECONDS, rate))
    maximum = replay.maximum_tick
    if maximum is not None and schedule.offset_ns(maximum) > request.max_schedule_ns:
        raise ValueError("requested replay wait exceeds its nanosecond budget")
    return schedule
