# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Run the Python examples of the documentation as they are printed."""

import json
import re
import runpy
from pathlib import Path
from typing import Final

import pytest

SOURCE: Final = Path(__file__).resolve().parents[2]
_FENCE: Final = re.compile(r"^```(python|json)\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def _examples(language: str) -> list[tuple[str, str]]:
    """List the place and the text of every example in one language."""
    found = []
    for path in (SOURCE / "README.md", *sorted((SOURCE / "docs").glob("*.md"))):
        page = path.read_text(encoding="utf-8")
        for match in _FENCE.finditer(page):
            if match[1] == language:
                line = page.count("\n", 0, match.start()) + 1
                found.append((f"{path.name}:{line}", match[2]))
    return found


def _places(language: str) -> list[str]:
    """Name every example by its page and line."""
    return [place for place, _ in _examples(language)]


@pytest.mark.parametrize(("place", "text"), _examples("python"), ids=_places("python"))
@pytest.mark.filterwarnings("error")
def test_a_python_example_runs_as_printed(place: str, text: str, tmp_path: Path) -> None:
    """Every statement of the example runs, and its own assertions hold."""
    script = tmp_path / f"{place.replace(':', '-')}.py"
    script.write_text(text, encoding="utf-8")
    assert "spike_log" in {
        value.__module__.partition(".")[0]
        for value in runpy.run_path(str(script)).values()
        if isinstance(value, type) or callable(value)
    }


@pytest.mark.parametrize(("place", "text"), _examples("json"), ids=_places("json"))
def test_a_json_example_can_be_read(place: str, text: str) -> None:
    """A reader who copies the example gets one JSON document."""
    assert isinstance(json.loads(text), dict), place


def test_the_payload_page_holds_examples_of_both_codecs() -> None:
    """The two tests above cannot pass because no example was found."""
    texts = [text for place, text in _examples("python") if place.startswith("native-payloads.md")]
    assert any("decode_dvs_columns(" in text for text in texts)
    assert any("decode_logical_records(" in text for text in texts)
    assert _examples("json")
