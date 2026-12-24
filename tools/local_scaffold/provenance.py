# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Inspect native attribution, JSON sidecars and actual licensed source bytes."""

from __future__ import annotations

import hashlib
import math
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from .identity import FIRST_END_YEAR, SPDX_PREFIX, accepted_years, notice_year
from .inputs import json_object, read_bytes, read_text
from .inventory import owned_tree
from .policy import ASSETS, LEAF_SECONDS, LICENCE_SHA256, MAX_FILE, PROVENANCE_SHA256
from .processes import ProcessResult, run_process
from .reports import Fault, Report
from .vendored_inputs import is_vendored_wheel, selected_by_provenance
from .vendored_snapshot import (
    is_response_note,
    is_snapshot_response,
    pinned_response,
    response_note,
)


def copyright_records(name: str, sidecar: str, years: range) -> tuple[str, str]:
    """Return the two records that an attribution must hold beside its notice.

    Parameters
    ----------
    name : str
        Lexical filename of the attribution.
    sidecar : str
        Decoded attribution text that starts with the notice.
    years : range
        Accepted end years.

    Returns
    -------
    tuple of str
        Records with the end year of the notice, or with the first accepted year
        when the notice itself is refused.
    """
    year = notice_year(name, sidecar, years) or FIRST_END_YEAR
    return (
        f"SPDX-FileCopyrightText: 1996-{year} Miroslav Šotek <protoscience@anulum.li> (concepts)",
        f"SPDX-FileCopyrightText: 2020-{year} Miroslav Šotek <protoscience@anulum.li> (code)",
    )


def header_check(name: str, text: str, report: Report, years: range) -> None:
    """Validate the native invisible/comment header and reject conflicting SPDX.

    Parameters
    ----------
    name : str
        Maintained lexical filename selecting invisible Markdown/HTML, bare licence or hash-comment ownership syntax.
    text : str
        Original decoded source/notice text; every SPDX declaration is checked for conflict.
    report : Report
        Receives exact ownership/header/SPDX conflicts without rewriting source.
    years : range
        Accepted end years of the notice.
    """
    if notice_year(name, text, years) is None:
        if name.endswith((".md", ".html")):
            code = "source_provenance.visible-header"
        elif name.endswith(".license") or SPDX_PREFIX in text[:1000]:
            code = "source_provenance.wrong-notice"
        else:
            code = "source_provenance.missing-spdx"
        report.add(code, name)
    declarations = [
        line.split(SPDX_PREFIX, 1)[1].strip()
        for line in text.splitlines()
        if line.lstrip().startswith(("# " + SPDX_PREFIX, SPDX_PREFIX))
    ]
    if declarations != ["AGPL-3.0-or-later"]:
        report.add("source_provenance.conflicting-spdx", name)


def public_bytes(root: Path, report: Report) -> dict[str, bytes]:
    """Read every bounded owned public input without traversing private caches.

    Parameters
    ----------
    root : Path
        Repository directory supplying bounded local inputs; it does not supply executable tool paths.
    report : Report
        Receives owned-tree findings; cached and owner-private working documents are outside the public projection.

    Returns
    -------
    dict[str, bytes]
        Every original owned public file's complete bounded bytes keyed by lexical name.

    Raises
    ------
    Fault
        Raised for owned-tree resource/availability or no-follow file read failure.
    """
    return {
        name: read_bytes(root, name, MAX_FILE)
        for name in owned_tree(root, report)
        if not name.startswith("docs/internal/")
    }


def analyse_reuse(root: Path, timeout: float = LEAF_SECONDS) -> ProcessResult:
    """Run unchanged native REUSE on every original public byte under one deadline.

    Original relative names, licences, sidecars and nested policy files are
    retained. A private temporary tree excludes only the already defined cache
    and internal-document scope. Received Git ignores cannot suppress public
    files. The absolute producer runs in isolated mode without executable
    discovery and never imports received code.
    Original and delivered bytes must still agree after the real producer exits.

    Parameters
    ----------
    root : Path
        Repository whose original public bytes are captured into an owned complete REUSE view.
    timeout : float
        Finite positive inclusive budget, at most LEAF_SECONDS; original capture, native REUSE, final identity checks and cleanup share it.

    Returns
    -------
    ProcessResult
        Unmodified native REUSE exit/captures after exact view/original identity verification; received Git configuration/modules are not executed.

    Raises
    ------
    Fault
        Raised for invalid budget, unavailable native producer, changed original/view bytes or exhausted deadline.
    """
    if (
        isinstance(timeout, bool)
        or not math.isfinite(timeout)
        or timeout <= 0
        or timeout > LEAF_SECONDS
    ):
        raise Fault("configuration_invalid", exit_code=4)
    deadline = time.monotonic() + timeout
    report = Report("source_provenance")
    original = public_bytes(root, report)
    if report.exit_code:
        raise Fault("policy_refusal", exit_code=report.exit_code)
    with tempfile.TemporaryDirectory(prefix="spike-log-reuse-") as temporary:
        directory = Path(temporary)
        for name, data in original.items():
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise Fault("tool_timeout", exit_code=3)
        result = run_process(
            [sys.executable, "-I", "-m", "reuse", "--root", str(directory), "lint", "--json"],
            directory,
            remaining,
            environment={
                **os.environ,
                "PATH": os.devnull,
                "GIT_CEILING_DIRECTORIES": str(directory.parent),
            },
        )
        if public_bytes(directory, report) != original or public_bytes(root, report) != original:
            raise Fault("source_identity_mismatch")
        if report.exit_code:
            raise Fault("policy_refusal", exit_code=report.exit_code)
    if time.monotonic() >= deadline:
        raise Fault("tool_timeout", exit_code=3)
    return result


