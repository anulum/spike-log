# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance


"""Reviewed bindings constants for local repository validation."""

from typing import Final

PYTHON_SUPPORTED_RANGE: Final = ">=3.13.18,<3.14"
"""Range of the development environment and its tools."""
PACKAGE_PYTHON_RANGE: Final = ">=3.13.18,<3.16"
"""Range that the package declares."""

ASSETS: Final = {
    "docs/assets/anulum_logo.png": "fe4b3b24226e87045d4aac09284f30ee8a83bd95f9af0509272a063e284067d3",
    "docs/assets/anulum_logo_company.jpg": "9da6307f95e6873a8cfd832711198585f3c941643ba34e294ecdee75c969ac98",
    "docs/assets/brand/PROTOSCIENCE.svg": "4e9ce3e8daad06abfd40adaacf6cc1eb0fb9d5de54ce870f6811716f6cba4763",
    "docs/assets/brand/PROTOSCIENCE_transparent.png": "fecb8c1947c3a766bd444aea120eef3fd86e28d9244943f843d935b727df1e79",
    "docs/assets/brand/SC-NCS_emblem_black.svg": "c48710c41eb3fd6fb08349c24a24676edd172063aab7076d8f10c8bbd054c2cc",
    "docs/assets/brand/SC-NCS_emblem_black_2048.png": "3e9978684ebab1cd80a0b28b5d4eb9d13bbd3a4f8998de94b56ef843fbf6109c",
    "docs/assets/brand/SC-NCS_emblem_white.svg": "2d27586071c1d5047c043f19a30382fbb321f02fd139633dd148e6ae88ea6c5b",
    "docs/assets/brand/SC-NCS_emblem_white_2048.png": "4ec44bd133ef2e04ab6e4e86e0bc60e04336b95233d551c9380fbc322f856cb1",
    "docs/assets/brand/SC-NCS_logo_with_title_black.svg": "d09b6ddb592d9462c6fdaf67635b913169d75c8fe6c29fd930ea481bf1414649",
    "docs/assets/brand/SC-NCS_logo_with_title_black_2048.png": "5191d3383e90a7407dbb60377ab1676306787f286edfdb6496aee2f277ab465f",
    "docs/assets/brand/SC-NCS_logo_with_title_white.svg": "2a99fdebd4631f83e995414e29feddf5e5c16321fd69ae68af7b365c74ad7754",
    "docs/assets/brand/SC-NCS_logo_with_title_white_2048.png": "fc7625cbe562c78eb172cc018389ff0775ae0bbc5b150c2354b6a990b929526e",
    "docs/assets/brand/anulum_aaa.svg": "350b0de8ade43bc49fcc36a3970f9fc6bbcc0e4f263f379d660f88e31cb30115",
    "docs/assets/brand/anulum_aaa_transparent.png": "2efb1126ed18f5999da8efc4863fd1acc56fe5cdebf809d398887066e7ad39fd",
    "docs/assets/fortis_studio_logo.jpg": "2ca030309b1c4a8dafcf0cf9de57d2b44fa6ff7725aa915ddb1bdd4718dc9b06",
    "docs/assets/protoscience_logo.png": "2b004254ace330cecba0e43906e6c2d1f1dc5264e74611ef286f69a3c1791b8f",
    "docs/assets/spike-log_header.png": "ebe4deebcb9cd13c1f05269a645f77328fd4ef2b625484dc392ad7c332971fac",
}


ACTIONS: Final = {
    "actions/cache/restore": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
    "actions/cache/save": "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/dependency-review-action": "bbc44d14a204704ccc493733616cd1e93a0321ec",
    "actions/download-artifact": "9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "github/codeql-action": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
    "github/codeql-action/init": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
    "github/codeql-action/analyze": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
    "step-security/harden-runner": "2729a7c62761011636927c1fdd6ae297c79cf96c",
}


SCHEMA_SHA256: Final = "d54e424248a3e5877115c1ef1dd322d601c9db6786c48826d1dc09b11bf9f3fa"


LICENCE_SHA256: Final = "d8a6cc31abc16b6748c7a21f21611f5a1ec33f67d22ca23d7da1c19b95496bee"


PROVENANCE_SHA256: Final = "2254f365829c823c5295d1f986d721aec3c6d9585e976bfc5e2db0636e5a419d"


LOCK_SHA256: Final = "1b64513e1f4edfff53059d7fa6cb992e4840570cafd371fc0774cd3cc771e88a"


