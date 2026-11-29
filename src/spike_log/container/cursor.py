# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — bounded raw JSON traversal

"""Read one canonical child value at a time from the ordered raw transport."""

from __future__ import annotations

import hashlib
import re
from io import BufferedReader

from evidence_manifest_toolkit import Limits, canonicalize_json

_OUTSIDE_QUOTES = re.compile(rb'[\[\]{}"]')
_INSIDE_QUOTES = re.compile(rb'["\\]')
_CLOSING = {b"{": b"}", b"[": b"]"}


class WireError(ValueError):
    """Carry the actual byte at which the ordered wire check stopped."""

    def __init__(self, reason: str, offset: int, *, resource_limit: bool = False) -> None:
        """Preserve the observed cursor position and whether its budget was exhausted."""
        super().__init__(f"{reason} at byte {offset}")
        self.reason = reason
        self.offset = offset
        self.resource_limit = resource_limit


class WireCursor:
    """Keep real byte offsets while acquiring at most one bounded child value."""

    def __init__(self, source: BufferedReader, *, maximum: int, limits: Limits) -> None:
        """Start at the beginning of an open byte source with explicit bounds."""
        self.source = source
        self.maximum = maximum
        self.limits = limits
        self._digest = hashlib.sha256()

    def tell(self) -> int:
        """Return the actual consumed byte position, excluding lookahead."""
        return self.source.tell()

    def raw_digest(self) -> str:
        """Return the raw identity of the bytes consumed so far."""
        return "sha256:" + self._digest.hexdigest()

    def fail(self, reason: str, *, resource_limit: bool = False) -> WireError:
        """Locate a wire failure without echoing received content."""
        return WireError(reason, self.tell(), resource_limit=resource_limit)

    def _read(self, size: int) -> bytes:
        """Read an exact bounded number of source bytes."""
        if self.tell() + size > self.maximum:
            raise self.fail("container exceeds its byte budget", resource_limit=True)
        data = self.source.read(size)
        if len(data) != size:
            raise self.fail("container ended inside a value")
        self._digest.update(data)
        return data

    def require(self, expected: bytes) -> None:
        """Consume an exact structural token without accepting whitespace."""
        if self._read(len(expected)) != expected:
            raise self.fail("unexpected container framing")

    def at(self, token: bytes) -> bool:
        """Check a single-byte delimiter without consuming it."""
        return self.source.peek(1).startswith(token)

    def finish(self) -> None:
        """Require the closing brace to be the last byte."""
        if self.source.peek(1):
            raise self.fail("bytes follow the container footer")

    def value(self, opening: bytes) -> bytes:
        """Return the exact canonical bytes of an array or object."""
        self.require(opening)
        raw = bytearray(opening)
        pending = [_CLOSING[opening]]
        quoted = False

        def extend(size: int) -> None:
            """Enforce the count before adding another block of child bytes."""
            if len(raw) + size > self.limits.max_json_bytes:
                raise self.fail("container member exceeds its JSON byte budget")
            raw.extend(self._read(size))

        while pending:
            available = self.source.peek(1)
            if not available:
                raise self.fail("container ended inside a value")
            grammar = _INSIDE_QUOTES if quoted else _OUTSIDE_QUOTES
            match = grammar.search(available)
            if match is None:
                extend(len(available))
                continue
            extend(match.end())
            token = match.group()
            if token == b'"':
                quoted = not quoted
            elif quoted:
                extend(1)
            elif token in _CLOSING:
                pending.append(_CLOSING[token])
                if len(pending) > self.limits.max_json_depth:
                    raise self.fail("container member exceeds its JSON depth budget")
            elif token != pending.pop():
                raise self.fail("mismatched container member delimiter")
        original = bytes(raw)
        if canonicalize_json(original, limits=self.limits) != original:
            raise self.fail("container member is not canonical JSON")
        return original
