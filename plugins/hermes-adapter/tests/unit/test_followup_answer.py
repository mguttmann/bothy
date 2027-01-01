# SPDX-License-Identifier: Apache-2.0
"""A person who writes during a turn gets an answer while it works (FIX-HERMES-ANSWER-FIRST)."""

from __future__ import annotations

import asyncio
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from adapter_kit import SILENCE_NOTICE, FakeRuntime, MemoryBridge, card_script, rig
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.faults import Fault, HoldGate

import bothy_hermes_adapter.handler as handler_module
from bothy_hermes_adapter.cloud import CLOUD_INSTRUCTIONS
from bothy_hermes_adapter.defaults import (
    FOLLOWUP_NOTE,
    MESSAGE_NO_RUN,
    MESSAGE_TOOL,
    MESSAGE_TOOLSET,
)
from bothy_hermes_adapter.entry import make_register, message_schema
from bothy_hermes_adapter.handler import (
    MESSAGE_EMPTY,
    MESSAGE_FAILED,
    MESSAGE_FILES,
    MESSAGE_PENDING,
    MESSAGE_REPEATED,
    MESSAGE_SENT,
    TOOL_UNANSWERED,
    HermesHandler,
)
from bothy_hermes_adapter.installer import InstallRequest, install
from bothy_hermes_adapter.runtime import CardKind, CardRequest, TurnOutcome, TurnRequest
from bothy_hermes_adapter.team import member_label

pytestmark = pytest.mark.anyio

REPLY = "The build is at step three; nothing failed so far."
PROGRESS = "Now I look at the next job."
FINAL = "The build passed."
UNCONFIRMED = 50  # more than the client tries


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _texts(r: Any) -> list[str]:
    return [m["content_md"] for m in r.fake.messages]


async def _run(
    tmp_path: Path, body: Callable[[HermesHandler, TurnRequest], Any], **settings: Any
) -> Any:
    """One run whose Hermes turn is ``body``; returns the rig after the run ended."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        await body(rt.events, turn)
        rt.events.on_turn_ended(turn.thread_id)  # Hermes ends the last turn it started
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script), **settings) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    # An assertion that fails in the body fails the run.
    assert r.fake.run_state(triggered.run_id).state == "completed"
    return r


async def _send(ev: HermesHandler, turn: TurnRequest, text: str, way: str) -> bool:
    """Send a text the way Hermes does (as `ServerPlatform.send`); whether it was taken."""
    thread, quoted = turn.thread_id, str(turn.message_id)
    if way == "edit":
        key = await ev.on_answer(thread, text[:5] + " \u2589", quoted, preview=True)
        assert key is not None
        return await ev.on_edit(thread, key, text, True)
    if ev.on_interim(thread, text, marked=way == "commentary"):
        return False
    return await ev.on_answer(thread, text, quoted) is not None


@pytest.mark.parametrize("way", ["draft", "commentary", "edit"])
async def test_the_reply_after_a_read_followup_is_one_message(tmp_path: Path, way: str) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        # The reply that was being written when the follow-up came is progress.
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, way)
        ev.on_followup_read(thread)
        # A heartbeat or notice of Hermes is no reply, and a reply without text answers nothing.
        assert ev.on_interim(thread, "Still working (3 min)", marked=True)
        ev.on_model_reply(thread, 1, "")
        ev.on_model_reply(thread, 1, REPLY)
        assert ev.on_interim(thread, "Still working (6 min)", marked=True)
        # The adapter posts it; Hermes' own send of it, once or twice, and later texts are progress.
        assert not await _send(ev, turn, REPLY, way)
        assert not await _send(ev, turn, REPLY, way)
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, way)
        ev.on_model_reply(thread, 0, FINAL)
        # Hermes never marks the final answer.
        assert await _send(ev, turn, FINAL, "edit" if way == "edit" else "draft")

    r = await _run(tmp_path, body)
    assert _texts(r) == [REPLY, FINAL]
    assert not r.requests("updateMessage")
    first, last = (q.json for q in r.requests("createMessage"))
    # It answers the follow-up, so it does not quote the message the run started with.
    assert not first.get("reply_to_message_id")
    assert last.get("reply_to_message_id")


async def test_a_reply_sent_after_the_next_one_arrived_is_still_the_message(
    tmp_path: Path,
) -> None:
    """Hermes sends from a queue of its own: a fast tool can bring the next reply first."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, REPLY)
        ev.on_model_reply(turn.thread_id, 1, PROGRESS)
        assert not await _send(ev, turn, REPLY, "draft")
        assert not await _send(ev, turn, PROGRESS, "commentary")

    assert _texts(await _run(tmp_path, body)) == [REPLY]


async def test_a_final_answer_after_a_followup_is_posted_once_as_the_answer(
    tmp_path: Path,
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 0, FINAL)
        assert await _send(ev, turn, FINAL, "draft")
        # The next turn of the run starts without the marking.
        ev.on_turn_started(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "commentary")

    assert _texts(await _run(tmp_path, body)) == [FINAL]


