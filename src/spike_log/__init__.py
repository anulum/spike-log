# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — native event payload codecs

"""Encode and read the explicit native event payload formats."""

from .container_digests import (
    fold_chain,
    header_digest,
    index_digest,
    metadata_chunk_digest,
    timed_chunk_digest,
)
from .container_schema import (
    CONTAINER_SCHEMA_ID,
    CONTAINER_SCHEMA_SHA256,
    CONTAINER_SCHEMA_URI,
    SchemaIssue,
    container_schema_bytes,
    validate_container_schema,
)
from .dvs_columns import DvsEvent, DvsGeometry, decode_dvs_columns, encode_dvs_columns
from .logical_records import LogicalEvent, decode_logical_records, encode_logical_records

__all__ = [
    "CONTAINER_SCHEMA_ID",
    "CONTAINER_SCHEMA_SHA256",
    "CONTAINER_SCHEMA_URI",
    "DvsEvent",
    "DvsGeometry",
    "LogicalEvent",
    "SchemaIssue",
    "container_schema_bytes",
    "decode_dvs_columns",
    "decode_logical_records",
    "encode_dvs_columns",
    "encode_logical_records",
    "fold_chain",
    "header_digest",
    "index_digest",
    "metadata_chunk_digest",
    "timed_chunk_digest",
    "validate_container_schema",
]
