# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Run the installed one-shot registry capture under its parent deadline."""

from __future__ import annotations

import hashlib
import json
import platform
import signal
from contextlib import closing
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from typing import cast

from .cli import interrupted, retain_fault
from .inputs import (
    Json,
    json_object,
    parse_json,
    read_bytes,
    relative_path,
    require_byte_budget,
    root_directory,
)
from .policy import MAX_INPUT, MAX_RESPONSE_STRING, PROVENANCE_SHA256
from .reports import DiagnosticLimit, Fault, Report


def capture_once(
    root: Path,
    name: str,
    report: Report,
    *,
    artefacts: Path | None = None,
    owner: Path | None = None,
) -> None:
    """Capture registry responses or revalidate a complete prepared source cohort.

    Parameters
    ----------
    root : Path
        Actual repository whose fixed baseline and installed graph are checked first.
    name : str
        Repository-relative snapshot directory; an incomplete existing directory is retained and refused.
    report : Report
        Receives repository failures; capture itself never produces trusted audit evidence.

    artefacts : Path | None
        Explicit local artefact root for revalidating a complete prepared cohort.
    owner : Path | None
        Explicit owner source tree; local wheel sources are never fetched from PyPI.

    Raises
    ------
    Fault
        Raised for unavailable transport, incomplete input, invalid source identity or failed publication.
    DiagnosticLimit
        Raised when source validation fills the supplied report's diagnostic budget.
    """
    from .inventory import publish
    from .metadata import check
    from .provenance_local import require_local_kind
    from .provenance_reproduction import package_record
    from .provenance_sources import SourceResponses, check_direct_requirements, load

    check(root, report)
    if report.exit_code:
        return
    original = read_bytes(root, "dependency-provenance.json")
    if hashlib.sha256(original).hexdigest() != PROVENANCE_SHA256:
        raise Fault("source_identity_mismatch", "dependency-provenance.json")
    baseline = cast(dict[str, Json], parse_json(original, "dependency-provenance.json"))
    check_direct_requirements(root)
    packages = cast(list[dict[str, Json]], baseline["packages"])
    directory = relative_path(root, name)
    if directory.exists():
        sources = load(directory)
        for record in packages:
            package_record(record, sources, artefacts=artefacts or directory, owner=owner)
        return
    for record in packages:
        kind = record.get("source_kind")
        if kind is not None:
            require_local_kind(kind)
            if artefacts is None or owner is None:
                raise Fault("input_unavailable", str(record["name"]), 3)
    try:
        directory.mkdir()
    except OSError as error:
        raise Fault("input_unavailable", name, 3) from error
    entries: list[Json] = []
    with closing(HTTPSConnection("pypi.org", timeout=10.0)) as registry:
        for record in packages:
            package = cast(str, record["name"])
            version = cast(str, record["version"])
            if "source_kind" in record:
                data = read_bytes(cast(Path, artefacts), package + ".json")
            else:
                data = registry_response(registry, package, version)
            require_byte_budget(len(data), MAX_INPUT)
            path = package + ".json"
            publish(directory, path, data)
            value = json_object(directory, path, MAX_RESPONSE_STRING)
            digest = hashlib.sha256(data).hexdigest()
            current: SourceResponses = {package: (digest, value)}
            package_record(record, current, artefacts=artefacts, owner=owner)
            entries.append({"name": package, "version": version, "path": path, "sha256": digest})
    index: dict[str, Json] = {
        "input_schema": "spike_log.dependency-source-inputs.v2",
        "python": platform.python_version(),
        "lock_sha256": baseline["lock_sha256"],
        "packages": entries,
    }
    publish(directory, "inputs.json", (json.dumps(index, sort_keys=True, indent=2) + "\n").encode())
    load(directory)


def registry_response(connection: HTTPSConnection, package: str, version: str) -> bytes:
    """Fetch one package version's complete raw metadata response over a kept connection.

    The registry may end a kept connection between two requests, and a busy network may refuse a
    new one. A request that loses its connection is therefore repeated once over a new one.

    Parameters
    ----------
    connection : HTTPSConnection
        Connection to the registry, which the caller keeps for all packages and closes.
    package : str
        Canonical package name selected by the baseline.
    version : str
        Exact version selected by the baseline.

    Returns
    -------
    bytes
        The response body, read to at most one byte past the input budget.

    Raises
    ------
    Fault
        Raised as unavailable for a second transport failure or a status other than 200.
    """
    try:
        return _requested(connection, package, version)
    except (OSError, HTTPException):
        connection.close()
    try:
        return _requested(connection, package, version)
    except (OSError, HTTPException) as error:
        raise Fault("tool_unavailable", exit_code=3) from error


def _requested(connection: HTTPSConnection, package: str, version: str) -> bytes:
    """Send one request, on a new connection when the given one is closed, and read its body.

    Parameters
    ----------
    connection : HTTPSConnection
        Open or closed connection to the registry.
    package : str
        Canonical package name selected by the baseline.
    version : str
        Exact version selected by the baseline.

    Returns
    -------
    bytes
        The response body, read to at most one byte past the input budget.

    Raises
    ------
    Fault
        Raised as unavailable for a status other than 200.
    """
    connection.request(
        "GET",
        "/pypi/" + package + "/" + version + "/json",
        headers={"Accept": "application/json", "User-Agent": "SPIKE-LOG-provenance/1"},
    )
    with connection.getresponse() as response:
        if response.status != 200:
            raise Fault("tool_unavailable", exit_code=3)
        return response.read(MAX_INPUT + 1)


def main(raw_root: str, name: str, raw_artefacts: str = "", raw_owner: str = "") -> int:
    """Emit one closed worker result after actual capture or source validation.

    Parameters
    ----------
    raw_root : str
        Inspected repository path supplied as data by the installed parent.
    name : str
        Root-relative snapshot destination, never an executable or source-module selector.

    raw_artefacts : str
        Optional explicit artefact directory, passed only as bounded source data.
    raw_owner : str
        Optional explicit owning source directory, never an executable selector.

    Returns
    -------
    int
        Native0/2/3/4 matching the complete provenance_inputs leaf report.
    """
    report = Report("provenance_reproduction", scope="provenance_inputs")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        capture_once(
            root_directory(raw_root),
            name,
            report,
            artefacts=root_directory(raw_artefacts) if raw_artefacts else None,
            owner=root_directory(raw_owner) if raw_owner else None,
        )
    except Fault as fault:
        retain_fault(report, fault)
    except DiagnosticLimit:
        pass
    except (ImportError, ModuleNotFoundError):
        retain_fault(report, Fault("tool_unavailable", exit_code=3))
    except KeyboardInterrupt:
        retain_fault(report, Fault("interrupted", exit_code=3))
    except Exception:
        retain_fault(report, Fault("unexpected_fault"))
    finally:
        signal.signal(signal.SIGTERM, previous)
    return report.emit(True)
