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

Local repository and validation infrastructure are under construction. No domain runtime or release has been published.

### Changed

- Identify the packaged `spike_log.container.v1` wire schema and its `claims` reference to the Evidence Manifest Toolkit manifest schema in the `urn:gotm:schema:` namespace so every external `$ref` target matches its pinned dependency's `$id`; no other byte of the reviewed schema changes.
