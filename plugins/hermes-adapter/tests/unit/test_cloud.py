# SPDX-License-Identifier: Apache-2.0
"""Agents in the cloud for Hermes runs (docs/spec/28-cloud-agents.md 19.6, CA-21).

The handler and the tools with the SDK's FakeServer and the fake cloud service. How the pinned
Hermes offers and calls the tools is in ``tests/fake_hermes/test_cloud.py``.
"""

from __future__ import annotations

import asyncio
import json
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
from adapter_kit import SILENCE_NOTICE, FakeRuntime, MemoryBridge, Rig, rig
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.fake_cloud import FakeCloud
from bothy_sdk.testing.faults import Fault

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
    MediaKind,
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
        self.turns: list[TurnRequest] = []
        self.runs_turns = True

    async def script(self, turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        handler = rt.events
        if self.runs_turns:
            handler.on_turn_started(turn.thread_id)  # ``pre_llm_call``
        self.turns.append(turn)
        if turn.context_taken:  # a turn of the held run: a note or a follow-up
            await handler.on_answer(turn.thread_id, "Read.", str(turn.message_id))
            return self.outcome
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
        loop = asyncio.get_running_loop()
        r.handler.cloud = Cloud(folder, root / "cloud", loop, r.handler.open_runs)
        r.handler.cloud.desk.interval = 0.02
        r.handler.cloud.start()
        try:
            yield r
        finally:
            await r.handler.cloud.close()


def _about_orders(r: Rig) -> list[str]:
    """The messages in the chat about an ended order: there is never one."""
    bodies = [request.json for request in r.requests("createMessage")]
    texts = [str(body.get("content_md")) for body in bodies if isinstance(body, dict)]
    return [text for text in texts if "loud order" in text or "The finding." in text]


def _note(turn: TurnRequest) -> str:
    """The note of the adapter in the first turn of a run or in a turn of its own."""
    return turn.user_text if turn.context_taken else turn.user_side.note


def _answers(r: Rig) -> list[str]:
    bodies = [q.json for q in r.requests("createMessage") if isinstance(q.json, dict)]
    return [str(body["content_md"]) for body in bodies if body.get("run_id")]


async def _owed(r: Rig, thread: UUID) -> int:
    assert r.handler.cloud is not None
    desk = r.handler.cloud.desk
    return len(await desk.owed(desk.book(thread)))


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


_NO_CLOUD = SimpleNamespace(
    read_by=lambda *_: [], turn_started=lambda *_: None, turn_over=lambda *_: None
)
"""For a run that may not call: it is asked for nothing else."""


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
        r.handler.cloud = _NO_CLOUD  # type: ignore[assignment]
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
        await r.until(lambda: service.orders)
        service.end(str(service.orders[0]["order"]))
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
        r.handler.cloud = _NO_CLOUD  # type: ignore[assignment]
        triggered = await _team_run(r)
        await r.until(lambda: runs.said == ["refused"])
        r.handler.cloud = None
        await r.until(lambda: r.finished(triggered.run_id))


# CA-T154
def test_the_prompt_fits_the_rules_of_a_team_channel() -> None:
    """Every end of a turn posts a reply there, and an open order keeps the run open."""
    text = " ".join(CLOUD_INSTRUCTIONS.split())
    assert "An open order keeps this run open: when it ends, you get a turn with a note" in text
    assert "While an order is open, such a reply mentions nobody with @" in text
    assert f"exactly {SILENT_REPLY} if no message asked you for something" in text
    assert "hand work on in the reply after the last order you need has ended" in text


# ---- the way of a result -------------------------------------------------------------------------


# CA-T155, CA-T163
@pytest.mark.parametrize("good", [True, False], ids=["completed", "failed"])
async def test_an_end_after_the_run_goes_to_the_next_run_and_never_into_the_chat(
    tmp_path: Path, service: FakeCloud, good: bool
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER | {"title": f"Order {n}"}) for n in range(3)]
    runs.gate.set()
    runs.outcome = TurnOutcome.FAILED  # the run is gone while its orders are open
    async with _rig(tmp_path, runs) as r:
        one = await r.fake.trigger()
        await r.until(lambda: r.finished(one.run_id))
        for order in service.orders:
            service.end(str(order["order"]), "The finding.")
        runs.steps = []
        runs.outcome = TurnOutcome.COMPLETED if good else TurnOutcome.FAILED
        two = await r.fake.trigger("Go on.", thread_id=one.thread_id)
        await r.until(lambda: r.finished(two.run_id))
        runs.outcome = TurnOutcome.COMPLETED
        three = await r.fake.trigger("And?", thread_id=one.thread_id)
        await r.until(lambda: r.finished(three.run_id))
        first, second, third = runs.turns
        assert _note(first) == ""
        note = _note(second)
        assert all(str(o["order"]) in note and str(o["title"]) in note for o in service.orders)
        assert "not from a person" in note
        assert "The finding." not in note
        assert note in second.user_side.compose().first_turn
        assert note not in second.user_text
        assert _note(third) == ("" if good else note)
        assert await _owed(r, one.thread_id) == 0
        assert _about_orders(r) == []


