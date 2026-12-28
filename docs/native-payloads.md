<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SPIKE-LOG — native payload API and typing
-->
# Native payload API

The Python package `spike_log` encodes and reads two distinct timed payload
formats. These functions retain complete original values and occurrence order.
They operate on decoded payload bytes; they do not create a container, interpret
a metadata-only carrier, infer a physical clock or accept a source's claims.

## Canonical DVS columns

A chunk contains five consecutive arrays: signed64 ticks, unsigned16 x,
unsigned16 y, signed8 polarity and unsigned16 stream IDs, all little-endian.
The exact length is `15 * event_count`. Every event has the same declared
chunk stream; coordinates must lie within the earlier image extent and
polarity follows the explicitly selected `minus_plus` or `zero_one` convention.

`DvsGeometry` stores pixel counts, not maximum coordinates. An extent of
65536 addresses values from 0 through 65535. Booleans, fractional values and
overflowing integers are rejected before packing. Encoding requires an immutable
tuple of exact DvsEvent instances. Pass the exact header declared_order:
per_stream_nondecreasing rejects descents within a stream; explicit_unsorted
makes no monotonicity or uniqueness claim. Both preserve equal timestamps,
duplicate records and the exact original occurrence order. Changing admitted
payload boundaries cannot alter that logical population.
The functions validate ordering within this payload. Whole-container acceptance
must additionally check per-stream order across chunk boundaries. Nothing is
sorted, deduplicated or narrowed; original fields and geometry are revalidated.

```python
from spike_log import DvsEvent, DvsGeometry, decode_dvs_columns, encode_dvs_columns

events = (DvsEvent(-1, 1, 2, -1, 7), DvsEvent(0, 3, 1, 1, 7))
geometry = DvsGeometry(width=4, height=3)
payload = encode_dvs_columns(
    events,
    geometry=geometry,
    stream_id=7,
    polarity="minus_plus",
    declared_order="per_stream_nondecreasing",
    max_events=2,
    max_payload_bytes=30,
)
assert (
    decode_dvs_columns(
        payload,
        event_count=2,
        geometry=geometry,
        stream_id=7,
        polarity="minus_plus",
        declared_order="per_stream_nondecreasing",
        max_events=2,
        max_payload_bytes=30,
    )
    == events
)
```

The count and byte values above describe those two events. Production callers
supply their admitted source/batch quotas and separately account for source,
decoded-record and output-buffer memory. Quotas are not limited to native
integer widths; actual wire fields retain their format bounds.

::: spike_log.dvs_columns

## Logical source records

A timed record contains one signed 64-bit tick followed by one unsigned 64-bit
source-scoped logical-unit ID, little-endian, exactly 16 bytes. The earlier plan
distinguishes neurons from binary output channels. Unit IDs are never DVS pixel
coordinates, and matching integers from different populations do not establish
a shared identity.

Encoding requires exact LogicalEvent instances and revalidates original fields.
Pass the full immutable inventory, including silent units, with its own
`max_units` bound. The codec rejects unknown/duplicate identities and retains
every repeated occurrence. Empty timed payloads are refused: a genuinely empty
container and a known zero-count metadata carrier belong to their respective
container contracts.

```python
from spike_log import LogicalEvent, decode_logical_records, encode_logical_records

events = (LogicalEvent(0, 3), LogicalEvent(1, 0), LogicalEvent(1, 1))
inventory = (0, 1, 2, 3)
payload = encode_logical_records(
    events,
    unit_ids=inventory,
    max_events=3,
    max_payload_bytes=48,
    max_units=4,
)
assert (
    decode_logical_records(
        payload,
        event_count=3,
        unit_ids=inventory,
        max_events=3,
        max_payload_bytes=48,
        max_units=4,
    )
    == events
)
```

::: spike_log.logical_records

## Container integrity components

The package also exposes the container's five digest calculations.
They use the actual public Common canonicaliser for header and index JSON.
They calculate byte integrity only; they do not accept a schema, source codec,
capture plan, reference closure, physical clock or scientific claim.

| Public operation | Exact input and output |
| --- | --- |
| `header_digest` | Bounded strict header object, canonicalised under explicit Common Limits; refuses integral values outside the exact safe interval in any spelling and numbers whose value binary64 rounding would change, so headers with distinct values never share canonical bytes and every admitted header can be read again from its canonical bytes with the same digest; returns the initial chain digest. |
| `timed_chunk_digest` | Exact native sequence, stream, positive count, signed bounds, selected encoding and all decoded bytes; returns the unchanged timed-domain digest. |
| `metadata_chunk_digest` | Exact sequence, stream and nonempty source-side bytes; hashes count zero with no tick slots under the separate metadata prefix. |
| `fold_chain` | Complete lower-case previous-chain and chunk digests, decoded to their original 32-byte values in that order. |
| `index_digest` | A single pass over ordered bounded row objects; hashes the canonical array without accumulating the complete index. |

