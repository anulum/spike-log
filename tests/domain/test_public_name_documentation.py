# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — documentation of every public name

"""Hold the payload API page to the names that the package exports."""

import re
from pathlib import Path

import spike_log

PAGE = Path(__file__).resolve().parents[2] / "docs/native-payloads.md"


def test_the_api_page_names_every_exported_object() -> None:
    """A name that the package exports without a word on the page is reported here."""
    page = PAGE.read_text(encoding="utf-8")
    missing = [name for name in spike_log.__all__ if re.search(rf"\b{name}\b", page) is None]
    assert missing == []
