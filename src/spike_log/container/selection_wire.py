# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — portable native selection

"""Encode and decode the selection shared by Spike Log readers and commands."""

from __future__ import annotations

import json
import re
from typing import Final, cast

from evidence_manifest_toolkit import BlobRef, Limits, canonicalize_json

from ..dvs_columns import DeclaredOrder, DvsGeometry
from .capture_window import CaptureProjection, CaptureWindow
from .framing import Preamble
from .native import DvsSelection, LogicalSelection, NativeSelection, NativeStream

_PREAMBLE_FIELDS = ("claims", "source_ref", "environment_ref", "header")
_LARGEST_NUMBER: Final = (1 << 53) - 1


def _bound_value(value: int) -> int | str:
    """Write a bound as a number, or in decimal where binary64 no longer holds every integer."""
    bound = _positive(value, "max_units")
    return bound if bound <= _LARGEST_NUMBER else str(bound)


def _stream_mapping(stream: NativeStream) -> dict[str, object]:
    """Keep the selected geometry or full logical population."""
    if isinstance(stream, DvsSelection):
        return {
            "kind": "dvs",
            "stream_id": stream.stream_id,
            "width": stream.geometry.width,
            "height": stream.geometry.height,
            "polarity": stream.polarity,
        }
    return {
        "kind": "logical",
        "stream_id": stream.stream_id,
        "unit_ids": [str(unit) for unit in stream.unit_ids],
        "max_units": _bound_value(stream.max_units),
    }


def _window_mapping(window: CaptureWindow | None) -> dict[str, object] | None:
    """Encode the original acquisition context and its exact occurrence count."""
    if window is None:
        return None
    return {
        "codec_ref": dict(window.codec_ref.to_mapping()),
        "plan_ref": dict(window.plan_ref.to_mapping()),
        "raw_result_ref": dict(window.raw_result_ref.to_mapping()),
        "completion_receipt_ref": dict(window.completion_receipt_ref.to_mapping()),
        "timed_event_count": str(window.timed_event_count),
    }


def _projection_mapping(projection: CaptureProjection | None) -> dict[str, object] | None:
    """Encode the exact immediate parent and derived capture extent."""
    if projection is None:
        return None
    return {
        "parent_ref": dict(projection.parent_ref.to_mapping()),
        "plan_ref": dict(projection.plan_ref.to_mapping()),
        "provenance_ref": dict(projection.provenance_ref.to_mapping()),
        "timed_event_count": str(projection.timed_event_count),
    }


def selection_bytes(selection: NativeSelection, *, limits: Limits) -> bytes:
    """Encode an already verified selection without rounding its integer bounds."""
    preamble = selection.preamble
    document = {
        "preamble": {
            "claims": json.loads(preamble.claims),
            "source_ref": json.loads(preamble.source_ref),
            "environment_ref": json.loads(preamble.environment_ref),
            "header": json.loads(preamble.header),
        },
        "streams": [_stream_mapping(stream) for stream in selection.streams],
        "capture_window": _window_mapping(selection.capture_window),
        "capture_projection": _projection_mapping(selection.capture_projection),
    }
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    canonicalize_json(encoded, limits=limits)
    return encoded


def _object(value: object, names: tuple[str, ...], role: str) -> dict[str, object]:
    """Require exactly the named fields before reading any context values."""
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"{role} requires exactly {', '.join(names)}")
    return cast(dict[str, object], value)


def _items(value: object, role: str) -> list[object]:
    """Require a JSON array in each repeated declaration position."""
    if not isinstance(value, list):
        raise ValueError(f"{role} must be an array")
    return cast(list[object], value)


def _integer(value: object, role: str) -> int:
    """Preserve exact integer arguments without coercing booleans or decimal forms."""
    if not isinstance(value, int) or type(value) is bool:
        raise ValueError(f"{role} must be an integer")
    return value


def _positive(value: object, role: str) -> int:
    """Admit an integer of at least one, because a smaller bound admits nothing."""
    number = _integer(value, role)
    if number < 1:
        raise ValueError(f"{role} must be an integer of at least 1")
    return number


def _bound(value: object, role: str) -> int:
    """Read a bound from its number, or from the decimal string that a wider one needs."""
    if not isinstance(value, str):
        return _positive(value, role)
    if re.fullmatch(r"[1-9][0-9]*", value) and int(value) > _LARGEST_NUMBER:
        return int(value)
    raise ValueError(f"{role} must be an integer, or in decimal above {_LARGEST_NUMBER}")