# CA-T162
@pytest.mark.parametrize("good", [True, False], ids=["completed", "failed"])
@pytest.mark.parametrize("tool", ["status", "result"])
async def test_ends_that_a_tool_told_are_handed_over_with_the_run(
    tmp_path: Path, service: FakeCloud, good: bool, tool: str
) -> None:
    """A long run sees its orders end with ``status`` alone and never calls ``result``."""
    runs = _Runs(service)
    runs.outcome = TurnOutcome.COMPLETED if good else TurnOutcome.FAILED
    runs.steps = [("start", ORDER | {"title": f"Order {n}"}) for n in range(4)]
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: len(runs.said) == 4)
        cloud, caller = r.handler.cloud, runs.caller
        assert cloud is not None
        assert caller is not None
        orders = [str(o["order"]) for o in service.orders]
        for order in orders[:2]:
            service.end(order, "The finding.")
            said = await asyncio.to_thread(cloud.call, caller, tool, {"order": order})
            assert "The finding." in said
        service.end(orders[2])
        await asyncio.to_thread(cloud.call, caller, "status", {"wait": True})
        service.end(orders[3])
        await asyncio.to_thread(cloud.call, caller, "status", {})
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        assert len(runs.turns) == 1  # the run was told of everything
        assert await _owed(r, triggered.thread_id) == (0 if good else 4)
        assert _about_orders(r) == []


# CA-T164
@pytest.mark.parametrize("together", [True, False], ids=["together", "one_by_one"])
async def test_an_open_order_holds_the_run_and_its_end_starts_a_turn(
    tmp_path: Path, service: FakeCloud, together: bool
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER | {"title": f"Order {n}"}) for n in range(2)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: _answers(r) == ["Done."])
        await asyncio.sleep(1)  # the last turn answered long ago: `background_settle` is over
        assert r.fake.run_state(triggered.run_id).state == "running"
        assert len(runs.turns) == 1
        doc = r.fake.run(triggered.run_id)
        steps = [s for s in doc["steps"].values() if s["kind"] == "subagent"]
        assert sorted((s["title"], s["status"]) for s in steps) == [
            ("Order 0", "running"),
            ("Order 1", "running"),
        ]
        one, two = (str(o["order"]) for o in service.orders)
        if together:  # between two looks
            service.end(one, "The finding.")
            service.end(two, "The finding.")
        else:
            service.end(one, "The finding.")
            await r.until(lambda: len(_answers(r)) == 2)
            await asyncio.sleep(0.5)
            assert r.fake.run_state(triggered.run_id).state == "running"
            service.end(two, "The finding.")
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        notes = [_note(turn) for turn in runs.turns[1:]]
        named = [[order in note for order in (one, two)] for note in notes]
        assert named == ([[True, True]] if together else [[True, False], [False, True]])
        assert _answers(r) == ["Done.", *["Read."] * len(notes)]
        quotes = [(q.json or {}).get("reply_to_message_id") for q in r.requests("createMessage")]
        assert not {str(turn.message_id) for turn in runs.turns[1:]} & set(quotes)
        assert await _owed(r, triggered.thread_id) == 0
        assert _about_orders(r) == []