async def test_an_answer_to_a_followup_mentions_nobody(tmp_path: Path) -> None:
    """09 3.9.4: every message of the run is handed to the members it mentions."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, "@dev, (@Ops) and a@example.com wait.")
        assert not await _send(ev, turn, "@dev, (@Ops) and a@example.com wait.", "draft")
        ev.on_model_reply(turn.thread_id, 0, "@dev please deploy.")
        assert await _send(ev, turn, "@dev please deploy.", "draft")

    r = await _run(tmp_path, body)
    assert _texts(r) == ["dev, (Ops) and a@example.com wait.", "@dev please deploy."]


async def test_a_silent_reply_is_no_answer_to_a_followup(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, "NOTHING_TO_ADD")
        assert not await _send(ev, turn, "NOTHING_TO_ADD", "commentary")
        ev.on_model_reply(turn.thread_id, 1, REPLY)

    assert _texts(await _run(tmp_path, body)) == [REPLY]


@pytest.mark.parametrize("way", ["draft", "edit"])
async def test_a_final_answer_with_the_same_text_is_not_posted_again(
    tmp_path: Path, way: str
) -> None:
    """Hermes repeats the text as the final answer, for example after an empty last reply."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        for text in (REPLY, "@dev please deploy."):
            ev.on_turn_started(turn.thread_id)
            ev.on_followup_read(turn.thread_id)
            ev.on_model_reply(turn.thread_id, 1, text)
            # After a tool Hermes streams the text behind an empty paragraph.
            assert not await _send(ev, turn, f"\n\n{text}", way)
            ev.on_model_reply(turn.thread_id, 0, text)
            assert await _send(ev, turn, text, way)
        # The same words in a later turn are an answer of that turn.
        ev.on_turn_started(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 0, REPLY)
        assert await _send(ev, turn, REPLY, way)

    # The final answer that hands work on is another message than the one without the mention.
    r = await _run(tmp_path, body)
    assert _texts(r) == [REPLY, "dev please deploy.", "@dev please deploy.", REPLY]


def _waiting() -> Any:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_model_reply(turn.thread_id, 1)
        await rt.stop_event(turn.thread_id).wait()
        await rt.events.on_answer(turn.thread_id, "Done.", None)
        return TurnOutcome.COMPLETED

    return script


async def test_every_steered_text_of_a_person_carries_the_note(tmp_path: Path) -> None:
    """The person's text stays in front as written; a member's request gets no note."""
    rt = FakeRuntime(script=_waiting())
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        triggered = await r.fake.trigger(author="robin")
        await r.until(lambda: rt.turns)
        robin = str(r.fake.world.robin.id)
        for n, text in enumerate(("How far are you?", "And the tests?"), start=1):
            await r.fake.deliver_followup(triggered.run_id, text, author="robin")
            await r.until(lambda n=n: len(rt.steered) == n)
        shot = r.fake.add_file(b"\xff\xd8\xff\xe0 shot", name="shot.jpg", mime="image/jpeg")
        await r.fake.deliver_followup(triggered.run_id, "This one", author="robin", files=[shot])
        await r.until(lambda: len(rt.steered) == 3)
        await r.fake.deliver_followup(
            triggered.run_id, "please deploy", author="texter", claims={"sub": robin}
        )
        await r.until(lambda: len(rt.steered) == 4)
        rt.stop_event(triggered.thread_id).set()
        await r.until(lambda: r.finished(triggered.run_id))
    first, second, picture, member = (text for _, text, _ in rt.steered)
    assert first == f"How far are you?\n\n{FOLLOWUP_NOTE}"
    assert second == f"And the tests?\n\n{FOLLOWUP_NOTE}"
    assert picture.endswith(f"This one\n\n{FOLLOWUP_NOTE}")
    assert member == f"{member_label('texter')}\n\nplease deploy"
    assert "Note from the chat adapter" not in str(r.fake.messages)


async def test_a_text_at_an_approval_carries_the_note_and_a_clarify_answer_does_not(
    tmp_path: Path,
) -> None:
    for kind in (CardKind.APPROVAL, CardKind.CLARIFY):
        root = tmp_path / kind.value
        root.mkdir()
        rt = FakeRuntime(script=card_script(CardRequest(kind, "c1", "Go on?", ("a", "deny"), "k")))
        async with rig(root, runtime=rt, busy_mode="steer") as r:
            triggered = await r.fake.trigger()
            await r.until(
                lambda r=r, t=triggered: r.fake.run_state(t.run_id).state == "waiting_input"
            )
            await r.fake.deliver_followup(triggered.run_id, "Why?")
            await r.until(lambda r=r, t=triggered: r.finished(t.run_id))
        steered = [text for _, text, _ in rt.steered]
        if kind is CardKind.APPROVAL:
            assert steered == [f"Why?\n\n{FOLLOWUP_NOTE}"]
        else:
            assert (steered, rt.answered) == ([], ["Why?"])


@pytest.mark.parametrize("own", [None, "300"])
def test_install_bounds_a_foreground_command_and_keeps_the_operators_value(
    tmp_path: Path, own: str | None
) -> None:
    name = "TERMINAL_MAX_FOREGROUND_TIMEOUT"
    bridge = MemoryBridge(tmp_path, env={} if own is None else {name: own})
    request = InstallRequest(
        server_url="https://example.com",
        instance_id=uuid7(),
        token_file=Path("/run/token"),
        busy_input_mode="steer",
    )
    lines = install(bridge, request, lambda _p, _t: None, [], lambda _a, _b: None)
    assert bridge.env == {name: own or "120"}
    assert f"{name}: set" in lines


