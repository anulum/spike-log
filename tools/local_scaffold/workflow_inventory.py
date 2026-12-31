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
            "sha256": "08f6bcf3dadde9ed2e00d4827872555617833144b14a9ebd13574a5430ac48c8"
        },
        "dependency-review.yml": {
            "sha256": "e0fa11e69563e308035739025f946cb464aeb2f392a53d6477b12892d64a7956"
        },
        "docs.yml": {"sha256": "3667f75c902c5a13a1f7b1d5378768ad5dd06d581df1eb379f7ec02f7c4591f8"},
        "interpreters.yml": {
            "sha256": "9c4154c8b1ced94f56dc1c482e44572d98bd9281c21ae4756258b4bb2c4a7244"
        },
        "fuzz.yml": {"sha256": "d3aed940415cedb9d7ca0ae7360c5f5b9ec24123608452d5c5b1565af585292b"},
        "link-check.yml": {
            "sha256": "55aee9de98c7d23c02a9e0e199ea8bb93217f3d2135b7d3a18852739ad934425"
        },
        "pre-commit.yml": {
            "sha256": "17df4b32b14453a0e836ee36d46766217c6e8e90e971b6063e86dcd78c751148"
        },
        "sbom.yml": {"sha256": "f76669e7500e5ebcd3efe31aba0d00335ab27be14d2dc240c5754b83519a92eb"},
        "scorecard.yml": {
            "sha256": "6f8aa014ebb6d61be6a49ca385f9d99444648617dff434db09b714c30b4f5306"
        },
        "security-audit.yml": {
            "sha256": "db2e1b8f1eaf087d135e8002740624cf4a828b17078c611a214781992e0b8617"
        },
    },
    "platform": "github.com",
    "step_inputs_sha256": {
        "ci.yml/complete": {
            "sha256": "8080034c58687daacb2c8e724aa227058546584e06458be792e75e370fba6886"
        },
        "codeql.yml/analysis": {
            "sha256": "d5a719f7e691f1235795a1b9635cd786c0d8573e63f58c7ac071e242aacf6e3a"
        },
        "dependency-review.yml/review": {
            "sha256": "5c73e68c641144d1b68848ea88f4697c8f6bdc77bf9033ead90e80a5929d3c04"
        },
        "docs.yml/render": {
            "sha256": "62099fed31930bdaa436773ad32a01005842abcc9295c6f5566c3da3d05464e9"
        },
        "interpreters.yml/tests": {
            "sha256": "ff99126780a777d04f71336dc913d112c5cfdbf36b0b936e7c051fb948baa180"
        },
        "fuzz.yml/targets": {
            "sha256": "b157e3bcd567de45c0d87b1aad52eb75185f60a8604b03e1b037764d195be938"
        },
        "link-check.yml/links": {
            "sha256": "81ff8263a6cee53a4755e2bd283055f091e8968fd23737e6d524f2e230ac36e5"
        },
        "pre-commit.yml/quality": {
            "sha256": "18400db8f1c02c401aef608a33652df240290ba521119885d30d751adbaf977a"
        },
        "pre-commit.yml/test-plan": {
            "sha256": "16c8dd9e72fa3818bae405b28019c315cdafbb3c07b58892da92c8b8ce53d4e2"
        },
        "pre-commit.yml/test-shard": {
            "sha256": "5ebe7ac380e94d17d72edec417c21411d1069e824f06e90c3e7f968b914944bd"
        },
        "pre-commit.yml/tests": {
            "sha256": "37cbc78fef71f532dba8e8bbaa320366885ab35e7111290c57ab08c9e3760c1e"
        },
        "sbom.yml/inventory": {
            "sha256": "df03347e0268f3c98634168caddbe89b35c727e3f067741b39fdea05d0b73a78"
        },
        "scorecard.yml/configuration": {
            "sha256": "23002d69570ef23c8228b79e791de6aeaa44e5aef7008da814c7034d1d60357c"
        },
        "security-audit.yml/dependency": {
            "sha256": "198d257a1953aeaf6dd6d10d9257a02dca65b4b2f1ad205ec6a311a1c2bb762e"
        },
        "security-audit.yml/rules": {
            "sha256": "3614bdef7d487886d317ef386ea84ee0012120288394c55b4ddf5d32c827ac00"
        },
        "security-audit.yml/secrets": {
            "sha256": "1069801edcc664a4cdf236ada6202d8b18d6014077b6af53642e63b6fc6f779a"
        },
        "security-audit.yml/static": {
            "sha256": "a681951a39ed83ff42b7b9ed250ca461901007460a0f2fa8a22cebdb02ed530c"
        },
        "security-audit.yml/workflow": {
            "sha256": "1278e3e93630e5b1394d1d3b2d4c0346ccb4dfc94c231d0473ac729ef74b817f"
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