# CA-T164
@pytest.mark.parametrize("hermes", ["fails", "takes_no_turn"])
async def test_a_note_that_hermes_did_not_answer_is_owed(
    tmp_path: Path, service: FakeCloud, hermes: str
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: (t := r.handler._turns.get(triggered.thread_id)) and t.seen_work)
        runs.runs_turns = hermes != "takes_no_turn"
        runs.outcome = TurnOutcome.FAILED if hermes == "fails" else TurnOutcome.COMPLETED
        service.end(str(service.orders[0]["order"]), "The finding.")
        await r.until(lambda: r.finished(triggered.run_id))
        assert len(runs.turns) == 2  # offered once
        assert await _owed(r, triggered.thread_id) == 1
        assert _about_orders(r) == []


# CA-T165
@pytest.mark.parametrize("then", ["nothing", "end", "followup"])
async def test_the_error_text_of_a_failed_model_request_settles_nothing(
    tmp_path: Path, service: FakeCloud, then: str
) -> None:
    """The gateway calls such a turn a success; only the end of its loop says that it failed."""
    runs = _Runs(service)
    runs.steps = [
        ("start", ORDER | {"title": f"Order {n}"}) for n in range(1 + (then != "nothing"))
    ]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        script = r.runtime.script

        async def refused(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
            runs.turns.append(turn)
            rt.events.on_turn_started(turn.thread_id)
            rt.events.on_turn_ended(turn.thread_id, failed=True)
            await rt.events.on_answer(turn.thread_id, "HTTP 429", str(turn.message_id))
            return TurnOutcome.COMPLETED

        triggered = await r.fake.trigger()
        await r.until(lambda: (t := r.handler._turns.get(triggered.thread_id)) and t.seen_work)
        r.runtime.script = refused
        first, *others = (str(o["order"]) for o in service.orders)
        service.end(first)
        await r.until(lambda: _answers(r) == ["Done.", "HTTP 429"])
        if then != "nothing":
            await asyncio.sleep(0.5)
            assert len(runs.turns) == 2  # it is not tried again and again
            assert r.fake.run_state(triggered.run_id).state == "running"
            r.runtime.script = script
        if then == "followup":  # its answer says nothing about the end
            await r.fake.deliver_followup(triggered.run_id, "How far is it?")
            await r.until(lambda: len(_answers(r)) == 3)
            await asyncio.sleep(0.5)
            assert await _owed(r, triggered.thread_id) == 1
        for order in others:
            service.end(order)
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        note = runs.turns[-1].user_text
        assert all(order in note for order in (first, *others))
        assert await _owed(r, triggered.thread_id) == (then == "nothing")
        assert _answers(r)[1:].count("HTTP 429") == 1


# CA-T167
@pytest.mark.parametrize("asks", ["nobody", "answered", "unanswered", "file"])
async def test_a_silent_turn_with_the_note_posts_nothing_and_settles_the_end(
    tmp_path: Path, service: FakeCloud, asks: str
) -> None:
    """Hermes takes the note for a person's message and replaces the marker with its notice.

    Only a person whose follow-up in that turn got no answer sees it; a file alone is none.
    The error text of a later turn takes the settled end back in no case.
    """
    runs = _Runs(service)
    runs.steps = [("start", ORDER), ("start", ORDER | {"title": "Later"})]
    runs.gate.set()
    path = tmp_path / "build.txt"
    path.write_bytes(b"made up")

    async def silent(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        runs.turns.append(turn)
        handler, thread = rt.events, turn.thread_id
        handler.on_turn_started(thread)
        if asks != "nobody":
            handler.on_model_reply(thread, 1)
            handler.on_followup_read(thread)
        if asks == "answered":
            handler.on_model_reply(thread, 1, "It is at step three.")
        if asks == "file":
            handler.on_model_reply(thread, 1)
            await handler.on_file(thread, str(path), MediaKind.DOCUMENT, None, None)
        handler.on_model_reply(thread, 0, "NO_REPLY")
        handler.on_final_text(thread, "")
        handler.on_turn_ended(thread)
        await handler.on_answer(thread, SILENCE_NOTICE, str(turn.message_id))
        return TurnOutcome.COMPLETED

    async def refused(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        runs.turns.append(turn)
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_turn_ended(turn.thread_id, failed=True)
        await rt.events.on_answer(turn.thread_id, "HTTP 429", str(turn.message_id))
        return TurnOutcome.COMPLETED

    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: (t := r.handler._turns.get(triggered.thread_id)) and t.seen_work)
        assert r.handler.cloud is not None
        marks = r.handler.cloud.desk.book(triggered.thread_id).marks
        first, second = (str(o["order"]) for o in service.orders)
        r.runtime.script = silent
        service.end(first)
        await r.until(lambda: first in marks and marks[first].done)
        shown = {
            "nobody": [],
            "answered": ["It is at step three."],
            "unanswered": [SILENCE_NOTICE],
            "file": ["", SILENCE_NOTICE],
        }
        assert _answers(r) == ["Done.", *shown[asks]]
        r.runtime.script = refused
        service.end(second)
        await r.until(lambda: r.finished(triggered.run_id))
        assert first not in runs.turns[-1].user_text
        assert marks[first].done
        assert not marks[second].done
        assert _answers(r) == ["Done.", *shown[asks], "HTTP 429"]


# CA-T167
async def test_a_final_text_that_hermes_did_not_send_in_the_turn_with_the_note_is_posted(
    tmp_path: Path, service: FakeCloud
) -> None:
    """The net of D-ADAPTER-INTERIM-3 is under every turn of the adapter."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()

    async def unsent(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_final_text(turn.thread_id, "OK")
        rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: (t := r.handler._turns.get(triggered.thread_id)) and t.seen_work)
        r.runtime.script = unsent
        service.end(str(service.orders[0]["order"]))
        await r.until(lambda: r.finished(triggered.run_id))
        assert _answers(r) == ["Done.", "OK"]
        assert await _owed(r, triggered.thread_id) == 0


# CA-T167
async def test_the_run_ends_after_the_text_that_the_adapter_posts_for_the_turn(
    tmp_path: Path, service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server refuses a message of an ended run, so the run waits until the turn is done.

    Here the turn is slow before it posts, when no message is on its way yet.
    The order ends before the run is held: then the hold saw no work and has no settle time.
    """
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]

    async def unsent(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_final_text(turn.thread_id, "OK")
        rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with _rig(tmp_path, runs) as r:
        flush = r.handler._flush_edits

        async def slow(*given: Any, **named: Any) -> None:
            await asyncio.sleep(0.5)
            await flush(*given, **named)

        monkeypatch.setattr(r.handler, "_flush_edits", slow)
        triggered = await r.fake.trigger()
        await r.until(lambda: runs.said)
        service.end(str(service.orders[0]["order"]))
        r.runtime.script = unsent
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        assert _answers(r) == ["Done.", "OK"]
        assert await _owed(r, triggered.thread_id) == 0


# CA-T167
@pytest.mark.parametrize(
    ("code", "state"), [("validation_failed", "completed"), ("forbidden", "failed")]
)
async def test_an_end_whose_answer_the_server_refused_is_told_again(
    tmp_path: Path, service: FakeCloud, code: str, state: str
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: _answers(r) == ["Done."])
        await r.until(lambda: (t := r.handler._turns.get(triggered.thread_id)) and t.seen_work)
        r.fake.inject("createMessage", Fault.problem(code), times=1 if state == "completed" else 99)
        service.end(str(service.orders[0]["order"]))
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: not r.handler.open_runs())
        assert r.fake.run_state(triggered.run_id).state == state
        assert len(r.fake.messages) == 1
        assert await _owed(r, triggered.thread_id) == 1


# CA-T165
async def test_an_end_that_a_tool_told_in_a_refused_turn_starts_no_turn(
    tmp_path: Path, service: FakeCloud
) -> None:
    """The next request would fail as well; the run was not told of the end all the same."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    async with _rig(tmp_path, runs) as r:
        cloud = r.handler.cloud
        assert cloud is not None
        triggered = await r.fake.trigger()
        thread = triggered.thread_id
        job = BackgroundTask("proc_1", BackgroundKind.JOB, "sleep 600", "running", True)
        r.runtime.background[thread] = [job]
        await r.until(lambda: runs.said)
        order = str(service.orders[0]["order"])
        service.end(order)
        assert runs.caller is not None
        await asyncio.to_thread(cloud.call, runs.caller, "result", {"order": order})
        assert not await cloud.working(triggered.run_id)
        r.handler.on_turn_ended(thread, failed=True)
        runs.answer = "HTTP 429"
        runs.gate.set()
        await r.until(lambda: _answers(r) == ["HTTP 429"])
        await asyncio.sleep(0.5)  # the job holds the run, so an end that is due would start a turn
        assert r.fake.run_state(triggered.run_id).state == "running"
        assert len(runs.turns) == 1
        assert await cloud.working(triggered.run_id)
        r.runtime.finish_background(thread, "proc_1")
        await r.until(lambda: r.finished(triggered.run_id))
        assert await _owed(r, thread) == 1


# CA-T164, CA-T154
@pytest.mark.parametrize("source", ["owner", "member"])
async def test_the_turn_with_the_note_knows_whether_a_person_waits(
    tmp_path: Path, service: FakeCloud, source: str
) -> None:
    """The rule for ``bothy_message`` stands only where the tool sends (D-HERMES-V1-12)."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await _team_run(r, source)
        await r.until(lambda: service.orders)
        service.end(str(service.orders[0]["order"]))
        await r.until(lambda: r.finished(triggered.run_id))
        assert [turn.person for turn in runs.turns] == [source == "owner"] * 2


# CA-T164
async def test_a_stop_while_the_run_waits_for_an_order(tmp_path: Path, service: FakeCloud) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: _answers(r) == ["Done."])
        await r.fake.cancel(triggered.run_id)
        await r.until(lambda: service.asked("cancel"), "the stop at the service")
        await asyncio.sleep(0.5)
        assert r.finished(triggered.run_id)
        assert len(runs.turns) == 1
        assert _about_orders(r) == []