EXPECTED_GRAPH: Final = {
    "arrow": "1.4.0",
    "ast-serialize": "0.13.1",
    "attrs": "26.1.0",
    "babel": "2.19.0",
    "backrefs": "8.3.3",
    "bandit": "1.9.4",
    "boolean-py": "5.0",
    "cachecontrol": "0.15.0",
    "certifi": "2026.11.20",
    "cfgv": "3.5.0",
    "chardet": "7.8.0",
    "charset-normalizer": "3.5.3",
    "click": "8.5.1",
    "colorama": "0.4.6",
    "conventional-pre-commit": "4.5.0",
    "coverage": "7.18.1",
    "cyclonedx-bom": "9.0.2",
    "cyclonedx-python-lib": "11.14.0",
    "defusedxml": "0.7.1",
    "deptry": "0.25.1",
    "distlib": "0.4.5",
    "docstring-parser-fork": "0.0.16",
    "evidence-manifest-toolkit": "0.2.0",
    "execnet": "2.1.2",
    "filelock": "4.7.0",
    "fqdn": "1.6.0",
    "ghp-import": "2.1.0",
    "griffelib": "2.5.0",
    "grimp": "3.21",
    "hypothesis": "6.179.0",
    "identify": "2.6.20",
    "idna": "3.22",
    "import-linter": "2.18",
    "iniconfig": "2.3.1",
    "isoduration": "20.11.0",
    "jinja2": "3.1.6",
    "jsonpointer": "3.13",
    "jsonschema": "4.26.0",
    "jsonschema-specifications": "2025.9.1",
    "lark": "1.3.1",
    "librt": "0.17.0",
    "license-expression": "30.4.4",
    "lxml": "6.2.1",
    "markdown": "3.11.5",
    "markdown-it-py": "4.4.0",
    "markupsafe": "3.0.4",
    "mdurl": "0.1.2",
    "mergedeep": "1.3.4",
    "mkdocs": "1.6.1",
    "mkdocs-autorefs": "1.4.5",
    "mkdocs-get-deps": "0.2.2",
    "mkdocs-material": "9.8.3",
    "mkdocs-material-extensions": "1.3.1",
    "mkdocstrings": "1.0.8",
    "mkdocstrings-python": "2.0.12",
    "msgpack": "1.2.4",
    "mypy": "2.5.0",
    "mypy-extensions": "1.2.0",
    "nodeenv": "1.12.0",
    "packageurl-python": "0.17.6",
    "packaging": "26.4",
    "paginate": "0.5.7",
    "pathspec": "1.1.1",
    "pip": "26.3.1",
    "pip-api": "0.0.35",
    "pip-audit": "2.10.1",
    "pip-requirements-parser": "32.0.1",
    "platformdirs": "4.16.0",
    "pluggy": "1.7.0",
    "poetry-core": "2.5.0",
    "pre-commit": "4.7.0",
    "py-serializable": "2.2.0",
    "pycryptodome": "4.8.1",
    "pydoclint": "0.12.1",
    "pygments": "2.21.1",
    "pymdown-extensions": "14.1",
    "pyparsing": "3.3.4",
    "pytest": "9.2.0",
    "pytest-cov": "7.1.0",
    "pytest-randomly": "5.1.0",
    "pytest-xdist": "3.9.0",
    "python-dateutil": "4.0.0",
    "python-debian": "1.2.0",
    "python-discovery": "1.9.16",
    "python-magic": "0.4.27",
    "pyyaml": "6.0.5",
    "pyyaml-env-tag": "1.1",
    "referencing": "0.37.0",
    "requests": "2.34.2",
    "requirements-parser": "0.13.1",
    "reuse": "6.3.0",
    "rfc3339-validator": "0.1.4",
    "rfc3986-validator": "0.1.1",
    "rfc3987-syntax": "1.1.0",
    "rfc8785": "0.1.4+emt.1",
    "rich": "15.0.0",
    "rpds-py": "2026.12.2",
    "ruff": "0.17.8",
    "rumdl": "0.5.0",
    "six": "1.17.0",
    "sortedcontainers": "2.4.0",
    "stevedore": "5.10.0",
    "taplo": "0.9.3",
    "tomli": "2.5.0",
    "tomli-w": "1.2.0",
    "tomlkit": "0.15.3",
    "types-jsonschema": "4.26.0.20261230",
    "types-markdown": "3.11.5.20261229",
    "types-pyyaml": "6.0.12.20261230",
    "typing-extensions": "4.16.0",
    "typos": "1.53.0",
    "tzdata": "2026.6",
    "uri-template": "1.3.0",
    "urllib3": "2.8.1",
    "uv": "0.14.0",
    "virtualenv": "21.19.0",
    "vulture": "2.17",
    "watchdog": "7.1.1",
    "webcolors": "26.12.1",
    "yamllint": "1.38.0",
    "zizmor": "1.34.0",
}


