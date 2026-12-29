# SPDX-License-Identifier: Apache-2.0
"""Recordings of client 2.1.358 from the live proof CA-07 (fixtures/README.md, "Recorded").

A test marked `xfail` shows a difference between the recording and the code that is not fixed yet.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
from conftest import SESSION, World
from test_launch import ORDER

from bothy_cloud_service import transcript as t
from bothy_cloud_service.background import open_tasks
from bothy_cloud_service.launch import launch
from bothy_cloud_service.marker import markers_of
from bothy_cloud_service.rows import blocks, content_of, text_of

RECORDED = Path(__file__).with_name("fixtures") / "recorded"
SCREENS = json.loads((RECORDED / "screens.json").read_text(encoding="utf-8"))
Entries = list[dict[str, Any]]


def recorded(name: str) -> Entries:
    text = (RECORDED / f"{name}.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def messages(entries: Entries) -> list[str]:
    """The markers of the recording in their order, each place where one counts."""
    found = []
    for entry in entries:
        queued = entry.get("attachment") or {}
        for marker in markers_of(text_of(queued.get("prompt") or content_of(entry))):
            if t.last_seen([entry], marker) is not None:
                found.append(marker)
    return found


def stops(entries: Entries) -> list[int]:
    return [i for i, entry in enumerate(entries) if entry.get("subtype") == "stop_hook_summary"]


def ended(entries: Entries) -> bool:
    start = t.last_seen(entries, messages(entries)[-1])
    assert start is not None
    return t.turn_end(entries, start) is not None


@pytest.mark.parametrize(
    ("name", "number"),
    [("busy-followups", 4), ("agents", 2), ("hooks", 1), ("denied", 1), ("push", 1)],
)
def test_every_message_is_seen_exactly_once(name: str, number: int) -> None:
    found = messages(recorded(name))
    assert len(found) == len(set(found)) == number


@pytest.mark.parametrize("name", ["busy-followups", "hooks", "denied", "push"])
def test_a_finished_turn_is_over(name: str) -> None:
    entries = recorded(name)
    assert ended(entries)
    assert not ended(entries[:-1])


def test_followups_move_a_running_command_to_the_background() -> None:
    entries = recorded("busy-followups")
    # The turn stops although the command goes on; its report starts the next one.
    waiting, last = stops(entries)[-2:]
    assert not ended(entries[: waiting + 1])
    begin = t.turn_begin(entries[: waiting + 1], waiting)
    assert [task.kind for task in open_tasks(entries[: waiting + 1], begin)] == ["command"]
    assert ended(entries[: last + 1])


def test_a_stop_hook_that_holds_the_turn_up() -> None:
    entries = recorded("hooks")
    held, last = stops(entries)
    assert not ended(entries[: held + 1])
    assert ended(entries[: last + 1])


def test_agents_keep_the_turn_open() -> None:
    entries = recorded("agents")
    for stop in stops(entries)[:-1]:
        assert not ended(entries[: stop + 1])


@pytest.mark.xfail(
    strict=True, reason="transcript.turn_end wants the stop summary to be the very last entry"
)
def test_the_late_report_of_an_agent_does_not_hold_the_turn_open() -> None:
    """The agent hands its text over, the session answers and stops; then the report follows.

    The recording had no further entry: nothing answers a report whose text was delivered before.
    """
    entries = recorded("agents")
    assert stops(entries)[-1] == len(entries) - 2
    assert ended(entries)


@pytest.mark.xfail(
    strict=True, reason="background.open_tasks drops commands of the turn before the message"
)
def test_a_command_outlives_the_turn_that_started_it() -> None:
    entries = recorded("agents")
    followup = t.last_seen(entries, messages(entries)[-1])
    assert followup is not None
    [report] = [
        i
        for i, entry in enumerate(entries)
        if i > followup and "Background command" in text_of(content_of(entry))
    ]
    before = entries[:report]
    kinds = {task.kind for task in open_tasks(before, t.turn_begin(before, followup))}
    assert kinds == {"agent", "command"}


def test_what_the_platform_says_to_refused_work() -> None:
    [refused] = [
        text_of(block["content"])
        for entry in recorded("denied")
        for block in blocks(entry, "tool_result")
        if "denied" in text_of(block["content"])
    ]
    assert refused == "Permission to use Bash with command hostid has been denied."


@pytest.mark.xfail(
    strict=True, reason="launch._drive presses the arrow key once and at once; it then waits"
)
def test_the_client_sets_the_trust_choice_back_after_early_keys(
    world: World, tmp_path: Path
) -> None:
    """Keys in the first moment move the choice, then the client draws the dialog anew with "No"."""
    steps = [
        {"draw": SCREENS["trust"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["reset"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["created"]},
    ]
    world.plan(launch={"steps": steps})
    settings = dataclasses.replace(world.settings, launch_timeout=6.0)
    assert launch(settings, ORDER, tmp_path).session == SESSION


def test_recorded_launch(world: World, tmp_path: Path) -> None:
    steps = [
        {"draw": SCREENS["trust"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["created"], "chunk": 7, "pause": 0.001},
    ]
    world.plan(launch={"steps": steps})
    result = launch(world.settings, ORDER, tmp_path)
    assert (result.session, result.problem) == (SESSION, None)
