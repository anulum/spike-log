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
    """One owned job and its fixed command, action or same-revision reusable call."""

    owner: str
    category: int
    needs: list[str]
    command: str
    uses: str
    interpreters: list[str]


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
        "ci.yml": {"sha256": "bee4a8b9d8ecf1ff5cb8dd4781f8f888c81e0c8ab78c9570e3b3242cce1e34a0"},
        "codeql.yml": {
            "sha256": "755a1e6670170e9f1e2e6369bf93e978d0e1ab725d37a5b0705552bf9df5623b"
        },
        "dependency-review.yml": {
            "sha256": "e0fa11e69563e308035739025f946cb464aeb2f392a53d6477b12892d64a7956"
        },
        "docs.yml": {"sha256": "3b6df12afdb42597dab69ee8b0cda04d6b87ae2a9f487e3e71ddc88e2f80a913"},
        "interpreters.yml": {
            "sha256": "6e5eb5b69e7f7c47a49c42369fdef914376a6ae9b0426f7d65c95403754bf294"
        },
        "fuzz.yml": {"sha256": "c560a35c8c69e8cc5e488a8cb46e385d7411ff8328e2c37d09933b6b18dd773f"},
        "link-check.yml": {
            "sha256": "55aee9de98c7d23c02a9e0e199ea8bb93217f3d2135b7d3a18852739ad934425"
        },
        "pre-commit.yml": {
            "sha256": "aa0675df80b981deb44c888b097621a3341048b98ffebbb6f96604409441e13f"
        },
        "sbom.yml": {"sha256": "dece3ecbc45d3ca3e8d98372f736ab4a070fd4b7dea993516c392070c03f3ec2"},
        "scorecard.yml": {
            "sha256": "a8801d7fef5254f10036472121ead85590897368382f35657a90ec3c03307223"
        },
        "security-audit.yml": {
            "sha256": "11768d855b009bbf9c4160f37f226a8263fd00ed981fab82ba8d39d06a2636c9"
        },
    },
    "platform": "github.com",
    "step_inputs_sha256": {
        "ci.yml/complete": {
            "sha256": "8080034c58687daacb2c8e724aa227058546584e06458be792e75e370fba6886"
        },
        "codeql.yml/analysis": {
            "sha256": "f9ec158fb8e8f73682d9db0f1e9361be5398da2d18fc85954ca1e99d96805c15"
        },
        "dependency-review.yml/review": {
            "sha256": "5c73e68c641144d1b68848ea88f4697c8f6bdc77bf9033ead90e80a5929d3c04"
        },
        "docs.yml/render": {
            "sha256": "11bc97096db600e4015e6dada52a533ab83ba02045e922c540ec263f8e2842a1"
        },
        "interpreters.yml/tests": {
            "sha256": "5837a515aa23d621612333ef16e0572b06f66ab0a73e83e0601634114bb89951"
        },
        "fuzz.yml/targets": {
            "sha256": "761104ce1a284ddad5c39cb758701e3a6a672bd377c9c32a3552d36093296330"
        },
        "link-check.yml/links": {
            "sha256": "81ff8263a6cee53a4755e2bd283055f091e8968fd23737e6d524f2e230ac36e5"
        },
        "pre-commit.yml/quality": {
            "sha256": "03e43b6cdbbe9e344bb205a8391a5cbbde0cc14a73a86c915dfb8eeed5bd08ae"
        },
        "pre-commit.yml/test-plan": {
            "sha256": "ae219b2ca715049932fd27249626c7f97582da24ecb1c71a392bd26b006d97e6"
        },
        "pre-commit.yml/test-shard": {
            "sha256": "d52926aa2d7edecd9d026ea0f28da1d9918bbbe121d6ffa5bcfb2ca09ad0f269"
        },
        "pre-commit.yml/tests": {
            "sha256": "53f33b1323d1e75b67b341e105893a623c2a60d7d0be4e42390669851682b198"
        },
        "sbom.yml/inventory": {
            "sha256": "3d8fda7d21e85e2cd1b77c680085bfe710338ef2747831158bc23234769e6721"
        },
        "scorecard.yml/configuration": {
            "sha256": "c79861b1854eb8b63b0968e99fbd97bca8823840156ac7036b53c1119c18c411"
        },
        "security-audit.yml/dependency": {
            "sha256": "bb82d6a6e3cee39e89b484e712eb08605be1504b1725542a350fba83481c873a"
        },
        "security-audit.yml/rules": {
            "sha256": "3614bdef7d487886d317ef386ea84ee0012120288394c55b4ddf5d32c827ac00"
        },
        "security-audit.yml/secrets": {
            "sha256": "25df103ec6f74410a0347d9f8faa5a622194edc8deb2154cffbdd61b4fdcf399"
        },
        "security-audit.yml/static": {
            "sha256": "0be634507543ffc5a09edb908c01f3fd7590635b57e1c7825c061ec7a1faeda4"
        },
        "security-audit.yml/workflow": {
            "sha256": "38e16fdbc089088c3130cf43ad20c3eb87d0434b40d8f071f9fac94c7dce04f3"
        },
    },
    "schema_revision": "spike_log.local-workflow-policy.v1",
    "workflows": {
        "pre-commit.yml": {
            "triggers": ["workflow_call", "workflow_dispatch"],
            "jobs": ["quality", "test-plan", "test-shard", "tests"],
        },
        "docs.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["render"]},
        "dependency-review.yml": {"triggers": ["pull_request"], "jobs": ["review"]},
        "interpreters.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["tests"]},
        "fuzz.yml": {"triggers": ["schedule", "workflow_dispatch"], "jobs": ["targets"]},
        "link-check.yml": {"triggers": ["schedule", "workflow_dispatch"], "jobs": ["links"]},
        "codeql.yml": {"triggers": ["workflow_call", "workflow_dispatch"], "jobs": ["analysis"]},
        "security-audit.yml": {
            "triggers": ["workflow_call", "workflow_dispatch"],
            "jobs": ["dependency", "static", "secrets", "workflow", "rules"],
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
                "interpreters",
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
        "security-audit.yml/rules": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "make code-rules",
        },
        "interpreters.yml/tests": {
            "owner": "local-validation-maintainer",
            "category": 4,
            "needs": [],
            "command": "make interpreter-tests",
            "interpreters": ["3.14.11", "3.15.3"],
        },
        "fuzz.yml/targets": {
            "owner": "local-validation-maintainer",
            "category": 4,
            "needs": [],
            "command": "make fuzz",
        },
        "link-check.yml/links": {
            "owner": "local-validation-maintainer",
            "category": 9,
            "needs": [],
            "command": "make link-check",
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
        "ci.yml/interpreters": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [],
            "uses": "$/.github/workflows/interpreters.yml",
        },
        "dependency-review.yml/review": {
            "owner": "local-validation-maintainer",
            "category": 8,
            "needs": [],
            "command": "actions/dependency-review-action",
        },
        "ci.yml/complete": {
            "owner": "local-validation-maintainer",
            "category": 1,
            "needs": [
                "pre-commit",
                "docs",
                "codeql",
                "security-audit",
                "sbom",
                "scorecard",
                "interpreters",
            ],
            "command": "aggregate_all",
        },
    },
    "actions": {
        "actions/cache/restore": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
        "actions/cache/save": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
        "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions/dependency-review-action": "bbc44d14a204704ccc493733616cd1e93a0321ec",
        "actions/download-artifact": "9000827ccba6bdab643e8b6fd33ac0654aef8333",
        "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
        "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
        "github/codeql-action/init": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
        "github/codeql-action/analyze": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
        "step-security/harden-runner": "2729a7c62761011636927c1fdd6ae297c79cf96c",
    },
    "python_version": PYTHON_VERSION,
    "job_timeout_minutes": 20,
    "workflow_max_bytes": 102400,
    "workflow_max_lines": 1000,
    "permissions": {},
    "concurrency_group": "${{ github.workflow }}-${{ github.ref }}",
    "cancel_in_progress": True,
}