async def test_the_note_of_a_followup_is_not_read_twice(tmp_path: Path) -> None:
    """A second follow-up before the reply asks for one more answer, not for two at once."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, REPLY)
        ev.on_model_reply(turn.thread_id, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "draft")

    assert _texts(await _run(tmp_path, body)) == [REPLY]


# ---- the gate (D-HAF-6) and bothy_message (D-HAF-7) ----------------------------------------------

ANNOUNCED = "I look the numbers up and send you the summary."
SUMMARY = "Summary: two of three builds passed."


async def test_a_read_followup_without_a_text_refuses_the_tools_until_a_text_comes(
    tmp_path: Path,
) -> None:
    """Seen in operation: the answer stood in the reasoning, the reply had tool calls only."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_model_reply(thread, 1, "")
        assert not await ev.refuse_tool(thread)  # nobody has written
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert ev.answer_due(thread)
        assert await ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, f"<think>{PROGRESS}</think>")  # thinking is no answer
        assert await ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, REPLY)
        assert not await ev.refuse_tool(thread)  # waits until the server has the message
        assert not ev.answer_due(thread)
        ev.on_model_reply(thread, 1, "")
        assert not await ev.refuse_tool(thread)

    assert _texts(await _run(tmp_path, body)) == [REPLY]


async def test_the_gate_opens_after_three_refused_replies(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        for _ in range(2):  # the next follow-up is refused anew
            caplog.clear()
            ev.on_followup_read(thread)
            for _ in range(3):
                ev.on_model_reply(thread, 3, "")
                # Several calls of one reply count once.
                assert [await ev.refuse_tool(thread) for _ in range(3)] == [True] * 3
            assert "no answer" not in caplog.text
            for _ in range(2):
                ev.on_model_reply(thread, 3, "")
                assert [await ev.refuse_tool(thread) for _ in range(3)] == [False] * 3
            assert caplog.text.count("no answer") == 1
        # The next text is still the answer.
        ev.on_model_reply(thread, 1, REPLY)

    assert _texts(await _run(tmp_path, body)) == [REPLY]


async def test_a_followup_read_after_a_reply_never_refuses_the_calls_of_that_reply(
    tmp_path: Path,
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_model_reply(turn.thread_id, 2, "")
        assert not await ev.refuse_tool(turn.thread_id)
        ev.on_followup_read(turn.thread_id)
        assert not await ev.refuse_tool(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, "")
        assert await ev.refuse_tool(turn.thread_id)

    await _run(tmp_path, body)


async def test_the_silent_reply_is_not_refused(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        for text in ("NOTHING_TO_ADD", ""):
            ev.on_model_reply(turn.thread_id, 1, text)
            assert not await ev.refuse_tool(turn.thread_id)

    await _run(tmp_path, body)


@pytest.mark.parametrize("end", ["ended", "failed", "next"])
async def test_the_gate_ends_with_its_hermes_turn(tmp_path: Path, end: str) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert await ev.refuse_tool(thread)
        if end == "next":  # a turn that failed without on_session_end
            ev.on_turn_started(thread)
        else:
            ev.on_turn_ended(thread, failed=end == "failed")
        assert not ev.answer_due(thread)
        ev.on_model_reply(thread, 1, "")
        assert not await ev.refuse_tool(thread)
        if end == "next":
            ev.on_turn_ended(thread)  # the run waits for that turn too (D-HAF-11)

    await _run(tmp_path, body, background_settle=0.2)


@pytest.mark.parametrize("how", ["stopped", "failed"])
async def test_a_stopped_or_failed_run_leaves_no_gate_for_the_next_one(
    tmp_path: Path, how: str
) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        ev, thread = rt.events, turn.thread_id
        ev.on_turn_started(thread)
        if len(rt.turns) == 1:
            ev.on_followup_read(thread)
            ev.on_model_reply(thread, 1, "")
            assert await ev.refuse_tool(thread)
            if how == "failed":
                return TurnOutcome.FAILED
            await rt.stop_event(thread).wait()
            return TurnOutcome.CANCELLED
        ev.on_model_reply(thread, 1, "")
        seen.append(await ev.refuse_tool(thread))
        return TurnOutcome.COMPLETED

    seen: list[bool] = []
    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        first = await r.fake.trigger()
        await r.until(lambda: rt.turns)
        if how == "stopped":
            await r.fake.cancel(first.run_id)
        await r.until(lambda: r.finished(first.run_id))
        assert not r.handler.answer_due(first.thread_id)
        assert "no person" in await r.handler.on_message(first.thread_id, SUMMARY)
        second = await r.fake.trigger("Again", thread_id=first.thread_id)
        await r.until(lambda: r.finished(second.run_id))
    assert seen == [False]
    assert _texts(r) == []


async def test_a_finished_answer_is_sent_during_the_run_and_once(tmp_path: Path) -> None:
    """Seen in operation: the announced summary never came, because the run went on for hours."""

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, ANNOUNCED)
        assert not await _send(ev, turn, ANNOUNCED, "commentary")
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "commentary")
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, f" {SUMMARY} @dev\n") == MESSAGE_SENT
        assert [s.state for s in ev._turns[thread].said] == ["sent"] * 2  # the run goes on
        assert await ev.on_message(thread, f"{SUMMARY} @dev") == MESSAGE_REPEATED
        for empty in ("", " \n", "NOTHING_TO_ADD"):
            assert await ev.on_message(thread, empty) == MESSAGE_EMPTY
        # What follows is progress and the final answer, as before.
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "commentary")
        ev.on_model_reply(thread, 0, FINAL)
        assert await _send(ev, turn, FINAL, "draft")

    r = await _run(tmp_path, body)
    assert _texts(r) == [ANNOUNCED, f"{SUMMARY} dev", FINAL]
    assert {m["run_id"] for m in r.fake.messages} == {str(next(iter(r.fake.world.runs)))}
    assert not r.requests("createMessage")[1].json.get("reply_to_message_id")


