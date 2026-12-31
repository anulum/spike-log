<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SPIKE-LOG — source and configuration provenance
-->

# Security

Report suspected vulnerabilities privately to <protoscience@anulum.li> or [ANULUM contact](https://anulum.li/contact.html). Include a finite safe reproduction, affected command and source/lock identity. Do not publish credentials, keys, private recordings or personal data.

Current supported scope is Linux: the package on Python 3.13.18 up to 3.15, the development environment on 3.13.18. It covers the recording commands, the payload codecs and the local repository validation. Fixes go into the main branch and the next release. Diagnostic output is bounded and contains fixed authored reasons. Missing tooling, incomplete scans, interruptions and invalid provenance refuse acceptance. See [the threat model](docs/THREAT_MODEL.md) for residual risks and process ownership.

There is no released signer, key store or deployed verification service. This repository makes no security certification or scientific qualification claim.
