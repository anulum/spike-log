# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Exercise the installed capture worker with complete real sources and refusals."""

from __future__ import annotations

import hashlib
import json
import socket
import subprocess
from contextlib import closing
from http.client import HTTPSConnection
from pathlib import Path
from typing import Literal, cast

import pytest

from local_scaffold.policy import PROVENANCE_SHA256
from local_scaffold.provenance_capture_worker import registry_response
from local_scaffold.provenance_local import LOCAL_KINDS, require_local_kind
from local_scaffold.reports import Fault, validate_child
from tests.conftest import CHILD_SECONDS, SOURCE, payload, source_python, traced_lines
from tests.test_atomic_publication import actual_strace as actual_strace
from tests.test_provenance_availability import coverage_only_python
from tests.test_provenance_local import INPUTS, OWNER
from tests.test_provenance_reproduction import invoke, reproduction_root

__all__ = ["coverage_only_python", "reproduction_root"]

WORKER_PROGRAM = (
    "import sys;sys.path.insert(0," + repr(str(SOURCE / "tools")) + ");"
    "from local_scaffold.provenance_capture_worker import main;"
    "raise SystemExit(main(*sys.argv[1:]))"
)
ROOTS = (str(INPUTS), str(OWNER))
"""The local artefact and owner roots every capture of owner-source packages reads."""


