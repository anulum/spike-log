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

- Every declaration of `evidence-manifest-toolkit` names its repository and commit. PyPI does not
  know this name, so an installation without the hashed lock could have taken the package of whoever
  registers it. Releases 0.1.0 and 0.1.1 declare the bare name; install them only with the lock.
- `CONTRIBUTING.md` replays the lock with the vendored wheels; the former command asked PyPI for the
  same name.
- The documentation check refuses a command that installs `spike-log` or `evidence-manifest-toolkit`
  by the bare name, wherever the name stands in the command, and a test refuses a declared package
  without a known source.
- The development lock moves `pymdown-extensions` from 14.0.1 to 14.1, which repairs four advisories
  on denial of service through crafted Markdown. Only the documentation build uses the package.

### Added

- `CITATION.cff` names the DOI of the archived 0.1.1 release, 10.5281/zenodo.25630772.
- `codemeta.json` describes the software in the CodeMeta 2.0 vocabulary. A test holds it to
  `CITATION.cff`, `.zenodo.json` and `repository-domain.json`.
- `MAINTAINERS.md` names the sole maintainer and states a bus factor of one.
- `SECURITY-INSIGHTS.yml` describes the repository in the OpenSSF Security Insights 2.2.0 form.
  A test holds its links to present files and its tools to the workflows that run them.
- The inventory check requires these files, and the licence record of `codemeta.json`.
- Every hosted job first runs `step-security/harden-runner` 2.24.1 in audit mode, which records its
  outgoing connections and blocks none.
- A workflow reviews the dependency changes of every pull request with
  `actions/dependency-review-action` 5.0.1 and fails at an advisory of any severity.
- The lint refuses a function with a cyclomatic complexity above 36, the highest value in the
  source. A test holds the ceiling to that value.
- Commit hooks refuse American spelling, faulty Markdown, YAML and TOML, a staged secret and a commit
  subject without the Conventional Commits form. `make text` checks the spelling and the three file
  formats over every tracked file, and `make quality` ends with it.
- Property tests draw event payloads, containers, selections, slice plans and simulator evidence. What
  was written is read back unchanged. A changed file is refused or read exactly as it stands, and
  changed simulator evidence never yields other events. The cases follow from each test and from the
  loaded project modules, and a rare accepted change stands as an explicit example.
- The Python and JSON examples of the documentation run in the tests as they are printed.
- A test compares the public names with the newest release. An incompatible change fails until the
  changelog names it with its full path.
- A warning fails the test that causes it. The last published run of all 2 452 tests had none.
- `make structure` refuses an import against the layers of the package, a dependency that is not
  declared or not used, and a docstring that does not agree with its signature. `make quality` runs
  it. `make dead-code` lists unused names and refuses nothing.
- The tests run in a random order. Every run prints the seed that repeats it.
- `make code-rules` holds the source to six Semgrep rules, among them no shell, no `eval` and no
  pickle. It runs with every change.
- `make lock-advisories` asks the OSV database about every package of the three locks, with
  osv-scanner. It runs with every change.
- `make link-check` asks the external links of the documentation. It runs every Monday.
- Hosted CI also runs the domain tests on Python 3.14.11 and 3.15.3, against the built package. The
  declared range of the package stays at Python 3.13. `make interpreter-environment` and
  `make interpreter-tests` do the same in a checkout.
- The README opens with the header of the project, shows the hosted check, the licence and two ways to
  support the work, and closes with the owner's marks. The marks lie in `docs/assets/brand/`.

### Changed

- The three logos stand under `LicenseRef-Owner-Supplied-Emblem` instead of the AGPL, as in the other
  repositories of the group. Copies from earlier releases keep the licence they came with.
- Texts, messages and names use British spelling. The development commands take `--artefacts`
  instead of `--artifacts`, and `make test` reads `LOCAL_SOURCE_ARTEFACTS`. Fields and values of
  recordings keep their published spelling.
- The refusal of a timed delivery names the `modelled-seconds` timebase.
- The internal module `spike_log.container.record_artifacts` is now
  `spike_log.container.record_artefacts`. It has no public name.
