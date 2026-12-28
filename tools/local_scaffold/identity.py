# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance


"""Reviewed identity constants for local repository validation."""

from datetime import UTC, datetime
from typing import Final

REPOSITORY: Final = "SPIKE-LOG"


GROUP: Final = "SC-NEUROMORPHIC-COMPUTING-SYSTEMS"

#: The Tier-0 lifecycle phase: the repository is published at its canonical public remote.
LIFECYCLE: Final = "public_repository"

#: The canonical public remote: the lower-case repository name under the owner account.
PUBLIC_REMOTE: Final = "https://github.com/anulum/spike-log"


SPDX_PREFIX: Final = "SPDX-License-Identifier" + ":"


#: The first end year of a notice; the last one is the current year in UTC.
FIRST_END_YEAR: Final = 2026


def accepted_years(now: datetime | None = None) -> range:
    """Return the end years that a notice may carry at one instant.

    Parameters
    ----------
    now : datetime | None
        Aware instant, or None for the current time.

    Returns
    -------
    range
        Every year from 2026 to the UTC year of the instant.
    """
    last = (datetime.now(UTC) if now is None else now.astimezone(UTC)).year
    return range(FIRST_END_YEAR, last + 1)


def header_lines(year: int) -> list[str]:
    """Return the seven ownership lines of a file without a description of its own.

    Parameters
    ----------
    year : int
        End year of the concepts and code lines.

    Returns
    -------
    list[str]
        Six fixed owner, licence and contact lines and the general file description.
    """
    return [
        SPDX_PREFIX + " AGPL-3.0-or-later",
        "Commercial license available",
        f"© Concepts 1996–{year} Miroslav Šotek. All rights reserved.",
        f"© Code 2020–{year} Miroslav Šotek. All rights reserved.",
        "ORCID: 0009-0009-3560-0851",
        "Contact: www.anulum.li | protoscience@anulum.li",
        "SPIKE-LOG — source and configuration provenance",
    ]


REQUIRED: Final = [
    (".editorconfig", "file"),
    (".gitattributes", "file"),
    (".github/CODEOWNERS", "file"),
    (".github/FUNDING.yml", "file"),
    (".github/ISSUE_TEMPLATE/bug_report.yml", "file"),
    (".github/ISSUE_TEMPLATE/config.yml", "file"),
    (".github/ISSUE_TEMPLATE/feature_request.yml", "file"),
    (".github/dependabot.yml", "file"),
    (".github/pull_request_template.md", "file"),
    (".github/workflows/ci.yml", "file"),
    (".github/workflows/codeql.yml", "file"),
    (".github/workflows/dependency-review.yml", "file"),
    (".github/workflows/fuzz.yml", "file"),
    (".github/workflows/link-check.yml", "file"),
    (".github/workflows/docs.yml", "file"),
    (".github/workflows/interpreters.yml", "file"),
    (".github/workflows/pre-commit.yml", "file"),
    (".github/workflows/sbom.yml", "file"),
    (".github/workflows/scorecard.yml", "file"),
    (".github/workflows/security-audit.yml", "file"),
    (".gitignore", "file"),
    (".pre-commit-config.yaml", "file"),
    (".taplo.toml", "file"),
    (".yamllint.yaml", "file"),
    (".zenodo.json", "file"),
    ("ARCHITECTURE.md", "file"),
    ("CHANGELOG.md", "file"),
    ("CITATION.cff", "file"),
    ("CODE_OF_CONDUCT.md", "file"),
    ("CONTRIBUTING.md", "file"),
    ("CONTRIBUTORS.md", "file"),
    ("GOVERNANCE.md", "file"),
    ("LICENSE", "file"),
    ("LICENSES", "directory"),
    ("MAINTAINERS.md", "file"),
    ("Makefile", "file"),
    ("NOTICE.md", "file"),
    ("README.md", "file"),
    ("REUSE.toml", "file"),
    ("ROADMAP.md", "file"),
    ("SECURITY-INSIGHTS.yml", "file"),
    ("SECURITY.md", "file"),
    ("SUPPORT.md", "file"),
    ("VALIDATION.md", "file"),
    ("codemeta.json", "file"),
    ("codemeta.json.license", "file"),
    ("docs/ARCHITECTURE.md", "file"),
    ("docs/THREAT_MODEL.md", "file"),
    ("docs/adr/0001-repository-boundary.md", "file"),
    ("pyproject.toml", "file"),
    ("src/spike_log/__init__.py", "file"),
    ("src/spike_log/dvs_columns.py", "file"),
    ("src/spike_log/logical_records.py", "file"),
    ("src/spike_log/py.typed", "file"),
    ("src/spike_log/py.typed.license", "file"),
    ("docs/native-payloads.md", "file"),
    ("requirements-dev.txt", "file"),
    ("tests", "directory"),
    ("tools/preflight.py", "file"),
    ("repository-domain.json", "file"),
    ("schemas/repository-domain.schema.json", "file"),
    ("capability-inventory.json", "file"),
    ("mkdocs.yml", "file"),
    ("tools/check_repository_metadata.py", "file"),
    ("tools/check_source_provenance.py", "file"),
    ("tools/check_workflow_policy.py", "file"),
    ("tools/check_dependency_alignment.py", "file"),
    ("tools/check_documentation.py", "file"),
    ("tools/check_repository_inventory.py", "file"),
    ("docs/assets/anulum_logo_company.jpg", "file"),
    ("docs/assets/anulum_logo.png", "file"),
    ("docs/assets/fortis_studio_logo.jpg", "file"),
    ("repository-domain.json.license", "file"),
    ("schemas/repository-domain.schema.json.license", "file"),
    ("capability-inventory.json.license", "file"),
    (".zenodo.json.license", "file"),
    ("requirements-dev.in", "file"),
    ("requirements-interpreters.in", "file"),
    ("requirements-interpreters.txt", "file"),
    ("dependency-provenance.json", "file"),
    ("dependency-provenance.json.license", "file"),
    ("docs/index.md", "file"),
    ("docs/validation-tooling.md", "file"),
    ("tests/test_repository_metadata.py", "file"),
    ("tests/test_source_provenance.py", "file"),
    ("tests/test_workflow_policy.py", "file"),
    ("tests/test_dependency_alignment.py", "file"),
    ("tests/test_documentation.py", "file"),
    ("tests/test_repository_inventory.py", "file"),
    ("tests/test_preflight.py", "file"),
    ("workflow-policy.json", "file"),
    ("workflow-policy.json.license", "file"),
    (".make/quality.mk", "file"),
    (".make/environment.mk", "file"),
    (".make/fixtures.mk", "file"),
    ("tools/reproduce_dependency_provenance.py", "file"),
]


