<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SPIKE-LOG — source and configuration provenance
-->

<p align="center">
  <img src="docs/assets/spike-log_header.png" width="1280" alt="Spike Log: Event-stream containers, integrity checks and logical replay">
</p>

# SPIKE-LOG

[![CI](https://github.com/anulum/spike-log/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/spike-log/actions/workflows/ci.yml)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://spdx.org/licenses/AGPL-3.0-or-later.html)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25508438.svg)](https://doi.org/10.5281/zenodo.25508438)

SPIKE-LOG is a record and replay container for event streams. It stores ordered canonical events in chunked `.slog` files with an index, an integrity chain and capture provenance, and binds each file to a detached evidence manifest.

SPIKE-LOG is part of the **SC Neuromorphic Computing Systems** group (SC-NEUROMORPHIC-COMPUTING-SYSTEMS). The [group and project map](https://github.com/anulum/sc-neurocore/blob/main/docs/ecosystem.md) shows the whole programme and where this repository sits in it.

Five commands work today: record, inspect, verify, replay and slice. The [recording commands](docs/native-payloads.md#installed-recording-commands) describe their inputs, outputs and exit codes. Recording reads one source, a retained simulator observation. No adapter converts other files or captures from hardware, and of the source-native side streams in the design only the logical capture window is read.

The commands are tested, not qualified. Evidence maturity is `architecture_only`, and the inventories of qualified capabilities, public claims and qualified schemas are empty. No physical measurement has been made.

## Native payload API

The Python source package provides canonical DVS column and logical source
record codecs with explicit geometry, polarity, population and resource bounds.
See the [native payload API](docs/native-payloads.md) for the exact byte layouts,
public functions and examples. These payload operations do not qualify a
container, capture source, replay schedule or physical measurement.

## Repository tooling

The local scaffold has metadata/inventory checks and explicit dependency
source capture, prospective provenance generation and offline comparison.
Start with [local checks](docs/validation-tooling.md#first-local-checks);
[source preparation](docs/validation-tooling.md#offline-source-workflow)
explains inputs and retained outputs. These tooling commands are separate
from the event-stream commands. Registry capture
uses a bounded installed worker; its budget control and retained snapshot
behaviour are documented in the source workflow.

## Boundary

The product owns recording, replay, metadata inspection, complete container verification and provenance-preserving slicing. External format conversion belongs to SPIKE-FORMAT-BRIDGE. Event quality judgement and ground-truth generation belong to their own tools. LOOP-TIMING-WITNESS owns capture instrumentation; SC-NeuroCore owns neural adapters and model outputs.

Logical replay preserves original values, ticks and ordering. Requested native or scaled delivery does not guarantee wall-clock timing. A source-native side stream retains its exact codec identity; archiving bytes does not qualify unknown neural semantics.

See [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md), [validation](VALIDATION.md) and [security](SECURITY.md). Contribution and support routes are [CONTRIBUTING.md](CONTRIBUTING.md) and [SUPPORT.md](SUPPORT.md).

## Licence and citation

AGPL-3.0-or-later; a commercial licence is available through [Anulum](https://www.anulum.li). See [NOTICE.md](NOTICE.md), [LICENSE](LICENSE) and [CITATION.cff](CITATION.cff). The current version is 0.1.1. [10.5281/zenodo.25508438](https://doi.org/10.5281/zenodo.25508438) leads to the newest archived release; the first one, 0.1.0, is [10.5281/zenodo.25508439](https://doi.org/10.5281/zenodo.25508439). No package is published to a package index, and no service is hosted.

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-10-19. Requests for permission: contact the
rightsholder through the contact listed in this repository.
