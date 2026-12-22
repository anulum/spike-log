<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SPIKE-LOG — source and configuration provenance
-->
# Changelog

## [Unreleased]

### Security

- The CodeQL actions move from 4.39.4 to 4.39.7, which fixes GHSA-r4rr-x8p7-qv2x.
  The workflow sets neither affected input.
- The CodeQL analysis uses the command-line tool 2.27.7 instead of 2.27.1, which fixes
  GHSA-xxjw-29hm-5vc9.

### Added

- The README shows the DOI of the archived 0.1.0 release, 10.5281/zenodo.25508438
  for all versions. `CITATION.cff` carries the version, the release date and both
  DOIs, and the documentation check accepts only these two.

### Changed

- The payload API page describes `CONTAINER_SCHEMA_URI`, `CONTAINER_SCHEMA_SHA256`
  and `SchemaIssue`. A test holds the page to the exported names.
- A native selection writes a `max_units` above 9007199254740991 as a decimal string,
  because a JSON number of that size can lose digits. Smaller bounds are written as
  before, and the reader still takes numbers.

### Fixed

- The licence change tests give the licence checker at least 56 seconds instead of
  four, so a busy machine no longer fails them.
- Two tests that watch system calls have wider time limits, so a busy machine no
  longer fails them.

### Repository hygiene

- The section for 0.1.0 lists its changes as categorised points.
- The prose of the documents, sources, tools and tests uses British spelling.

## [0.1.0] - 2026-12-22

First archived source release. No package is published to a package index, and no
capability is qualified.

### Security

- The development lock moves `filelock` from 4.2.9 to 4.3.0, which fixes its
  open advisories of medium and low severity.

### Added

- Commands `spike-log record`, `inspect`, `verify`, `replay` and `slice`, with
  bounded file access and explicit registry and verification inputs.
- Unsigned slices bound to the parent recording, the parent manifest and the
  original plan. Verification refuses a change to either file.
- `docs/coverage-debt.md` with the four guards that are excluded from coverage,
  each with the test that proves why no input reaches it. A test refuses any
  other exclusion.
- Tests of recording, verification, replay and slicing under the Toolkit's
  self-bound launch and over a signed manifest, for simulator captures, DVS
  recordings and derivatives of another producer.
- Tests of the wire, native, capture-window, framing, writer, slice plan and
  command refusals.

### Changed

- The package declares version 0.1.0 instead of the placeholder 0.0.0.dev0.
- The documentation describes the five commands as present and unqualified.
- The archive metadata titles the record "SC NEUROMORPHIC COMPUTING SYSTEMS Spike
  Log" and describes the container and its commands.
- The hosted suite runs in six shards that are balanced by recorded durations. The
  `Infrastructure tests` job requires every shard and applies the 100 % coverage
  threshold to the combined data.
- The packaged `spike_log.container.v1` schema and its `claims` reference use the
  `urn:gotm:schema:` namespace.

### Fixed

- `header_digest` and `validate_container_schema` refuse a JSON number whose value
  binary64 rounding would change. Before, `1e-400` and `0` shared one digest.
- Both functions refuse an integral value outside the safe integer interval in any
  spelling. Before, `9007199254740992.0` and `1e20` were admitted.
- A file whose content exceeds its stated size is refused in a test that reads
  procfs, which states size 0.
- The provenance capture tests no longer leave directories in `.tool-cache`, and
  the inventory report test passes when it runs again in the same checkout.