FORBIDDEN: Final = [
    ".coordination",
    ".env",
    "04_ARCANE_SAPIENCE",
    "AGENTS.md",
    "BACKUP",
    "CLAUDE.md",
    "CODEX.md",
    "GEMINI.md",
    "GROK.md",
    "KIMI.md",
]


PLANNED: Final = ["spike_log.container.v1"]


FUNDING: Final = {
    "github": "anulum",
    "buy_me_a_coffee": "anulum",
    "custom": [
        "https://buy.stripe.com/4gM00kbiMdjAberaYz5J601",
        "https://www.paypal.com/donate?hosted_button_id=4X5F6DNT934HY",
        "https://go.twint.ch/1/e/tw?tw=acq.lJTAypb8SL2s8vPg7fL0ubi2C220ajOH0BEQn1aKfEJIiIakLpt8jlEv8XdQ9tCp.",
        "https://anulum.li/contact.html",
    ],
}


NATIVE_FILE_PURPOSES: Final = {
    "src/spike_log/cli/__init__.py": "SPIKE-LOG — installed domain commands",
    "src/spike_log/cli/inputs.py": "SPIKE-LOG — closed command inputs",
    "src/spike_log/cli/main.py": "SPIKE-LOG — installed command entry",
    "src/spike_log/cli/operations.py": "SPIKE-LOG — command operations",
    "src/spike_log/cli/outcome.py": "SPIKE-LOG — command outcomes",
    "src/spike_log/cli/record.py": "SPIKE-LOG — installed recording operation",
    "src/spike_log/container/__init__.py": "SPIKE-LOG — native container construction",
    "src/spike_log/container/capture_window.py": "SPIKE-LOG — logical capture window",
    "src/spike_log/container/cursor.py": "SPIKE-LOG — bounded raw JSON traversal",
    "src/spike_log/container/delivery.py": "SPIKE-LOG — local timed delivery",
    "src/spike_log/container/framing.py": "SPIKE-LOG — container framing",
    "src/spike_log/container/identities.py": "SPIKE-LOG — names of the container and manifest formats",
    "src/spike_log/container/limits.py": "SPIKE-LOG — resource failures",
    "src/spike_log/container/local_input.py": "SPIKE-LOG — bounded native file acquisition",
    "src/spike_log/container/manifest.py": "SPIKE-LOG — detached manifest binding",
    "src/spike_log/container/native.py": "SPIKE-LOG — native payload verification",
    "src/spike_log/container/reader.py": "SPIKE-LOG — ordered wire inspection",
    "src/spike_log/container/record_artefacts.py": "SPIKE-LOG — verified recording receipts",
    "src/spike_log/container/recording.py": "SPIKE-LOG — simulator record publication",
    "src/spike_log/container/replay.py": "SPIKE-LOG — bounded logical replay",
    "src/spike_log/container/schedule.py": "SPIKE-LOG — exact replay scheduling",
    "src/spike_log/container/selection_wire.py": "SPIKE-LOG — portable native selection",
    "src/spike_log/container/sim_capture.py": "SPIKE-LOG — retained simulation bindings",
    "src/spike_log/container/sim_observation.py": "SPIKE-LOG — retained simulated observations",
    "src/spike_log/container/sim_plan.py": "SPIKE-LOG — earlier simulator plan",
    "src/spike_log/container/slice.py": "SPIKE-LOG — slice publication",
    "src/spike_log/container/slice_manifest.py": "SPIKE-LOG — slice manifest",
    "src/spike_log/container/slice_plan.py": "SPIKE-LOG — selection and derivation plan",
    "src/spike_log/container/slice_records.py": "SPIKE-LOG — selected record batches",
    "src/spike_log/container/structural_slice_claim.py": "SPIKE-LOG — unsigned slice claims",
    "src/spike_log/container/writer.py": "SPIKE-LOG — bounded container output",
    "tests/domain/test_public_name_documentation.py": "SPIKE-LOG — documentation of every public name",
    "tests/domain/test_recording_commands.py": "SPIKE-LOG — command result regression tests",
    "tests/domain/test_native_selection.py": "SPIKE-LOG — native selection round trips",
    "src/spike_log/container_digests.py": "SPIKE-LOG — native container digest preimages",
    "src/spike_log/container_schema.py": "SPIKE-LOG — packaged container schema validation",
    "src/spike_log/_schemas/spike_log.container.v1.schema.json.license": (
        "SPIKE-LOG — packaged container schema"
    ),
    "tests/domain/test_container_digests.py": "SPIKE-LOG — independent container digest preimages",
    "tests/domain/test_container_schema.py": (
        "SPIKE-LOG — packaged container schema validation contracts"
    ),
    "tests/test_environment_inputs.py": "SPIKE-LOG — actual pre-mutation environment checks",
    "tools/local_scaffold/bootstrap_bindings.py": "SPIKE-LOG — frozen environment input identities",
    "tools/local_scaffold/bootstrap_inputs.py": "SPIKE-LOG — read-only environment input verification",
    "tools/local_scaffold/bootstrap_cli.py": "SPIKE-LOG — environment input command",
    "tools/check_environment_inputs.py": "SPIKE-LOG — public environment input check",
    "tools/local_scaffold/provenance_wheels.py": "SPIKE-LOG — complete local wheel member and installed byte identity",
    "tools/local_scaffold/provenance_local.py": "SPIKE-LOG — hash-bound first-party and maintained dependency sources",
    "tests/test_provenance_local.py": "SPIKE-LOG — actual local dependency source reconstruction",
    "tests/test_provenance_local_boundaries.py": "SPIKE-LOG — local source refusal boundaries",
    "tests/domain/test_dvs_ordering.py": "SPIKE-LOG — declared event order and occurrence conservation",
    "tests/test_documentation_fragments.py": "SPIKE-LOG — actual Markdown fragment normalisation and native hook wiring",
    "tests/test_processes.py": "SPIKE-LOG — synchronous process calling-context contract",
    "tests/test_provenance_record_identity.py": "SPIKE-LOG — native distribution and selected record version correspondence",
    "tests/test_report_scopes.py": "SPIKE-LOG — existing operation report scopes and owning consumers",
    "tools/local_scaffold/documentation_fragments.py": "SPIKE-LOG — canonical local documentation fragment spellings",
    "src/spike_log/__init__.py": "SPIKE-LOG — native event payload codecs",
    "src/spike_log/dvs_columns.py": "SPIKE-LOG — canonical DVS event columns",
    "src/spike_log/logical_records.py": "SPIKE-LOG — logical source record bytes",
    "tests/domain/__init__.py": "SPIKE-LOG — native format test namespace",
    "tests/domain/test_dvs_columns.py": "SPIKE-LOG — canonical event column contracts",
    "tests/domain/test_logical_records.py": "SPIKE-LOG — logical output record contracts",
    "docs/native-payloads.md": "SPIKE-LOG — native payload API and typing",
    "src/spike_log/py.typed.license": "SPIKE-LOG — native payload API and typing",
}


