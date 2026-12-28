# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Metadata conformance through genuine public CLI and actual installed tooling."""

import copy
import itertools
import json
import re
import tomllib
from collections.abc import Sequence
from fnmatch import fnmatchcase
from pathlib import Path
from typing import cast

import pytest
import yaml

from local_scaffold.inputs import Json
from local_scaffold.policy import ASSETS
from tests.conftest import SOURCE, change, closed_stdout, payload, run_guard, snapshots

ARRAY_TYPE_REPLACEMENTS: tuple[Json, ...] = (None, {}, "")


def test_actual_metadata_input_symlink_is_refused(root: Path, tmp_path: Path) -> None:
    """A linked original metadata file cannot bypass the public no-follow boundary."""
    path = root / "repository-domain.json"
    original = path.read_bytes()
    retained = tmp_path / "retained-original-repository-domain.json"
    path.rename(retained)
    path.symlink_to(retained)
    before = snapshots(root)
    result = payload(run_guard("repository_metadata", root), 2)
    assert result["reasons"] == [
        {
            "code": "repository_inventory.symlink-entry",
            "location": "repository-domain.json",
            "detail": "Required local infrastructure condition failed: repository_inventory.symlink-entry.",
        }
    ]
    assert snapshots(root) == before
    assert path.is_symlink() and retained.read_bytes() == original


REQUIRED_MEMBERS: Sequence[tuple[str, ...]] = [
    (name,)
    for name in (
        "repository_name",
        "owner_group",
        "lifecycle",
        "public_remote",
        "evidence_maturity",
        "capabilities",
        "claims",
        "qualified_owned_schema_ids",
        "planned_owned_schema_ids",
        "tooling_python",
        "domain_runtime_dependencies",
    )
] + [
    ("tooling_python", name)
    for name in (
        "design_baseline",
        "actual_version",
        "supported_range",
        "development_lock_sha256",
    )
]


@pytest.mark.parametrize("path", REQUIRED_MEMBERS)
def test_every_required_schema_member(root: Path, path: tuple[str, ...]) -> None:
    """Remove every actual required member and compare public shape refusal."""
    filename = root / "repository-domain.json"
    value = cast(dict[str, Json], json.loads(filename.read_bytes()))
    parent = value
    for key in path[:-1]:
        parent = cast(dict[str, Json], parent[key])
    del parent[path[-1]]
    filename.write_text(json.dumps(value) + "\n")
    before = snapshots(root)
    report = payload(run_guard("repository_metadata", root), 2)
    assert b"repository_metadata.wrong-types" in json.dumps(report).encode()
    assert snapshots(root) == before


SHAPE_MUTATIONS: list[tuple[tuple[str, ...], Json]] = [
    (("tooling_python",), []),
    (("tooling_python",), None),
    (("tooling_python",), True),
    (("validation_profile",), "untrusted"),
    (("tooling_python", "extra"), "untrusted"),
    (("tooling_python", "actual_version"), "3.13.016"),
    (("tooling_python", "actual_version"), "3x13x16"),
    (("tooling_python", "development_lock_sha256"), "A" * 64),
    (("tooling_python", "development_lock_sha256"), "a" * 63),
    (("tooling_python", "development_lock_sha256"), 64),
] + [
    ((name,), replacement)
    for name in (
        "capabilities",
        "claims",
        "qualified_owned_schema_ids",
        "domain_runtime_dependencies",
    )
    for replacement in ARRAY_TYPE_REPLACEMENTS
]


@pytest.mark.parametrize(("path", "replacement"), SHAPE_MUTATIONS)
def test_fixed_schema_matches_native_shape_refusal(
    root: Path, path: tuple[str, ...], replacement: Json
) -> None:
    """Observe genuine public schema type, closure and pattern refusals."""
    change(root, "repository-domain.json", path, replacement)
    before = snapshots(root)
    report = payload(run_guard("repository_metadata", root), 2)
    assert b"repository_metadata.wrong-types" in json.dumps(report).encode()
    assert snapshots(root) == before