async def test_the_message_tool_answers_the_followup(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 2, "")
        assert await ev.refuse_tool(thread)
        assert await ev.on_message(thread, REPLY) == MESSAGE_SENT
        assert not await ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await ev.refuse_tool(thread)
        assert not await _send(ev, turn, PROGRESS, "commentary")
        # The same words as text and as message of one reply are one message, and so is a final
        # answer that repeats them.
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, SUMMARY)
        assert await ev.on_message(thread, SUMMARY) == MESSAGE_SENT
        assert not await _send(ev, turn, SUMMARY, "commentary")
        ev.on_model_reply(thread, 0, SUMMARY)
        assert await _send(ev, turn, SUMMARY, "draft")

    assert _texts(await _run(tmp_path, body)) == [REPLY, SUMMARY]


Body = Callable[[HermesHandler, TurnRequest, Any], Any]


async def _faulty(tmp_path: Path, body: Body) -> Any:
    """As `_run`, for a body that gets the rig as well and makes the server fail."""
    rigs: list[Any] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        await body(rt.events, turn, rigs[0])
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        rigs.append(r)
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    # An assertion that fails in the body fails the run.
    assert r.fake.run_state(triggered.run_id).state == "completed"
    return r


@pytest.mark.parametrize("how", ["reply", "tool"])
async def test_a_refused_message_leaves_the_followup_open(tmp_path: Path, how: str) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest, r: Any) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        for n in range(2):
            if n == 0:
                r.fake.inject("createMessage", Fault.problem("validation_failed"))
            ev.on_model_reply(thread, 1, REPLY if how == "reply" else "")
            if how == "tool":
                assert await ev.on_message(thread, REPLY) == (MESSAGE_SENT if n else MESSAGE_FAILED)
            assert await ev.refuse_tool(thread) is (n == 0)

    r = await _faulty(tmp_path, body)
    assert _texts(r) == [REPLY]


async def test_a_notice_on_its_way_is_no_answer_to_the_followup(tmp_path: Path) -> None:
    """A notice of the gateway that Hermes does not mark, while the server is slow."""
    gate = HoldGate()

    async def body(ev: HermesHandler, turn: TurnRequest, r: Any) -> None:
        thread = turn.thread_id
        r.fake.inject("createMessage", Fault.hold(gate))
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        notice = asyncio.ensure_future(ev.on_answer(thread, "Your credits run low.", None))
        await gate.reached.wait()
        ev.on_model_reply(thread, 1, REPLY)
        gate.open()
        await notice

    r = await _faulty(tmp_path, body)
    assert _texts(r) == ["Your credits run low.", REPLY]


@pytest.mark.parametrize("later", ["the same", "another"])
@pytest.mark.parametrize("how", ["reply", "tool"])
async def test_an_unconfirmed_message_is_never_followed_by_a_second_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str, later: str
) -> None:
    """The server has the message, but every answer about it is lost."""
    monkeypatch.setattr(handler_module, "_POST_SECONDS", 60.0)
    text = REPLY if later == "the same" else PROGRESS

    async def body(ev: HermesHandler, turn: TurnRequest, r: Any) -> None:
        thread = turn.thread_id
        r.fake.inject("createMessage", Fault.stored_then_502(), times=UNCONFIRMED)
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, REPLY if how == "reply" else "")
        if how == "tool":
            assert await ev.on_message(thread, REPLY) == MESSAGE_PENDING
        assert await ev.refuse_tool(thread)  # not known: the follow-up stays due
        r.fake._faults["createMessage"].clear()
        ev.on_model_reply(thread, 1, text)
        assert not await ev.refuse_tool(thread)
        ev.on_model_reply(thread, 0, REPLY)
        assert await _send(ev, turn, REPLY, "draft")

    r = await _faulty(tmp_path, body)
    assert _texts(r) == [REPLY]
    assert len({q.json["client_msg_id"] for q in r.requests("createMessage")}) == 1


async def test_a_message_the_outbox_sent_meanwhile_opens_the_gate(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest, r: Any) -> None:
        thread = turn.thread_id
        r.fake.inject("createMessage", Fault.disconnect(), times=UNCONFIRMED)
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, REPLY)
        [said] = ev._turns[thread].said
        await r.until(lambda: said.state is not None)
        assert said.state == "pending"
        r.fake._faults["createMessage"].clear()
        await ev._turns[thread].handle.outbox.flush()
        assert not await ev.refuse_tool(thread)

    assert _texts(await _faulty(tmp_path, body)) == [REPLY]


async def test_a_message_refused_later_never_hides_the_final_answer(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest, r: Any) -> None:
        thread = turn.thread_id
        r.fake.inject("createMessage", Fault.disconnect(), times=UNCONFIRMED)
        assert await ev.on_message(thread, REPLY) == MESSAGE_PENDING
        r.fake._faults["createMessage"].clear()
        r.fake.inject("createMessage", Fault.problem("validation_failed"))
        await ev._turns[thread].handle.outbox.flush()
        ev.on_model_reply(thread, 0, REPLY)
        assert await _send(ev, turn, REPLY, "draft")

    assert _texts(await _faulty(tmp_path, body)) == [REPLY]


STALLED = "The build is at step three. I'll now check the log."


