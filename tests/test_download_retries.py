# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Run the download command of the make files against a local server that fails for a while."""

from __future__ import annotations

import re
import shlex
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from tests.conftest import CHILD_SECONDS, SOURCE

CONTENT = b"the complete file"


@contextmanager
def _server(*statuses: int) -> Iterator[tuple[str, list[str]]]:
    """Serve these answers in turn, the last one for good, and list the requested paths."""
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        """Answer with the next status and send the content only with a 200."""

        def do_GET(self) -> None:
            """Send one answer."""
            status = statuses[min(len(requests), len(statuses) - 1)]
            requests.append(self.path)
            body = CONTENT if status == 200 else b"not the file"
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """Keep the test output free of the server's own lines."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/file", requests
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def _download(address: str, target: Path) -> int:
    """Run the own command of the make files; only the protocol differs, for the local server."""
    shown = subprocess.run(
        [
            "make",
            "--no-print-directory",
            "--eval",
            'show-download: ; @printf "%s" "$(DOWNLOAD)"',
            "show-download",
        ],
        cwd=SOURCE,
        capture_output=True,
        check=True,
        text=True,
        timeout=CHILD_SECONDS,
    ).stdout
    return subprocess.run(
        [*shlex.split(shown), "--proto", "=http", "--output", str(target), address],
        capture_output=True,
        timeout=CHILD_SECONDS,
    ).returncode


def test_a_download_outlasts_a_server_that_is_unavailable_twice(tmp_path: Path) -> None:
    """Repeat the request after two answers with 503 and keep the complete file only."""
    target = tmp_path / "file"
    with _server(503, 503, 200) as (address, requests):
        assert _download(address, target) == 0
    assert target.read_bytes() == CONTENT
    assert len(requests) == 3


def test_a_download_of_a_missing_file_fails_at_once(tmp_path: Path) -> None:
    """Ask once for a file the server does not have and fail."""
    with _server(404) as (address, requests):
        assert _download(address, tmp_path / "file") == 22
    assert len(requests) == 1


def test_every_download_uses_the_command_that_repeats() -> None:
    """Name the program once in the make files, in the definition of the shared command."""
    files = [SOURCE / "Makefile", *sorted((SOURCE / ".make").glob("*.mk"))]
    lines = [line for file in files for line in file.read_text(encoding="utf-8").splitlines()]
    calls = [line for line in lines if re.search(r"\bcurl\b", line)]
    assert len(calls) == 1
    assert calls[0].startswith("DOWNLOAD := curl ")
    assert sum("$(DOWNLOAD) " in line for line in lines) == 11
