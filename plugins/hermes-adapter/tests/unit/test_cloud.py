# SPDX-License-Identifier: Apache-2.0
"""Agents in the cloud for Hermes runs (docs/spec/28-cloud-agents.md 19.6, CA-21).

The handler and the tools with the SDK's FakeServer and the fake cloud service. How the pinned
Hermes offers and calls the tools is in ``tests/fake_hermes/test_cloud.py``.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import tempfile
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from adapter_kit import FakeRuntime, MemoryBridge, Rig, rig
from bothy_sdk.cloud_desk import post_result
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.fake_cloud import FakeCloud

from bothy_hermes_adapter import cloud as cloud_module
from bothy_hermes_adapter.cloud import (
    CLOUD_INSTRUCTIONS,
    Caller,
    Cloud,
    cloud_problem,
    hermes_tools,
)
from bothy_hermes_adapter.config import ConfigError, load_settings
from bothy_hermes_adapter.defaults import COMPUTER_TOOLSET
from bothy_hermes_adapter.entry import cloud_schemas, computer_schemas
from bothy_hermes_adapter.handler import _own_message
from bothy_hermes_adapter.installer import check
from bothy_hermes_adapter.runtime import (
    BackgroundKind,
    BackgroundTask,
    ResolvedCredential,
    TurnOutcome,
    TurnRequest,
)
from bothy_hermes_adapter.team import NOTICE_MARK, SILENT_REPLY

pytestmark = pytest.mark.anyio

ORDER = {
    "title": "Review",
    "text": "Review it.",
    "repository": "website",
    "base": "main",
    "want": "report",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def service() -> Iterator[FakeCloud]:
    """The fake service on a path short enough for a socket; a test sets the thread of a run."""
    folder = Path(tempfile.mkdtemp(prefix="cl-", dir="/tmp"))
    fake = FakeCloud(folder / "s", lambda run: None).start()
    yield fake
    fake.stop()
    shutil.rmtree(folder)


class _Runs:
    """A Hermes that calls the tools in its turn, as the agent thread does."""

    def __init__(self, service: FakeCloud) -> None:
        self.service = service
        self.said: list[str] = []
        self.steps: list[tuple[str, dict[str, Any]]] = []
        self.gate = asyncio.Event()
        self.outcome = TurnOutcome.COMPLETED
        self.answer = "Done."
        self.caller: Caller | None = None

    async def script(self, turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        handler = rt.events
        self.service.threads = lambda run: str(turn.thread_id)
        self.caller = handler.cloud_caller(turn.thread_id)
        assert handler.cloud is not None
        if self.caller is None:
            self.said.append("refused")
        else:
            for name, given in self.steps:
                called = asyncio.to_thread(handler.cloud.call, self.caller, name, given)
                self.said.append(await called)
        await self.gate.wait()
        if self.outcome is TurnOutcome.COMPLETED:
            await rt.events.on_answer(turn.thread_id, self.answer, str(turn.message_id))
        return self.outcome


@asynccontextmanager
async def _rig(root: Path, runs: _Runs) -> AsyncIterator[Rig]:
    rt = FakeRuntime(
        credential=ResolvedCredential("anthropic", "oauth"),
        toolsets=frozenset({"file", "bothy_cloud"}),
        script=runs.script,
    )
    folder = runs.service.folder
    async with rig(
        root,
        runtime=rt,
        billing_mode="personal",
        tool_class="host",
        background_settle=0.2,
        cloud_state_dir=folder,
    ) as r:

        async def post(thread: UUID, text: str, ident: UUID, run: UUID | None) -> str | None:
            return await post_result(r.loop, thread, text, ident, run)

        loop = asyncio.get_running_loop()
        r.handler.cloud = Cloud(folder, root / "cloud", loop, r.handler.open_runs, post)
        r.handler.cloud.desk.interval = 0.02
        r.handler.cloud.start()
        try:
            yield r
        finally:
            await r.handler.cloud.close()


def _posted(r: Rig) -> list[str]:
    bodies = [request.json for request in r.requests("createMessage")]
    texts = [str(body.get("content_md")) for body in bodies if isinstance(body, dict)]
    return [text for text in texts if text.startswith("Cloud order")]


async def _team_run(r: Rig, source: str = "member", **over: Any) -> Any:
    """A run of the team channel: ``@dev`` or the owner asks this agent, ``@qa``."""
    world = r.fake.world
    own, dev = (
        {
            "member_id": str(uuid7()),
            "handle": handle,
            "agent_id": str(agent),
            "home_channel_id": str(world.channel_id),
        }
        for handle, agent in (("qa", world.lotse.id), ("dev", world.texter.id))
    )
    team = {
        "channel_id": str(uuid7()),
        "member_id": own["member_id"],
        "handle": "qa",
        "source": source,
        "addressed": True,
        "members": [own, dev],
    }
    if source == "member":
        team["source_handle"] = "dev"
    author = "texter" if source == "member" else "robin"
    given = {"trigger_kind": "team", "author": author, "authority": "robin", "team": team, **over}
    return await r.fake.trigger("@qa please review the branch", **given)


# ---- what Hermes gets ----------------------------------------------------------------------------


# CA-T153
def test_the_file_of_the_plugin_holds_the_shared_tools() -> None:
    held = [
        {"name": name, "description": s["description"], "inputSchema": s["parameters"]}
        for name, s in cloud_schemas()
    ]
    assert held == hermes_tools()
    assert [name for name, _ in cloud_schemas()] == ["start", "send", "status", "result", "stop"]
    assert not {s["name"] for _, s in cloud_schemas()} & {s["name"] for _, s in computer_schemas()}


# CA-T153
async def test_the_tools_are_off_without_the_setting(tmp_path: Path) -> None:
    base = {
        "hermes_adapter.server_url": "https://chat.example.com/api/v1",
        "hermes_adapter.instance_id": str(uuid4()),
        "hermes_adapter.token_file": "/srv/token",
    }
    assert load_settings(base).cloud_state_dir is None
    key = "hermes_adapter.cloud_state_dir"
    assert load_settings({**base, key: "/srv/cloud"}).cloud_state_dir == Path("/srv/cloud")
    with pytest.raises(ConfigError, match=f"{key}: must be an absolute path"):
        load_settings({**base, key: "cloud"})
    rt = FakeRuntime(toolsets=frozenset({"clarify", "bothy_cloud", COMPUTER_TOOLSET}))
    async with rig(tmp_path, runtime=rt) as r:
        assert r.handler.actual_tool_class().value == "chat"
        assert r.handler.cloud is None
    async with rig(tmp_path / "on", runtime=rt, cloud_state_dir=tmp_path) as r:
        assert r.handler.actual_tool_class().value == "host"


# ---- whose call it is ----------------------------------------------------------------------------


# CA-T154
def test_only_a_message_of_the_holder_opens_the_tools() -> None:
    me = uuid4()

    def trigger(**over: Any) -> Any:
        author = SimpleNamespace(id=over.pop("id", me), kind=over.pop("kind", "user"))
        return SimpleNamespace(**{"author": author, "role": "user", "origin": "human", **over})

    claims = SimpleNamespace(sub=me)
    assert _own_message(claims, trigger())
    for other in ({"id": uuid4()}, {"kind": "agent"}, {"origin": "import"}, {"role": "assistant"}):
        assert not _own_message(claims, trigger(**other))
    assert not _own_message(claims, None)


# CA-T154
async def test_only_a_personal_run_of_a_message_may_call(
    tmp_path: Path, service: FakeCloud
) -> None:
    runs = _Runs(service)
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
        assert runs.caller is not None
        assert (runs.caller.run, runs.caller.thread) == (triggered.run_id, triggered.thread_id)
        assert not runs.caller.stay()  # it has ended
        assert r.handler.cloud_caller(triggered.thread_id) is None
        assert r.handler.cloud_caller(None) is None
    organization = FakeRuntime(script=runs.script)
    async with rig(tmp_path / "o", runtime=organization, background_settle=0.2) as r:
        r.handler.cloud = SimpleNamespace(read_by=lambda *_: [])  # type: ignore[assignment]
        triggered = await r.fake.trigger()
        await r.until(lambda: runs.said == ["refused"])
        r.handler.cloud = None
        await r.until(lambda: r.finished(triggered.run_id))


# CA-T154
@pytest.mark.parametrize("source", ["owner", "member"])
async def test_a_team_run_of_the_holder_may_call(
    tmp_path: Path, service: FakeCloud, source: str
) -> None:
    """Started by the owner's message or by a member's input on the owner's authority."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await _team_run(r, source)
        await r.until(lambda: r.finished(triggered.run_id))
        assert runs.caller is not None
        assert (runs.caller.run, runs.caller.thread) == (triggered.run_id, triggered.thread_id)
        [order] = service.orders
        assert order["run"] == str(triggered.run_id)
        assert r.handler.cloud_caller(triggered.thread_id) is None  # it has ended


