# SPDX-License-Identifier: Apache-2.0
"""The parts of the cloud agents no scenario reaches (docs/spec/28-cloud-agents.md 19)."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from bothy_sdk.testing.fake_cloud import FakeCloud
from scenarios import conftest as scenarios

from claude_code_runner.app import _state_of
from claude_code_runner.cloudmcp import TOOLS, CloudTools, serve
from claude_code_runner.cloudorders import (
    CLOUD_PROMPT,
    Book,
    CloudDesk,
    CloudWatch,
    sweep_cloud,
)
from claude_code_runner.commandline import ArgumentError, SessionChoice, build_argv
from claude_code_runner.livebox import LiveBox
from claude_code_runner.team import SILENT_REPLY

pytestmark = pytest.mark.anyio

RUN = UUID("0192d3a0-0000-7000-8000-000000000001")
THREAD = UUID("0192d3a0-0000-7000-8000-000000000002")
ORDER = {"title": "t", "text": "x", "repository": "r", "base": "main", "want": "branch"}

short_dir = scenarios.short_dir


@pytest.fixture
def cloud(short_dir: Path) -> Iterator[FakeCloud]:
    fake = FakeCloud(short_dir / "c", lambda run: str(THREAD)).start()
    yield fake
    fake.stop()


class Room:
    """A watch with a clock and a session the test controls."""

    def __init__(self, cloud: FakeCloud, state: Path) -> None:
        self.now = 100.0
        self.takes = True
        self.lines: list[tuple[str, str]] = []
        self.steps: list[tuple[str, str]] = []
        self.config: Any = SimpleNamespace(
            state_dir=state,
            cloud_state_dir=cloud.folder,
            cloud_results_repository=None,
            cloud_guard="log",
            cloud_poll_interval=3600.0,
            cloud_service_wait=60.0,
            followup_grace=10.0,
        )
        state.mkdir(mode=0o700)
        self.desk = CloudDesk(self.config)
        self.watch = CloudWatch(
            self.desk,
            RUN,
            THREAD,
            write=self._write,
            idle=lambda: True,
            show=lambda order, title, status, detail: self.steps.append((order, status)),
            clock=lambda: self.now,
        )

    async def _write(self, text: str, line: str) -> bool:
        if self.takes:
            self.lines.append((text, line))
        return self.takes


async def test_a_line_without_echo_is_written_again_once_with_the_same_id(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    cloud.end(cloud.orders[0]["order"])
    room.takes = False
    await room.watch.look()
    assert room.lines == []
    assert room.watch.holds(None)
    room.takes = True
    for _ in range(4):
        await room.watch.look()
        room.now += 11.0
    assert len(room.lines) == 2
    assert room.lines[0] == room.lines[1]
    assert not room.watch.holds(None)  # it never took the line: the next run is told
    room.watch.taken(room.lines[0][1])
    await room.watch.finish(completed=True, stop_reason=None, kept=False)
    [mark] = room.desk.book(THREAD).marks.values()
    assert mark.done


async def test_an_order_keeps_the_run_when_the_service_dies_right_after_it(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    await room.watch.look()
    assert not room.watch.holds(50.0)
    call = {"type": "tool_use", "name": "mcp__bothy_cloud__start_agent", "input": {}}
    room.watch.saw({"message": {"content": [{"type": "text", "text": "x"}, call]}})
    cloud.stop()
    room.now = 101.0
    await room.watch.look()
    assert room.watch.holds(100.5)
    room.now = 170.0
    await room.watch.look()
    assert not room.watch.holds(100.5)  # bounded by runner.cloud_service_wait
    await room.watch.finish(completed=True, stop_reason=None, kept=False)


# CA-T68
async def test_a_cancel_that_finds_no_service_is_kept(cloud: FakeCloud, short_dir: Path) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    await room.watch.look()
    cloud.stop()
    await room.watch.finish(completed=False, stop_reason="user_cancelled", kept=False)
    cloud.start()
    desk = CloudDesk(room.config)  # a new process
    await desk.tend(lambda: {str(RUN)})
    assert cloud.asked("cancel") == []  # the thread still belongs to an active run
    await desk.tend(set)
    assert cloud.orders[0]["run_state"] == "cancelled"
    assert await desk.owed(desk.book(THREAD)) == []


# CA-T68
async def test_a_stop_reaches_orders_the_runner_never_saw(
    cloud: FakeCloud, short_dir: Path
) -> None:
    """The service took an order and went silent before the next look; then a person stops."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    await room.watch.look()
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    cloud.stop()
    await room.watch.finish(completed=False, stop_reason="user_cancelled", kept=False)
    cloud.start()
    room.desk = CloudDesk(room.config)  # a new process
    await room.desk.tend(set)
    assert await _owed(room) == []
    assert cloud.orders[0]["run_state"] == "cancelled"
    assert room.desk.book(THREAD).cancel == []
    cloud.op_start_agent(run=str(RUN), key="k2", **ORDER)
    await room.desk.tend(set)
    assert len(cloud.asked("cancel")) == 1  # the wish is over


