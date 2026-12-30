# SPDX-License-Identifier: Apache-2.0
"""Recordings of client 2.1.358 from the live proof CA-07 (fixtures/README.md, "Recorded")."""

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
from bothy_cloud_service.launch import LaunchProblem, launch
from bothy_cloud_service.marker import markers_of
from bothy_cloud_service.platform_tools import ToolUse, platform_tools
from bothy_cloud_service.rows import blocks, content_of, text_of

RECORDED = Path(__file__).with_name("fixtures") / "recorded"
SCREENS = json.loads((RECORDED / "screens.json").read_text(encoding="utf-8"))
SNAPSHOTS = json.loads((RECORDED / "tools.json").read_text(encoding="utf-8"))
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


def test_the_late_report_of_an_agent_does_not_hold_the_turn_open() -> None:
    """The agent hands its text over, the session answers and stops; then the report follows.

    The recording had no further entry: nothing answers a report whose text was delivered before.
    """
    entries = recorded("agents")
    assert stops(entries)[-1] == len(entries) - 2
    start = t.last_seen(entries, messages(entries)[-1])
    assert start is not None
    assert t.turn_end(entries, start) == t.TurnEnd(entries[-1]["uuid"], answered=True)


# CA-T10
def test_every_prefix_of_a_recording_ends_only_where_the_session_rests() -> None:
    """Read at any moment: the end shows after a stop with nothing open, and nowhere else."""
    found = {}
    for name in ("agents", "busy-followups", "hooks", "denied", "push", "wakeup", "moved-command"):
        entries = recorded(name)
        found[name] = [
            (size - len(entries), end.answered)
            for size in range(1, len(entries) + 1)
            if (last := messages(entries[:size]))
            and (start := t.last_seen(entries[:size], last[-1])) is not None
            and (end := t.turn_end(entries[:size], start)) is not None
        ]
    # From the end of each recording: how many entries were still to come.
    assert found == {
        "agents": [(0, True)],
        # The first turn; the report of the command, which the session answered a second later.
        "busy-followups": [(-24, True), (-6, False), (0, True)],
        "hooks": [(0, True)],
        "denied": [(0, True)],
        "push": [(0, True)],
        # Two stops while the wake-up is pending are no end; then it comes, and its turn ends.
        "wakeup": [(-11, False), (-5, True), (0, True)],
        "moved-command": [],
    }


# CA-T111
def test_a_command_that_goes_on_is_named_and_not_read_as_ended() -> None:
    """The command of the recording hung: the client reported its end 32 minutes later."""
    entries = recorded("moved-command")
    start = t.last_seen(entries, messages(entries)[-1])
    assert start is not None
    assert t.turn_end(entries, start, 3599.0) is None
    [task] = open_tasks(entries, t.turn_begin(entries, start))
    assert (task.kind, "b00000001" in task.ids) == ("command", True)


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


# CA-T91
@pytest.mark.parametrize("name", ["offered", "denied"])
def test_tools_of_the_platform_in_the_list_of_a_session(name: str) -> None:
    found = platform_tools([SNAPSHOTS[name]])
    assert {one.use for one in found} == ({ToolUse.OFFERED} if name == "offered" else set())
    assert len(found) == (37 if name == "offered" else 0)
    assert ("create_session" in {one.tool for one in found}) is (name == "offered")


def test_a_call_of_the_platform_in_a_recording() -> None:
    [found] = platform_tools(recorded("busy-followups"))
    assert (found.tool, found.use) == ("get_session", ToolUse.CALLED)
    # The order of that session names the tools and prints the rule against them.
    assert "mcp__claude-code-remote__" in json.dumps(recorded("denied"))
    assert platform_tools(recorded("denied")) == []


def test_what_the_platform_says_to_refused_work() -> None:
    [refused] = [
        text_of(block["content"])
        for entry in recorded("denied")
        for block in blocks(entry, "tool_result")
        if "denied" in text_of(block["content"])
    ]
    assert refused == "Permission to use Bash with command hostid has been denied."


# CA-T92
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