def _decimal(value: object, role: str) -> int:
    """Decode the selected wide signed or unsigned decimal field without rounding."""
    if not isinstance(value, str) or len(value) > 20 or not re.fullmatch(r"0|-?[1-9][0-9]*", value):
        raise ValueError(f"{role} must be a canonical decimal string")
    return int(value)


def _reference(value: object) -> BlobRef:
    """Decode one complete Toolkit reference with its original role fields."""
    if not isinstance(value, dict):
        raise ValueError("an exact source reference object is required")
    return BlobRef.from_mapping(value)


def _stream(value: object) -> NativeStream:
    """Use the explicitly selected installed codec and its earlier inventory."""
    msg = "each native stream selects DVS or logical interpretation"
    if not isinstance(value, dict):
        raise ValueError(msg)
    fields = ("kind", "stream_id")
    match value.get("kind"):
        case "dvs":
            row = _object(value, (*fields, "width", "height", "polarity"), "DVS selection")
            polarity = row["polarity"]
            if polarity not in ("minus_plus", "zero_one"):
                raise ValueError("DVS selection requires a known polarity convention")
            return DvsSelection(
                _integer(row["stream_id"], "stream_id"),
                DvsGeometry(_integer(row["width"], "width"), _integer(row["height"], "height")),
                polarity,
            )
        case "logical":
            row = _object(value, (*fields, "unit_ids", "max_units"), "logical selection")
            return LogicalSelection(
                _integer(row["stream_id"], "stream_id"),
                tuple(_decimal(unit, "unit ID") for unit in _items(row["unit_ids"], "unit IDs")),
                _bound(row["max_units"], "max_units"),
            )
        case _:
            raise ValueError(msg)


def _window(value: object) -> CaptureWindow | None:
    """Read the original logical capture carrier from its independently pinned references."""
    if value is None:
        return None
    names = ("codec_ref", "plan_ref", "raw_result_ref", "completion_receipt_ref")
    row = _object(value, (*names, "timed_event_count"), "capture window")
    return CaptureWindow(
        _reference(row["codec_ref"]),
        _reference(row["plan_ref"]),
        _reference(row["raw_result_ref"]),
        _reference(row["completion_receipt_ref"]),
        _decimal(row["timed_event_count"], "timed event count"),
    )


def _projection(value: object) -> CaptureProjection | None:
    """Read the typed context of a previous native slice when one is selected."""
    if value is None:
        return None
    names = ("parent_ref", "plan_ref", "provenance_ref")
    row = _object(value, (*names, "timed_event_count"), "capture projection")
    return CaptureProjection(
        _reference(row["parent_ref"]),
        _reference(row["plan_ref"]),
        _reference(row["provenance_ref"]),
        _decimal(row["timed_event_count"], "projected timed event count"),
    )


def decode_selection(data: bytes, *, limits: Limits) -> NativeSelection:
    """Decode persisted native selection bytes for the native recording reader.

    Parameters
    ----------
    data : bytes
        Complete earlier selection, such as the selection emitted by a slice.
    limits : Limits
        Bounds for the selection document and its canonical preamble fields.

    Returns
    -------
    NativeSelection
        Exact reader context, including geometry or unit inventory, order, and
        any capture window or projection. The caller still verifies that
        the selected context belongs to the recording and its evidence.

    Raises
    ------
    InputRefused
        The JSON violates Toolkit admission or the selected document limits.
    ValueError
        The selection does not have the required shape or value types.
    """
    canonicalize_json(data, limits=limits)
    item = _object(
        json.loads(data),
        ("preamble", "streams", "capture_window", "capture_projection"),
        "native selection",
    )
    preamble = _object(item["preamble"], _PREAMBLE_FIELDS, "native preamble")
    header = preamble["header"]
    if not isinstance(header, dict) or header.get("declared_order") not in (
        "explicit_unsorted",
        "per_stream_nondecreasing",
    ):
        raise ValueError("the earlier header must select its original order")
    streams = tuple(_stream(stream) for stream in _items(item["streams"], "streams"))
    canonical = Preamble(
        *(
            canonicalize_json(json.dumps(preamble[name]).encode(), limits=limits)
            for name in _PREAMBLE_FIELDS
        )
    )
    return NativeSelection(
        canonical,
        streams,
        cast(DeclaredOrder, header["declared_order"]),
        _window(item["capture_window"]),
        _projection(item["capture_projection"]),
    )