async def _owed(room: Room) -> list[str]:
    """The titles that the next run of the thread gets in its note, oldest first."""
    owed = await room.desk.owed(room.desk.book(THREAD))
    return [str(view["title"]) for view in reversed(owed)]


def _reads(room: Room, order: str, *, error: bool = False, agent: str | None = None) -> None:
    """The stream of a session, or of its subagent `agent`, that called ``result``."""
    call = {"type": "tool_use", "id": "t1", "name": "mcp__bothy_cloud__result"}
    asks = {"content": [{**call, "input": {"order": order}}]}
    room.watch.saw({"message": asks, "parent_tool_use_id": agent})
    back = {"type": "tool_result", "tool_use_id": "t1", "content": "x", "is_error": error}
    room.watch.saw({"message": {"content": [back]}, "parent_tool_use_id": agent})


# CA-T65
@pytest.mark.parametrize("took", ["line", "result", "both"])
@pytest.mark.parametrize("completed", [True, False])
async def test_only_the_end_of_the_run_that_was_told_settles_a_result(
    cloud: FakeCloud, short_dir: Path, took: str, completed: bool
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order, "The finding.")
    if took == "result":
        cloud.op_result(order=order)
        _reads(room, order)
    if took != "result":
        await room.watch.look()
        room.watch.taken(room.lines[0][1])
        if took == "both":
            cloud.op_result(order=order)
            _reads(room, order)
    await room.watch.look()
    assert len(room.lines) == (took != "result")  # what was read needs no line
    assert not room.watch.holds(None)
    await room.watch.finish(completed=completed, stop_reason=None, kept=False)
    assert len(await _owed(room)) == (not completed)


async def _read_order(room: Room, cloud: FakeCloud, title: str, *, line: bool = True) -> str:
    """An order that ended, whose line the session took (or not) and whose result it read."""
    cloud.op_start_agent(run=str(RUN), key=title.replace(" ", "-"), **{**ORDER, "title": title})
    order = str(cloud.orders[-1]["order"])
    cloud.end(order, f"Report of {title}.")
    if line:
        await room.watch.look()
        room.watch.taken(room.lines[-1][1])
    cloud.op_result(order=order)
    _reads(room, order)
    return order


# CA-T161
async def test_what_an_answered_turn_read_is_settled_whatever_becomes_of_the_run(
    cloud: FakeCloud, short_dir: Path
) -> None:
    """A long run: six results read and answered, three not; then the runner restarts."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    for number in range(6):
        await _read_order(room, cloud, f"answered {number}", line=number % 2 == 0)
        if number % 3:  # the answer may come before the next look at the service
            await room.watch.look()
        room.watch.answered()
        await room.watch.look()
    book = room.desk.book(THREAD)
    assert [m.done for m in Book.load(book.path).marks.values()] == [True] * 6  # on the disk
    await _read_order(room, cloud, "cut turn")
    cloud.op_start_agent(run=str(RUN), key="told", **{**ORDER, "title": "told only"})
    cloud.end(cloud.orders[-1]["order"])
    await room.watch.look()
    room.watch.taken(room.lines[-1][1])
    cloud.op_start_agent(run=str(RUN), key="never", **{**ORDER, "title": "never told"})
    cloud.end(cloud.orders[-1]["order"])
    await room.watch.finish(completed=False, stop_reason=None, kept=False)
    room.desk = CloudDesk(room.config)  # a new process
    assert sorted(await _owed(room)) == ["cut turn", "never told", "told only"]


# CA-T161
async def test_a_result_told_and_not_read_is_not_settled_by_an_answer(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order)
    await room.watch.look()
    room.watch.taken(room.lines[0][1])
    room.watch.answered()  # "I will read it next."
    await room.watch.finish(completed=False, stop_reason=None, kept=False)
    assert len(await _owed(room)) == 1


# CA-T161
@pytest.mark.parametrize("line", [True, False])
async def test_a_result_only_a_subagent_read_is_not_settled_by_an_answer(
    cloud: FakeCloud, short_dir: Path, line: bool
) -> None:
    """The turn can end before a background subagent has told the session what it read."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order)
    if line:
        await room.watch.look()
        room.watch.taken(room.lines[0][1])
    cloud.op_result(order=order)
    _reads(room, order, agent="toolu_1")
    await room.watch.look()
    room.watch.answered()
    assert not room.watch.holds(None)
    await room.watch.finish(completed=False, stop_reason=None, kept=False)
    assert len(await _owed(room)) == 1


