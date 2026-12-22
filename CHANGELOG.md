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

The source release 0.1.0 is archived on Zenodo. The README shows its DOI
(10.5281/zenodo.25508438, all versions) and `CITATION.cff` carries the version, the
release date and both DOIs. The documentation check accepts these two DOIs and
the one badge, and still refuses every other DOI and badge.

## [0.1.0] - 2026-12-22

The first archived source release. No package is published to a package index,
and no capability is qualified.

The documentation now describes the record, inspect, verify, replay and slice
commands as present and unqualified. It had still called the container and its
runtime planned.

The package declares version 0.1.0 instead of the development placeholder
0.0.0.dev0. The archive metadata titles the record "SC NEUROMORPHIC COMPUTING
SYSTEMS Spike Log", so it names the group the repository belongs to, and
describes the container and commands that exist.

The hosted suite now runs in six duration-balanced shards instead of one job
close to its 20-minute bound. A plan job assigns every test module to exactly one
shard, longest first by the durations recorded on main, and checks the workflow
matrix against the planned count; each shard records its executed modules and
their durations; the `Infrastructure tests` job requires every shard to have run
its plan, combines the coverage data and applies the 100% threshold once. The
workflow policy admits the new jobs and the pinned cache and artifact actions.

### Added

- Add the installed spike-log commands for native recording, inspection,
  verification, replay and slicing. Commands use bounded file access and
  explicit registry and verification inputs.
- Bind unsigned slices to the parent recording, parent manifest and original
  input-only plan. The detached manifest covers the completed recording and
  emitted selection. Verification refuses changes to either file and claims
  that include output identities.

### Fixed

- Refuse a JSON number whose value binary64 rounding would change in `header_digest` and `validate_container_schema`. Before, `9007199254740993.0` and `9007199254740992.0`, `1e-400` and `0`, or `0.10000000000000000001` and `0.1` produced the same canonical bytes and therefore the same header digest; only integer tokens were guarded. A number is now admitted only when its value equals the shortest representation of its binary64 rounding, so headers with distinct values never share canonical bytes, while equal values written differently (`1.5` and `1.50`) still do.
- Refuse an integral value outside the safe integer interval
  [-9007199254740991,9007199254740991] in `header_digest` and
  `validate_container_schema`, however it is spelled. Before,
  `9007199254740992.0` and `1e20` were admitted, but their canonical spellings
  `9007199254740992` and `100000000000000000000` are refused by the same
  functions, so a header's own canonical bytes could not be hashed again.
  Integral values must be in the safe interval regardless of token spelling.
  Every admitted header can be read again from its canonical bytes with the
  same digest. The converse does not hold: a header refused as lossy, such as
  `{"x":1e-400}`, canonicalizes to `{"x":0}`, which is admitted.

### Changed

- Coverage is 100 % of statements and branches with four excluded guards, which
  `docs/coverage-debt.md` lists with the test that proves why no input reaches
  each one. A test refuses any other exclusion.
- Verification, replay and slicing are tested under Toolkit's actual self-bound
  launch and under its trusted report over a signed manifest, for simulator
  captures, DVS recordings and derivatives that another producer wrote. The
  hosted test jobs provide the host clock sample the launch reads.
- Tests that need an input path inside the repository create it with the `repository_scratch`
  fixture, which removes it after the test. The provenance capture and capture-budget tests no
  longer leave `capture-budget-*`, `make-capture-budget-*` or `provenance-capture-*` directories in
  `.tool-cache`.
- Refusals that need no Common report are tested. Wire refusals change one chunk member, index row,
  footer member or budget of a real recording (`tests/domain/test_wire_refusals.py`); native,
  capture-window, framing and writer refusals use containers written by the package's own writer
  (`tests/domain/test_native_refusals.py`); slice plans round-trip and refuse each contract rule
  over a recorded parent (`tests/domain/test_slice_plan_contract.py`); and each kind of command
  failure maps to its exit status and reason (`tests/domain/test_command_refusals.py`). A file
  whose content exceeds its stated size is now read from procfs, which states size 0, instead of
  being grown from a profiling callback whose lines coverage cannot measure.
- Verifying a recorded capture is tested from the command and the library.
  `tests/domain/test_simulation_verification.py` checks that `verify` reports the native and
  detached binding the recording produced, refuses a manifest of another recording, and withholds
  current verification, replay and slicing without an explicit Common launch, a request directory inside
  the output, half of the launch context, a foreign declaration and inexact quotas or time scales.
  The recording tests share the capture's record and command-file helpers.
- Recording a retained capture is tested through its detached manifest. The test registry
  holds the Toolkit manifest schema and the packaged container schema, and the capture carries
  one simulated claim. `tests/domain/test_simulation_recording.py` records each layout, checks the
  container against the packaged schema, retrieves an identical retry unchanged, and refuses an
  incomplete destination, another request, a changed manifest, a reordered stored recording and a
  registry without the payload path. The `record` command runs with the project's distribution
  metadata written by its own build backend, as an installation provides it.
- Retained simulator captures are tested from canonical source documents.
  `tests/domain/simulation_capture_inputs.py` builds a complete capture (plan, consumed inputs,
  observer output, Execute record, conversion observation and completed receipt) for each of the
  three observer layouts. `tests/domain/test_simulation_capture.py` checks that `prepare_capture`
  decodes each layout to its original occurrences and refuses each changed document, selection or
  limit at the check that owns it.
- No coverage exclusion remains. The capture worker's refusal of a non-local source kind is the tested
  `require_local_kind` in `tools/local_scaffold/provenance_local.py`, and the test helper's unmeasured
  child command is the tested `traced_command`, which takes the active measurement as an argument.
  The inventory-report test removes the output it writes into `.tool-cache`, so it passes when run again
  in the same checkout.
- The development lock moves filelock from 4.2.9 to 4.3.0, the release that fixes the open filelock
  security advisories Dependabot reports (medium and low; filelock is a development tool dependency).
  Only filelock moves. Its original registry response for 4.3.0 is captured with the repository's own
  capture function into `vendor/provenance-inputs`; every other retained response keeps its original
  bytes. The repository's provenance generator derives the record, including `official_metadata_sha256`
  over the raw response bytes, and reproduces `dependency-provenance.json` byte for byte; the lock,
  receipt and installed-graph bindings follow.
- Identify the packaged `spike_log.container.v1` wire schema and its `claims` reference to the Evidence Manifest Toolkit manifest schema in the `urn:gotm:schema:` namespace so every external `$ref` target matches its pinned dependency's `$id`; no other byte of the reviewed schema changes.