def test_native_worker_api_and_closed_scope(reproduction_root: Path) -> None:
    """The real installed worker captures every source and admits only its explicit scope."""
    result = subprocess.run(
        source_python("-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS),
        cwd=SOURCE,
        capture_output=True,
        timeout=CHILD_SECONDS,
    )
    value = payload(result, 0)
    admitted = validate_child(
        value, "provenance_reproduction", 0, expected_scope="provenance_inputs"
    )
    assert admitted["scope"] == "provenance_inputs"
    with pytest.raises(Fault) as native_mismatch:
        validate_child(value, "provenance_reproduction", 2, expected_scope="provenance_inputs")
    assert native_mismatch.value.code == "child_status_mismatch"
    with pytest.raises(Fault):
        validate_child(value, "provenance_reproduction", 0)
    with pytest.raises(Fault):
        validate_child(value, "repository_metadata", 0, expected_scope="provenance_inputs")
    unsupported = cast(Literal["local_scaffold", "provenance_inputs"], "unsupported")
    with pytest.raises(Fault):
        validate_child(value, "provenance_reproduction", 0, expected_scope=unsupported)
    index = json.loads((reproduction_root / ".tool-cache/inputs/inputs.json").read_bytes())
    assert len(index["packages"]) == len(
        json.loads((SOURCE / "dependency-provenance.json").read_bytes())["packages"]
    )
    for entry in index["packages"]:
        data = (reproduction_root / ".tool-cache/inputs" / entry["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    directory = reproduction_root / ".tool-cache/inputs"
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.rglob("*")}
    payload(
        subprocess.run(
            source_python(
                "-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS
            ),
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        0,
    )
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.rglob("*")}
    assert after == before
    response = payload(
        invoke(
            reproduction_root,
            Path(".tool-cache/inputs"),
            "--mode",
            "capture",
            "--capture-seconds",
            "120",
        ),
        0,
    )
    assert response["scope"] == "provenance_inputs"


@pytest.mark.parametrize(
    ("case", "expected", "code"),
    [
        ("repository", 2, "repository_metadata.wrong-identity"),
        ("baseline", 2, "source_identity_mismatch"),
        ("incomplete", 3, "input_unavailable"),
        ("missing-parent", 3, "input_unavailable"),
        ("no-roots", 3, "input_unavailable"),
        ("missing-root", 3, "root_unavailable"),
        ("file-root", 3, "root_unavailable"),
    ],
)
def test_native_worker_input_refusals(
    reproduction_root: Path, case: str, expected: int, code: str
) -> None:
    """The installed worker rejects actual incomplete, unavailable and changed inputs."""
    root = reproduction_root
    name = ".tool-cache/inputs"
    retained: bytes | None = None
    target: Path | None = None
    if case == "repository":
        target = root / "repository-domain.json"
        value = json.loads(target.read_bytes())
        value["repository_name"] = "SC-NEUROCORE"
        target.write_text(json.dumps(value) + "\n")
        retained = target.read_bytes()
    elif case == "baseline":
        target = root / "dependency-provenance.json"
        target.write_bytes(target.read_bytes() + b"\n")
        retained = target.read_bytes()
    elif case == "incomplete":
        target = root / name / "retained.json"
        target.parent.mkdir()
        target.write_bytes(b'{"retained":true}\n')
        retained = target.read_bytes()
    elif case == "missing-parent":
        name = ".tool-cache/missing-parent/inputs"
    elif case == "missing-root":
        root = root / "missing"
    elif case == "file-root":
        root = root / "repository-domain.json"
    result = payload(
        subprocess.run(
            source_python(
                "-c", WORKER_PROGRAM, str(root), name, *(() if case == "no-roots" else ROOTS)
            ),
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        expected,
    )
    assert result["scope"] == "provenance_inputs"
    assert code in [row["code"] for row in cast(list[dict[str, object]], result["reasons"])]
    if target is not None:
        assert target.read_bytes() == retained
    assert not (reproduction_root / name / "inputs.json").exists()


def test_native_worker_missing_dependency(coverage_only_python: Path, tmp_path: Path) -> None:
    """An actual interpreter without Packaging reports unavailable before publication."""
    result = payload(
        subprocess.run(
            source_python(
                "-c",
                WORKER_PROGRAM,
                str(tmp_path),
                "inputs",
                *ROOTS,
                executable=str(coverage_only_python),
            ),
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        3,
    )
    assert [row["code"] for row in cast(list[dict[str, object]], result["reasons"])] == [
        "tool_unavailable"
    ]
    assert not (tmp_path / "inputs").exists()


def test_native_worker_unavailable_transport(
    reproduction_root: Path, actual_strace: Path, tmp_path: Path
) -> None:
    """A transport the operating system refuses yields no complete source snapshot.

    The worker reaches the registry directly, so its transport is made unavailable
    below it: the pinned native strace fails every connect with ENETUNREACH.
    """
    trace = tmp_path / "unavailable-transport.native-trace"
    result = payload(
        subprocess.run(
            [
                str(actual_strace),
                "-f",
                "-qq",
                "-o",
                str(trace),
                "-e",
                "trace=connect",
                "-e",
                "inject=connect:error=ENETUNREACH",
                *source_python(
                    "-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS
                ),
            ],
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        3,
    )
    assert any(
        "ENETUNREACH (Network is unreachable) (INJECTED)" in line for line in traced_lines(trace)
    )
    assert [row["code"] for row in cast(list[dict[str, object]], result["reasons"])] == [
        "tool_unavailable"
    ]
    directory = reproduction_root / ".tool-cache/inputs"
    assert directory.is_dir() and not list(directory.iterdir())


def test_native_worker_user_interruption(
    reproduction_root: Path, actual_strace: Path, tmp_path: Path
) -> None:
    """A user interruption during a full capture retains an unavailable outcome.

    The pinned native strace interrupts the first connection to the registry, so the signal
    reaches the worker inside the capture and never while its coverage is being recorded.
    """
    trace = tmp_path / "interrupted-transport.native-trace"
    result = payload(
        subprocess.run(
            [
                str(actual_strace),
                "-f",
                "-qq",
                "-o",
                str(trace),
                "-e",
                "trace=connect",
                "-e",
                "inject=connect:error=EINTR:signal=SIGINT:when=1",
                *source_python(
                    "-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS
                ),
            ],
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        3,
    )
    assert sum("--- SIGINT " in line for line in traced_lines(trace)) == 1
    assert [row["code"] for row in cast(list[dict[str, object]], result["reasons"])] == [
        "interrupted"
    ]
    assert not (reproduction_root / ".tool-cache/inputs/inputs.json").exists()


def test_native_worker_unencodable_root() -> None:
    """The public Python worker API contains an actual filesystem encoding failure."""
    program = (
        "import sys;sys.path.insert(0," + repr(str(SOURCE / "tools")) + ");"
        "from local_scaffold.provenance_capture_worker import main;"
        "raise SystemExit(main(chr(0xD800),'inputs'))"
    )
    result = payload(
        subprocess.run(
            source_python("-c", program), cwd=SOURCE, capture_output=True, timeout=CHILD_SECONDS
        ),
        2,
    )
    assert [row["code"] for row in cast(list[dict[str, object]], result["reasons"])] == [
        "unexpected_fault"
    ]


def test_worker_bounded_diagnostics(reproduction_root: Path) -> None:
    """The real worker retains a complete bounded refusal for excess input findings."""
    path = reproduction_root / "repository-domain.json"
    metadata = json.loads(path.read_bytes())
    metadata["capabilities"] = ["ARCH" + "-CASE-" + str(i) for i in range(300)]
    path.write_text(json.dumps(metadata) + "\n")
    before = path.read_bytes()
    result = payload(
        subprocess.run(
            source_python(
                "-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS
            ),
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        2,
    )
    reasons = cast(list[dict[str, object]], result["reasons"])
    assert len(reasons) == 256 and reasons[-1]["code"] == "diagnostic_budget_exceeded"
    assert path.read_bytes() == before
    assert not (reproduction_root / ".tool-cache/inputs").exists()


def test_registry_refusal_of_an_absent_version_is_unavailable() -> None:
    """The real registry's refusal of a version it does not hold reports the source unavailable."""
    with closing(HTTPSConnection("pypi.org", timeout=CHILD_SECONDS)) as connection:
        with pytest.raises(Fault) as raised:
            registry_response(connection, "packaging", "0.0.0.dev0")
    assert (raised.value.code, raised.value.exit_code) == ("tool_unavailable", 3)


def test_a_registry_connection_lost_between_two_requests_is_opened_again() -> None:
    """The real registry answers the next request although the kept connection has ended."""
    with closing(HTTPSConnection("pypi.org", timeout=CHILD_SECONDS)) as connection:
        before = registry_response(connection, "packaging", "25.0")
        ended = connection.sock
        ended.shutdown(socket.SHUT_RDWR)
        after = registry_response(connection, "packaging", "25.0")
        assert connection.sock is not ended
    assert [json.loads(data)["info"]["version"] for data in (before, after)] == ["25.0", "25.0"]


def test_native_worker_keeps_its_registry_connection(
    reproduction_root: Path, actual_strace: Path, tmp_path: Path
) -> None:
    """A complete capture reads many packages over one connection.

    The registry may end a kept connection, and one connection asks the operating system
    several times, once for each address. So the bound is half the number of packages.
    """
    trace = tmp_path / "kept-connection.native-trace"
    payload(
        subprocess.run(
            [
                str(actual_strace),
                "-f",
                "--seccomp-bpf",
                "-qq",
                "-o",
                str(trace),
                "-e",
                "trace=connect",
                *source_python(
                    "-c", WORKER_PROGRAM, str(reproduction_root), ".tool-cache/inputs", *ROOTS
                ),
            ],
            cwd=SOURCE,
            capture_output=True,
            timeout=CHILD_SECONDS,
        ),
        0,
    )
    index = json.loads((reproduction_root / ".tool-cache/inputs/inputs.json").read_bytes())
    requests = sum("htons(443)" in line for line in traced_lines(trace))
    assert 0 < requests < len(index["packages"]) // 2


@pytest.mark.parametrize("kind", ["registry", "", 1, ["maintained_wheel"]])
def test_a_non_local_source_kind_is_refused(kind: object) -> None:
    """A baseline record with any kind other than a local one cannot reach capture."""
    with pytest.raises(Fault) as error:
        require_local_kind(kind)
    assert error.value.code == "configuration_invalid"


@pytest.mark.parametrize("kind", sorted(LOCAL_KINDS))
def test_each_local_source_kind_is_admitted(kind: str) -> None:
    """Every declared local kind passes the refusal unchanged."""
    assert require_local_kind(kind) == kind


def test_every_pinned_baseline_source_kind_is_a_local_kind() -> None:
    """The pinned baseline names only local kinds, the invariant the worker's kind refusal guards."""
    original = (SOURCE / "dependency-provenance.json").read_bytes()
    assert hashlib.sha256(original).hexdigest() == PROVENANCE_SHA256
    packages = cast(list[dict[str, object]], json.loads(original)["packages"])
    kinds = {record["source_kind"] for record in packages if "source_kind" in record}
    assert kinds and kinds <= set(LOCAL_KINDS)