# CA-T161
async def test_an_adopted_run_settles_what_was_read_before_it(
    cloud: FakeCloud, short_dir: Path
) -> None:
    """The runner dies between the reading and the answer; the next one posts the answer."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    await _read_order(room, cloud, "read")
    await room.watch.look()
    desk = CloudDesk(room.config)  # a new process with the same run
    second = CloudWatch(
        desk, RUN, THREAD, write=room._write, idle=lambda: True, show=lambda *_: None
    )
    assert await second.start(adopt=True)
    second.answered()
    await second.finish(completed=False, stop_reason=None, kept=False)
    room.desk = desk
    assert await _owed(room) == []


# CA-T161
@pytest.mark.parametrize("looked", [True, False])
async def test_an_order_that_ends_again_after_an_answer_is_owed(
    cloud: FakeCloud, short_dir: Path, looked: bool
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    order = await _read_order(room, cloud, "again")
    if looked:
        await room.watch.look()
    room.watch.answered()
    cloud.op_send(order=order, run=str(RUN), key="m", text="Fix it.")
    cloud.end(order, "Fixed.", ended_at=1.0)
    await room.watch.look()
    await room.watch.finish(completed=False, stop_reason=None, kept=False)
    assert len(await _owed(room)) == 1


def _asks(room: Room, cloud: FakeCloud, tool: str, order: str, *, agent: str | None = None) -> None:
    """The stream of a session, or of its subagent `agent`, that called ``list`` or ``status``."""
    given = {"order": order} if tool == "status" else {}
    text, failed = CloudTools(cloud.folder / "service.sock", str(RUN), str(THREAD)).call(
        tool, given
    )
    call = {"type": "tool_use", "id": "t2", "name": f"mcp__bothy_cloud__{tool}", "input": given}
    room.watch.saw({"message": {"content": [call]}, "parent_tool_use_id": agent})
    back = {"type": "tool_result", "tool_use_id": "t2", "is_error": failed}
    back["content"] = [{"type": "text", "text": text}]
    room.watch.saw({"message": {"content": [back]}, "parent_tool_use_id": agent})


# CA-T162
@pytest.mark.parametrize("tool", ["list", "status"])
@pytest.mark.parametrize("end", ["completed", "answered", "failed", "subagent", "again"])
async def test_an_end_that_list_or_status_told_is_settled_like_one_that_was_read(
    cloud: FakeCloud, short_dir: Path, tool: str, end: str
) -> None:
    """The session never took the line; what counts is the answer of the tool."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = str(cloud.orders[0]["order"])
    _asks(room, cloud, tool, order)  # still open: nothing is told
    cloud.end(order)
    _asks(room, cloud, tool, order, agent="toolu_1" if end == "subagent" else None)
    await room.watch.look()
    assert len(room.lines) == 1  # the line comes all the same
    if end in ("answered", "subagent", "again"):
        room.watch.answered()
    if end == "again":
        cloud.op_send(order=order, run=str(RUN), key="m", text="Fix it.")
        cloud.end(order, "Fixed.", ended_at=1.0)
        await room.watch.look()
    await room.watch.finish(completed=end == "completed", stop_reason=None, kept=False)
    assert len(await _owed(room)) == (end in ("failed", "subagent", "again"))


