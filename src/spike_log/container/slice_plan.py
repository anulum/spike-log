# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — selection and derivation plan

"""Describe the complete earlier source and exact scope of a recorded slice."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from evidence_manifest_toolkit import BlobRef, Limits, canonicalize_json

from ..container_schema import CONTAINER_SCHEMA_ID
from .framing import UINT64_MAX
from .identities import CONTAINER_MEDIA_TYPE, MANIFEST_SCHEMA_ID
from .selection_wire import _decimal, _items, _object, _reference


@dataclass(frozen=True, slots=True)
class LogicalChannels:
    """Select earlier logical units within one retained stream.

    Attributes
    ----------
    stream_id : int
        The unsigned 16-bit source stream identity.
    unit_ids : tuple of int
        The nonempty unique earlier logical channels to retain.
    """

    stream_id: int
    unit_ids: tuple[int, ...]

    def __post_init__(self) -> None:
        """Require an exact stream identity and a bounded canonical unit selection."""
        if type(self.stream_id) is not int or not 0 <= self.stream_id <= 65535:
            raise ValueError("logical channel stream is outside uint16")
        _unique_ids(self.unit_ids, UINT64_MAX)


def _unique_ids(values: tuple[int, ...], maximum: int) -> None:
    """Require unique, ordered, unsigned identifiers without numeric coercion."""
    if type(values) is not tuple or not values:
        raise ValueError("the selected source inventory must be a nonempty tuple")
    previous = -1
    for value in values:
        if type(value) is not int or not previous < value <= maximum:
            raise ValueError(
                "source identifiers must be distinct, ascending and within their width"
            )
        previous = value


@dataclass(frozen=True, slots=True)
class SlicePlan:
    """Bind an explicit half-open original-tick window before any output.

    Attributes
    ----------
    parent, parent_manifest : BlobRef
        Exact complete original container and detached Common identities.
    start_tick, stop_tick : int
        Inclusive lower and exclusive upper original tick. The upper endpoint
        admits one past the maximum signed 64-bit tick.
    stream_ids : tuple of int
        Unique ascending source streams selected even when no events match.
    environment_ref : BlobRef
        Exact existing environment used for derivation.
    channels : tuple of LogicalChannels
        Optional nonempty channel selection for each listed logical stream.
        All channels are selected for streams without a channel filter.
    """

    parent: BlobRef
    parent_manifest: BlobRef
    start_tick: int
    stop_tick: int
    stream_ids: tuple[int, ...]
    environment_ref: BlobRef
    channels: tuple[LogicalChannels, ...] = ()

    def __post_init__(self) -> None:
        """Validate source reference roles and the precise selection coordinates."""
        self.parent.to_mapping()
        self.parent_manifest.to_mapping()
        self.environment_ref.to_mapping()
        if (
            self.environment_ref.schema_id is not None
            or self.environment_ref.digest_basis != "raw_bytes"
        ):
            raise ValueError("slice environment must name the actual untyped raw record")
        if (self.parent.schema_id, self.parent.media_type, self.parent.digest_basis) != (
            CONTAINER_SCHEMA_ID,
            CONTAINER_MEDIA_TYPE,
            "raw_bytes",
        ):
            raise ValueError("slice plan requires the original raw Spike Log reference")
        if (
            self.parent_manifest.schema_id != MANIFEST_SCHEMA_ID
            or self.parent_manifest.digest_basis != "jcs_content"
        ):
            raise ValueError("slice plan requires the original canonical Common manifest")
        lower, upper = self.start_tick, self.stop_tick
        if (
            type(lower) is not int
            or type(upper) is not int
            or not -(1 << 63) <= lower < 1 << 63
            or not lower <= upper <= 1 << 63
        ):
            raise ValueError("slice requires an exact ordered half-open signed tick window")
        _unique_ids(self.stream_ids, 65535)
        if type(self.channels) is not tuple:
            raise ValueError("slice channel filters require an immutable tuple")
        prior = -1
        for channel in self.channels:
            if not prior < channel.stream_id or channel.stream_id not in self.stream_ids:
                raise ValueError(
                    "slice channel filters must identify distinct selected streams in order"
                )
            prior = channel.stream_id

    def canonical_bytes(self, *, limits: Limits) -> bytes:
        """Render an immutable raw plan identity using the selected canonicaliser."""
        payload = {
            "operation": "spike-log-slice",
            "parent": dict(self.parent.to_mapping()),
            "parent_manifest": dict(self.parent_manifest.to_mapping()),
            "start_tick": str(self.start_tick),
            "stop_tick": str(self.stop_tick),
            "stream_ids": [str(stream) for stream in self.stream_ids],
            "environment_ref": dict(self.environment_ref.to_mapping()),
            "logical_channels": [
                {"stream_id": str(row.stream_id), "unit_ids": [str(unit) for unit in row.unit_ids]}
                for row in self.channels
            ],
        }
        return canonicalize_json(json.dumps(payload).encode(), limits=limits)


def decode_slice_plan(raw: bytes, *, limits: Limits) -> SlicePlan:
    """Decode the input-only slice plan fields without accepting output identities."""
    canonicalize_json(raw, limits=limits)
    document: object = json.loads(raw)
    data = _object(
        document,
        (
            "operation",
            "parent",
            "parent_manifest",
            "start_tick",
            "stop_tick",
            "stream_ids",
            "environment_ref",
            "logical_channels",
        ),
        "slice plan",
    )
    if data["operation"] != "spike-log-slice":
        raise ValueError("the earlier plan must select the Spike Log slice operation")
    channels = []
    for row in _items(data["logical_channels"], "logical channels"):
        channel = _object(row, ("stream_id", "unit_ids"), "logical channels")
        channels.append(
            LogicalChannels(
                _decimal(channel["stream_id"], "channel stream"),
                tuple(
                    _decimal(unit, "logical unit")
                    for unit in _items(channel["unit_ids"], "unit IDs")
                ),
            )
        )
    return SlicePlan(
        _reference(data["parent"]),
        _reference(data["parent_manifest"]),
        _decimal(data["start_tick"], "start tick"),
        _decimal(data["stop_tick"], "stop tick"),
        tuple(_decimal(stream, "stream ID") for stream in _items(data["stream_ids"], "stream IDs")),
        _reference(data["environment_ref"]),
        tuple(channels),
    )


def read_slice_plan(path: Path, *, plan: SlicePlan, limits: Limits) -> bytes:
    """Read only enough earlier plan bytes to verify the exact selected request."""
    expected = plan.canonical_bytes(limits=limits)
    with path.open("rb") as saved:
        if saved.read(len(expected) + 1) != expected:
            raise ValueError("earlier slice plan bytes differ from the selected request")
    return expected