All identities include the `sha256:` prefix. Native integer fields reject
Boolean, fractional and overflowing values before little-endian encoding.
Original numeric integer tokens outside the exact safe JSON interval
[-9007199254740991,9007199254740991] refuse before canonical bytes are hashed.
Integral values must be in the safe interval regardless of token spelling, so
`9007199254740992.0`, `1e20` and `1e+21` are refused like `9007199254740992`.
Every admitted header can be read again from its canonical bytes with the same
digest. A number that rounding would change, such as `1e-400`, has no canonical
bytes: the Toolkit refuses it as `unsupported_canonical_number`.
Native wide counts and ticks still use their schema-defined decimal strings.
Canonical DVS columns require exactly 15 bytes per event. A metadata payload's
actual positive length is hashed; null bounds are never replaced with 0.
Changing bytes, order, sequence or the selected domain changes the identity.

Header and index operations require explicit Common `Limits`. Index callers
also supply positive `max_rows` and `max_index_bytes`. The latter bounds both
the cumulative original input and canonical index bytes, including commas and
array delimiters. Counters never reset between rows. Common's per-row JSON,
blob and depth bounds remain in force. Native source, buffer and index-storage
budgets are separate caller responsibilities.

The digest operations do not decode auxiliary bytes, recompute event extrema,
validate index offsets or construct a complete container. Those checks remain
with the source codec and complete reader/writer. An empty index can be hashed,
but a metadata-only chunk cannot be silently treated as an empty recording.
A matching component hash supplies neither a signature nor complete verification.

::: spike_log.container_digests

## Packaged container schema

The package distributes the Draft 2020-12 `spike_log.container.v1` schema,
identified as `urn:gotm:schema:spike_log.container.v1` (its reviewed design
differs only in carrying the draft prefix `urn:gotm:design:` on its `$id` and
its reference to the manifest), and an offline structural validator. Validation enforces Common strict
JSON admission under explicit `Limits`, rejects integer tokens and integral
numbers outside the exact safe interval and any number whose value binary64
rounding would change, and
resolves the statically pinned `/claims` reference against the installed Common
manifest schema without network access.

```python
from spike_log import CONTAINER_SCHEMA_ID, container_schema_bytes, validate_container_schema
```

`CONTAINER_SCHEMA_URI` is the schema's `$id`, and `CONTAINER_SCHEMA_SHA256` is the
digest of its packaged bytes. `validate_container_schema` returns one `SchemaIssue`
for each refusal, with the `pointer` to the member, the `validator` keyword and a
fixed `detail` that never repeats a received value.

An empty issue tuple establishes closed Draft 2020-12 structural conformance
only. It does not decode binary column payloads, verify container digest chains
or raw index byte offsets, qualify source codecs, verify detached signatures or
accept scientific claims.

::: spike_log.container_schema

## Select an exact window from a recording

Open the complete source with `spike_log.container.replay.open_timed_replay`
and its earlier native selection, detached manifest and eligible Common
report for the selected registry and policy. Create a `SlicePlan`
with the exact source container, manifest and derivation environment, and
save its canonical bytes before creating the slice. Pass the open replay,
the unchanged plan file and the new output directory to `write_slice`.
The replay starts at its first occurrence.

Windows use signed original ticks with an inclusive start and exclusive stop.
An exclusive stop one past the largest signed 64-bit tick includes that tick.
Select an ascending tuple of stream identifiers. For logical streams,
`LogicalChannels` can limit the selected units within an included stream.
The earlier unit inventory stays intact, including silent units. For DVS,
stream selection keeps the original sensor geometry and polarities.

The derived container keeps original ticks, duplicate occurrences, explicit
ordering and any required logical capture-window carrier. A time window can
have zero timed events while retaining that original metadata. The
`ordinals.u64le` file contains one unsigned little-endian 64-bit position in
the parent for each selected event. The new plan and provenance bind those
positions, the parent and the earlier scope. The slice records its own
header, chunk chain, index, footer and detached Common manifest identities.

The output directory contains `plan.json`, `provenance.json`,
`ordinals.u64le`, `recording.slog`, `selection.json` and the completed
`manifest.json`. Supply the new selection as `--selection` when verifying
or replaying the derived recording. Python consumers can pass the same file
bytes to `spike_log.container.selection_wire.decode_selection` with the
selected Toolkit limits, then pass the returned selection to the native
reader. The reader verifies the recording and its evidence with that context.
Retain the source and derivation objects required by the selected registry
for detached verification.
The slice has unsigned authenticity. Its native and detached claim arrays
carry one identical structural claim naming the parent manifest and recording.
The claim also refers to the original input-only plan.
The detached manifest binds the completed native file as its payload
and the exact emitted selection as its source. Before releasing any records,
verified replay compares the entire claim with the expected structural claim,
including the scope and limitations, and checks the selection bytes. The
provenance preserves the source's actual authenticity, Common eligibility,
current eligibility, domain status
and exact registry and policy references. The command reports the unsigned
slice status alongside the original Common result. An unsigned source is
admitted only with Common eligibility, refused current eligibility and an
unevaluated domain status.