# CA-T164
async def test_a_silent_service_holds_the_run_only_for_a_while(
    tmp_path: Path, service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloud_module, "_SERVICE_WAIT", 1.5)
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: _answers(r) == ["Done."])
        service.stop()
        await asyncio.sleep(0.7)
        assert r.fake.run_state(triggered.run_id).state == "running"
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        assert len(runs.turns) == 1


# CA-T164
async def test_a_service_silent_from_the_first_look_holds_the_run_for_an_earlier_order(
    tmp_path: Path, service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloud_module, "_SERVICE_WAIT", 1.5)
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    async with _rig(tmp_path, runs) as r:
        one = await r.fake.trigger()
        assert r.handler.cloud is not None
        book = r.handler.cloud.desk.book(one.thread_id)
        await r.until(lambda: book.opened)
        r.handler._turns[one.thread_id].failed_turn = True  # the run is gone, its order is open
        await r.until(lambda: r.finished(one.run_id))
        service.stop()
        runs.steps = []
        two = await r.fake.trigger("Go on.", thread_id=one.thread_id)
        await r.until(lambda: len(_answers(r)) == 2)
        await asyncio.sleep(0.7)
        assert r.fake.run_state(two.run_id).state == "running"
        await r.until(lambda: r.finished(two.run_id))
        assert r.fake.run_state(two.run_id).state == "completed"


