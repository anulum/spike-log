# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — logical capture window

"""Bind the logical capture-window carrier to the earlier selected source."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from evidence_manifest_toolkit import BlobRef, Limits, canonicalize_json

from .framing import UINT64_MAX, Chunk, Preamble

CODEC_NAME = "logical-spike-tick-neuron-interleaved-le"
CODEC_VERSION = "author-r2"


@dataclass(frozen=True, slots=True)
class CaptureWindow:
    """Retain the independently selected logical capture-window source bindings.

    Attributes
    ----------
    codec_ref : BlobRef
        Exact raw specification of the selected logical codec.
    plan_ref, raw_result_ref, completion_receipt_ref : BlobRef
        Exact earlier plan, retained observation and completed receipt.
    timed_event_count : int
        Complete selected timed occurrence count. Metadata does not add to it.
    """

    codec_ref: BlobRef
    plan_ref: BlobRef
    raw_result_ref: BlobRef
    completion_receipt_ref: BlobRef
    timed_event_count: int

    def __post_init__(self) -> None:
        """Validate the required count and complete raw-only reference types."""
        count = self.timed_event_count
        if type(count) is not int or not 0 <= count <= UINT64_MAX:
            raise ValueError("capture window count must be an unsigned 64-bit integer")
        for reference in (
            self.codec_ref,
            self.plan_ref,
            self.raw_result_ref,
            self.completion_receipt_ref,
        ):
            reference.to_mapping()
            if reference.digest_basis != "raw_bytes" or reference.schema_id is not None:
                raise ValueError("capture window requires untyped raw references")

    def stream_declaration(self) -> dict[str, Any]:
        """Return the exact logical stream declaration selected by this carrier."""
        return {
            "stream_id": "0",
            "kind": "ext",
            "polarity_convention": "not_applicable",
            "source_codec": {
                "name": CODEC_NAME,
                "version": CODEC_VERSION,
                "content_ref": dict(self.codec_ref.to_mapping()),
            },
        }

    def metadata_chunk(self, *, limits: Limits) -> Chunk:
        """Encode the required first untimed chunk using the selected Common canonicalizer."""
        body = {
            "codec_version": CODEC_VERSION,
            "kind": "capture_window",
            "plan_ref": dict(self.plan_ref.to_mapping()),
            "raw_result_ref": dict(self.raw_result_ref.to_mapping()),
            "completion_receipt_ref": dict(self.completion_receipt_ref.to_mapping()),
            "timed_event_count": str(self.timed_event_count),
        }
        payload = canonicalize_json(json.dumps(body).encode(), limits=limits)
        return Chunk(0, 0, None, None, "source_side_stream_bytes", payload)


@dataclass(frozen=True, slots=True)
class CaptureProjection:
    """Describe the independently selected slice context of an original capture window.

    Attributes
    ----------
    parent_ref : BlobRef
        Original complete Spike Log raw container reference.
    plan_ref, provenance_ref : BlobRef
        Exact earlier slice plan and binding to its selected original ordinals.
    timed_event_count : int
        Number of timed events selected by the derived scope.
    """

    parent_ref: BlobRef
    plan_ref: BlobRef
    provenance_ref: BlobRef
    timed_event_count: int


@dataclass(slots=True)
class _CaptureWindowCheck:
    """Track the exact presence, order and counted extent of a selected carrier."""

    expected: Chunk
    expected_count: int
    seen: bool = False

    def consume(self, chunk: Chunk) -> bool:
        """Verify the unique first metadata chunk or pass a subsequent timed chunk onward."""
        if not self.seen:
            if chunk != self.expected:
                raise ValueError("first chunk does not match the selected capture window")
            self.seen = True
            return True
        if chunk.event_count == 0:
            raise ValueError("capture window permits exactly one metadata chunk")
        return False

    def finish(self, event_count: int) -> None:
        """Check that the complete native record stream matches the earlier extent."""
        if not self.seen or event_count != self.expected_count:
            raise ValueError("complete capture does not match the selected capture window count")


def _claims_window(stream: object) -> bool:
    """Recognize the logical codec profile only when it explicitly names this version."""
    if not isinstance(stream, dict) or not isinstance(codec := stream.get("source_codec"), dict):
        raise ValueError("logical capture requires a declared stream codec")
    return codec.get("name") == CODEC_NAME and codec.get("version") == CODEC_VERSION


def _select_window(
    expected: CaptureWindow | None,
    preamble: Preamble,
    header: dict[str, Any],
    limits: Limits,
    projection: CaptureProjection | None,
) -> _CaptureWindowCheck | None:
    """Compare the earlier carrier context with the exact complete preamble."""
    streams = header.get("streams")
    if not isinstance(streams, list):
        raise ValueError("capture requires a declared stream inventory")
    if expected is None:
        if projection is not None:
            raise ValueError("capture projection requires the selected original capture window")
        if any(_claims_window(stream) for stream in streams):
            raise ValueError("logical capture requires the selected capture window")
        return None
    selected_plan = expected.plan_ref
    selected_provenance = expected.completion_receipt_ref
    count = expected.timed_event_count
    if projection is not None:
        if (
            header.get("sliced_from") != [dict(projection.parent_ref.to_mapping())]
            or type(projection.timed_event_count) is not int
            or not 0 <= projection.timed_event_count <= count
        ):
            raise ValueError("capture projection disagrees with the source lineage or count")
        selected_plan = projection.plan_ref
        selected_provenance = projection.provenance_ref
        count = projection.timed_event_count
    declared = (
        header.get("geometry", object()),
        streams,
        header.get("run_plan_ref"),
        header.get("capture_provenance_ref"),
        json.loads(preamble.source_ref),
    )
    selected = (
        None,
        [expected.stream_declaration()],
        dict(selected_plan.to_mapping()),
        dict(selected_provenance.to_mapping()),
        dict(expected.raw_result_ref.to_mapping()),
    )
    if declared != selected:
        raise ValueError("capture window bindings disagree with the selected preamble")
    return _CaptureWindowCheck(expected.metadata_chunk(limits=limits), count)
