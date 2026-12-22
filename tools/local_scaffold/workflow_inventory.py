# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance


"""Reviewed workflow inventory constants for local repository validation."""

from typing import Final, TypedDict

from .bootstrap_bindings import PYTHON_VERSION


class WorkflowSpec(TypedDict):
    """The exact trigger and job inventory for one reviewed analysis workflow."""

    triggers: list[str]
    jobs: list[str]


class JobSpec(TypedDict, total=False):
    """One owned job and its fixed command or same-revision reusable call."""

    owner: str
    category: int
    needs: list[str]
    command: str
    uses: str


class StepSource(TypedDict):
    """Explicit algorithm and digest for one complete parsed step sequence."""

    sha256: str


class WorkflowPolicy(TypedDict):
    """Closed build-time workflow parameters; input cannot weaken safety policy."""

    schema_revision: str
    workflows: dict[str, WorkflowSpec]
    jobs: dict[str, JobSpec]
    actions: dict[str, str]
    python_version: str
    job_timeout_minutes: int
    workflow_max_bytes: int
    workflow_max_lines: int
    permissions: dict[str, str]
    concurrency_group: str
    cancel_in_progress: bool
    platform: str
    step_inputs_sha256: dict[str, StepSource]
    workflow_inputs_sha256: dict[str, StepSource]