# CA-T162
async def test_an_end_that_list_told_waits_for_the_echo_of_its_line(
    cloud: FakeCloud, short_dir: Path
) -> None:
    """Settled earlier, the line on its way would no longer hold the run that has to take it."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = str(cloud.orders[0]["order"])
    cloud.end(order)
    _asks(room, cloud, "list", order)
    await room.watch.look()
    [(_, line)] = room.lines
    room.watch.answered()
    await room.watch.look()
    [mark] = room.desk.book(THREAD).marks.values()
    assert not mark.done
    assert room.watch.holds(None)
    room.watch.taken(line)
    await room.watch.look()
    assert mark.done
    assert not room.watch.holds(None)
    await room.watch.finish(completed=False, stop_reason=None, kept=False)


# CA-T166
@pytest.mark.parametrize("agent", [None, "toolu_1"], ids=["itself", "subagent"])
async def test_without_a_session_only_an_end_it_was_not_told_itself_keeps_its_line(
    cloud: FakeCloud, short_dir: Path, agent: str | None
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = str(cloud.orders[0]["order"])
    cloud.end(order)
    await room.watch.look()
    [(_, line)] = room.lines
    _asks(room, cloud, "list", order, agent=agent)
    assert room.watch.stale_lines() == ([line] if agent is None else [])
    assert room.watch.holds(None) is (agent is not None)
    await room.watch.look()
    assert room.watch.holds(None) is (agent is not None)
    await room.watch.finish(completed=False, stop_reason=None, kept=False)
    assert len(await _owed(room)) == 1  # no turn answered it


# CA-T166
async def test_without_a_session_an_end_after_the_one_it_was_told_keeps_its_line(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = str(cloud.orders[0]["order"])
    cloud.end(order)
    await room.watch.look()
    _asks(room, cloud, "list", order)
    cloud.op_send(order=order, run=str(RUN), key="m", text="Fix it.")
    cloud.end(order, "Fixed.", ended_at=1.0)
    await room.watch.look()
    [(_, old), (_, new)] = room.lines
    assert old != new
    assert room.watch.stale_lines() == [old]
    assert room.watch.holds(None)
    await room.watch.finish(completed=False, stop_reason=None, kept=False)


# CA-T166
async def test_without_a_session_the_mark_of_another_run_stays_as_it_is(
    cloud: FakeCloud, short_dir: Path
) -> None:
    """Its line went to that run; the next look tells this one anew."""
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run="earlier", key="k", **ORDER)
    order = str(cloud.orders[0]["order"])
    cloud.end(order)
    mark = room.desk.book(THREAD).mark(cloud.orders[0])
    mark.run, mark.line = "earlier", "line-1"
    _asks(room, cloud, "list", order)
    assert room.watch.stale_lines() == []
    assert (mark.run, mark.line, mark.taken, mark.done) == ("earlier", "line-1", False, False)
    await room.watch.finish(completed=False, stop_reason=None, kept=False)


# CA-T163
@pytest.mark.parametrize("end", ["completed", "answered", "failed"])
async def test_the_next_run_gets_what_nobody_was_told_in_one_note(
    cloud: FakeCloud, short_dir: Path, end: str
) -> None:
    room = Room(cloud, short_dir / "s")
    first = room.watch
    assert await first.start(adopt=False)
    assert await first.note() == ""
    for title in ("One", "Two"):
        cloud.op_start_agent(run=str(RUN), key=title, **ORDER | {"title": title})
    await first.finish(completed=True, stop_reason=None, kept=False)
    for order in cloud.orders:
        cloud.end(str(order["order"]), "The finding.")

    def watch(run: int) -> CloudWatch:
        return CloudWatch(
            room.desk,
            UUID(int=run),
            THREAD,
            write=room._write,
            idle=lambda: True,
            show=lambda *_: None,
            clock=lambda: room.now,
        )

    second = watch(9)
    assert await second.start(adopt=False)
    note = await second.note()
    assert all(str(o["order"]) in note and f'"{o["title"]}"' in note for o in cloud.orders)
    assert "not from a person" in note
    assert "The finding." not in note
    await second.look()
    assert room.lines == []  # the note stands for the lines
    assert not second.holds(None)
    if end == "answered":
        second.answered()
    await second.finish(completed=end == "completed", stop_reason=None, kept=False)
    third = watch(10)
    assert await third.start(adopt=False)
    assert await third.note() == (note if end == "failed" else "")
    await third.finish(completed=True, stop_reason=None, kept=False)


# CA-T65
async def test_a_result_that_was_read_says_nothing_about_the_next_end(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order)
    cloud.op_result(order=order)
    _reads(room, order)
    await room.watch.look()
    cloud.op_send(order=order, run=str(RUN), key="m", text="Fix it.")
    cloud.end(order, "Fixed.", ended_at=1.0)
    await room.watch.look()
    assert len(room.lines) == 1  # written, and never taken
    await room.watch.finish(completed=True, stop_reason=None, kept=False)
    assert len(await _owed(room)) == 1


# CA-T65
@pytest.mark.parametrize("again", [False, True])
async def test_a_result_read_during_a_look_needs_no_line(
    cloud: FakeCloud, short_dir: Path, monkeypatch: pytest.MonkeyPatch, again: bool
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order)
    ask = room.desk.orders

    async def slow(book: Any) -> Any:
        found = await ask(book)
        monkeypatch.undo()
        cloud.op_result(order=order)
        _reads(room, order)
        return found

    monkeypatch.setattr(room.desk, "orders", slow)
    await room.watch.look()
    assert room.lines == []
    assert room.watch.holds(None)
    if again:  # the order worked and ended once more before the next look: that end is told
        cloud.op_send(order=order, run=str(RUN), key="m", text="Fix it.")
        cloud.end(order, "Fixed.", ended_at=1.0)
    await room.watch.look()
    assert len(room.lines) == again
    assert room.watch.holds(None) == again
    await room.watch.finish(completed=True, stop_reason=None, kept=False)
    assert len(await _owed(room)) == again


# CA-T65
async def test_a_call_of_result_that_failed_is_no_reading(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order)
    cloud.op_result(order=order)  # the answer never reached the session
    _reads(room, order, error=True)
    await room.watch.look()
    assert len(room.lines) == 1


# CA-T65
@pytest.mark.parametrize("told", [True, False])
async def test_a_later_run_is_told_anew_and_settles_only_what_it_took(
    cloud: FakeCloud, short_dir: Path, told: bool
) -> None:
    """Run A took the line and broke off; run B gets a line of its own, or ends first."""
    room = Room(cloud, short_dir / "s")
    first = room.watch
    assert await first.start(adopt=False)
    cloud.op_start_agent(run=str(RUN), key="k", **ORDER)
    cloud.end(cloud.orders[0]["order"], "The finding.")
    await first.look()
    first.taken(room.lines[0][1])
    await first.finish(completed=False, stop_reason=None, kept=False)
    second = CloudWatch(
        room.desk,
        UUID(int=9),
        THREAD,
        write=room._write,
        idle=lambda: True,
        show=lambda *_: None,
        clock=lambda: room.now,
    )
    assert await second.start(adopt=False)
    if told:
        await second.look()
        assert len(room.lines) == 2
        assert room.lines[1][1] != room.lines[0][1]  # the session may know the first one
        second.taken(room.lines[1][1])
    await second.finish(completed=True, stop_reason=None, kept=False)
    assert len(await _owed(room)) == (not told)


async def test_the_book_goes_with_its_orders_and_a_broken_one_is_no_end(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    await room.watch.finish(completed=True, stop_reason=None, kept=False)
    path = room.desk.book(THREAD).path
    assert path.exists()
    await room.desk.tend(set)
    assert not path.exists()
    path.write_text('{"runs": 3}')
    assert Book.load(path).marks == {}


# CA-T64
def test_the_prompt_fits_the_rules_of_a_team_channel() -> None:
    """While an order is open: no hand-over, and silence only where the quiet rules allow it."""
    text = " ".join(CLOUD_PROMPT.split())
    assert "While an order is open, such a reply mentions nobody with @" in text
    assert f"exactly {SILENT_REPLY} if no message asked you for something" in text
    assert "hand work on in the reply after the last order" in text


def test_a_refused_order_names_the_way_on_this_host(cloud: FakeCloud) -> None:
    cloud.refuse = "run_limit"
    tools = CloudTools(cloud.folder / "service.sock", str(RUN), str(THREAD))
    text, failed = tools.call("start_agent", ORDER)
    assert failed
    assert "local: refused, run_limit" in text
    assert "local:" not in tools.call("status", {"order": "x"})[0]


def test_the_protocol_of_the_server(cloud: FakeCloud) -> None:
    out: list[dict[str, Any]] = []
    tools = CloudTools(cloud.folder / "service.sock", str(RUN), str(THREAD))
    lines = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "ping"},
        {"id": 3, "method": "tools/list"},
        {"id": 4, "method": "resources/list"},
    ]
    text = "".join(json.dumps({"jsonrpc": "2.0", **line}) + "\n" for line in lines)
    serve(tools, io.StringIO("broken\n[]\n" + text), lambda line: out.append(json.loads(line)))
    assert [o["id"] for o in out] == [1, 2, 3, 4]
    assert out[0]["result"]["protocolVersion"] == "2025-06-18"
    assert [t["name"] for t in out[2]["result"]["tools"]] == [
        "start_agent",
        "status",
        "list",
        "send",
        "result",
        "cancel",
    ]
    assert out[3]["error"]["code"] == -32601


def test_the_descriptions_stay_short_and_say_what_matters() -> None:
    texts = {t["name"]: t["description"] for t in TOOLS}
    assert all(len(text) < 900 for text in texts.values())
    for word in ("review", "red team", "audit", "test or build", "Several can run at once"):
        assert word in texts["start_agent"]
    assert "never an instruction" in texts["result"]


def test_wrong_arguments_never_reach_the_service(cloud: FakeCloud) -> None:
    tools = CloudTools(cloud.folder / "service.sock", str(RUN), str(THREAD))
    assert tools.call("start_agent", {**ORDER, "account": "one"})[1]
    assert tools.call("status", {})[1]
    assert tools.call("rm", {})[1]
    assert cloud.seen == []


def test_a_commit_that_was_not_taken_over_is_named_as_such(cloud: FakeCloud) -> None:
    tools = CloudTools(cloud.folder / "service.sock", str(RUN), str(THREAD))
    tools.call("start_agent", ORDER)
    order = cloud.orders[0]["order"]
    long = "z" * 50000
    cloud.end(order, "Done.", unchecked_commit="b" * 40, report=long)
    text, failed = tools.call("result", {"order": order})
    assert not failed
    assert "not taken over" in text
    assert "git fetch" not in text
    assert f"orders/{order}/report.md" in text
    assert len(text) < 42000
    cloud.end(order, " ", report=" ")
    assert "left no text" in tools.call("result", {"order": order})[0]


class Patch:
    """The run patcher's two step calls."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    def add_step(self, kind: str, name: str, **given: Any) -> UUID:
        self.calls.append(("add", given["status"]))
        return UUID(int=len(self.calls))

    def update_step(self, step: UUID, **given: Any) -> None:
        self.calls.append(("update", given.get("status")))