def verify(root: Path, report: Report, *, now: datetime | None = None) -> None:
    """Validate actual source ownership and run the installed REUSE checker.

    Parameters
    ----------
    root : Path
        Repository directory supplying bounded local inputs; it does not supply executable tool paths.
    report : Report
        Receives owned/third-party licence/header/provenance and actual native REUSE refusals.
    now : datetime.datetime or None, optional
        Aware instant whose UTC year is the last accepted end year of a notice,
        or None for the current time.

    Raises
    ------
    Fault
        Raised for unsafe/unavailable/unbounded input or native process/identity failure.
    """
    years = accepted_years(now)
    files = owned_tree(root, report)
    for name in files:
        if name.startswith("docs/internal/"):
            continue
        try:
            if name in ASSETS:
                if hashlib.sha256(read_bytes(root, name, MAX_FILE)).hexdigest() != ASSETS[name]:
                    report.add("source_provenance.third-party", name)
                continue
            if is_snapshot_response(name):
                if not pinned_response(root, name):
                    report.add("source_provenance.third-party", name)
                continue
            if is_response_note(name):
                if name.removesuffix(".license") not in files or read_text(root, name) not in map(
                    response_note, years
                ):
                    report.add("source_provenance.wrong-notice", name)
                continue
            if is_vendored_wheel(name):
                if not selected_by_provenance(root, name):
                    report.add("source_provenance.third-party", name)
                continue
            if name == "LICENSE" or name.startswith("LICENSES/"):
                if name in ("LICENSE", "LICENSES/AGPL-3.0-or-later.txt"):
                    if hashlib.sha256(read_bytes(root, name)).hexdigest() != LICENCE_SHA256:
                        report.add("source_provenance.third-party", name)
                continue
            if name == "src/spike_log/py.typed":
                sidecar_name = name + ".license"
                if read_bytes(root, name) != b"" or sidecar_name not in files:
                    report.add("source_provenance.wrong-notice", name)
                    continue
                sidecar = read_text(root, sidecar_name)
                records = copyright_records(sidecar_name, sidecar, years)
                if any(line not in sidecar.splitlines() for line in records):
                    report.add("source_provenance.copyright-record", sidecar_name)
                continue
            if name.lower().endswith(".json"):
                value = json_object(root, name)
                sidecar_name = name + ".license"
                if sidecar_name not in files:
                    report.add("source_provenance.json-sidecar", name)
                    continue
                sidecar = read_text(root, sidecar_name)
                records = copyright_records(sidecar_name, sidecar, years)
                if any(line not in sidecar.splitlines() for line in records):
                    report.add("source_provenance.copyright-record", sidecar_name)
                for key in ("SPDX-License-Identifier", "spdx_license_identifier"):
                    if key in value and value[key] != "AGPL-3.0-or-later":
                        report.add("source_provenance.conflicting-spdx", name)
                if name == "capability-inventory.json":
                    source = value.get("source_metadata")
                    digest = hashlib.sha256(read_bytes(root, "repository-domain.json")).hexdigest()
                    if source != {"path": "repository-domain.json", "sha256": digest}:
                        report.add("source_provenance.generated-drift", name)
            else:
                header_check(name, read_text(root, name), report, years)
        except Fault as fault:
            report.observe(fault)
    if (
        hashlib.sha256(read_bytes(root, "dependency-provenance.json")).hexdigest()
        != PROVENANCE_SHA256
    ):
        report.add("source_provenance.third-party", "dependency-provenance.json")
    result = analyse_reuse(root)
    if result.exit_code:
        report.add("source_provenance.reuse-invalid", "REUSE.toml")