def test_descriptor_and_schema_name_no_unpublished_document() -> None:
    """Refuse a return of the field that named a document no reader can obtain."""
    schema = json.loads((SOURCE / "schemas/repository-domain.schema.json").read_bytes())
    assert "validation_profile" not in json.loads((SOURCE / "repository-domain.json").read_bytes())
    assert "validation_profile" not in schema["properties"]
    assert "validation_profile" not in schema["required"]


def test_complete_genuine_schema_oracle() -> None:
    """Independently validate every tested mutation with the genuine Draft oracle."""
    from jsonschema import Draft202012Validator

    schema = json.loads((SOURCE / "schemas/repository-domain.schema.json").read_bytes())
    original = json.loads((SOURCE / "repository-domain.json").read_bytes())
    validator = Draft202012Validator(schema)
    assert validator.is_valid(original)
    for path in REQUIRED_MEMBERS:
        value = copy.deepcopy(original)
        parent = value
        for key in path[:-1]:
            parent = parent[key]
        del parent[path[-1]]
        assert not validator.is_valid(value), path
    for path, replacement in SHAPE_MUTATIONS:
        value = copy.deepcopy(original)
        parent = value
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = replacement
        assert not validator.is_valid(value), path


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("repository_name",), "FOREIGN-REPOSITORY"),
        (("owner_group",), "FOREIGN"),
        (("unknown",), "private-sentinel"),
        (("tooling_python", "actual_version"), True),
        (("capabilities",), ["verify"]),
        (("claims",), ["qualified"]),
        (("qualified_owned_schema_ids",), ["spike_log.container.v1"]),
        (("planned_owned_schema_ids",), []),
        (("lifecycle",), "implemented"),
        (("lifecycle",), "local_scaffold"),
        (("public_remote",), "https://github.com/anulum/other-repository"),
        (("public_remote",), "https://github.com/anulum/SPIKE-LOG"),
        (("evidence_maturity",), "qualified"),
        (("validation_profile",), {"id": "another-profile"}),
        (("tooling_python", "actual_version"), "3.13.01"),
        (("tooling_python", "design_baseline"), "3.14"),
        (("tooling_python", "supported_range"), "invalid"),
        (("tooling_python", "supported_range"), ""),
        (("tooling_python", "supported_range"), ">=4"),
        (("tooling_python", "supported_range"), True),
        (("tooling_python",), {}),
        (("domain_runtime_dependencies",), ["unimplemented-runtime"]),
    ],
)
def test_closed_identity(root: Path, path: tuple[str, ...], replacement: Json) -> None:
    """Refuse each independently authored identity/state/type/compatibility fault."""
    change(root, "repository-domain.json", path, replacement)
    result = run_guard("repository_metadata", root)
    payload(result, 2)
    assert b"private-sentinel" not in result.stdout


def test_valid_without_output(root: Path) -> None:
    """Metadata acceptance is deterministic and independent of generated output."""
    (root / "capability-inventory.json").unlink()
    before = snapshots(root)
    first = run_guard("repository_metadata", root)
    second = run_guard("repository_metadata", root)
    payload(first, 0)
    assert first.stdout == second.stdout
    assert snapshots(root) == before


@pytest.mark.parametrize(
    "data",
    [
        b'{"repository_name":"SPIKE-LOG","repository_name":"SPIKE-LOG"}',
        b'{"private-sentinel":NaN}',
        b'{"private-sentinel":Infinity}',
        b'{"private-sentinel":1e400}',
        b'{"private-sentinel":"\\ud800"}',
        b'{"private-sentinel":"\\u001b"}',
        b"\xff",
        b"null",
        b"[]",
        b"{",
        b"[" * 65 + b"0" + b"]" * 65,
        b'{"value":"' + b"x" * 65537 + b'"}',
        b" " * 1048577,
        b'"' + b'\\"' * 200000 + b"\\",
        b'"' + b'\\"' * 200000 + b'"',
    ],
    ids=[
        "duplicate",
        "nan",
        "infinity",
        "overflow",
        "surrogate",
        "escaped-control",
        "utf8",
        "null",
        "array",
        "syntax",
        "depth",
        "string",
        "raw-size",
        "unterminated-escaped-string",
        "oversized-escaped-string",
    ],
)
def test_strict_finite_json(root: Path, data: bytes) -> None:
    """Exercise actual raw parser refusals without echoing received values."""
    (root / "repository-domain.json").write_bytes(data)
    result = run_guard("repository_metadata", root)
    payload(result, 2)
    assert b"private-sentinel" not in result.stdout