NATIVE_TOOLS: Final = [
    {
        "role": "actionlint",
        "artefact_url": "https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz",
        "artefact_sha256": "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
        "bytes": 2353908,
        "binary_relative_path": ".tool-cache/native/actionlint/actionlint",
        "binary_sha256": "c872d6db8c6bf83a8eaa704fc93999f027d55dffbc63b8a6abdccb47df5f4cd4",
    },
    {
        "role": "gitleaks",
        "artefact_url": "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz",
        "artefact_sha256": "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
        "bytes": 8230402,
        "binary_relative_path": ".tool-cache/native/gitleaks/gitleaks",
        "binary_sha256": "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509",
    },
    {
        "role": "codeql",
        "artefact_url": "https://github.com/github/codeql-action/releases/download/codeql-bundle-v2.27.7/codeql-bundle-python-linux64.tar.zst",
        "artefact_sha256": "b64de518545115d428d2acce0f500bf9e34e29f29f92c782863cce59e4f290e8",
        "bytes": 111376644,
        "binary_relative_path": ".tool-cache/native/codeql/codeql/codeql",
        "binary_sha256": "4cc0b30cb027a9e162bb7b2ae71a8de688ba5cb71b06fa46e5903d538e5e119c",
    },
]


AUDIT_SHA256: Final = "3bf24d1cc9e4d4448e1f48d85cc49636fa0fe980a022ad2c5ff93d850d695418"


AUDIT_PRODUCED_AT: Final = "2026-10-13T10:16:05.080220+00:00"


MKDOCS_SHA256: Final = "9a5ff4877cae96fdf8962db479a5cea795fcc6b314922843b98bc6112228ba7a"

DOCUMENTATION_TEMPLATE_SHA256: Final = (
    "b4b89ed459eaa0f1ed061fa76e4780df3f7c1c43ba05fca9cb8d0cff1dd38bbb"
)

DOCUMENTATION_FRAGMENT_HOOK_SHA256: Final = (
    "9f5a4b3b57e4f27eea4c959ce4f1cc2f32da13c520ef795a8ff92d1b3f9e9cc2"
)


PAYLOAD_API_NAMES: Final = frozenset(
    {
        "CONTAINER_SCHEMA_ID",
        "CONTAINER_SCHEMA_SHA256",
        "CONTAINER_SCHEMA_URI",
        "DvsEvent",
        "DvsGeometry",
        "LogicalEvent",
        "SchemaIssue",
        "container_schema_bytes",
        "decode_dvs_columns",
        "encode_dvs_columns",
        "decode_logical_records",
        "encode_logical_records",
        "header_digest",
        "timed_chunk_digest",
        "metadata_chunk_digest",
        "fold_chain",
        "index_digest",
        "validate_container_schema",
    }
)

PAYLOAD_API_SOURCE_SHA256: Final = {
    "src/spike_log/__init__.py": "3e66ae060b44ed94b85eb264fb202c05114909aae8d12755552c884a5f907c11",
    "src/spike_log/_schemas/spike_log.container.v1.schema.json": (
        "377eaf8ea8204f5f7875f3bf9b7ad4e69dbec1bca746281f7da713fed5b5876c"
    ),
    "src/spike_log/dvs_columns.py": "9ff67480efdf5ff6ccaa03a53ad8703515512f9a89f9bd5f4d4c50fc2874fa65",
    "src/spike_log/logical_records.py": "bbec96569cb1316e7e47cc0d958b7d2156d78d47dcad1ca427f70f8db967ee22",
    "src/spike_log/container_digests.py": "39658862e84fa7ef36a4c2dd3f563bc0ada6726171bfe12009d2884615f98cb4",
    "src/spike_log/container_schema.py": (
        "a197240feb3198bca6f6ff6311de0099e189c3befe9031725dc45b06a7e9e745"
    ),
}