# CA-T92
def test_a_dialog_that_is_set_back_again_and_again(world: World, tmp_path: Path) -> None:
    """Also in small pieces: a key follows only what a whole drawing shows."""
    small = {"chunk": 5, "pause": 0.001}
    steps: list[dict[str, Any]] = [{"draw": SCREENS["trust"], "key": "\x1b[B"} | small]
    for _ in range(3):
        steps.append({"draw": SCREENS["chosen"], "key": "\r"} | small)
        steps.append({"draw": SCREENS["reset"], "key": "\x1b[B"} | small)
        steps.append({"draw": SCREENS["reset"], "key": "\x1b[B"} | small)
    steps += [{"draw": SCREENS["chosen"], "key": "\r"}, {"draw": SCREENS["created"]}]
    world.plan(launch={"steps": steps})
    assert launch(world.settings, ORDER, tmp_path).session == SESSION


# CA-T92
def test_a_dialog_that_never_takes_the_choice(world: World, tmp_path: Path) -> None:
    steps = [{"draw": SCREENS["trust"], "key": "\x1b[B"}]
    steps += [{"draw": SCREENS["reset"], "key": "\x1b[B"}] * 9
    world.plan(launch={"steps": [*steps, {"draw": SCREENS["reset"], "listen": True}]})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.UNKNOWN_DIALOG
    assert world.keys() == b"\x1b[B" * 10


# CA-T92
def test_another_dialog_after_the_choice_was_set_back(world: World, tmp_path: Path) -> None:
    upload = str(RECORDED.with_name("upload.txt"))
    steps = [
        {"draw": SCREENS["trust"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["reset"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["chosen"], "pause": 0.5},  # no second Enter for the same choice
        {"draw": upload, "file": True, "listen": True},
    ]
    world.plan(launch={"steps": steps})
    assert launch(world.settings, ORDER, tmp_path).problem is LaunchProblem.UNKNOWN_DIALOG
    assert world.keys() == b"\x1b[B\r" * 2


def test_recorded_launch(world: World, tmp_path: Path) -> None:
    steps = [
        {"draw": SCREENS["trust"], "key": "\x1b[B"},
        {"draw": SCREENS["chosen"], "key": "\r"},
        {"draw": SCREENS["created"], "chunk": 7, "pause": 0.001},
    ]
    world.plan(launch={"steps": steps})
    result = launch(world.settings, ORDER, tmp_path)
    assert (result.session, result.problem) == (SESSION, None)


# CA-T111
def test_a_wake_up_that_the_session_cancelled_holds_nothing() -> None:
    entries = recorded("wakeup-cancelled")
    assert len(messages(entries)) == 1
    assert ended(entries)
    entries = recorded("wakeup-stopped")
    asked, stop = messages(entries)
    rest, _ = stops(entries)
    begin = t.last_seen(entries, asked)
    assert begin is not None
    assert [task.kind for task in open_tasks(entries[: rest + 1], begin)] == ["wakeup"]
    assert t.turn_end(entries[: rest + 1], begin) is None
    begin = t.last_seen(entries, stop)
    assert begin is not None
    assert open_tasks(entries, t.turn_begin(entries, begin)) == []
    assert ended(entries)


# CA-T111
def test_what_the_client_says_to_a_stopped_command() -> None:
    """No text says "not running": an ended command is as unknown as one that never was."""
    entries = recorded("taskstop")
    assert ended(entries)
    said = [
        text_of(block["content"])
        for entry in entries
        for block in blocks(entry, "tool_result")
        if "task" in text_of(block["content"]) and "running in background" not in str(block)
    ]
    assert [text.count("No task found with ID") for text in said] == [1, 1, 0, 1]
    entries = recorded("left-command")
    result, wrote = (t.last_seen(entries, marker) for marker in messages(entries))
    assert result is not None
    assert wrote is not None
    before = entries[:wrote]
    [left] = open_tasks(before, t.turn_begin(before, result))
    assert (left.kind, "b00000003" in left.ids) == ("command", True)
    assert not ended(before)
    assert open_tasks(entries, t.turn_begin(entries, wrote)) == []
    assert ended(entries)


def test_repeated_jobs_are_missing_where_the_settings_deny_them() -> None:
    entries = recorded("cron-denied")
    said = [text_of(b["content"]) for e in entries for b in blocks(e, "tool_result")]
    assert "No matching deferred tools found" in said
    assert "CronCreate" not in {b["name"] for e in entries for b in blocks(e, "tool_use")}
    assert ended(entries)