WORKFLOW_POLICY: Final[WorkflowPolicy] = {
    "workflow_inputs_sha256": {
        "ci.yml": {"sha256": "64445a0ef5fe296928ae6f30370aaf2626703dfe06bc2d8c8f8f17500b45baaa"},
        "codeql.yml": {
            "sha256": "d932d82eadd2c4f8ae02a260e3af0018adfd261d95f1f6d533968d9e9a1f4ada"
        },
        "docs.yml": {"sha256": "cc3043fa8b58b0a7e995f6327c0b0ad3243570777234f72328bbe7cf023db4aa"},
        "pre-commit.yml": {
            "sha256": "765be5afff7fbdc70472f073adeead987651e9e7d78584bd44e512695af2f1da"
        },
        "sbom.yml": {"sha256": "c4454ed5962a8130db551379512d81122790d470306fb4edfeb9624c19e6646a"},
        "scorecard.yml": {
            "sha256": "7139549d1ccd2903a9d541ea2d93de266ef426254718550e82923e670e28ae44"
        },
        "security-audit.yml": {
            "sha256": "d34c63ceaf96ef400447484df1741812cbdf89d0197a895ebc1454f0a68b38ef"
        },
    },
    "platform": "github.com",
    "step_inputs_sha256": {
        "ci.yml/complete": {
            "sha256": "27a8d67d28e7c37496270963292e378b2f9afa3bafdf3f98948e101a0851c1aa"
        },
        "codeql.yml/analysis": {
            "sha256": "ce7fdf2109e8c641694a16691ba72e116af4e489a62a58ac68f95735dcb77b98"
        },
        "docs.yml/render": {
            "sha256": "e67bc0eb8c111359a1ce053ae9871b8979b0cc8191c676656303b2fb11226b95"
        },
        "pre-commit.yml/quality": {
            "sha256": "2678b073d1c438825006a0d2872adad6eab92ee89c48442cb7e5c817278de652"
        },
        "pre-commit.yml/test-plan": {
            "sha256": "5d5a50097cb76bbe8ea6fa366eef02113f0918b77a69ee133d88ccae90f7027c"
        },
        "pre-commit.yml/test-shard": {
            "sha256": "4f941cbbf116cc1036fec74735d13cb95e4b3cdafec1d1e9326c416406a95817"
        },
        "pre-commit.yml/tests": {
            "sha256": "cd0e1fc2a41ef514cc85051e4ee2083c09943aa5bfe5ed8b53e07e800821c00a"
        },
        "sbom.yml/inventory": {
            "sha256": "3909e60821bfb1c2bfe8411f8e7b5fa6c0fee9fe5efa6e35a8c91fc73483f68d"
        },
        "scorecard.yml/configuration": {
            "sha256": "6652c0be51d92200ebd693cfee28a4d613f06a482078341798dc0c23c96766c8"
        },
        "security-audit.yml/dependency": {
            "sha256": "81f6a9075bc84f5d6e06914a088565516fbbd9f250abe5e63e2167d3783e7917"
        },
        "security-audit.yml/secrets": {
            "sha256": "a3f8840be9a8643fcdaed5c564c532da317ed44748f884a1fab10f87be5eb53d"
        },
        "security-audit.yml/static": {
            "sha256": "f5d5bd4f961e9ee391312b57d757dc7c64799c7d19f3ae005c2c9c0dfbf24c5b"
        },
        "security-audit.yml/workflow": {
            "sha256": "2cb4f5e492e81d57f5343c138a96ee32b5c155a6c1bc78f6f19133056a4de841"
        },
    },
    "schema_revision": "spike_log.local-workflow-policy.v1",
    "workflows": {
        "pre-commit.yml": {
            "triggers": ["workflow_call", "workflow_dispatch"],
            "jobs": ["quality", "test-plan", "test-shard", "tests"],
        },
        "docs.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["render"]},
        "codeql.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["analysis"]},
        "security-audit.yml": {
            "triggers": ["workflow_call", "workflow_dispatch"],
            "jobs": ["dependency", "static", "secrets", "workflow"],
        },
        "sbom.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["inventory"]},
        "scorecard.yml": {
            "triggers": ["workflow_call", "workflow_dispatch"],
            "jobs": ["configuration"],
        },
        "ci.yml": {
            "triggers": ["push", "pull_request", "workflow_dispatch"],
            "jobs": [
                "pre-commit",
                "docs",
                "codeql",
                "security-audit",
                "sbom",
                "scorecard",
                "complete",
            ],
        },
    },
    "jobs": {
        "pre-commit.yml/quality": {
            "owner": "local-validation-maintainer",
            "category": 2,
            "needs": [],
            "command": "make quality",
        },
        "pre-commit.yml/test-plan": {
            "owner": "local-validation-maintainer",
            "category": 4,
            "needs": [],
            "command": "make test-plan",
        },
        "pre-commit.yml/test-shard": {
            "owner": "local-validation-maintainer",
            "category": 4,
            "needs": ["test-plan"],
            "command": "make test-shard",
        },
        "pre-commit.yml/tests": {
            "owner": "local-validation-maintainer",
            "category": 4,
            "needs": ["test-shard"],
            "command": "make test-coverage",
        },
        "docs.yml/render": {
            "owner": "local-validation-maintainer",
            "category": 9,
            "needs": [],
            "command": "make docs",
        },
        "codeql.yml/analysis": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make source-analysis",
        },
        "security-audit.yml/dependency": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make dependency-security",
        },
        "security-audit.yml/static": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make static-security",
        },
        "security-audit.yml/secrets": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make secret-scan",
        },
        "security-audit.yml/workflow": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make workflow-security",
        },
        "sbom.yml/inventory": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make sbom",
        },
        "scorecard.yml/configuration": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make supply-chain",
        },
        "ci.yml/pre-commit": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/pre-commit.yml",
        },
        "ci.yml/docs": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/docs.yml",
        },
        "ci.yml/codeql": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/codeql.yml",
        },
        "ci.yml/security-audit": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/security-audit.yml",
        },
        "ci.yml/sbom": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/sbom.yml",
        },
        "ci.yml/scorecard": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/scorecard.yml",
        },
        "ci.yml/complete": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": ["pre-commit", "docs", "codeql", "security-audit", "sbom", "scorecard"],
            "command": "aggregate_all_six",
        },
    },
    "actions": {
        "actions/cache/restore": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
        "actions/cache/save": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
        "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions/download-artifact": "9000827ccba6bdab643e8b6fd33ac0654aef8333",
        "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
        "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
        "github/codeql-action/init": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
        "github/codeql-action/analyze": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
    },
    "python_version": PYTHON_VERSION,
    "job_timeout_minutes": 20,
    "workflow_max_bytes": 102400,
    "workflow_max_lines": 1000,
    "permissions": {},
    "concurrency_group": "${{ github.workflow }}-${{ github.ref }}",
    "cancel_in_progress": True,
}
