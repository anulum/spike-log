<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SPIKE-LOG — source and configuration provenance
-->
# Coverage debt

The combined hosted coverage of `src`, `tools` and `tests` must be 100 % of
statements and branches. No file is omitted and no pattern is excluded.

Five guards carry a `pragma: no cover`, because no input reaches them: Toolkit
already guarantees what they check. They stay in the code in case a later
Toolkit stops doing so, and are never removed for coverage. Each has an entry
in `tests/fixtures/coverage_exclusions.json` and a test in
`tests/domain/test_guard_invariants.py` that proves the behaviour it relies on.
`tests/test_coverage_exclusions.py` refuses any other exclusion and any
difference between the inventory and this table.

| File | Function | Why no input reaches the guard | Invariant test |
| --- | --- | --- | --- |
| `src/spike_log/cli/operations.py` | `_required` | Toolkit binds the whole closure of the content to the evaluation-time subject of a self-bound launch and raises the first mismatch there, so the launch refuses a corrupted object and never returns a mismatched report. | `test_a_corrupted_object_stops_the_launch_before_any_report` |
| `src/spike_log/container/manifest.py` | `_check_replay_report` | Toolkit requires a domain verifier for every content of the manifest schema and refuses current eligibility for it, whatever the signature state. | `test_no_report_over_a_manifest_is_current_or_evaluated_by_a_domain` |
| `src/spike_log/container/manifest.py` | `_check_replay_report` | The domain verdict of a Toolkit report has the single value not_evaluated. | `test_no_report_over_a_manifest_is_current_or_evaluated_by_a_domain` |
| `src/spike_log/container/slice_manifest.py` | `_SliceObjects.resolve_digest` | Toolkit asks for an object by digest alone only to acquire the authority behind a signature, and a slice is sealed without a signer. | `test_sealing_a_slice_asks_the_source_only_by_full_reference` |
| `src/spike_log/container_digests.py` | `_exact_json_number` | Toolkit reads the same bytes first and refuses every number whose exact decimal value differs from the shortest spelling of its binary64 value. | `test_toolkit_refuses_every_number_that_rounding_would_change` |