- The development lock adds conventional-pre-commit 4.5.0, deptry 0.25.1, hypothesis 6.179.0,
  import-linter 2.18, pydoclint 0.12.1, pytest-randomly 5.1.0, rumdl 0.4.4, taplo 0.9.3, typos
  1.53.0, vulture 2.16 and yamllint 1.38.0, and moves types-PyYAML to 6.0.12.20261226. None is a
  runtime dependency.
- The development lock and the interpreter fixtures move `coverage`, which measures the tests, from
  7.18.0 to 7.18.1.
- The development lock moves `webcolors`, which jsonschema loads for its colour formats, from 25.10.0
  to 26.12.1.
- The downloads of the make files repeat a request up to four times within two minutes after a
  time-out or an answer of 408, 429, 500, 502, 503 or 504. A missing file still fails at once.
- The readiness check of the environment inputs reads at most 192 MiB instead of 128 MiB, because the
  selected development wheels alone take 132 MiB.
- `REUSE.toml` says why a path has another licence than the repository, and cites the recorded
  decision of the rights holder for the marks, the emblem and the logos.

### Fixed

- Two logo files no longer name in their metadata the program that wrote them.
- `spike-log verify`, `replay` and `slice` refuse a derived recording whose manifest names a parent
  without the manifest schema. If that parent was no manifest, they ended with a traceback instead
  of a finding.
- `spike-log slice` refuses a recording whose header declares a stream without `stream_id`, and
  `verify`, `replay` and `slice` refuse a recording whose `sliced_from` is no array. When the selected
  registry held a container schema that admits such a header, a derived recording ended with a
  traceback, and an original one with `null` or another empty value was accepted. The packaged schema
  admits neither.
- A selection file whose `max_units` is below 1 is refused when it is written and when it is read.
  Before, 0 and negative bounds were accepted, although they admit no unit.
- The reader refuses a chunk payload with `+` or `/` before it decodes the text. Python 3.15 decodes
  both with a warning and announces that a later version drops them.
- `validate_container_schema` refuses a number or a digest that ends with a line feed. The schema
  allows none, but the check read the end of a pattern as the end of the last line.
- The package declares `jsonschema` 4.26.0 and `referencing` 0.37.0, which it imports. Before, they
  came only with the evidence toolkit, in the same versions.
- The guide to the validation tools no longer implies an independent security review of the two
  packages from local sources. None exists.
- The limit after which the tests end a child process is ten minutes, and it only ends a child that
  hangs. Shorter limits ended tests on a busy machine.
- The tests of the runner's own time limits use 4 to 60 seconds instead of 0.2 to 10.
- The runner of the checks closes both pipes of a child whose output it refuses, and of a child that
  has not ended when the time for its cleanup is over. They stayed open until the garbage collector
  found them.
- The capture of the registry responses keeps one connection for all packages and repeats a request
  once when it loses the connection. Before, it opened 119 connections within seconds, and a single
  refused one ended the capture.
- `make fetch-environment-inputs` keeps one connection for all artefacts and repeats a request that
  loses it, twice at most and after a wait. Before, it opened a new connection for each of more than a
  hundred artefacts, and a single refused one ended the command.
- A test that ends a child also closes the pipes of that child. An open one made a later test fail.
- A preflight role with less than two seconds of the shared time left does not start and is recorded as
  not run. Before, it was started and killed, and nothing waited for its end.
- The tests that act while a check runs stop the process first. Before, they had one or two seconds
  for it, which a busy machine does not always allow.
- The test of the complete environment waits for the tests that change a package record in it.

## [0.1.1] - 2026-12-25

### Security

- The development lock moves ten tools past 50 published advisories, ten of them of high
  severity: `filelock`, `lxml`, `mkdocs-material`, `msgpack`, `platformdirs`,
  `pymdown-extensions`, `python-discovery`, `urllib3`, `uv` and `virtualenv`. None of them
  is a runtime dependency.
- The CodeQL actions move from 4.39.4 to 4.39.7, which fixes GHSA-r4rr-x8p7-qv2x.
  The workflow sets neither affected input.
