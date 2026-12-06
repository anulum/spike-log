# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Decode, re-read and refuse input-only slice plans over a real recorded parent.

The parent and parent manifest identities come from an actual recording of a
retained capture, so a valid plan names objects that exist.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from spike_log.container.manifest import _raw_payload_reference
from spike_log.container.slice_plan import (
    LogicalChannels,
    SlicePlan,
    decode_slice_plan,
    read_slice_plan,
)
from tests.domain.simulation_capture_inputs import LIMITS, record, reference, retained_capture


@pytest.fixture(scope="module")
def plan(tmp_path_factory: pytest.TempPathFactory) -> SlicePlan:
    """Select ticks 120 to 149 of unit 3 from a recorded capture."""
    work = tmp_path_factory.mktemp("parent")
    result = record(retained_capture(), work)
    return SlicePlan(
        _raw_payload_reference(result.binding.container),
        result.binding.manifest.content_ref,
        120,
        150,
        (0,),
        reference(b'{"backend":"python","runtime":"cpython-3.13"}'),
        (LogicalChannels(0, (3,)),),
    )


def test_a_plan_round_trips_through_its_canonical_bytes(tmp_path: Path, plan: SlicePlan) -> None:
    """Decode the canonical plan bytes to the same plan and re-read them from a file."""
    data = plan.canonical_bytes(limits=LIMITS)
    assert decode_slice_plan(data, limits=LIMITS) == plan
    path = tmp_path / "plan.json"
    path.write_bytes(data)
    assert read_slice_plan(path, plan=plan, limits=LIMITS) == data


def test_a_saved_plan_with_other_bytes_is_refused(tmp_path: Path, plan: SlicePlan) -> None:
    """Refuse a saved plan that differs from the selected request, even by a trailing byte."""
    path = tmp_path / "plan.json"
    path.write_bytes(plan.canonical_bytes(limits=LIMITS) + b"\n")
    with pytest.raises(ValueError, match="earlier slice plan bytes differ"):
        read_slice_plan(path, plan=plan, limits=LIMITS)


def test_a_plan_of_another_operation_is_refused(plan: SlicePlan) -> None:
    """Refuse a plan document that selects a different operation."""
    document = json.loads(plan.canonical_bytes(limits=LIMITS))
    document["operation"] = "spike-log-replay"
    raw = json.dumps(document, separators=(",", ":"), sort_keys=True).encode()
    with pytest.raises(ValueError, match="must select the Spike Log slice operation"):
        decode_slice_plan(raw, limits=LIMITS)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"environment_ref": "typed"}, "slice environment must name the actual untyped raw record"),
        ({"parent": "manifest"}, "requires the original raw Spike Log reference"),
        ({"parent_manifest": "parent"}, "requires the original canonical Common manifest"),
        ({"start_tick": 150, "stop_tick": 120}, "exact ordered half-open signed tick window"),
        ({"start_tick": 1 << 63}, "exact ordered half-open signed tick window"),
        ({"stop_tick": (1 << 63) + 1}, "exact ordered half-open signed tick window"),
        ({"start_tick": True}, "exact ordered half-open signed tick window"),
        ({"stream_ids": [0]}, "must be a nonempty tuple"),
        ({"stream_ids": ()}, "must be a nonempty tuple"),
        ({"stream_ids": (1, 0)}, "distinct, ascending and within their width"),
        ({"stream_ids": (65536,)}, "distinct, ascending and within their width"),
        ({"channels": [LogicalChannels(0, (3,))]}, "require an immutable tuple"),
        ({"channels": (LogicalChannels(1, (3,)),)}, "must identify distinct selected streams"),
        (
            {
                "stream_ids": (0, 1),
                "channels": (LogicalChannels(1, (3,)), LogicalChannels(0, (3,))),
            },
            "must identify distinct selected streams in order",
        ),
    ],
)
def test_a_plan_outside_its_contract_is_refused(
    plan: SlicePlan, change: dict[str, Any], message: str
) -> None:
    """Refuse each reference role, tick window, stream list and channel filter rule."""
    roles = {
        "typed": replace(plan.environment_ref, schema_id="spike_log.environment"),
        "manifest": plan.parent_manifest,
        "parent": plan.parent,
    }
    selected: dict[str, Any] = {
        key: roles[value] if isinstance(value, str) else value for key, value in change.items()
    }
    with pytest.raises(ValueError, match=message):
        replace(plan, **selected)


@pytest.mark.parametrize(
    ("stream", "units", "message"),
    [
        (65536, (3,), "logical channel stream is outside uint16"),
        (True, (3,), "logical channel stream is outside uint16"),
        (0, (11, 3), "distinct, ascending and within their width"),
        (0, (3, 3), "distinct, ascending and within their width"),
        (0, (), "must be a nonempty tuple"),
    ],
)
def test_a_channel_filter_names_ordered_unique_units(stream: Any, units: Any, message: str) -> None:
    """Refuse a channel filter outside its stream width or unit order."""
    with pytest.raises(ValueError, match=message):
        LogicalChannels(stream, units)
