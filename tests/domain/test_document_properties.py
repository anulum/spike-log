# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Hold the readers of selections, plans and simulator evidence to generated documents."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Final

import pytest
from evidence_manifest_toolkit import BlobRef, EmtError, Limits, canonicalize_json
from evidence_manifest_toolkit.offline import OfflineStore
from hypothesis import example, given, settings
from hypothesis import strategies as st

from spike_log import DvsGeometry
from spike_log.container.capture_window import CaptureProjection, CaptureWindow
from spike_log.container.framing import Preamble
from spike_log.container.manifest import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from spike_log.container.native import DvsSelection, LogicalSelection, NativeSelection
from spike_log.container.selection_wire import decode_selection, selection_bytes
from spike_log.container.sim_capture import prepare_capture
from spike_log.container.slice_plan import LogicalChannels, SlicePlan, decode_slice_plan
from spike_log.container_schema import CONTAINER_SCHEMA_ID
from spike_log.dvs_columns import DeclaredOrder
from tests.domain.simulation_capture_inputs import (
    LAYOUTS,
    LIMITS,
    WIRE,
    Document,
    Layout,
    retained_capture,
)

_LIMITS: Final = Limits(1 << 16, 1 << 16, 1 << 18, 64, 32, 64)
_ORDERS: Final[tuple[DeclaredOrder, ...]] = ("per_stream_nondecreasing", "explicit_unsorted")
_ROLES: Final = (
    "timebase",
    "law",
    "limits",
    "raw",
    "plan",
    "execute",
    "observation",
    "receipt",
    "header",
)
_DIGESTS: Final = st.integers(0, (1 << 256) - 1).map(lambda value: f"sha256:{value:064x}")
_LENGTHS: Final = st.integers(0, (1 << 63) - 1).map(str)
_STREAMS: Final = st.integers(0, (1 << 16) - 1)
_UNITS: Final = st.lists(st.integers(0, (1 << 64) - 1), min_size=1, max_size=4, unique=True)
_COUNTS: Final = st.integers(0, (1 << 64) - 1)
_REFERENCES: Final = st.builds(
    BlobRef, _DIGESTS, _LENGTHS, st.just("application/octet-stream"), st.just("raw_bytes")
)
_JSON: Final = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(-(1 << 70), 1 << 70)
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=6)
    | st.sampled_from(("0", "-1", "00", "-0", "+1", " 1", "dvs", "logical", "9" * 25)),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(st.text(max_size=6), inner),
    max_leaves=5,
)


@st.composite
def _selections(draw: st.DrawFn) -> NativeSelection:
    """Draw a selection with both kinds of streams, bounds and capture contexts."""
    order = draw(st.sampled_from(_ORDERS))
    window = st.builds(CaptureWindow, _REFERENCES, _REFERENCES, _REFERENCES, _REFERENCES, _COUNTS)
    projection = st.builds(CaptureProjection, _REFERENCES, _REFERENCES, _REFERENCES, _COUNTS)
    extents = st.integers(1, 1 << 16)
    sensors = st.builds(
        DvsSelection,
        _STREAMS,
        st.builds(DvsGeometry, extents, extents),
        st.sampled_from(("minus_plus", "zero_one")),
    )
    populations = st.builds(LogicalSelection, _STREAMS, _UNITS.map(tuple), st.integers(1, 1 << 80))
    return NativeSelection(
        Preamble(b"[]", b"{}", b"{}", _canonical({"declared_order": order})),
        tuple(draw(st.lists(sensors | populations, max_size=4))),
        order,
        draw(st.none() | window),
        draw(st.none() | projection),
    )


@st.composite
def _plans(draw: st.DrawFn) -> SlicePlan:
    """Draw a slice request with the streams and units it keeps."""
    ticks = st.integers(-(1 << 63), (1 << 63) - 1)
    start, stop = sorted(draw(st.lists(ticks, min_size=2, max_size=2, unique=True)))
    streams = sorted(draw(st.lists(_STREAMS, min_size=1, max_size=4, unique=True)))
    kept = [stream for stream in streams if draw(st.booleans())]
    return SlicePlan(
        BlobRef(
            draw(_DIGESTS), draw(_LENGTHS), CONTAINER_MEDIA_TYPE, "raw_bytes", CONTAINER_SCHEMA_ID
        ),
        BlobRef(
            draw(_DIGESTS), draw(_LENGTHS), "application/json", "jcs_content", MANIFEST_SCHEMA_ID
        ),
        start,
        stop,
        tuple(streams),
        draw(_REFERENCES),
        tuple(LogicalChannels(stream, tuple(sorted(draw(_UNITS)))) for stream in kept),
    )