@pytest.mark.parametrize("sign", ["marked", "next-reply", "next-text"])
async def test_a_reply_after_which_hermes_goes_on_is_posted_then(tmp_path: Path, sign: str) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 0, STALLED)
        await asyncio.sleep(0.05)
        assert ev._turns[thread].said == []  # it may be the turn's answer
        if sign == "marked":
            assert not await _send(ev, turn, STALLED, "commentary")
        ev.on_model_reply(thread, 1, PROGRESS if sign == "next-text" else "")
        assert not await ev.refuse_tool(thread)
        assert not await _send(ev, turn, STALLED, "draft")  # late, from Hermes' queue
        ev.on_model_reply(thread, 0, FINAL)
        assert await _send(ev, turn, FINAL, "draft")

    r = await _run(tmp_path, body)
    assert _texts(r) == [STALLED, FINAL]
    assert not r.requests("createMessage")[0].json.get("reply_to_message_id")


@pytest.mark.parametrize("way", ["draft", "edit"])
async def test_a_reply_hermes_sent_as_the_answer_before_it_went_on_is_one_message(
    tmp_path: Path, way: str
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 0, STALLED)
        # After a tool Hermes streams the text behind an empty paragraph.
        sending = asyncio.ensure_future(_send(ev, turn, f"\n\n{STALLED}", way))
        await asyncio.sleep(0)
        ev.on_model_reply(thread, 1, "")  # the next reply comes while it is on its way
        assert await sending
        assert not await ev.refuse_tool(thread)

    assert _texts(await _run(tmp_path, body)) == [STALLED]


async def test_each_question_gets_its_answer_also_the_same_one(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        for _ in range(2):
            ev.on_followup_read(thread)
            ev.on_model_reply(thread, 1, REPLY)
            assert not await ev.refuse_tool(thread)
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, REPLY) == MESSAGE_SENT
        assert not await ev.refuse_tool(thread)
        ev.on_followup_read(thread)
        # Hermes sends the text of an earlier reply late: no answer to the new question.
        assert not await _send(ev, turn, REPLY, "draft")
        ev.on_model_reply(thread, 0, REPLY)
        assert await _send(ev, turn, REPLY, "draft")

    assert _texts(await _run(tmp_path, body)) == [REPLY] * 4


async def test_a_message_and_the_text_of_its_reply_are_one(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 2, REPLY)
        assert not await _send(ev, turn, REPLY, "commentary")
        assert await ev.on_message(thread, REPLY) == MESSAGE_SENT
        # The other way round: the message first, then a reply with the same text.
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, SUMMARY) == MESSAGE_SENT
        ev.on_model_reply(thread, 1, SUMMARY)
        assert not await _send(ev, turn, SUMMARY, "commentary")

    assert _texts(await _run(tmp_path, body)) == [REPLY, SUMMARY]


@pytest.mark.parametrize("later", [False, True], ids=["same-turn", "later-turn"])
@pytest.mark.parametrize(
    ("text", "final", "repeats"),
    [
        (SUMMARY, SUMMARY, True),
        (f"{SUMMARY} @dev", f"{SUMMARY} dev", True),
        (f"{SUMMARY} @dev", f"{SUMMARY} @dev", False),  # the mention hands work on
    ],
)
async def test_a_message_covers_a_final_answer_of_its_own_turn_only(
    tmp_path: Path, text: str, final: str, repeats: bool, later: bool
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, text) == MESSAGE_SENT
        if later:
            ev.on_turn_ended(thread)
            ev.on_turn_started(thread)
        ev.on_model_reply(thread, 0, final)
        assert await _send(ev, turn, final, "draft")

    expected = [text.replace("@", "")] + [final] * (later or not repeats)
    assert _texts(await _run(tmp_path, body)) == expected


@pytest.mark.parametrize("texts", [("for @dev", "for dev"), ("for dev", "for @dev")])
async def test_the_tool_sends_what_the_person_sees_once(
    tmp_path: Path, texts: tuple[str, str]
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, f"Summary {texts[0]}") == MESSAGE_SENT
        assert await ev.on_message(thread, f"Summary {texts[1]}") == MESSAGE_REPEATED
        ev.on_model_reply(thread, 0, "Summary for @dev")  # the mention was left out
        assert await _send(ev, turn, "Summary for @dev", "draft")

    assert _texts(await _run(tmp_path, body)) == ["Summary for dev", "Summary for @dev"]