def source_header(name: str, year: int) -> list[str]:
    """Return the exact seven ownership fields for one maintained source kind.

    Parameters
    ----------
    name : str
        Lexical root-relative path; only fixed owned native paths use their
        descriptive module purpose. Unknown paths retain the original header.
    year : int
        End year of the concepts and code lines.

    Returns
    -------
    list[str]
        All six unchanged ownership fields and the exact fixed project purpose,
        detached from the installation constants.
    """
    lines = header_lines(year)
    return [*lines[:6], NATIVE_FILE_PURPOSES.get(name, lines[6])]


def notice_year(name: str, text: str, years: range) -> int | None:
    """Find the end year of the complete notice that a maintained file starts with.

    Parameters
    ----------
    name : str
        Lexical filename; it selects the invisible, bare or hash-comment syntax and the purpose line.
    text : str
        Decoded text of the file.
    years : range
        Accepted end years of the concepts and code lines, which carry the same one.

    Returns
    -------
    int | None
        The end year, or None when the text starts with no accepted notice.
    """
    for year in years:
        lines = source_header(name, year)
        if name.endswith((".md", ".html")):
            expected = "<!--\n" + "\n".join(lines) + "\n-->"
        elif name.endswith(".license"):
            expected = "\n".join(lines) + "\n"
        else:
            expected = "\n".join("# " + line for line in lines)
        if text.startswith(expected):
            return year
    return None
