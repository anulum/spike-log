# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Hold every target to its first inputs, to changed ones and to arbitrary bytes."""

from __future__ import annotations

import json
import re
import tracemalloc
from typing import Final

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from tests.conftest import SOURCE
from tests.fuzz.seeds import seeds
from tests.fuzz.targets import Target, targets

NAMES: Final[tuple[str, ...]] = tuple(
    yaml.safe_load((SOURCE / ".github/workflows/fuzz.yml").read_bytes())["jobs"]["targets"][
        "strategy"
    ]["matrix"]["target"]
)
"""The targets that the hosted run reads."""

_VALUES: Final = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | st.text(max_size=8),
    lambda inner: (
        st.lists(inner, max_size=3) | st.dictionaries(st.text(max_size=8), inner, max_size=3)
    ),
    max_leaves=4,
)


@pytest.fixture(scope="module")
def inputs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[bytes]]:
    """Return the first inputs of every target."""
    return seeds(tmp_path_factory.mktemp("seeds"))


@pytest.fixture(scope="module")
def readers(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Target]:
    """Return every target by its name."""
    return targets(tmp_path_factory.mktemp("targets"))


def _with_other_bytes(draw: st.DrawFn, data: bytes) -> bytes:
    """Replace one piece of an input with drawn bytes."""
    start = draw(st.integers(0, len(data)))
    stop = draw(st.integers(start, min(len(data), start + 16)))
    return data[:start] + draw(st.binary(max_size=16)) + data[stop:]


def _with_another_member(draw: st.DrawFn, data: bytes) -> bytes:
    """Replace, remove or add one value at a drawn depth of a JSON document."""
    document = json.loads(data)
    holder = document
    while True:
        keys = list(holder) if isinstance(holder, dict) else list(range(len(holder)))
        key = draw(st.sampled_from(keys)) if keys else None
        if key is None or not isinstance(holder[key], dict | list) or draw(st.booleans()):
            break
        holder = holder[key]
    change = draw(st.sampled_from(("replace", "remove", "add")))
    if change == "add" or key is None:
        value = draw(_VALUES)
        if isinstance(holder, dict):
            holder[draw(st.text(max_size=8))] = value
        else:
            holder.append(value)
    elif change == "remove":
        del holder[key]
    else:
        holder[key] = draw(_VALUES)
    return json.dumps(document).encode()


@st.composite
def _changed(draw: st.DrawFn, written: list[bytes]) -> bytes:
    """Draw arbitrary bytes, or a first input with one change."""
    data = draw(st.sampled_from([b"", *written]))
    if not data:
        return draw(st.binary(max_size=256))
    if data.startswith(b"{") and b"\n{" not in data and draw(st.booleans()):
        return _with_another_member(draw, data)
    return _with_other_bytes(draw, data)


def test_every_list_of_the_targets_names_the_same_ones(
    inputs: dict[str, list[bytes]], readers: dict[str, Target]
) -> None:
    """The workflow, the make variable, the first inputs and the functions agree."""
    makefile = (SOURCE / "Makefile").read_text(encoding="utf-8")
    (variable,) = re.findall(r"^FUZZ_TARGETS \?= (.+)$", makefile, re.MULTILINE)
    assert list(NAMES) == variable.split() == sorted(readers) == sorted(inputs)


def test_the_first_inputs_stay_small(inputs: dict[str, list[bytes]]) -> None:
    """The inputs that a run writes for all targets take less than 200 kB together."""
    assert sum(len(data) for written in inputs.values() for data in written) < 200_000


@pytest.mark.parametrize("name", NAMES)
def test_a_target_admits_what_the_encoders_wrote(
    name: str, inputs: dict[str, list[bytes]], readers: dict[str, Target]
) -> None:
    """Every first input passes its reader and the comparison that follows."""
    assert [readers[name](data) for data in inputs[name]] == [True] * len(inputs[name])


@pytest.mark.parametrize("data", [b"{", bytes(8)])
@pytest.mark.parametrize("name", NAMES)
def test_a_target_reports_a_refusal(name: str, data: bytes, readers: dict[str, Target]) -> None:
    """A cut input, and one whose payload has no whole record, are refused."""
    assert not readers[name](data)


@pytest.mark.parametrize("name", NAMES)
def test_a_target_meets_no_undocumented_exception(
    name: str, inputs: dict[str, list[bytes]], readers: dict[str, Target]
) -> None:
    """Arbitrary bytes and changed inputs are refused as documented, or read as they stand."""

    @given(data=_changed(inputs[name]))
    def hold(data: bytes) -> None:
        """Hand one drawn input to the target."""
        readers[name](data)

    hold()


@pytest.mark.parametrize("name", NAMES)
def test_a_target_takes_memory_in_proportion_to_its_limits(
    name: str, readers: dict[str, Target]
) -> None:
    """Inputs of 64 KiB, the limit of a document, and of 1 MiB take at most 32 MiB."""
    peaks = {}
    for size in (1 << 16, 1 << 20):
        for unit in (b"[", b'"', b"9", b" ", b"\n", b"[],", b"\x00", b"\xff"):
            data = (unit * size)[:size]
            tracemalloc.start()
            try:
                readers[name](data)
                peaks[size, unit] = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
    assert max(peaks.values()) < 1 << 25, peaks