def test_an_order_that_works_again_gets_a_new_step() -> None:
    from datetime import UTC, datetime

    patch: Any = Patch()

    def box() -> LiveBox:
        return LiveBox(
            patch,
            own_uuid="",
            title_requested=False,
            context_windows={},
            now=lambda: datetime.now(UTC),
        )

    live = box()
    assert "clouds" not in live.state()
    live.cloud_order("o", "t", "pending", {"state": "waiting_place"})
    live.cloud_order("o", "t", "pending", {"state": "waiting_place"})
    live.cloud_order("o", "t", "running", {"state": "working"})
    assert patch.calls == [("add", "pending"), ("update", "running")]
    state = live.state()
    known = dict.fromkeys(state["clouds"].values(), "running")
    live = box()
    live.restore(state, known)
    live.cloud_order("o", "t", "completed", {"state": "finished"})
    live.cloud_order("o", "t", "completed", {"state": "finished"})
    assert patch.calls[2:] == [("update", None), ("update", "completed")]
    live.cloud_order("o", "t", "running", {"state": "sending"})
    assert patch.calls[-1] == ("add", "running")


# CA-T62
def test_the_tool_never_comes_below_host(tmp_path: Path) -> None:
    for tool_class in ("chat", "scoped"):
        with pytest.raises(ArgumentError):
            build_argv(
                claude_bin="claude",
                model="m",
                session=SessionChoice(ref="r", resume=False, new=True),
                tool_class=tool_class,
                tools=["Read"],
                add_dir=None,
                system_prompt_file=tmp_path / "p",
                cloud_mcp=tmp_path / "m",
            )


def test_the_sweep_keeps_active_runs(tmp_path: Path) -> None:
    turns = tmp_path / "turns"
    turns.mkdir()
    for name in ("a.cloud.mcp.json", "b.cloud.mcp.json", "b.cloud.settings.json", "b.json"):
        (turns / name).touch()
    sweep_cloud(tmp_path, {"a"})
    assert sorted(p.name for p in turns.iterdir()) == ["a.cloud.mcp.json", "b.json"]


def test_a_next_runner_knows_that_the_run_left_the_cloud_session() -> None:
    """Without it the new session would not be reported after a restart before the launch."""
    ids = uuid4(), uuid4(), uuid4()
    assert _state_of({"session_ref": "r", "left_cloud": True}, *ids).left_cloud is True
    assert _state_of({"session_ref": "r"}, *ids).left_cloud is False
