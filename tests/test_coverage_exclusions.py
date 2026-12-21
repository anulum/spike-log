# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Hold every coverage exclusion in the source to the owner's licence inventory.

Coverage excludes a line only through a ``pragma: no cover`` or ``pragma: no branch``
comment; the configuration adds no pattern and omits no file. Each pragma must match one
licensed entry by file, enclosing function, pragma and excluded statement, and the function's
source must still have the licensed digest, so changed code needs a new licence.

An exclusion is for a guard that no input reaches. Each entry therefore names a test that
proves why, and the coverage-debt page registers the guard with its reason and that test.
"""

from __future__ import annotations

import ast
import hashlib
import io
import json
import tokenize
import tomllib

from tests.conftest import SOURCE

INVENTORY = SOURCE / "tests/fixtures/coverage_exclusions.json"
DEBT_PAGE = SOURCE / "docs/coverage-debt.md"
PRAGMAS = ("pragma: no cover", "pragma: no branch")


def _function(tree: ast.Module, line: int) -> ast.FunctionDef | ast.AsyncFunctionDef:
    """Return the innermost function whose source holds the line."""
    found = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.lineno <= line <= (node.end_lineno or node.lineno)
    ]
    assert found, f"pragma on line {line} lies outside every function"
    return max(found, key=lambda node: node.lineno)


def _qualified(tree: ast.Module, target: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Return the dotted class and function path of a function node."""
    owners = [
        node.name + "."
        for node in tree.body
        if isinstance(node, ast.ClassDef) and any(member is target for member in node.body)
    ]
    return "".join(owners) + target.name


def _statement(text: str, tree: ast.Module, line: int) -> str:
    """Return the excluded statement, or the condition of an excluded branch, on one line."""
    (node,) = [
        node for node in ast.walk(tree) if isinstance(node, ast.stmt) and node.lineno == line
    ]
    part = node.test if isinstance(node, ast.If) else node
    return " ".join(str(ast.get_source_segment(text, part)).split())


def _observed() -> list[dict[str, str]]:
    """Return every pragma of the maintained source with its function and digest."""
    rows = []
    for path in sorted((SOURCE / "src").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        tree = ast.parse(text)
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type != tokenize.COMMENT:
                continue
            kinds = [kind for kind in PRAGMAS if kind in token.string]
            if not kinds:
                continue
            (kind,) = kinds
            line = token.start[0]
            function = _function(tree, line)
            body = "\n".join(lines[function.lineno - 1 : function.end_lineno]) + "\n"
            rows.append(
                {
                    "path": str(path.relative_to(SOURCE)),
                    "function": _qualified(tree, function),
                    "pragma": kind,
                    "statement": _statement(text, tree, line),
                    "function_sha256": hashlib.sha256(body.encode()).hexdigest(),
                }
            )
    return rows


def test_every_pragma_is_licensed_and_unchanged() -> None:
    """Match the source's pragmas one to one with the licensed entries and digests."""
    inventory = json.loads(INVENTORY.read_bytes())
    assert inventory["schema"] == "spike_log.coverage_exclusions.v1"
    assert inventory["rulings"]
    key = ("path", "function", "pragma", "statement", "function_sha256")
    licensed = sorted(tuple(entry[name] for name in key) for entry in inventory["licensed"])
    observed = sorted(tuple(row[name] for name in key) for row in _observed())
    assert observed == licensed


def _table(text: str) -> list[list[str]]:
    """Return the cells of every body row of the page's only table."""
    rows = [line for line in text.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows[2:]]


def test_every_exclusion_names_its_invariant_test_and_is_registered_as_debt() -> None:
    """Match the inventory with real tests and with the coverage-debt page, row by row."""
    licensed = json.loads(INVENTORY.read_bytes())["licensed"]
    for entry in licensed:
        path, name = entry["invariant_test"].split("::")
        tree = ast.parse((SOURCE / path).read_text(encoding="utf-8"))
        assert name in {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    expected = sorted(
        [
            f"`{entry['path']}`",
            f"`{entry['function']}`",
            entry["justification"],
            f"`{entry['invariant_test'].split('::')[1]}`",
        ]
        for entry in licensed
    )
    assert sorted(_table(DEBT_PAGE.read_text(encoding="utf-8"))) == expected


def test_the_configuration_excludes_nothing_else() -> None:
    """Keep coverage's own default exclusion and no added pattern or omitted file."""
    configuration = tomllib.loads((SOURCE / "pyproject.toml").read_text(encoding="utf-8"))
    coverage = configuration["tool"]["coverage"]
    for section in ("run", "report"):
        for name in ("omit", "exclude_lines", "exclude_also", "partial_branches"):
            assert name not in coverage.get(section, {}), (section, name)