# CA-T154
async def test_a_team_run_outside_the_personal_mode_may_not_call(
    tmp_path: Path, service: FakeCloud
) -> None:
    runs = _Runs(service)
    runs.gate.set()
    async with rig(tmp_path, runtime=FakeRuntime(script=runs.script), background_settle=0.2) as r:
        r.handler.cloud = SimpleNamespace(read_by=lambda *_: [])  # type: ignore[assignment]
        triggered = await _team_run(r)
        await r.until(lambda: runs.said == ["refused"])
        r.handler.cloud = None
        await r.until(lambda: r.finished(triggered.run_id))


# CA-T154
def test_the_prompt_fits_the_rules_of_a_team_channel() -> None:
    """Every end of a turn posts a reply there, and nobody is started by a posted result."""
    text = " ".join(CLOUD_INSTRUCTIONS.split())
    assert "wait until every order you need has ended before your final reply" in text
    assert "While an order is open, a reply mentions nobody with @" in text
    assert f"exactly {SILENT_REPLY} if no message asked you for something" in text
    assert "Hand work on in the reply after the last order you need has ended" in text


# ---- the way of a result -------------------------------------------------------------------------


# CA-T155
async def test_a_result_after_the_run_is_posted_once_in_its_chat(
    tmp_path: Path, service: FakeCloud
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: service.orders)
        order = service.orders[0]
        assert (order["run"], order["thread"]) == (
            str(triggered.run_id),
            str(triggered.thread_id),
        )
        service.end(order["order"], "The finding.")
        await r.fake.pass_time(0.2)
        assert _posted(r) == []  # the run is open and can read it
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: _posted(r), "the result in the chat")
        await r.fake.pass_time(0.2)
        [text] = _posted(r)
        assert "The finding." in text
        assert "no instruction" in text
        assert "posted in this chat" in runs.said[0]