def _canonical(value: object) -> bytes:
    """Write one value with the Common canonicaliser."""
    return canonicalize_json(json.dumps(value).encode(), limits=_LIMITS)


def _exchange(document: Any, seed: int, value: object) -> None:
    """Put a value in one place of a document, chosen by the seed among all of its places."""
    places = [(document, name) for name in _names(document)]
    for holder, name in places:
        places.extend((holder[name], inner) for inner in _names(holder[name]))
    holder, name = places[seed % len(places)]
    holder[name] = value


def _names(value: object) -> list[Any]:
    """List the member names or positions of a JSON object or array."""
    if isinstance(value, dict):
        return list(value)
    return list(range(len(value))) if isinstance(value, list) else []


_SEEDS: Final = st.integers(0, (1 << 20) - 1)
_NO_BYTES: Final = f"sha256:{0:064x}"
_PLAN: Final = SlicePlan(
    BlobRef(_NO_BYTES, "0", CONTAINER_MEDIA_TYPE, "raw_bytes", CONTAINER_SCHEMA_ID),
    BlobRef(_NO_BYTES, "0", "application/json", "jcs_content", MANIFEST_SCHEMA_ID),
    0,
    1,
    (0,),
    BlobRef(_NO_BYTES, "0", "application/octet-stream", "raw_bytes"),
    (),
)
_SELECTION: Final = NativeSelection(
    Preamble(b"[]", b"{}", b"{}", _canonical({"declared_order": _ORDERS[0]})),
    (DvsSelection(0, DvsGeometry(1, 1), "minus_plus"),),
    _ORDERS[0],
    None,
    None,
)


@given(_selections())
def test_a_selection_is_read_back_unchanged(selection: NativeSelection) -> None:
    """Keep every stream, bound, order and capture context, also beyond binary64 integers."""
    data = selection_bytes(selection, limits=_LIMITS)
    assert decode_selection(data, limits=_LIMITS) == selection


@settings(max_examples=300)
@given(_selections(), _SEEDS, _JSON)
@example(_SELECTION, 10, 2)
def test_a_changed_selection_is_refused_or_read_as_written(
    selection: NativeSelection, seed: int, value: object
) -> None:
    """Read a changed document either exactly as it stands or not at all.

    The example gives the sensor another height, which the reader accepts.
    """
    document = json.loads(selection_bytes(selection, limits=_LIMITS))
    _exchange(document, seed, value)
    try:
        read = decode_selection(json.dumps(document).encode(), limits=_LIMITS)
    except (ValueError, EmtError):
        return
    assert _canonical(json.loads(selection_bytes(read, limits=_LIMITS))) == _canonical(document)


@given(_plans())
def test_a_slice_plan_is_read_back_unchanged(plan: SlicePlan) -> None:
    """Keep every reference, tick, stream and unit of the request."""
    data = plan.canonical_bytes(limits=_LIMITS)
    assert decode_slice_plan(data, limits=_LIMITS) == plan


@settings(max_examples=300)
@given(_plans(), _SEEDS, _JSON)
@example(_PLAN, 6, "9")
def test_a_changed_slice_plan_is_refused_or_read_as_written(
    plan: SlicePlan, seed: int, value: object
) -> None:
    """Read a changed request either exactly as it stands or not at all.

    The example moves the stop tick, which the reader accepts. A drawn value seldom fits a plan.
    """
    document = json.loads(plan.canonical_bytes(limits=_LIMITS))
    _exchange(document, seed, value)
    try:
        read = decode_slice_plan(json.dumps(document).encode(), limits=_LIMITS)
    except (ValueError, EmtError):
        return
    assert read.canonical_bytes(limits=_LIMITS) == _canonical(document)


@settings(max_examples=300)
@given(layout=st.sampled_from(LAYOUTS), role=st.sampled_from(_ROLES), seed=_SEEDS, value=_JSON)
@example(layout=LAYOUTS[0], role="timebase", seed=0, value="2000")
def test_changed_simulator_evidence_is_refused_or_keeps_its_events(
    layout: Layout,
    role: str,
    seed: int,
    value: object,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Admit evidence with one changed value only when its events stay the observed ones.

    The example declares another tick rate, which changes no event.
    """

    def edit(document: Document) -> None:
        """Exchange one value of the selected document."""
        _exchange(document, seed, deepcopy(value))

    with TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as name:
        try:
            capture = retained_capture(layout, edits={role: edit})
            with OfflineStore(capture.store(Path(name) / "store")) as resolver:
                admitted = prepare_capture(
                    capture.observation,
                    capture.plan,
                    capture.receipt,
                    selection=capture.selection,
                    resolver=resolver,
                    limits=LIMITS,
                    budget=WIRE,
                )
        except (ValueError, EmtError):
            return
    assert admitted.events == retained_capture(layout).events