The manifest appears after native and Common closure validation succeeds.
If a write or validation fails, use a fresh directory for any new attempt.
Operational admission and interpretation follow the consuming application's
own policy.

::: spike_log.container.slice_plan.LogicalChannels

::: spike_log.container.slice_plan.SlicePlan

::: spike_log.container.selection_wire.decode_selection

::: spike_log.container.slice.write_slice

::: spike_log.container.slice.SliceResult

## Installed recording commands

`spike-log inspect` consumes the ordered file and verifies framing, chunk
digests, index positions and the footer. Its JSON result includes the
actual original header, counts, raw reference and `wire` scope. A wire
failure includes the observed byte position when available.

```sh
spike-log inspect recording.slog --limits limits.json \
  --wire-limits wire-limits.json --scratch ./scratch
```

`verify` also accepts the earlier `--selection`, the detached
`--manifest`, the selected Toolkit `--registry` and its flat local
`--objects` directory. The selection contains the exact earlier
`preamble`, `streams`, `capture_window` and `capture_projection`.
The preamble contains `claims`, `source_ref`, `environment_ref` and
`header`. Each DVS stream specifies `kind`, `stream_id`, `width`,
`height` and `polarity`. Each logical stream specifies `kind`,
`stream_id`, `unit_ids` and `max_units`. Logical unit identifiers
and capture-window counts use exact decimal strings. `max_units` is at
least 1. It is a number up to 9007199254740991 and a decimal string above it.
Use null for an absent capture window or projection. This context comes from the
existing source plan and source receipt.

All commands take finite Common limits, wire limits and an existing scratch
directory. The Common limits file supplies all six positive integer bounds.
The wire file contains `max_output_bytes`, `max_index_bytes`,
`max_payload_bytes`, `max_chunks` and `max_events` as JSON integers.
The command reads each selected control file from one inspected regular-file
descriptor within its byte limit. On platforms that support refusing symlinks
at open time, the selected control file must be a regular file itself.
The source values, registry, selected limits and manifest are immutable
inputs during an operation.

For `replay` and `slice`, supply both a Common `--declaration` and a
fresh `--verification-request` directory. The Toolkit launch verifies
the actual source declaration and publishes its request into the
selected local object store. The Spike Log operation checks this actual
report against the native and detached source identities before creating
its own `--output` directory. Use `--require-current` when the caller
requires current eligibility. Unsigned sources can replay only with
Common eligible, current refused and domain unevaluated. The report
preserves the source status for each field.

`replay` takes `--max-replay-bytes`, `--mode` and
`--max-schedule-ns`. Scaled delivery accepts `--time-scale` as an exact
positive integer or fraction. It writes event records, monotonic
observations and the completed local receipt. Every event and timing-observation row carries
`authenticity: "unsigned"`. The receipt records that same result status
and the actual source report's authenticity, Common, current and domain
status alongside the selected registry and policy references.
`slice` takes the
earlier `--plan`, `--max-replay-bytes`, `--max-spool-bytes` and the
derivation `--principal`. The result reports references for the new
container, manifest and native selection alongside the preserved
original ordinal bindings.

Completed commands write one JSON object to stdout. A refusal writes one
JSON object with the observed reason to stderr. Exit codes distinguish
completed operations (0), invalid selections (2), unavailable inputs
or required verification (3), integrity failures (4), and failed local
execution or exhausted resources (5).

## Record from a retained simulator observation

`spike-log record` accepts the exact original simulator observation,
the earlier `--plan` and the complete earlier `--receipt`. Use the
earlier native `--selection` for that full logical capture window,
along with `--limits`, `--wire-limits`, `--scratch`, `--registry` and
the selected `--objects` store. Specify the output directory and
the conversion producer's `--principal`.

```sh
spike-log record simulator-output.json --plan capture-plan.json \
  --receipt capture-receipt.json --selection native-selection.json \
  --limits limits.json --wire-limits wire-limits.json --scratch ./scratch \
  --registry registry.json --objects ./objects --output ./recorded \
  --principal "local simulation archive"
```

The simulator adapter recognises neuron-by-step and step-by-neuron
matrices and binary channel output. It validates the exact source identity,
earlier time mapping, complete unit population, original consumed inputs
and completed receipt. It compares each decoded occurrence with the
earlier execution trace and preserves the required logical capture-window
carrier. The bytes of the earlier source plan, receipt and observation
are explicit inputs. Other original objects resolve from the selected
offline store.

The output directory receives `recording.slog`, `recorded.json`
and the completed detached `manifest.json`. The completion receipt
contains the exact source, plan, original receipt, registry, selected
limits, original header and observed native output. The command publishes
`manifest.json` last, after it writes and verifies the recording and receipt.
A matching retry returns the completed result without rewriting it.
A different request or an incomplete destination is refused.

If another process is still recording to that destination, retry after it
publishes the manifest. If the writer was interrupted before publishing the
manifest, use a new output directory for a fresh attempt. The partial result
remains available for inspection.

The detached manifest retains the original claim inventory. Current
eligibility requires separate consumer verification.