async def test_a_message_still_on_its_way_covers_no_later_turn(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_model_reply(thread, 1, "")
        async with ev._turns[thread].posting:
            first = asyncio.ensure_future(ev.on_message(thread, SUMMARY))
            await asyncio.sleep(0.01)
            ev.on_turn_ended(thread)
            ev.on_turn_started(thread)
        ev.on_model_reply(thread, 0, SUMMARY)
        assert await _send(ev, turn, SUMMARY, "draft")
        assert await first == MESSAGE_SENT

    assert _texts(await _run(tmp_path, body)) == [SUMMARY, SUMMARY]


async def test_a_final_answer_like_an_earlier_message_is_never_lost(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, f"{FINAL} I go on.")
        ev.on_model_reply(thread, 0, FINAL)
        assert await _send(ev, turn, FINAL, "draft")

    assert _texts(await _run(tmp_path, body)) == [f"{FINAL} I go on.", FINAL]


async def _cleaned(tmp_path: Path, clean: Callable[[str], str | None], body: Any) -> Any:
    """As `_run`, with Hermes' clean-up of a text."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        await body(rt.events, turn)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script, clean=clean)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    # An assertion that fails in the body fails the run.
    assert r.fake.run_state(triggered.run_id).state == "completed"
    return r


@pytest.mark.parametrize("masked", [True, False], ids=["masked", "raw"])
@pytest.mark.parametrize("way", ["draft", "commentary", "edit"])
async def test_a_text_is_cleaned_before_it_is_kept_and_compared(
    tmp_path: Path, way: str, masked: bool
) -> None:
    raw = f"{REPLY} secret"

    def clean(text: str) -> str:
        return text.replace("secret", "***")

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread, sent = turn.thread_id, clean(raw) if masked else raw
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, raw)
        assert not await _send(ev, turn, sent, way)
        assert await ev.on_message(thread, raw) == MESSAGE_SENT
        assert [s.text for s in ev._turns[thread].said] == [clean(raw)]
        ev.on_model_reply(thread, 0, raw)
        assert await _send(ev, turn, sent, "edit" if way == "edit" else "draft")

    assert _texts(await _cleaned(tmp_path, clean, body)) == [clean(raw)]


async def test_a_text_that_cannot_be_cleaned_is_not_posted(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        for refused in (True, True, True, False):  # the limit still ends the gate
            ev.on_model_reply(thread, 1, REPLY)
            assert not await _send(ev, turn, REPLY, "draft")  # progress, as before
            assert await ev.on_message(thread, REPLY) == MESSAGE_FAILED
            assert await ev.refuse_tool(thread) is refused
        assert ev._turns[thread].said == []

    assert _texts(await _cleaned(tmp_path, lambda _: None, body)) == []


async def test_a_file_tag_goes_with_the_final_reply(tmp_path: Path) -> None:
    def clean(text: str) -> str:
        return text.replace("MEDIA:/tmp/x.png", "")

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "MEDIA:/tmp/x.png")
        assert await ev.refuse_tool(thread)  # nothing is left: a reply without a text
        only = await ev.on_message(thread, "MEDIA:/tmp/x.png")
        assert only == f"{MESSAGE_EMPTY} {MESSAGE_FILES}"
        both = await ev.on_message(thread, f"{REPLY} MEDIA:/tmp/x.png")
        assert both == f"{MESSAGE_SENT} {MESSAGE_FILES}"

    assert _texts(await _cleaned(tmp_path, clean, body)) == [REPLY]


async def test_an_image_tag_goes_with_the_final_reply(tmp_path: Path) -> None:
    tag = "![chart](https://example.invalid/c.png)"

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        result = await ev.on_message(turn.thread_id, f"{REPLY} {tag}")
        assert result == f"{MESSAGE_SENT} {MESSAGE_FILES}"
        assert "![alt](url)" in result

    r = await _cleaned(tmp_path, lambda text: text.replace(tag, ""), body)
    assert _texts(r) == [REPLY]


async def test_a_final_answer_the_person_had_is_recognised_from_the_ledger(tmp_path: Path) -> None:
    """Hermes masks the final answer in its own way, and its ledger sends that form again."""
    notice = (
        "\u267b\ufe0f Recovered reply \u2014 "
        "the gateway restarted during delivery, so this may be a duplicate:\n\n"
    )

    def clean(text: str) -> str:
        return text.replace("secret", "***").replace("s...t", "***")

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "The secret")
        ev.on_model_reply(thread, 0, "The secret")
        assert await _send(ev, turn, "The s...t", "draft")
        assert await ev.recovered_duplicate(thread, f"{notice}The s...t")

    assert _texts(await _cleaned(tmp_path, clean, body)) == ["The ***"]


async def test_an_outbox_that_cannot_be_read_changes_no_first_send(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        store = ev._turns[thread].handle.outbox.store

        read = store.by_key

        async def broken(key: str) -> Any:
            if sys._getframe(1).f_code.co_name == "_outbox_state":  # the handler, not the outbox
                raise OSError
            return await read(key)

        monkeypatch.setattr(store, "by_key", broken)
        assert await ev.on_message(thread, REPLY) == MESSAGE_SENT

    r = await _run(tmp_path, body)
    assert [(m["content_md"], bool(m["run_id"])) for m in r.fake.messages] == [(REPLY, True)]


async def test_a_call_waits_once_for_all_messages_on_their_way(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(handler_module, "_POST_SECONDS", 0.3)

    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        async with ev._turns[thread].posting:
            sends = [asyncio.ensure_future(ev.on_message(thread, t)) for t in "abcd"]
            await asyncio.sleep(0.01)
            began = asyncio.get_running_loop().time()
            assert await ev.refuse_tool(thread)
            assert asyncio.get_running_loop().time() - began < 0.6
        assert await asyncio.gather(*sends) == [MESSAGE_SENT] * 4

    assert _texts(await _run(tmp_path, body)) == list("abcd")


async def test_thinking_leaves_the_text_around_it(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        for text in (
            "One.\n<think>hm</think>\nTwo.",
            "The tag <think> is not closed.",
            "A\n<think>b",
        ):
            ev.on_followup_read(turn.thread_id)
            ev.on_model_reply(turn.thread_id, 1, text)

    assert _texts(await _run(tmp_path, body)) == [
        "One.\n\nTwo.",
        "The tag <think> is not closed.",
        "A",
    ]


async def test_the_note_and_the_tool_say_how_an_answer_reaches_the_person() -> None:
    schema = message_schema()
    assert schema["name"] == MESSAGE_TOOL == "bothy_message"
    assert schema["parameters"]["required"] == ["text"]
    assert list(schema["parameters"]["properties"]) == ["text"]
    assert "not for progress" in schema["description"]
    for text in (FOLLOWUP_NOTE, TOOL_UNANSWERED):
        assert "thinking is not sent" in text
        assert "normal text" in text
        assert MESSAGE_TOOL in text
    assert f"send it with `{MESSAGE_TOOL}`" in " ".join(CLOUD_INSTRUCTIONS.split())


def test_every_profile_gets_the_tool_from_the_connected_platform(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools: dict[str, dict[str, Any]] = {}

    class Ctx:
        def register_platform(self, **_: Any) -> None: ...
        def register_hook(self, *_: Any) -> None: ...
        def register_tool(self, **given: Any) -> None:
            tools[given["name"]] = given

    name = "bothy_hermes_adapter.platform"
    monkeypatch.delitem(sys.modules, name, raising=False)
    make_register("bothy")(Ctx())
    tool = tools[MESSAGE_TOOL]
    assert tool["toolset"] == MESSAGE_TOOLSET
    assert not tool["check_fn"]()
    assert tool["handler"]({"text": REPLY}, session_id="s") == MESSAGE_NO_RUN
    module = types.ModuleType(name)
    module.message_enabled = lambda key: key == "bothy"  # type: ignore[attr-defined]
    module.dispatch_message = lambda *given: given  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, name, module)
    assert tool["check_fn"]()
    assert tool["handler"]({"text": REPLY}, session_id="s") == (
        "bothy",
        MESSAGE_TOOL,
        {"text": REPLY},
        {"session_id": "s"},
    )


async def test_the_message_tool_raises_no_tool_class(tmp_path: Path) -> None:
    rt = FakeRuntime(toolsets=frozenset({"todo", MESSAGE_TOOLSET}))
    async with rig(tmp_path, runtime=rt) as r:
        assert r.handler.actual_tool_class().value == "chat"


# ---- a follow-up that Hermes keeps for later (D-HAF-10) ------------------------------------

KEPT: dict[str, Any] = {"background_poll_interval": 0.02, "background_settle": 0.3}


def _writes_first(gate: asyncio.Event) -> Any:
    """A first turn that ends at ``gate``; a turn of a follow-up's own answers it."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        if len(rt.turns) > 1:
            await rt.events.on_answer(turn.thread_id, REPLY, str(turn.message_id))
            return TurnOutcome.COMPLETED
        await gate.wait()
        await rt.events.on_answer(turn.thread_id, FINAL, str(turn.message_id))
        rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    return script


@pytest.mark.parametrize("silent", [False, True], ids=["ends", "silent-after-the-answer"])
async def test_the_run_waits_for_the_turn_hermes_queued_for_a_followup(
    tmp_path: Path, silent: bool
) -> None:
    """Hermes queues a text that comes before its agent works, and runs it after the turn."""
    gate = asyncio.Event()
    rt = FakeRuntime(script=_writes_first(gate), reads=False)
    async with rig(tmp_path, runtime=rt, **KEPT) as r:
        triggered = await r.fake.trigger()
        run, thread = triggered.run_id, triggered.thread_id
        await r.until(lambda: rt.turns, "the first turn")
        followup = await r.fake.deliver_followup(run, "How far are you?")
        await r.until(lambda: rt.steered, "the text passed to Hermes")
        gate.set()
        await r.until(lambda: r.fake.messages, "the first answer")
        await asyncio.sleep(0.1)
        assert r.fake.run_state(run).state == "running"
        assert r.fake.followup_state(run, followup) == "delivered"
        r.handler.on_turn_started(thread)
        r.handler.on_text_read(thread, rt.steered[0][1])
        r.handler.on_followup_read(thread, opens=True)
        r.handler.on_model_reply(thread, int(silent), REPLY)
        if silent:  # a reply beside a tool call was the answer; the last one has no text
            await r.until(lambda: len(r.fake.messages) == 2, "the answer")
            r.handler.on_model_reply(thread, 0, "NO_REPLY")
            r.handler.on_final_text(thread, "")
            r.handler.on_turn_ended(thread)
            assert await r.handler.on_answer(thread, SILENCE_NOTICE, None) is not None
        else:
            assert await r.handler.on_answer(thread, REPLY, None) is not None
            r.handler.on_turn_ended(thread)
        await r.until(lambda: r.finished(run), "the end of the run")
        assert r.fake.followup_state(run, followup) == "absorbed"
        assert r.fake.run_state(run).state == "completed"
    assert _texts(r) == [FINAL, REPLY]
    assert (len(rt.turns), rt.dropped) == (1, [])


async def test_a_followup_hermes_never_runs_gets_one_turn_of_its_own(tmp_path: Path) -> None:
    """It stays in the buffer of an agent without a turn: taken back, then run once."""
    gate = asyncio.Event()
    rt = FakeRuntime(script=_writes_first(gate), reads=False)
    async with rig(tmp_path, runtime=rt, **KEPT) as r:
        triggered = await r.fake.trigger()
        run = triggered.run_id
        await r.until(lambda: rt.turns, "the first turn")
        shot = r.fake.add_file(b"\xff\xd8\xff\xe0 shot", name="shot.jpg", mime="image/jpeg")
        followup = await r.fake.deliver_followup(run, "How far are you?", files=[shot])
        await r.until(lambda: rt.steered, "the text passed to Hermes")
        gate.set()
        await r.until(lambda: r.fake.messages, "the first answer")
        await r.until(lambda: len(rt.turns) == 2, "the follow-up's own turn")
        await r.until(lambda: r.finished(run), "the end of the run")
        assert r.fake.followup_state(run, followup) == "absorbed"
        assert r.fake.run_state(run).state == "completed"
    assert _texts(r) == [FINAL, REPLY]
    assert (len(rt.turns), rt.dropped) == (2, [triggered.thread_id])
    assert rt.turns[1].message_id == followup
    assert "How far are you?" in rt.turns[1].user_text


# ---- the next turn of Hermes begins while the answer of the one in front is posted (D-HAF-11) --


def _overlaps(begun: asyncio.Event, returns: asyncio.Event) -> Any:
    """A first turn whose post has not returned when Hermes begins the turn it queued."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        await begun.wait()
        rt.events.on_model_reply(turn.thread_id, 0, FINAL)
        rt.events.on_final_text(turn.thread_id, FINAL)
        rt.events.on_turn_ended(turn.thread_id)
        await rt.events.on_answer(turn.thread_id, FINAL, str(turn.message_id))
        await returns.wait()
        return TurnOutcome.COMPLETED

    return script


@pytest.mark.parametrize("end", ["after", "before", "failed"])
async def test_a_turn_hermes_begins_before_the_first_answer_is_posted_is_of_the_run(
    tmp_path: Path, end: str
) -> None:
    """``end``: the queued turn ends after or before the post in front returned, or it fails."""
    gate, returns = asyncio.Event(), asyncio.Event()
    rt = FakeRuntime(script=_overlaps(gate, returns), reads=False)
    async with rig(tmp_path, runtime=rt, **KEPT) as r:
        triggered = await r.fake.trigger()
        run, thread = triggered.run_id, triggered.thread_id
        await r.until(lambda: rt.turns, "the first turn")
        followup = await r.fake.deliver_followup(run, "How far are you?")
        await r.until(lambda: rt.steered, "the text passed to Hermes")
        gate.set()
        await r.until(lambda: r.fake.messages, "the first answer")
        r.handler.on_turn_started(thread)
        r.handler.on_text_read(thread, rt.steered[0][1])
        r.handler.on_followup_read(thread, opens=True)
        if end == "after":
            # Streamed as edits: the first turn's end must not post what the next one has so far.
            key = await r.handler.on_answer(thread, "The build is", None, preview=True)
            assert key is not None
            returns.set()
            await asyncio.sleep(0.2)
            assert r.fake.run_state(run).state == "running"
            assert r.fake.followup_state(run, followup) == "delivered"
            assert _texts(r) == [FINAL]
        r.handler.on_model_reply(thread, 0, REPLY)
        if end == "failed":
            r.handler.on_turn_ended(thread, failed=True)
            returns.set()
        elif end == "before":
            r.handler.on_final_text(thread, REPLY)
            r.handler.on_turn_ended(thread)
            returns.set()
            await r.until(lambda: len(r.fake.messages) == 2, "the text of the ended turn")
            await r.handler.on_answer(thread, REPLY, None)  # Hermes sends it a moment later
        else:
            r.handler.on_final_text(thread, REPLY)
            await r.handler.on_edit(thread, key, REPLY, finalize=True)
            r.handler.on_turn_ended(thread)
        await r.until(lambda: r.finished(run), "the end of the run")
        state = (r.fake.run_state(run).state, r.fake.followup_state(run, followup))
        failed = end == "failed"
        assert state == (("failed", "delivered") if failed else ("completed", "absorbed"))
    assert _texts(r) == ([FINAL] if failed else [FINAL, REPLY])
    assert (len(rt.turns), rt.dropped) == (1, [])


async def test_a_followup_is_absorbed_when_the_server_has_its_answer(tmp_path: Path) -> None:
    gate, held = asyncio.Event(), HoldGate()
    rt = FakeRuntime(script=_writes_first(gate), reads=False)
    async with rig(tmp_path, runtime=rt, **{**KEPT, "background_settle": 1.5}) as r:
        triggered = await r.fake.trigger()
        run, thread = triggered.run_id, triggered.thread_id
        await r.until(lambda: rt.turns, "the first turn")
        followup = await r.fake.deliver_followup(run, "How far are you?")
        await r.until(lambda: rt.steered, "the text passed to Hermes")
        gate.set()
        await r.until(lambda: r.fake.messages, "the first answer")
        r.fake.inject("createMessage", Fault.hold(held))
        r.handler.on_turn_started(thread)
        r.handler.on_text_read(thread, rt.steered[0][1])
        r.handler.on_model_reply(thread, 0, REPLY)
        r.handler.on_final_text(thread, REPLY)
        r.handler.on_turn_ended(thread)
        for _ in range(10):  # the run looks several times before Hermes begins to send
            await asyncio.sleep(0.02)
        assert r.fake.followup_state(run, followup) == "delivered"
        sent = asyncio.ensure_future(r.handler.on_answer(thread, REPLY, None))
        await r.until(held.reached.is_set, "the answer on its way")
        for _ in range(40):
            await r.fake.pass_time(0.05)
            await asyncio.sleep(0.02)
        assert r.fake.followup_state(run, followup) == "delivered"
        held.open()
        assert await sent is not None
        await r.until(lambda: r.finished(run), "the end of the run")
        assert r.fake.followup_state(run, followup) == "absorbed"
    assert _texts(r) == [FINAL, REPLY]