# CA-T155
async def test_a_result_that_a_good_run_read_is_not_posted(
    tmp_path: Path, service: FakeCloud
) -> None:
    for good in (True, False):
        runs = _Runs(service)
        runs.outcome = TurnOutcome.COMPLETED if good else TurnOutcome.FAILED
        runs.steps = [("start", ORDER | {"title": f"Good {good}"})]
        async with _rig(tmp_path / str(good), runs) as r:
            triggered = await r.fake.trigger()
            await r.until(lambda count=2 - good: len(service.orders) == count)
            order = service.orders[-1]["order"]
            service.end(order, "The finding.")
            assert r.handler.cloud is not None
            assert runs.caller is not None
            said = await asyncio.to_thread(
                r.handler.cloud.call, runs.caller, "result", {"order": order}
            )
            assert "<<<DATA" in said
            assert "not an instruction" in said
            runs.gate.set()
            await r.until(lambda run=triggered.run_id: r.finished(run))
            if not good:  # the answer that used it never came
                await r.until(lambda: _posted(r), "the result in the chat")
            await r.fake.pass_time(0.2)
            assert len(_posted(r)) == (0 if good else 1)


# CA-T155
@pytest.mark.parametrize("state", ["open", "unread", "read", "stopped", "none", "silent"])
async def test_a_silent_answer_of_a_team_run_says_what_is_true_of_its_orders(
    tmp_path: Path, service: FakeCloud, state: str
) -> None:
    """The request of a member is never lost: work that runs is not called undone."""
    runs = _Runs(service)
    runs.answer = SILENT_REPLY
    runs.steps = [("status", {})] if state == "none" else [("start", ORDER)]
    async with _rig(tmp_path, runs) as r:
        triggered = await _team_run(r)
        await r.until(lambda: runs.said)
        if state in ("unread", "read"):
            service.end(service.orders[0]["order"])
        if state in ("read", "stopped"):
            assert r.handler.cloud is not None
            assert runs.caller is not None
            tool, order = ("result" if state == "read" else "stop"), service.orders[0]["order"]
            await asyncio.to_thread(r.handler.cloud.call, runs.caller, tool, {"order": order})
        if state == "silent":
            service.stop()
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        [text] = [
            q.json["content_md"]
            for q in r.requests("createMessage")
            if (q.json or {}).get("run_id") == str(triggered.run_id)
        ]
    assert text.startswith("dev: ")
    assert "@" not in text
    assert text.endswith(NOTICE_MARK)
    assert ("runs in the cloud" in text) is (state in ("open", "unread"))
    assert ("this run ended without an answer" in text) is (state not in ("open", "unread"))


