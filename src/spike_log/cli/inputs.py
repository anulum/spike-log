# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — closed command inputs

"""Read explicit local command selections using the existing Common acquisition rules."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from evidence_manifest_toolkit import Limits, SchemaRegistry
from evidence_manifest_toolkit.offline import acquire_document, decode_limits, decode_registry

from ..container.framing import WireLimits
from ..container.local_input import read_file
from ..container.native import NativeSelection
from ..container.selection_wire import (
    _integer,
    _object,
    decode_selection,
)
from ..container.slice_plan import SlicePlan, decode_slice_plan
from .outcome import Rejected, input_scope

_CONTROL = Limits(1 << 20, 1 << 20, 1 << 20, 128, 32, 64)
_WIRE_FIELDS = (
    "max_output_bytes",
    "max_index_bytes",
    "max_payload_bytes",
    "max_chunks",
    "max_events",
)


def require_path(path: Path) -> None:
    """Report an unavailable selected input before the owning reader opens it."""
    path.stat()


def _json(path: Path, limits: Limits) -> object:
    """Validate strict complete JSON and preserve the original numeric spellings."""
    require_path(path)
    data = read_file(path, max_bytes=limits.max_json_bytes)
    acquire_document(data, limits=limits)
    return cast(object, json.loads(data))


@dataclass(frozen=True, slots=True)
class Bounds:
    """Preserve both independent Common and ordered wire bounds."""

    limits: Limits
    wire: WireLimits
    scratch: Path

    @classmethod
    def read(cls, limits: Path, wire: Path, scratch: Path) -> Bounds:
        """Acquire the two explicit configurations and the selected scratch path."""
        require_path(limits)
        require_path(scratch)
        with input_scope():
            content = read_file(limits, max_bytes=_CONTROL.max_json_bytes)
            selected = decode_limits(acquire_document(content, limits=_CONTROL))
            budget = _object(_json(wire, _CONTROL), _WIRE_FIELDS, "wire limits")
            ordered = WireLimits(*(_integer(budget[name], name) for name in _WIRE_FIELDS))
        return cls(selected, ordered, scratch)


def read_registry(path: Path, *, limits: Limits) -> SchemaRegistry:
    """Decode the same selected amount and exact registry configuration as Toolkit."""
    require_path(path)
    data = read_file(path, max_bytes=limits.max_json_bytes)
    with input_scope():
        return decode_registry(acquire_document(data, limits=limits).value, limits=limits)


def read_selection(path: Path, *, limits: Limits) -> tuple[NativeSelection, bytes]:
    """Read the actual selection once, retaining the bytes used for interpretation."""
    with input_scope():
        require_path(path)
        raw = read_file(path, max_bytes=limits.max_json_bytes)
        return decode_selection(raw, limits=limits), raw


def read_plan(path: Path, *, limits: Limits) -> SlicePlan:
    """Acquire and decode a selected input-only slice plan."""
    with input_scope():
        require_path(path)
        return decode_slice_plan(read_file(path, max_bytes=limits.max_json_bytes), limits=limits)


def require_self_bound(declaration: Path | None, request: Path | None) -> tuple[Path, Path] | None:
    """Require all of the selected Common launch context or its explicit absence."""
    if declaration is None and request is None:
        return None
    if declaration is None or request is None:
        raise Rejected(
            2, "invalid_input", "declaration and verification-request must be used together"
        )
    require_path(declaration)
    return declaration, request
