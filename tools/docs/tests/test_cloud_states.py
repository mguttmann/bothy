# SPDX-License-Identifier: Apache-2.0
"""Every state of a cloud session says who has to act and has a sentence for the owner.

The table is docs/spec/28-cloud-agents.md section 10 (R-CA-10): the actor is `nobody` or `owner`,
the run state is one of the run states of the core, and no state and no sentence stands twice.
"""

from __future__ import annotations

import re
from pathlib import Path

CHAPTER = Path(__file__).resolve().parents[3] / "docs" / "spec" / "28-cloud-agents.md"
RUN_STATES = {"queued", "running", "completed", "failed", "cancelled"}
COLUMNS = 4


def problems(text: str) -> list[str]:
    """Return what is wrong with the state table of the chapter `text`."""
    section = text.split("\n## 10. States\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    found, states, sentences = [], set(), set()
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != COLUMNS:
            found.append(f"{line}: not {COLUMNS} cells")
            continue
        state, run, actor, sentence = cells
        if not re.fullmatch(r"`[a-z_]+`", state) or state in states:
            found.append(f"{state}: no name, or named twice")
        if run.strip("`") not in RUN_STATES:
            found.append(f"{state}: unknown run state {run}")
        if actor not in ("`nobody`", "`owner`"):
            found.append(f"{state}: unknown actor {actor!r}")
        if not re.fullmatch(r"[A-Z].+\.", sentence) or sentence in sentences:
            found.append(f"{state}: no sentence of its own")
        states.add(state)
        sentences.add(sentence)
    return found if states else ["no states"]


def test_every_state_has_an_actor_and_a_sentence() -> None:
    assert problems(CHAPTER.read_text(encoding="utf-8")) == []


def test_a_state_without_actor_or_sentence_is_found() -> None:
    head = "\n## 10. States\n\n| State | Run state | Actor | Sentence |\n|---|---|---|---|\n"
    assert problems(head) == ["no states"]
    assert problems(head + "| `a` | `running` | `nobody` | Works. |\n") == []
    assert len(problems(head + "| `a` | `running` |  | Works. |\n")) == 1
    assert len(problems(head + "| `a` | `running` | `admin` |  |\n")) == 2
    assert len(problems(head + "| `a` | `odd` | `owner` | Works. |\n" * 2)) == 4