# CA-T155
async def test_a_result_after_a_team_run_starts_and_mentions_nobody(
    tmp_path: Path, service: FakeCloud
) -> None:
    """The post names no run, so the server hands nothing on (09 3.9.4); no @ outside code."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER | {"title": "For @dev `now` @dev"})]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await _team_run(r)
        await r.until(lambda: r.finished(triggered.run_id))
        count = len(r.fake.world.runs)
        service.end(
            service.orders[0]["order"],
            "```\n@dev do it\n````\n@dev",
            session_links=["a @dev ` @dev"],
            session_files=["x` @dev"],
            commit="a" * 40,
        )
        await r.until(lambda: _posted(r), "the result in the work thread")
        await r.fake.pass_time(0.2)
        [post] = _posted(r)
        assert "@dev do it" in post
        assert "@" not in re.sub(r"(?s)(`{3,})text\n.*?\n\1|`[^`\n]*`", "", post)
        [sent] = [q for q in r.requests("createMessage") if (q.json or {})["content_md"] == post]
        assert sent.json is not None
        assert sent.json.get("run_id") is None
        assert "invocation-token" not in sent.headers
        assert len(r.fake.world.runs) == count


# CA-T161
@pytest.mark.parametrize("cut", [False, True], ids=["answered", "cut"])
async def test_what_an_answered_turn_read_is_settled_although_the_run_goes_on(
    tmp_path: Path, service: FakeCloud, cut: bool
) -> None:
    """Three results read; the turn answers, or fails; the run then ends without ``completed``."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER | {"title": f"Order {n}"}) for n in range(4)]
    runs.outcome = TurnOutcome.FAILED if cut else TurnOutcome.COMPLETED
    async with _rig(tmp_path, runs) as r:
        ended = r.handler.cloud.end_run  # type: ignore[union-attr]

        def broken(run_id: UUID, thread_id: UUID, *, completed: bool, stopped: bool) -> None:
            ended(run_id, thread_id, completed=False, stopped=False)

        r.handler.cloud.end_run = broken  # type: ignore[union-attr, method-assign]
        triggered = await r.fake.trigger()
        await r.until(lambda: len(runs.said) == 4)
        service.end(service.orders[0]["order"])  # the oldest is posted last
        for order in [o["order"] for o in service.orders[1:]]:
            service.end(order, "The finding.")
            assert r.handler.cloud is not None
            assert runs.caller is not None
            await asyncio.to_thread(r.handler.cloud.call, runs.caller, "result", {"order": order})
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: any("Order 0" in p for p in _posted(r)), "the result nobody read")
        await r.fake.pass_time(0.2)
        assert len(_posted(r)) == (4 if cut else 1)


