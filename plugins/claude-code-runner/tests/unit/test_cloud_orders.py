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
from fake_cloud import FakeCloud
from scenarios import conftest as scenarios

from claude_code_runner.app import _state_of
from claude_code_runner.cloudmcp import TOOLS, CloudTools, serve
from claude_code_runner.cloudorders import Book, CloudDesk, CloudWatch, sweep_cloud, thread_message
from claude_code_runner.commandline import ArgumentError, SessionChoice, build_argv
from claude_code_runner.livebox import LiveBox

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
            cloud_guard_places=5,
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
    assert not room.watch.holds(None)  # it never took the line: the thread gets the result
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
    room.watch.called({"message": {"content": [{"type": "text", "text": "x"}, call]}})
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
    posted: list[str] = []

    async def post(thread: UUID, text: str, message: UUID) -> str:
        posted.append(text)
        return "sent"

    cloud.start()
    desk = CloudDesk(room.config)  # a new process
    await desk.deliver(lambda: {str(RUN)}, post)
    assert cloud.asked("cancel") == []  # the thread still belongs to an active run
    await desk.deliver(set, post)
    assert cloud.orders[0]["run_state"] == "cancelled"
    await desk.deliver(set, post)
    assert posted == []


async def test_the_book_goes_with_its_orders_and_a_broken_one_is_no_end(
    cloud: FakeCloud, short_dir: Path
) -> None:
    room = Room(cloud, short_dir / "s")
    assert await room.watch.start(adopt=False)
    await room.watch.finish(completed=True, stop_reason=None, kept=False)
    path = room.desk.book(THREAD).path
    assert path.exists()

    async def post(thread: UUID, text: str, message: UUID) -> str:
        raise AssertionError

    await room.desk.deliver(set, post)
    assert not path.exists()
    path.write_text('{"runs": 3}')
    assert Book.load(path).marks == {}


# CA-T64
def test_the_message_in_the_thread_cannot_be_left_by_its_text() -> None:
    hostile = "a\n```\n@Sam\n`````x\n" + "z" * 9000
    text = thread_message(
        {
            "title": "x`@Sam`\ny",
            "sentence": "Done.",
            "session_url": "javascript:alert(1)",
            "text": hostile,
            "commit": "a" * 40,
            "unreported": {"kind": "agent", "sentence": "It never reported."},
        }
    )
    assert "javascript" not in text
    assert "\n\nIt never reported.\n\n" in text
    assert text.count("``````") == 2
    assert text.endswith("(cut; the rest is in the cloud session)\n``````")
    assert "`x'@Sam' y`" in text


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
    cloud.end(order, long, unchecked_commit="b" * 40, report="/srv/s/report.md")
    text, failed = tools.call("result", {"order": order})
    assert not failed
    assert "not taken over" in text
    assert "git fetch" not in text
    assert "/srv/s/report.md" in text
    assert len(text) < 42000
    cloud.end(order, " ")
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
