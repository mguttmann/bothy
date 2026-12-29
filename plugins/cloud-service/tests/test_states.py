# SPDX-License-Identifier: Apache-2.0
"""The states of the code are the rows of the chapter table (28-cloud-agents.md section 10)."""

from __future__ import annotations

from pathlib import Path

from bothy_cloud_service.states import STATES

CHAPTER = Path(__file__).resolve().parents[3] / "docs" / "spec" / "28-cloud-agents.md"


def test_states_are_those_of_the_chapter() -> None:
    text = CHAPTER.read_text(encoding="utf-8")
    section = text.split("\n## 10. States\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.strip("| ").split(" | ") for line in section.splitlines() if line[:3] == "| `"]
    table = {row[0].strip("`"): (row[1].strip("`"), row[2].strip("`"), row[3]) for row in rows}
    assert table == {name: tuple(state) for name, state in STATES.items()}