def test_multiple_failures(root: Path) -> None:
    """Preserve both independent state violations instead of first-error acceptance."""
    change(root, "repository-domain.json", ("capabilities",), ["runtime"])
    change(root, "repository-domain.json", ("claims",), ["qualified"])
    result = payload(run_guard("repository_metadata", root), 2)
    assert isinstance(result["reasons"], list)
    assert len(result["reasons"]) >= 2


def test_quoted_structures_preserve_actual_depth(root: Path) -> None:
    """Quoted delimiters and escaped quotes cannot invent a structural limit."""
    import json

    change(root, "repository-domain.json", ("unknown",), '[{\\"' * 100)
    report = payload(run_guard("repository_metadata", root), 2)
    reasons = cast(list[dict[str, Json]], report["reasons"])
    codes = [reason["code"] for reason in reasons]
    assert "repository_metadata.unknown-field" in codes
    assert "resource_limit" not in codes
    assert b"unknown" in json.dumps(report).encode()


def test_schema_cannot_weaken_policy(root: Path) -> None:
    """A permissive caller-supplied schema cannot replace the trusted design."""
    (root / "schemas/repository-domain.schema.json").write_text("{}\n")
    result = run_guard("repository_metadata", root)
    payload(result, 2)
    assert b"malicious-schema" in result.stdout


def test_raw_lock_drift(root: Path) -> None:
    """Even whitespace changes require the actual lock/source digest to agree."""
    path = root / "requirements-dev.txt"
    path.write_bytes(path.read_bytes() + b"\n")
    result = run_guard("repository_metadata", root)
    payload(result, 2)
    assert b"lock-drift" in result.stdout


def test_invocation_and_roots(root: Path, tmp_path: Path) -> None:
    """Unknown options, absent roots and real symbolic roots preserve native exits."""
    payload(run_guard("repository_metadata", tmp_path / "absent"), 3)
    link = tmp_path / "link"
    link.symlink_to(root, target_is_directory=True)
    payload(run_guard("repository_metadata", link), 2)
    result = run_guard("repository_metadata", root, "--private-sentinel")
    payload(result, 4)
    assert b"private-sentinel" not in result.stdout


def test_missing_input_and_closed_consumer(root: Path) -> None:
    """Required input absence and a broken real pipe never return success."""
    (root / "repository-domain.json").unlink()
    payload(run_guard("repository_metadata", root), 3)
    assert closed_stdout("repository_metadata", root) != 0


def test_codemeta_agrees_with_the_citation_and_the_archive_metadata() -> None:
    """The software description repeats the citation, archive and remote facts without drift."""
    codemeta = json.loads((SOURCE / "codemeta.json").read_bytes())
    citation = yaml.safe_load((SOURCE / "CITATION.cff").read_bytes())
    archive = json.loads((SOURCE / ".zenodo.json").read_bytes())
    remote = json.loads((SOURCE / "repository-domain.json").read_bytes())["public_remote"]
    assert codemeta["@context"] == "https://doi.org/10.5063/schema/codemeta-2.0"
    assert codemeta["@type"] == "SoftwareSourceCode"
    assert codemeta["name"] == citation["title"]
    assert codemeta["version"] == citation["version"]
    assert codemeta["datePublished"] == citation["date-released"]
    assert codemeta["identifier"] == "https://doi.org/" + citation["doi"]
    assert codemeta["license"] == "https://spdx.org/licenses/" + citation["license"]
    assert [author["@id"] for author in codemeta["author"]] == [
        author["orcid"] for author in citation["authors"]
    ]
    assert codemeta["description"] == archive["description"]
    assert codemeta["keywords"] == archive["keywords"]
    assert codemeta["codeRepository"] == remote
    assert codemeta["issueTracker"] == remote + "/issues"