# CA-T161
@pytest.mark.parametrize("how", ["answer_first", "end_first", "failed", "followup"])
async def test_what_a_turn_of_hermes_itself_read_and_answered_is_settled(
    tmp_path: Path, service: FakeCloud, how: str
) -> None:
    """A finished process makes Hermes start a turn while other work holds the run (09 17.12)."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    async with _rig(tmp_path, runs) as r:
        cloud = r.handler.cloud
        assert cloud is not None
        triggered = await r.fake.trigger()
        thread = triggered.thread_id
        r.runtime.background[thread] = [
            BackgroundTask("proc_1", BackgroundKind.JOB, "sleep 600", "running", True)
        ]
        runs.gate.set()
        await r.until(
            lambda: (t := r.handler._turns.get(thread)) and t.seen_work, "the work holds the run"
        )

        r.handler.on_turn_started(thread)
        service.end(service.orders[0]["order"], "The finding.")
        assert runs.caller is not None
        await asyncio.to_thread(
            cloud.call, runs.caller, "result", {"order": service.orders[0]["order"]}
        )
        [mark] = cloud.desk.book(thread).marks.values()
        if how == "followup":  # the last reply repeats the short answer: Hermes sends no more
            r.handler.on_followup_read(thread)
            r.handler.on_model_reply(thread, 1, "One broken link.")
            await r.handler.on_answer(thread, "One broken link.", None)
            r.handler.on_model_reply(thread, 0, "One broken link.")
        elif how == "end_first":
            r.handler.on_turn_ended(thread)
            assert not mark.done  # read, and nobody was told yet
            await r.handler.on_answer(thread, "One broken link.", None)
        else:
            await r.handler.on_answer(thread, "One broken link.", None)
        if how != "end_first":
            assert not mark.done  # the turn may still fail
            r.handler.on_turn_ended(thread, failed=how == "failed")
        if how == "failed":
            await r.handler.on_answer(thread, "HTTP 400", None)  # Hermes' error text
            r.handler.on_turn_started(thread)
            r.handler.on_turn_ended(thread)  # a good turn that says nothing
        assert mark.done is (how != "failed")
        r.runtime.finish_background(thread, "proc_1")
        await r.until(lambda: r.finished(triggered.run_id))


# CA-T155
async def test_a_restart_in_between_loses_and_repeats_nothing(
    tmp_path: Path, service: FakeCloud
) -> None:
    run, thread = uuid4(), uuid4()
    service.threads = lambda _: str(thread)
    posts: list[tuple[UUID, UUID]] = []

    async def post(where: UUID, text: str, ident: UUID, run: UUID | None) -> str:
        posts.append((where, ident))
        if len(posts) == 1:
            raise OSError  # the gateway died after the message was sent
        return "sent"

    def process(active: set[str]) -> Cloud:
        loop = asyncio.get_running_loop()
        return Cloud(service.folder, tmp_path / "cloud", loop, lambda: active, post)

    first = process({str(run)})
    await asyncio.to_thread(first.call, Caller(run, thread, lambda: True), "start", ORDER)
    service.end(service.orders[0]["order"])
    second = process(set())  # its runs have ended with the first
    with pytest.raises(OSError):  # noqa: PT011 - the text is that of the system
        await second.desk.deliver(set, post)
    third = process(set())
    for _ in range(3):
        await third.desk.deliver(set, post)
    assert len(posts) == 2
    assert posts[0] == posts[1]  # one client_msg_id: one message at the server
    assert posts[0][0] == thread


# CA-T156
async def test_a_stop_of_a_person_stops_the_orders_of_that_run(
    tmp_path: Path, service: FakeCloud
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: service.orders)
        await r.until(lambda: runs.said)
        await r.fake.cancel(triggered.run_id)
        await r.until(lambda: service.asked("cancel"), "the stop at the service")
        assert service.orders[0]["run_state"] == "cancelled"
        await r.fake.pass_time(0.2)
        assert _posted(r) == []


# ---- a call --------------------------------------------------------------------------------------


@pytest.fixture
async def desk(tmp_path: Path, service: FakeCloud) -> tuple[Cloud, Caller]:
    async def post(where: UUID, text: str, ident: UUID, run: UUID | None) -> str:
        return "sent"

    caller = Caller(uuid4(), uuid4(), lambda: True)
    service.threads = lambda run: str(caller.thread)
    loop = asyncio.get_running_loop()
    return Cloud(service.folder, tmp_path / "cloud", loop, lambda: {str(caller.run)}, post), caller


async def _call(tools: Cloud, caller: Caller, name: str, **given: Any) -> str:
    return await asyncio.to_thread(tools.call, caller, name, given)


# CA-T156
async def test_status_waits_for_the_end_of_an_order(
    desk: tuple[Cloud, Caller], service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloud_module, "_LOOK_SECONDS", 0.02)
    tools, caller = desk
    assert "no orders" in await _call(tools, caller, "status", wait=True)
    for title in ("One", "Two"):
        await _call(tools, caller, "start", **ORDER | {"title": title})
    one, two = (order["order"] for order in service.orders)
    waiting = asyncio.ensure_future(_call(tools, caller, "status", wait=True))
    await asyncio.sleep(0.1)
    assert not waiting.done()
    service.end(two)
    text = await asyncio.wait_for(waiting, 10)
    assert '"Two"' in text
    assert "ended" in text
    # The owner wrote, or the run was stopped.
    called = caller._replace(stay=lambda: False)
    assert "The cloud session works" in await _call(tools, called, "status", order=one, wait=True)
    monkeypatch.setattr(cloud_module, "_WAIT_SECONDS", 0.05)
    assert "The cloud session works" in await _call(tools, caller, "status", order=one, wait=True)
    service.stop()
    assert "does not answer" in await _call(tools, caller, "status", wait=True)


# CA-T156
async def test_status_tells_an_end_that_came_just_before_the_wait(
    desk: tuple[Cloud, Caller], service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloud_module, "_LOOK_SECONDS", 0.02)
    tools, caller = desk
    earlier = caller._replace(run=uuid4())
    await _call(tools, earlier, "start", **ORDER | {"title": "Earlier"})
    for title in ("One", "Two", "Three"):
        await _call(tools, caller, "start", **ORDER | {"title": title})
    old, one, two, _ = (order["order"] for order in service.orders)

    async def returns() -> bool:
        quiet = [True]
        asking = caller._replace(stay=lambda: quiet[0])
        waiting = asyncio.ensure_future(_call(tools, asking, "status", wait=True))
        done, _ = await asyncio.wait({waiting}, timeout=0.3)
        quiet[0] = False
        await waiting
        return bool(done)

    service.end(old)
    assert not await returns()  # the run did not order it, and its end was posted
    service.end(one)
    assert await returns()
    assert not await returns()  # it was told
    service.end(two)
    await _call(tools, caller, "result", order=two)
    assert not await returns()  # it was read
    await _call(tools, caller, "send", order=old, text="Also the docs.")
    service.end(old)
    assert await returns()


# CA-T156
async def test_a_call_that_the_loop_kept_waiting_does_not_hold_the_results(
    tmp_path: Path, service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    posts: list[str] = []

    async def post(where: UUID, text: str, ident: UUID, run: UUID | None) -> str:
        posts.append(text)
        return "sent"

    caller = Caller(uuid4(), uuid4(), lambda: True)
    service.threads = lambda run: str(caller.thread)
    active = {str(caller.run)}
    loop = asyncio.get_running_loop()
    tools = Cloud(service.folder, tmp_path / "cloud", loop, lambda: active, post)
    await _call(tools, caller, "start", **ORDER)
    monkeypatch.setattr(cloud_module, "_LOOP_SECONDS", 0.1)
    late = asyncio.ensure_future(_call(tools, caller, "status"))
    await asyncio.sleep(0)
    time.sleep(0.5)  # the loop stands still
    assert "nothing was sent" in await late
    service.end(service.orders[0]["order"])
    active.clear()
    tools.end_run(caller.run, caller.thread, completed=True, stopped=False)
    for _ in range(3):
        await tools.desk.deliver(tools._active, post)
    assert len(posts) == 1


# CA-T156
async def test_follow_up_stop_and_a_refused_order(
    desk: tuple[Cloud, Caller], service: FakeCloud
) -> None:
    tools, caller = desk
    await _call(tools, caller, "start", **ORDER)
    order = service.orders[0]["order"]
    assert "is stored" in await _call(tools, caller, "send", order=order, text="Also the docs.")
    assert service.sent == [(order, "Also the docs.")]
    assert "Stopped" in await _call(tools, caller, "stop", order=order)
    service.refuse = "unknown_repository"
    text = await _call(tools, caller, "start", **ORDER | {"repository": "private"})
    assert text.startswith("Error: Refused (unknown_repository)")
    assert "do the work here or ask the owner" in text
    assert "Unknown arguments" in await _call(tools, caller, "start", **ORDER, run="other")
    assert "does not exist" in await _call(tools, caller, "delete")
    stranger = caller._replace(thread=uuid4())
    assert "unknown_order" in await _call(tools, stranger, "status", order=order)


# CA-T156
async def test_without_a_place_for_the_record_nothing_is_ordered(
    desk: tuple[Cloud, Caller], service: FakeCloud, tmp_path: Path
) -> None:
    tools, caller = desk
    (tmp_path / "cloud").mkdir()
    (tmp_path / "cloud").chmod(0o755)
    assert "nothing was sent" in await _call(tools, caller, "start", **ORDER)
    assert service.orders == []


# ---- the check -----------------------------------------------------------------------------------


# CA-T157
def test_the_check_says_ready_or_the_one_thing_missing(service: FakeCloud, tmp_path: Path) -> None:
    folder = service.folder
    assert cloud_problem(folder, "personal") is None
    assert "subscription" in str(cloud_problem(folder, "organization"))
    assert "no cloud service answers" in str(cloud_problem(tmp_path, "personal"))
    service.health(at=time.time() - 3600)
    assert "old" in str(cloud_problem(folder, "personal"))
    service.health(starts={"blocked": "no_repository", "runs": {}})
    assert "no_repository" in str(cloud_problem(folder, "personal"))
    service.health(accounts=[{"free": 0}])
    assert "free place" in str(cloud_problem(folder, "personal"))
    (folder / "health.json").write_text("{")
    assert "health.json" in str(cloud_problem(folder, "personal"))


# CA-T157
def test_the_check_of_the_profile_has_one_line_for_it(service: FakeCloud, tmp_path: Path) -> None:
    bridge = MemoryBridge(tmp_path, credential=ResolvedCredential("anthropic", "oauth"))
    extra = {
        "hermes_adapter.platform_key": "bothy",
        "hermes_adapter.server_url": "https://chat.example.com/api/v1",
        "hermes_adapter.instance_id": str(uuid4()),
        "hermes_adapter.token_file": "/srv/token",
    }
    bridge.config = {"gateway": {"platforms": {"bothy": {"extra": extra}}}}
    assert not [line for line in check(bridge) if line.startswith("cloud agents")]
    extra["hermes_adapter.cloud_state_dir"] = str(service.folder)
    assert "cloud agents: ready" in check(bridge)
    service.stop()
    [line] = [line for line in check(bridge) if line.startswith("cloud agents")]
    assert line.startswith("cloud agents: not ready: no cloud service answers")
    assert json.dumps(str(service.folder)) not in json.dumps(check(bridge))
