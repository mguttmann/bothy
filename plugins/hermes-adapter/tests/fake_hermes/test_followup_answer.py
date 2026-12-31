# SPDX-License-Identifier: Apache-2.0
"""A person who writes during a turn of the pinned Hermes gets an answer while it works.

FIX-HERMES-ANSWER-FIRST: the follow-up reaches the model with the adapter's note, the text of the
next model reply becomes one message of the run, and a long foreground command goes to the
background, so the person waits for no long command.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
from typing import Any

import pytest
from fake_hermes_kit import (
    PLATFORM_KEY,
    BoundTurn,
    HermesRig,
    HermesWorld,
    Profile,
    gateway_log,
    hermes_rig,
)
from hermes_harness.fake_model import ScriptTurn

from bothy_hermes_adapter.defaults import FOLLOWUP_NOTE, MESSAGE_TOOL

pytestmark = pytest.mark.anyio

QUESTION = "How far is the build?"
WRITING = "Now I wait for the build."
REPLY = "The build is at step three; nothing failed so far."
PROGRESS = "Now I look at the test report."
FINAL = "The build passed."
TODO = {
    "name": "todo_list",
    "arguments": {"todos": [{"content": "Build", "id": "1", "status": "pending"}]},
}
STREAMING: dict[str, dict[str, Any]] = {
    "draft": {"enabled": True},
    "edit": {"enabled": True, "transport": "edit"},
    "commentary": {"enabled": False},
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _texts(rig: HermesRig) -> list[str]:
    return [m["content_md"] for m in rig.fake.messages]


async def _until(rig: HermesRig, predicate: Any, what: str) -> None:
    try:
        await rig.until(predicate, what)
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


def _delivered(rig: HermesRig, message_id: Any) -> bool:
    return any(
        op["path"] == f"/followups/{message_id}/state" and op["value"] == "delivered"
        for q in rig.requests("patchRun")
        for op in q.json["ops"]
    )


@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_followup_during_a_held_tool_call_is_answered_before_the_final_answer(
    world: HermesWorld, way: str
) -> None:
    held = "touch build-runs; until test -e build-done; do sleep 0.1; done"
    script = [
        ScriptTurn(
            text=(WRITING,),
            tool_calls=({"name": "terminal", "arguments": {"command": held}},),
            paced=True,
        ),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(PROGRESS,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
    ]
    profile = Profile(toolsets=("todo", "terminal"), config={"streaming": STREAMING[way]})
    async with hermes_rig(
        world, script, profile=profile, texts=[QUESTION], tool_class="host"
    ) as rig:
        work = rig.homes.home
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await _until(rig, (work / "build-runs").exists, "the running command")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        assert _texts(rig) == []
        (work / "build-done").touch()
        await asyncio.to_thread(rig.model.wait_held, "final")
        # The answer is there while the run still works, and nothing else is.
        await _until(rig, lambda: _texts(rig), "the answer to the follow-up")
        assert _texts(rig) == [REPLY], gateway_log(rig)
        assert not rig.finished(triggered.run_id)
        rig.model.release("final")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert _texts(rig) == [REPLY, FINAL], gateway_log(rig)
        assert {m["run_id"] for m in rig.fake.messages} == {str(triggered.run_id)}
        assert not rig.requests("updateMessage")
        # The model read the person's text unchanged, with the note behind it.
        bodies = json.dumps(rig.model.raw)
        assert json.dumps(f"{QUESTION}\n\n{FOLLOWUP_NOTE}")[1:-1] in bodies


@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_followup_during_a_turn_hermes_started_itself_is_answered_in_it(
    world: HermesWorld, way: str
) -> None:
    """A finished background command makes Hermes go on by itself, and that work takes long."""

    def background(name: str) -> dict[str, Any]:
        command = f"until test -e {name}; do sleep 0.1; done"
        given = {"command": command, "background": True, "notify_on_complete": True}
        return {"name": "terminal", "arguments": given}

    held = "touch build-runs; until test -e build-done; do sleep 0.1; done"
    script = [
        ScriptTurn(tool_calls=(background("first-done"), background("second-done"))),
        ScriptTurn(text=("Started.",), paced=True),
        ScriptTurn(tool_calls=({"name": "terminal", "arguments": {"command": held}},)),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
        ScriptTurn(text=("All done.",), paced=True),
    ]
    profile = Profile(
        toolsets=("todo", "terminal"),
        config={"streaming": STREAMING[way], "approvals": {"mode": "off"}},
    )
    async with hermes_rig(
        world, script, profile=profile, texts=[QUESTION], tool_class="host"
    ) as rig:
        work = rig.homes.home
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await _until(rig, lambda: _texts(rig), "the first answer")
        (work / "first-done").touch()
        await _until(rig, (work / "build-runs").exists, "the command of Hermes' own turn")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        (work / "build-done").touch()
        await asyncio.to_thread(rig.model.wait_held, "final")
        await _until(rig, lambda: len(_texts(rig)) == 2, "the answer to the follow-up")
        assert _texts(rig) == ["Started.", REPLY], gateway_log(rig)
        assert not rig.finished(triggered.run_id)
        rig.model.release("final")
        # Answered and read: absorbed at the end of that turn, while other work holds the run.
        await _until(
            rig,
            lambda: rig.fake.followup_state(triggered.run_id, message) == "absorbed",
            "the absorbed follow-up",
        )
        await _until(rig, lambda: len(_texts(rig)) == 3, "the final answer of the turn")
        assert not rig.finished(triggered.run_id)
        (work / "second-done").touch()
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert _texts(rig) == ["Started.", REPLY, FINAL, "All done."], gateway_log(rig)


@pytest.mark.parametrize("way", ["draft", "commentary"])
async def test_a_followup_during_the_final_answer_is_answered_in_its_own_turn(
    world: HermesWorld, way: str
) -> None:
    """No tool batch takes the steer: Hermes makes it the user message of a next turn."""
    script = [
        ScriptTurn(text=(FINAL,), hold="answer", paced=True),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(PROGRESS,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=("Report done.",), paced=True),
    ]
    profile = Profile(config={"streaming": STREAMING[way]})
    async with hermes_rig(world, script, profile=profile, texts=[QUESTION]) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "answer")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        rig.model.release("answer")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert _texts(rig) == [FINAL, REPLY, "Report done."], gateway_log(rig)


@pytest.mark.parametrize("last", [REPLY, ""], ids=["repeated", "empty"])
@pytest.mark.parametrize("way", list(STREAMING))
async def test_the_same_text_as_the_final_answer_is_posted_once(
    world: HermesWorld, way: str, last: str
) -> None:
    """The model repeats its answer, or ends without a text and Hermes takes the last one."""
    script = [
        ScriptTurn(tool_calls=(TODO,), hold="first"),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        *[ScriptTurn(text=(last,) if last else (), paced=bool(last))] * 6,
    ]
    profile = Profile(config={"streaming": STREAMING[way]})
    async with hermes_rig(world, script, profile=profile, texts=[QUESTION]) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "first")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert _texts(rig) == [REPLY], gateway_log(rig)


def _results(rig: HermesRig) -> str:
    return json.dumps(rig.model.raw)


def _terminal(command: str) -> dict[str, Any]:
    return {"name": "terminal", "arguments": {"command": command}}


@pytest.mark.parametrize("ignored", [1, 4], ids=["answers", "never-answers"])
async def test_a_reply_that_leaves_the_person_without_an_answer_runs_no_tool(
    world: HermesWorld, ignored: int
) -> None:
    """Seen in operation: the reply after a follow-up had an empty text and tool calls."""
    marks = [_terminal(f"touch call-{n}") for n in range(ignored)]
    # Two calls in one reply count once.
    script = [
        ScriptTurn(tool_calls=(TODO,), hold="first"),
        *[ScriptTurn(tool_calls=(mark, TODO)) for mark in marks],
        ScriptTurn(text=(REPLY,), tool_calls=(_terminal("touch call-last"),), paced=True),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
    ]
    profile = Profile(
        toolsets=("todo", "terminal"),
        config={"streaming": STREAMING["commentary"], "approvals": {"mode": "off"}},
    )
    async with hermes_rig(
        world, script, profile=profile, texts=[QUESTION], tool_class="host"
    ) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "first")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await asyncio.to_thread(rig.model.wait_held, "final")
        await _until(rig, lambda: _texts(rig), "the answer to the follow-up")
        assert _texts(rig) == [REPLY], gateway_log(rig)
        ran = {path.name for path in rig.homes.root.rglob("call-*")}
        # Three replies are refused at most, and nothing of a refused call happened.
        assert ran == ({"call-3"} if ignored == 4 else set()) | {"call-last"}, gateway_log(rig)
        assert "has not received an answer" in _results(rig)
        rig.model.release("final")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert _texts(rig) == [REPLY, FINAL], gateway_log(rig)


@pytest.mark.parametrize("announced", [True, False], ids=["announced", "at-once"])
async def test_a_finished_answer_arrives_while_the_run_goes_on(
    world: HermesWorld, announced: bool
) -> None:
    """Seen in operation: the announced summary never came, because the run went on for hours."""
    summary = "Summary: two of three builds passed."
    send = {"name": "bothy_message", "arguments": {"text": f"{summary} @dev"}}
    script = [
        ScriptTurn(tool_calls=(TODO,), hold="first"),
        *[ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True)] * announced,
        ScriptTurn(tool_calls=(send,)),
        ScriptTurn(tool_calls=(send, TODO)),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
    ]
    # A profile without cloud tools has the tool.
    async with hermes_rig(world, script, texts=[QUESTION]) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "first")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await asyncio.to_thread(rig.model.wait_held, "final")
        expected = [REPLY] * announced + [f"{summary} dev"]
        assert _texts(rig) == expected, gateway_log(rig)
        assert not rig.finished(triggered.run_id)
        assert "has not received an answer" not in _results(rig)
        rig.model.release("final")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert _texts(rig) == [*expected, FINAL], gateway_log(rig)
        assert {m["run_id"] for m in rig.fake.messages} == {str(triggered.run_id)}


def _message(text: str) -> dict[str, Any]:
    return {"name": "bothy_message", "arguments": {"text": text}}


STALLED = "The build is at step three. I'll now check the log."
_FIRST = ScriptTurn(tool_calls=(TODO,), hold="first")
_LAST = ScriptTurn(text=(FINAL,), hold="final", paced=True)
_ENDS = ScriptTurn(text=(REPLY,), hold="final", paced=True)
_WORKS = ScriptTurn(tool_calls=(TODO,))
_SAYS = ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True)
_THINKS = "Step three.\n<think>hm</think>\nNothing failed."
_SLEEP = _terminal("sleep 2; echo ok")


def _both(*calls: dict[str, Any]) -> ScriptTurn:
    return ScriptTurn(text=(REPLY,), tool_calls=calls, paced=True)


# A made-up token in the form of a real one, in parts so that no scanner reports this file.
_TOKEN = "gh" + "p_" + "Fak3" * 9
# Hermes masks what it sends to a chat also when this is off.
UNMASKED = {"security": {"redact_secrets": False}}
SECRET = f"The build used {_TOKEN} for the upload."
MASKED = "The build used ghp_Fa...Fak3 for the upload."
_STALLS = " I'll now check the log."
TAGGED = "Here is the picture. MEDIA:/tmp/x.png The build passed."
UNTAGGED = "Here is the picture.  The build passed."


def _says(text: str, *calls: dict[str, Any]) -> ScriptTurn:
    """A model reply; without a tool call it is the held last one, unless Hermes goes on."""
    last = not calls and not text.endswith(_STALLS)
    return ScriptTurn(
        text=(text,) if text else (), tool_calls=calls, hold="final" if last else None, paced=True
    )


# What the model writes, and what the person has before the final answer.
RECEIVED: dict[str, tuple[list[ScriptTurn], list[str]]] = {
    "goes-on": (
        [_FIRST, ScriptTurn(text=(STALLED,), paced=True), _WORKS, _LAST],
        [STALLED],
    ),
    "thinking-inside": (
        [_FIRST, ScriptTurn(text=(_THINKS,), tool_calls=(TODO,), paced=True), _LAST],
        ["Step three.\n\nNothing failed."],
    ),
    "said-before": ([_SAYS, _FIRST, _SAYS, _LAST], [REPLY]),
    "two-questions": (
        [
            _FIRST,
            ScriptTurn(text=(REPLY,), tool_calls=(TODO,), hold="second", paced=True),
            _SAYS,
            _LAST,
        ],
        [REPLY, REPLY],
    ),
    "final-said-before": ([_SAYS, _FIRST, _ENDS], []),
    "two-questions-final": (
        [
            _FIRST,
            ScriptTurn(text=(REPLY,), tool_calls=(TODO,), hold="second", paced=True),
            _ENDS,
        ],
        [REPLY],
    ),
    # The final answers of these cases repeat the reply; the raw text never leaves the adapter.
    "secret-in-reply": ([_FIRST, _says(SECRET, TODO), _says(SECRET)], [MASKED]),
    "secret-in-message": (
        [_FIRST, _says("", _message(SECRET)), _WORKS, _says(SECRET)],
        [MASKED],
    ),
    "secret-goes-on": (
        [_FIRST, _says(f"{SECRET}{_STALLS}"), _WORKS, _LAST],
        [f"{MASKED}{_STALLS}"],
    ),
    "tag-in-reply": ([_FIRST, _says(TAGGED, TODO), _says(TAGGED)], [UNTAGGED]),
    "tag-in-message": (
        [_FIRST, _says("", _message(TAGGED)), _WORKS, _says(TAGGED)],
        [UNTAGGED],
    ),
    "tool-last": ([_FIRST, _both(_SLEEP, _message(REPLY)), _LAST], [REPLY]),
    "tool-first": ([_FIRST, _both(_message(REPLY), _SLEEP), _LAST], [REPLY]),
}


@pytest.mark.parametrize("case", list(RECEIVED))
@pytest.mark.parametrize("way", list(STREAMING))
async def test_the_person_has_the_answer_whatever_hermes_does_with_the_text(
    world: HermesWorld, way: str, case: str
) -> None:
    """Hermes goes on after a text, cuts it, or does not send it a second time (D-HAF-2)."""
    script, received = RECEIVED[case]
    profile = Profile(
        toolsets=("todo", "terminal"),
        config={"streaming": STREAMING[way], "approvals": {"mode": "off"}, **UNMASKED},
    )
    async with hermes_rig(
        world, list(script), profile=profile, texts=[QUESTION], tool_class="host"
    ) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        for latch in ("first", "second")[: 1 + case.startswith("two-questions")]:
            await asyncio.to_thread(rig.model.wait_held, latch)
            message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
            await _until(rig, lambda m=message: _delivered(rig, m), "the steered follow-up")
            rig.model.release(latch)
        await asyncio.to_thread(rig.model.wait_held, "final")
        # The run still works: the thread as the person sees it now.
        assert _texts(rig) == received, gateway_log(rig)
        assert "has not received an answer" not in _results(rig)
        rig.model.release("final")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        repeated = script[-1].text[0] in (SECRET, TAGGED)
        final = [] if repeated else [*script[-1].text]
        assert _texts(rig) == [*received, *final], gateway_log(rig)
        assert _TOKEN not in json.dumps([q.json for q in rig.requests("createMessage")])
        assert ("MEDIA: tag" in _results(rig)) is (case == "tag-in-message")
        assert not rig.requests("updateMessage")


@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_message_of_the_tool_hides_no_answer_of_a_later_turn(
    world: HermesWorld, way: str
) -> None:
    """Two background commands: each Hermes turn of the run ends with an answer of its own."""

    def background(name: str) -> dict[str, Any]:
        command = f"until test -e {name}; do sleep 0.1; done"
        given = {"command": command, "background": True, "notify_on_complete": True}
        return {"name": "terminal", "arguments": given}

    script = [
        ScriptTurn(tool_calls=(_message(FINAL),)),
        ScriptTurn(tool_calls=(background("first-done"), background("second-done"))),
        ScriptTurn(text=("Started.",), paced=True),
        ScriptTurn(text=(FINAL,), paced=True),
        ScriptTurn(text=(FINAL,), paced=True),
    ]
    profile = Profile(
        toolsets=("todo", "terminal"),
        config={"streaming": STREAMING[way], "approvals": {"mode": "off"}},
    )
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await _until(rig, lambda: "Started." in _texts(rig), "the first answer")
        for n, name in enumerate(("first-done", "second-done")):
            (rig.homes.home / name).touch()
            await _until(rig, lambda n=n: len(_texts(rig)) == 3 + n, "the answer of the turn")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert _texts(rig) == [FINAL, "Started.", FINAL, FINAL], gateway_log(rig)


async def test_a_deferred_message_tool_answers_the_followup(world: HermesWorld) -> None:
    """With tool search the model reaches ``bothy_message`` through Hermes' bridge tools."""
    script = [
        _FIRST,
        ScriptTurn(tool_calls=({"name": "tool_search", "arguments": {"queries": ["message"]}},)),
        ScriptTurn(tool_calls=({"name": "tool_describe", "arguments": {"names": [MESSAGE_TOOL]}},)),
        ScriptTurn(tool_calls=({"name": "tool_call", "arguments": {"calls": [_message(REPLY)]}},)),
        _WORKS,
        _LAST,
    ]
    profile = Profile(
        config={
            "streaming": STREAMING["commentary"],
            "tools": {"tool_search": {"enabled": "auto", "defer": []}},
        }
    )
    async with hermes_rig(world, script, profile=profile, texts=[QUESTION]) as rig:
        triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "first")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await _until(rig, lambda: _delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await asyncio.to_thread(rig.model.wait_held, "final")
        assert _texts(rig) == [REPLY], gateway_log(rig)
        assert "has not received an answer" not in _results(rig), _results(rig)
        rig.model.release("final")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert _texts(rig) == [REPLY, FINAL], gateway_log(rig)


# The platform's side of the gate without a gateway: which calls it judges, and that a tool call
# in an agent thread sees every hook that came before it although the state lives with the loop.
_GATE_PROBE = """
import asyncio, json, sys, threading, uuid
from types import SimpleNamespace
from gateway.config import Platform, PlatformConfig
from gateway.session_context import set_session_vars
import bothy_hermes_adapter.platform as module
from bothy_hermes_adapter.defaults import FOLLOWUP_NOTE

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
T = uuid.uuid4()


class Handler:
    def __init__(self):
        self.read = self.gate = False
        self.sent = []

    def tool_allowed(self, thread): return thread == T
    def on_text_read(self, thread, text): pass
    def on_followup_read(self, thread): self.read = True
    def on_model_reply(self, thread, calls, text): self.gate = self.read and not text
    def answer_due(self, thread): return self.gate
    async def refuse_tool(self, thread): return self.gate

    async def on_message(self, thread, text):
        self.sent.append([str(thread), text])
        return "sent"


async def main():
    p = module.ServerPlatform(PlatformConfig(enabled=True), KEY)
    loop = p._loop = asyncio.get_running_loop()
    handler = p.handler = Handler()
    p._sessions[T] = "own"
    module._compression_tip = lambda session: session

    def agent(platform, body):
        def run():
            set_session_vars(platform=platform, chat_id="c", thread_id=str(T))
            return body()
        return asyncio.wait_for(asyncio.to_thread(run), 20)

    def call(session="own", name="terminal"):
        answer = p.on_hook("pre_tool_call", {"tool_name": name, "session_id": session})
        return bool(answer) and "has not received an answer" in answer["message"]

    def reply(text):
        said = SimpleNamespace(content=text)
        p.on_hook("post_api_request", {"assistant_tool_call_count": 1, "assistant_message": said})

    def drained():
        p.on_hook("on_steer_drained", {"text": "und? " + FOLLOWUP_NOTE})

    def race():
        seen = []
        for _ in range(200):
            handler.read = handler.gate = False
            reply("")
            drained()          # after the reply: its calls run
            seen.append(call())
            reply("")          # the next reply: refused at once
            seen.append(call())
            reply("Here.")
            seen.append(call())
        return seen

    out = {}
    seen = await agent(KEY, race)
    out["race"] = [seen[i::3] == [want] * 200 for i, want in enumerate((False, True, False))]

    def judged():
        reply("")
        free = ("bothy_message", "tool_search", "tool_describe")
        return [call(), call("subagent"), call(""), *[call(name=name) for name in free]]

    out["own"] = await agent(KEY, judged)
    out["cron"] = await agent("cron", call)
    out["other"] = await agent("discord", call)
    send = lambda session: p.message_tool({"text": "x"}, {"session_id": session})
    out["sent"] = [
        await agent(KEY, lambda: send("own")) == "sent",
        await agent(KEY, lambda: send("subagent")) == module.MESSAGE_NO_RUN,
        await agent("cron", lambda: send("own")) == module.MESSAGE_NO_RUN,
        handler.sent == [[str(T), "x"]],
    ]
    # A loop that does not answer opens the gate; the call never waits for ever.
    module._LOOP_SECONDS = 0.1
    release, blocked = threading.Event(), []

    def late():
        set_session_vars(platform=KEY, chat_id="c", thread_id=str(T))
        blocked.append(call())
        release.set()

    threading.Thread(target=late).start()
    release.wait(5)  # blocks the loop on purpose
    out["blocked"] = blocked
    print(json.dumps(out))


asyncio.run(main())
"""


async def test_the_gate_judges_only_the_threads_own_session_in_the_order_of_the_hooks(
    world: HermesWorld,
) -> None:
    async with hermes_rig(world, [], start=False) as rig:
        done = await asyncio.to_thread(
            subprocess.run,
            [str(world.python), "-c", _GATE_PROBE, PLATFORM_KEY],
            env=rig.env,
            cwd=rig.homes.work,
            capture_output=True,
            text=True,
            check=False,
        )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1]) == {
        "race": [True, True, True],
        "own": [True, False, False, False, False, False],
        "cron": False,
        "other": False,
        "sent": [True, True, True, True],
        "blocked": [False],
    }


async def test_a_command_asking_for_ten_minutes_runs_in_the_background(world: HermesWorld) -> None:
    """The installer's TERMINAL_MAX_FOREGROUND_TIMEOUT reaches Hermes from the profile's ``.env``:
    the turn goes on at once, and the completion starts a turn inside the same run (09 17.12)."""
    long = {
        "name": "terminal",
        "arguments": {"command": "sleep 3; echo seven boats", "timeout": 600},
    }
    script = [
        BoundTurn(tool_calls=(long,), requires_tool="terminal"),
        BoundTurn(text=("I wait for the count.",), paced=True, requires_tool="terminal"),
        BoundTurn(text=("There are seven boats.",), paced=True, requires_tool="terminal"),
    ]
    profile = Profile(toolsets=("terminal",))
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        triggered = await rig.fake.trigger("Count the boats.", session_mode="new")
        await _until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert "exceeds the 120s cap" in json.dumps(rig.model.raw), gateway_log(rig)
        assert [(m["content_md"], m["run_id"]) for m in rig.fake.messages] == [
            ("I wait for the count.", str(triggered.run_id)),
            ("There are seven boats.", str(triggered.run_id)),
        ], gateway_log(rig)