SECURITY_TOOL_STEPS = {
    "CodeQL": r"uses: github/codeql-action/analyze@",
    "Bandit": r"run: make (?:source-analysis|static-security)$",
    "pip-audit": r"run: make (?:produce-audit|prepare-test-inputs)$",
    "OSV-Scanner": r"run: make lock-advisories$",
    "Dependency review": r"uses: actions/dependency-review-action@",
    "Semgrep": r"run: make code-rules$",
    "Atheris": r"run: make fuzz$",
    "Gitleaks": r"run: make secret-scan$",
    "zizmor": r"run: make workflow-security$",
}


def test_security_insights_name_present_files_and_the_tools_the_workflows_run() -> None:
    """Every linked file exists, and each tool names exactly the workflow files that run it."""
    text = (SOURCE / "SECURITY-INSIGHTS.yml").read_text(encoding="utf-8")
    remote = json.loads((SOURCE / "repository-domain.json").read_bytes())["public_remote"]
    linked = re.findall(re.escape(remote) + r"/blob/main/(\S+)", text)
    assert linked
    assert [name for name in linked if not (SOURCE / name).is_file()] == []
    insights = yaml.safe_load(text)
    assert insights["repository"]["url"] == remote
    workflows = {
        path.name: path.read_text(encoding="utf-8")
        for path in (SOURCE / ".github/workflows").glob("*.yml")
    }
    running = {
        tool: sorted(
            name for name, body in workflows.items() if re.search(pattern, body, re.MULTILINE)
        )
        for tool, pattern in SECURITY_TOOL_STEPS.items()
    }
    assert all(running.values())
    assert {
        tool["name"]: re.findall(r"[\w-]+\.yml", tool["comment"])
        for tool in insights["repository"]["security"]["tools"]
    } == running


def test_the_advisory_check_asks_about_every_committed_lock() -> None:
    """Hold the recipe to all locks, all severities and a result that nothing turns into a pass."""
    lines = (SOURCE / ".make/quality.mk").read_text(encoding="utf-8").splitlines()
    start = lines.index("lock-advisories:") + 1
    recipe = lines[start : lines.index("", start)]
    command, *locks = recipe[-1].split(" --lockfile requirements.txt:")
    assert command == (
        "\t.tool-cache/osv/osv-scanner-2.8.1 scan source --config=/dev/null --no-resolve --all-vulns"
    )
    assert sorted(locks) == sorted(path.name for path in SOURCE.glob("requirements*.txt"))


def test_every_image_has_a_licence_entry_of_its_own() -> None:
    """No image rests on the general entry, and the owner's marks keep their own licence."""
    entries = tomllib.loads((SOURCE / "REUSE.toml").read_text(encoding="utf-8"))["annotations"]
    own = {
        name: [
            entry["SPDX-License-Identifier"]
            for entry in entries
            if entry["precedence"] == "override"
            and any(fnmatchcase(name, pattern) for pattern in entry["path"])
        ]
        for name in ASSETS
    }
    mark = "LicenseRef-Owner-Supplied-Emblem"
    header = "docs/assets/spike-log_header.png"
    assert own == {
        name: ["AGPL-3.0-or-later AND " + mark if name == header else mark] for name in ASSETS
    }
    assert (SOURCE / "LICENSES" / (mark + ".txt")).is_file()


IMAGE_FIELDS = (b"Title", b"Author", b"Description", b"Copyright", b"Creation Time", b"Comment")
"""What an image may say about itself."""