# CA-T164
async def test_a_service_that_falls_silent_holds_no_run_for_a_stopped_order(
    desk: tuple[Cloud, Caller], service: FakeCloud
) -> None:
    """What the last look showed counts: the order was being stopped, so nobody waits for it."""
    cloud, caller = desk
    await _call(cloud, caller, "start", **ORDER)
    assert (await cloud.work(caller)).open
    service.view(str(service.orders[0]["order"]))["run_state"] = "cancelled"  # not ended yet
    assert not (await cloud.work(caller)).open
    service.stop()
    assert not (await cloud.work(caller)).open


# CA-T164
async def test_a_follow_up_and_an_end_at_the_same_time(tmp_path: Path, service: FakeCloud) -> None:
    runs = _Runs(service)
    # The second order keeps the run open until the follow-up is answered: one that arrives after
    # the run ended, as on a slow machine, rightly stays queued for the server's follow-on run.
    runs.steps = [("start", ORDER), ("start", ORDER | {"title": "Another"})]
    runs.gate.set()
    busy: set[UUID] = set()

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        busy.add(turn.thread_id)  # Hermes tells whether a turn runs, also after the note's turn
        try:
            return await runs.script(turn, rt)
        finally:
            busy.discard(turn.thread_id)

    async with _rig(tmp_path, runs) as r:
        r.runtime.busy, r.runtime.script = busy, script
        triggered = await r.fake.trigger()
        await r.until(lambda: _answers(r) == ["Done."])
        order, other = (str(view["order"]) for view in service.orders)
        service.end(order)
        message = await r.fake.deliver_followup(triggered.run_id, "And the docs?")
        await r.until(
            lambda: (
                r.fake.followup_state(triggered.run_id, message) == "absorbed"
                and any(order in turn.user_text for turn in runs.turns[1:])
            )
        )
        service.end(other)
        await r.until(lambda: r.finished(triggered.run_id))
        notes = [turn for turn in runs.turns[1:] if order in turn.user_text]
        asked = [turn for turn in runs.turns[1:] if "And the docs?" in turn.user_text]
        assert len(notes) == 1
        # A turn of its own, or steered into the turn of the note; never both.
        assert len(asked) + len(r.runtime.steered) == 1
        assert len(runs.turns) == 3 + len(asked)  # the run's own and one note for each order
        assert r.fake.followup_state(triggered.run_id, message) == "absorbed"
        assert _answers(r) == ["Done.", *["Read."] * (2 + len(asked))]