- The CodeQL analysis uses the command-line tool 2.27.7 instead of 2.27.1, which fixes
  GHSA-xxjw-29hm-5vc9.

### Added

- The README shows the DOI of the archived 0.1.0 release, 10.5281/zenodo.25508438
  for all versions. `CITATION.cff` carries the version, the release date and both
  DOIs, and the documentation check accepts only these two.

### Changed

- The package declares version 0.1.1. The main branch still declared 0.1.0 after that release,
  although its runtime dependency and its behaviour had changed.
- The runtime and development locks move `rpds-py`, which the schema check uses, from 2026.9.1 to
  2026.12.2.
- The payload API page describes `CONTAINER_SCHEMA_URI`, `CONTAINER_SCHEMA_SHA256`
  and `SchemaIssue`. A test holds the page to the exported names.
- A native selection writes a `max_units` above 9007199254740991 as a decimal string,
  because a JSON number of that size can lose digits. Smaller bounds are written as
  before, and the reader still takes numbers.
- The runtime dependency `evidence-manifest-toolkit` moves from 0.0.0.dev0 to 0.1.0. With
  it, `pycryptodome` moves from 3.24.0 to 4.8.0 and `rpds-py` from 2026.6.3 to 2026.9.1.
- The toolkit now refuses a JSON number that binary64 rounding would change. Digests and
  schema validation therefore raise its `InputRefused` with the code
  `unsupported_canonical_number` instead of `ValueError`, and a selection that states
  such a number is refused.
- The development lock moves 57 further packages to their newest compatible releases and
  gains `ast-serialize`, which mypy requires. The test preparation fetches the
  locked `pyyaml` wheel, 6.0.5 instead of 6.0.3.
- The coverage role of the preflight reports the data of the last `make test` run instead of
  starting the whole test suite, which could not end within the 120 seconds of a role. It
  refuses missing data and data older than a source, tool or test file.
- `SECURITY.md` names the recording commands and the payload codecs in its scope, and
  `VALIDATION.md` states the coverage that the hosted checks require. Both described a
  repository without a package.
- `GOVERNANCE.md` states that the maintainer reviews every change, and `CONTRIBUTING.md` how
  changes reach the public repository.
- `CONTRIBUTING.md` names `poetry-core` as the builder of this package. It called it the builder
  of REUSE, which is installed from its published wheel.
- A registry response added to the vendored snapshot has an ownership note beside it. The
  source check accepts one text for that note, which names the publisher and
  `LicenseRef-PyPI-Metadata`.
- The source and documentation checks accept a notice whose end year is any year from 2026 to the
  current one, in UTC.

### Fixed

- Signature checks accept four valid Ed25519 encodings, those with the y coordinates 3
  and 4, which the former signature provider refused.
- The style, typing, documentation and security roles of the preflight read the package under
  `src` as well. They read only `tools` and `tests` before, unlike `make quality`.
- The notes on the vendored toolkit wheel state the build time that its records carry.
  A test compares both.
- The provenance tools read registry responses with texts of up to 256 KiB. The package
  description of `watchdog` 7.1.1 exceeds the former limit of 64 KiB, which stopped
  `make prepare-provenance-inputs`. Other inputs keep the former limit.
- The licence change tests give the licence checker at least 56 seconds instead of
  four, so a busy machine no longer fails them.
- Two tests that watch system calls have wider time limits, so a busy machine no
  longer fails them.
- The tests that read a record of system calls join a call which the record splits when
  another process reports before the call ends. Such a call counted as missing before.
- The tests give a child process 120 seconds before it counts as hung. The test that an
  interrupted call ends before its own deadline keeps that deadline above its limit.
- The test of a timed-out process group gives the group ten seconds to start instead of two.
- The tests that launch on the host's clock wait for its next NTP reply when the host ignored the
  last one. They failed before, although only the host's reply was unusable.
- The pause of that wait is tested with recorded replies. Its test coverage no longer depends
  on the state of the host's clock.

### Removed

- The repository descriptor and its schema no longer name a validation profile and its
  digests, which belonged to a document that is not published. A descriptor that still
  carries the field is refused.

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