def foreign_parts(data: bytes) -> list[bytes]:
    """Return what describes an image and is none of the project's own fields.

    Parameters
    ----------
    data : bytes
        Complete PNG, JPEG or SVG file.

    Returns
    -------
    list[bytes]
        PNG chunks, JPEG segments or SVG constructs that the project does not write.
    """
    if data.startswith(b"\x89PNG"):
        chunks, position = [], 8
        while position < len(data):
            end = position + 8 + int.from_bytes(data[position : position + 4])
            chunks.append(data[position + 4 : end])
            position = end + 4
        # The two zero bytes end the field name and say that its text is not compressed.
        own = tuple(b"iTXt" + field + b"\0\0" for field in IMAGE_FIELDS)
        return [
            part
            for part in chunks
            if not part.startswith((b"IHDR", b"IDAT", b"IEND", b"pHYs", *own))
        ]
    if data.startswith(b"\xff\xd8"):
        segments, position = [], 2
        while data[position + 1] != 0xDA:
            end = position + 2 + int.from_bytes(data[position + 2 : position + 4])
            segments.append(data[position + 1 : end])
            position = end
        own = tuple(field + b": " for field in IMAGE_FIELDS)
        return [
            part
            for part in segments
            if not part.startswith((b"\xdb", b"\xc0", b"\xc4", b"\xdd"))
            and part[3:8] != b"JFIF\0"
            and not (part[:1] == b"\xfe" and all(x.startswith(own) for x in part[3:].splitlines()))
        ]
    return re.findall(rb"<metadata\b|<!--|<\?(?!xml )|\bxmlns:\w+", data)


def test_every_image_is_described_by_the_fields_of_the_project_only() -> None:
    """No image carries a field, a comment or a data block that the project did not write."""
    found = {name: foreign_parts((SOURCE / name).read_bytes()) for name in ASSETS}
    assert {name: parts for name, parts in found.items() if parts} == {}


@pytest.mark.parametrize(
    ("suffix", "position", "planted"),
    [
        (".png", 33, b"\0\0\0\x0dtEXtSoftware\0tool\0\0\0\0"),
        (".png", 33, b"\0\0\0\x0eiTXtComment\0\1\0\0\0xy\0\0\0\0"),
        (".png", 33, b"\0\0\0\4eXIfMM\0*\0\0\0\0"),
        (".jpg", 2, b"\xff\xe1\0\x08Exif\0\0"),
        (".jpg", 2, b"\xff\xfe\0\x0fTitle: x\ntool"),
        (".svg", -7, b"<metadata/>"),
        (".svg", -7, b"<!-- made with a tool -->"),
        (".svg", -7, b'<g xmlns:tool="tool"/>'),
    ],
)
def test_a_planted_description_of_an_image_is_found(
    suffix: str, position: int, planted: bytes
) -> None:
    """The search for foreign parts names exactly the one that was put into a real image."""
    data = (SOURCE / next(name for name in ASSETS if name.endswith(suffix))).read_bytes()
    assert foreign_parts(data) == []
    (part,) = foreign_parts(data[:position] + planted + data[position:])
    assert part in planted


def uncited_licences(text: str) -> list[str]:
    """Return the first path of each entry whose other licence lacks its reason or its decision.

    Parameters
    ----------
    text : str
        Content of ``REUSE.toml``.

    Returns
    -------
    list[str]
        Paths of the entries that a reader cannot trace to a reason.
    """
    found = []
    pieces = text.split("[[annotations]]\n")
    for before, entry in itertools.pairwise(pieces):
        table = tomllib.loads(entry)
        if table["SPDX-License-Identifier"] == "AGPL-3.0-or-later":
            continue
        reason = before.rpartition("\n\n")[2]
        own = "Miroslav Šotek" in table["SPDX-FileCopyrightText"]
        cited = re.search(r"^# Decision record: sha256:[0-9a-f]{64}$", reason, re.M)
        if not reason.startswith("# ") or (own and not cited):
            found.append(table["path"][0])
    return found


def test_every_other_licence_gives_its_reason_and_the_decision_of_the_owner() -> None:
    """An entry of the owner cites a recorded decision, one of somebody else only says why."""
    text = (SOURCE / "REUSE.toml").read_text(encoding="utf-8")
    assert uncited_licences(text) == []
    without = re.sub(r"^# Decision record: .*\n", "", text, flags=re.M)
    owned = uncited_licences(without)
    assert "docs/assets/brand/**" in owned
    bare = uncited_licences(re.sub(r"^#.*\n", "", text, flags=re.M))
    assert [path for path in bare if path not in owned] == [
        "vendor/environment-inputs/rfc8785-0.1.4+emt.1-py3-none-any.whl",
        "vendor/provenance-inputs/registry/**",
    ]