# CA-T163
async def test_a_run_that_may_not_use_the_tools_gets_no_note(
    tmp_path: Path, service: FakeCloud
) -> None:
    runs = _Runs(service)
    runs.steps = [("start", ORDER)]
    runs.gate.set()
    runs.outcome = TurnOutcome.FAILED
    async with _rig(tmp_path, runs) as r:
        one = await r.fake.trigger()
        await r.until(lambda: r.finished(one.run_id))
        runs.outcome = TurnOutcome.COMPLETED
        service.end(str(service.orders[0]["order"]))
        runs.steps = []
        prepare = r.handler.prepare

        async def foreign(inv: Any, run: Any) -> Any:
            options = await prepare(inv, run)
            r.handler._cloud_runs.discard(run.run_id)  # not a message of the holder
            return options

        r.handler.prepare = foreign  # type: ignore[method-assign]
        two = await r.fake.trigger("Hello.", thread_id=one.thread_id)
        await r.until(lambda: r.finished(two.run_id))
        assert runs.said[-1] == "refused"
        assert [_note(turn) for turn in runs.turns] == ["", ""]
        assert await _owed(r, one.thread_id) == 1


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
        await _team_run(r)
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
        await r.until(lambda: _answers(r))
        [text, *_] = _answers(r)
    assert text.startswith("dev: ")
    assert "@" not in text
    assert text.endswith(NOTICE_MARK)
    assert ("runs in the cloud" in text) is (state in ("open", "unread"))
    assert ("this run ended without an answer" in text) is (state not in ("open", "unread"))


# CA-T161
@pytest.mark.parametrize("cut", [False, True], ids=["answered", "cut"])
async def test_what_an_answered_turn_read_is_settled_although_the_run_goes_on(
    tmp_path: Path, service: FakeCloud, cut: bool
) -> None:
    """Three results read; the turn answers, or fails; the run then ends without ``completed``."""
    runs = _Runs(service)
    runs.steps = [("start", ORDER | {"title": f"Order {n}"}) for n in range(3)]
    runs.outcome = TurnOutcome.FAILED if cut else TurnOutcome.COMPLETED
    async with _rig(tmp_path, runs) as r:
        ended = r.handler.cloud.end_run  # type: ignore[union-attr]

        def broken(run_id: UUID, thread_id: UUID, *, completed: bool, stopped: bool) -> None:
            ended(run_id, thread_id, completed=False, stopped=False)

        r.handler.cloud.end_run = broken  # type: ignore[union-attr, method-assign]
        triggered = await r.fake.trigger()
        await r.until(lambda: len(runs.said) == 3)
        for order in [o["order"] for o in service.orders]:
            service.end(order, "The finding.")
            assert r.handler.cloud is not None
            assert runs.caller is not None
            await asyncio.to_thread(r.handler.cloud.call, runs.caller, "result", {"order": order})
        runs.gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
        assert await _owed(r, triggered.thread_id) == (3 if cut else 0)
        assert _about_orders(r) == []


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


