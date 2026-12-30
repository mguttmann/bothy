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
from adapter_kit import FakeRuntime, MemoryBridge, card_script, rig
from bothy_sdk.ids import uuid7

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


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _texts(r: Any) -> list[str]:
    return [m["content_md"] for m in r.fake.messages]


async def _run(tmp_path: Path, body: Callable[[HermesHandler, TurnRequest], Any]) -> Any:
    """One run whose Hermes turn is ``body``; returns the rig after the run ended."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        await body(rt.events, turn)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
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
        assert await _send(ev, turn, REPLY, way)
        # Exactly once: a second send of the same text and later texts are progress again.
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
        assert await _send(ev, turn, REPLY, "commentary")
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
        assert await _send(ev, turn, "@dev, (@Ops) and a@example.com wait.", "draft")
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
        assert await _send(ev, turn, REPLY, "commentary")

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
            assert await _send(ev, turn, f"\n\n{text}", way)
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
        assert await _send(ev, turn, REPLY, "draft")
        ev.on_model_reply(turn.thread_id, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "draft")
        await asyncio.sleep(0)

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
        assert not ev.refuse_tool(thread)  # nobody has written
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert ev.answer_due(thread)
        assert ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, f"<think>{PROGRESS}</think>")  # thinking is no answer
        assert ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, REPLY)
        assert not ev.answer_due(thread)
        assert not ev.refuse_tool(thread)
        assert await _send(ev, turn, REPLY, "commentary")
        ev.on_model_reply(thread, 1, "")
        assert not ev.refuse_tool(thread)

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
                assert [ev.refuse_tool(thread) for _ in range(3)] == [True] * 3
            assert "no answer" not in caplog.text
            for _ in range(2):
                ev.on_model_reply(thread, 3, "")
                assert [ev.refuse_tool(thread) for _ in range(3)] == [False] * 3
            assert caplog.text.count("no answer") == 1
        # The next text is still the answer.
        ev.on_model_reply(thread, 1, REPLY)
        assert await _send(ev, turn, REPLY, "commentary")

    assert _texts(await _run(tmp_path, body)) == [REPLY]


async def test_a_followup_read_after_a_reply_never_refuses_the_calls_of_that_reply(
    tmp_path: Path,
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_model_reply(turn.thread_id, 2, "")
        assert not ev.refuse_tool(turn.thread_id)
        ev.on_followup_read(turn.thread_id)
        assert not ev.refuse_tool(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, "")
        assert ev.refuse_tool(turn.thread_id)

    await _run(tmp_path, body)


async def test_the_silent_reply_is_not_refused(tmp_path: Path) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        ev.on_followup_read(turn.thread_id)
        for text in ("NOTHING_TO_ADD", ""):
            ev.on_model_reply(turn.thread_id, 1, text)
            assert not ev.refuse_tool(turn.thread_id)

    await _run(tmp_path, body)


@pytest.mark.parametrize("end", ["ended", "failed", "next"])
async def test_the_gate_ends_with_its_hermes_turn(tmp_path: Path, end: str) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        thread = turn.thread_id
        ev.on_followup_read(thread)
        ev.on_model_reply(thread, 1, "")
        assert ev.refuse_tool(thread)
        if end == "next":  # a turn that failed without on_session_end
            ev.on_turn_started(thread)
        else:
            ev.on_turn_ended(thread, failed=end == "failed")
        assert not ev.answer_due(thread)
        ev.on_model_reply(thread, 1, "")
        assert not ev.refuse_tool(thread)

    await _run(tmp_path, body)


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
            assert ev.refuse_tool(thread)
            if how == "failed":
                return TurnOutcome.FAILED
            await rt.stop_event(thread).wait()
            return TurnOutcome.CANCELLED
        ev.on_model_reply(thread, 1, "")
        seen.append(ev.refuse_tool(thread))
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
        assert await _send(ev, turn, ANNOUNCED, "commentary")
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not await _send(ev, turn, PROGRESS, "commentary")
        ev.on_model_reply(thread, 1, "")
        assert await ev.on_message(thread, f" {SUMMARY} @dev\n") == MESSAGE_SENT
        assert len(ev._turns[thread].answers) == 2  # there already, while the run goes on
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
        assert ev.refuse_tool(thread)
        assert await ev.on_message(thread, REPLY) == MESSAGE_SENT
        assert not ev.refuse_tool(thread)
        ev.on_model_reply(thread, 1, PROGRESS)
        assert not ev.refuse_tool(thread)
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


async def test_a_message_that_was_not_stored_leaves_the_followup_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def body(ev: HermesHandler, turn: TurnRequest) -> None:
        async def refused(*_: Any, **__: Any) -> None:
            return None

        ev.on_followup_read(turn.thread_id)
        ev.on_model_reply(turn.thread_id, 1, "")
        with monkeypatch.context() as patched:
            patched.setattr(ev, "_post_answer", refused)
            assert await ev.on_message(turn.thread_id, REPLY) == MESSAGE_FAILED
        assert ev.refuse_tool(turn.thread_id)
        assert await ev.on_message(turn.thread_id, REPLY) == MESSAGE_SENT

    assert _texts(await _run(tmp_path, body)) == [REPLY]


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