# CA-T163
async def test_a_note_that_no_turn_took_is_owed_after_a_restart(
    tmp_path: Path, service: FakeCloud
) -> None:
    thread = uuid4()
    service.threads = lambda _: str(thread)

    def process() -> Cloud:
        loop = asyncio.get_running_loop()
        return Cloud(service.folder, tmp_path / "cloud", loop, set)

    def caller() -> Caller:
        return Caller(uuid4(), thread, lambda: True)

    assert await process().note(caller()) == ""
    assert service.seen == []  # a thread without orders asks nothing
    await asyncio.to_thread(process().call, caller(), "start", ORDER)
    order = str(service.orders[0]["order"])
    service.end(order)
    second, third = caller(), caller()
    assert order in await process().note(second)  # the gateway dies before the turn
    cloud = process()
    assert order in await cloud.note(third)
    assert await cloud.note(third) == ""  # once per run
    cloud.turn_started(third.run, thread)
    cloud = process()  # it dies in the turn: nothing was answered
    last = caller()
    assert order in await cloud.note(last)
    cloud.turn_started(last.run, thread)
    cloud.end_run(last.run, thread, completed=True, stopped=False)
    assert await process().note(caller()) == ""


# CA-T163
async def test_a_note_that_its_turn_did_not_take_is_not_told_by_a_later_turn(
    tmp_path: Path, service: FakeCloud
) -> None:
    caller = Caller(uuid4(), uuid4(), lambda: True)
    service.threads = lambda _: str(caller.thread)
    cloud = Cloud(service.folder, tmp_path / "cloud", asyncio.get_running_loop(), set)
    await asyncio.to_thread(cloud.call, caller, "start", ORDER)
    order = str(service.orders[0]["order"])
    service.end(order)
    assert order in await cloud.note(caller)
    cloud.turn_over(caller.run)  # Hermes took the message without a turn
    cloud.turn_started(caller.run, caller.thread)  # a turn for something else
    cloud.end_run(caller.run, caller.thread, completed=True, stopped=False)
    assert order in await cloud.note(caller._replace(run=uuid4()))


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
        assert await _owed(r, triggered.thread_id) == 0
        assert _about_orders(r) == []


# ---- a call --------------------------------------------------------------------------------------


@pytest.fixture
async def desk(tmp_path: Path, service: FakeCloud) -> tuple[Cloud, Caller]:
    caller = Caller(uuid4(), uuid4(), lambda: True)
    service.threads = lambda run: str(caller.thread)
    loop = asyncio.get_running_loop()
    return Cloud(service.folder, tmp_path / "cloud", loop, lambda: {str(caller.run)}), caller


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
async def test_a_call_that_the_loop_kept_waiting_does_not_hold_the_thread(
    tmp_path: Path, service: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    caller = Caller(uuid4(), uuid4(), lambda: True)
    service.threads = lambda run: str(caller.thread)
    active = {str(caller.run)}
    loop = asyncio.get_running_loop()
    tools = Cloud(service.folder, tmp_path / "cloud", loop, lambda: active)
    await _call(tools, caller, "start", **ORDER)
    monkeypatch.setattr(cloud_module, "_LOOP_SECONDS", 0.1)
    late = asyncio.ensure_future(_call(tools, caller, "status"))
    await asyncio.sleep(0)
    time.sleep(0.5)  # the loop stands still
    assert "nothing was sent" in await late
    service.end(service.orders[0]["order"])
    active.clear()
    tools.end_run(caller.run, caller.thread, completed=True, stopped=False)
    await asyncio.sleep(0)
    assert tools._active() == set()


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
    assert "tell the person now" in text
    assert "do not do the work on this computer before they agree" in text
    service.refuse = "repository_checking"
    text = await _call(tools, caller, "start", **ORDER | {"repository": "private"})
    assert text.startswith("Error: Refused (repository_checking)")
    assert "tell the person" not in text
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
