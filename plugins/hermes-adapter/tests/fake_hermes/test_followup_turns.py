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
from followup_kit import (
    FINAL,
    FIRST,
    LAST,
    PROGRESS,
    QUESTION,
    REPLY,
    STREAMING,
    TODO,
    WORKS,
    WRITING,
    delivered,
    message_call,
    results,
    terminal,
    texts,
    until,
)
from hermes_harness.fake_model import ScriptTurn

from bothy_hermes_adapter.defaults import FOLLOWUP_NOTE, MESSAGE_TOOL

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_followup_during_a_held_tool_call_is_answered_before_the_final_answer(
    rig: HermesRig,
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
    rig.play(script)
    work = rig.homes.home
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await until(rig, (work / "build-runs").exists, "the running command")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    assert texts(rig) == []
    (work / "build-done").touch()
    await asyncio.to_thread(rig.model.wait_held, "final")
    # The answer is there while the run still works, and nothing else is.
    await until(rig, lambda: texts(rig), "the answer to the follow-up")
    assert texts(rig) == [REPLY], gateway_log(rig)
    assert not rig.finished(triggered.run_id)
    rig.model.release("final")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [REPLY, FINAL], gateway_log(rig)
    assert {m["run_id"] for m in rig.fake.messages} == {str(triggered.run_id)}
    assert not rig.requests("updateMessage")
    # The model read the person's text unchanged, with the note behind it.
    bodies = json.dumps(rig.model.raw)
    assert json.dumps(f"{QUESTION}\n\n{FOLLOWUP_NOTE}")[1:-1] in bodies


@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_followup_during_a_turn_hermes_started_itself_is_answered_in_it(
    rig: HermesRig,
) -> None:
    """A finished background command makes Hermes go on by itself, and that work takes long."""

    def background(name: str) -> dict[str, Any]:
        command = f"until test -e {name}; do sleep 0.1; done"
        given = {"command": command, "background": True, "notify_on_complete": True}
        return {"name": "terminal", "arguments": given}

    held = "touch own-runs; until test -e own-build; do sleep 0.1; done"
    script = [
        ScriptTurn(tool_calls=(background("own-first"), background("own-second"))),
        ScriptTurn(text=("Started.",), paced=True),
        ScriptTurn(tool_calls=({"name": "terminal", "arguments": {"command": held}},)),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
        ScriptTurn(text=("All done.",), paced=True),
    ]
    rig.play(script)
    work = rig.homes.home
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await until(rig, lambda: texts(rig), "the first answer")
    (work / "own-first").touch()
    await until(rig, (work / "own-runs").exists, "the command of Hermes' own turn")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    (work / "own-build").touch()
    await asyncio.to_thread(rig.model.wait_held, "final")
    await until(rig, lambda: len(texts(rig)) == 2, "the answer to the follow-up")
    assert texts(rig) == ["Started.", REPLY], gateway_log(rig)
    assert not rig.finished(triggered.run_id)
    rig.model.release("final")
    # Answered and read: absorbed at the end of that turn, while other work holds the run.
    await until(
        rig,
        lambda: rig.fake.followup_state(triggered.run_id, message) == "absorbed",
        "the absorbed follow-up",
    )
    await until(rig, lambda: len(texts(rig)) == 3, "the final answer of the turn")
    assert not rig.finished(triggered.run_id)
    (work / "own-second").touch()
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == ["Started.", REPLY, FINAL, "All done."], gateway_log(rig)


@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_followup_during_the_final_answer_is_answered_in_its_own_turn(
    rig: HermesRig,
) -> None:
    """No tool batch takes the steer: Hermes makes it the user message of a next turn."""
    script = [
        ScriptTurn(text=(FINAL,), hold="answer", paced=True),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=(PROGRESS,), tool_calls=(TODO,), paced=True),
        ScriptTurn(text=("Report done.",), paced=True),
    ]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await asyncio.to_thread(rig.model.wait_held, "answer")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    rig.model.release("answer")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert texts(rig) == [FINAL, REPLY, "Report done."], gateway_log(rig)


@pytest.mark.parametrize("ignored", [1, 4], ids=["answers", "never-answers"])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_reply_that_leaves_the_person_without_an_answer_runs_no_tool(
    rig: HermesRig, ignored: int
) -> None:
    """Seen in operation: the reply after a follow-up had an empty text and tool calls."""
    marks = [terminal(f"touch call-{ignored}-{n}") for n in range(ignored)]
    # Two calls in one reply count once.
    script = [
        ScriptTurn(tool_calls=(TODO,), hold="first"),
        *[ScriptTurn(tool_calls=(mark, TODO)) for mark in marks],
        ScriptTurn(text=(REPLY,), tool_calls=(terminal(f"touch call-{ignored}-last"),), paced=True),
        ScriptTurn(text=(FINAL,), hold="final", paced=True),
    ]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await asyncio.to_thread(rig.model.wait_held, "first")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    rig.model.release("first")
    await asyncio.to_thread(rig.model.wait_held, "final")
    await until(rig, lambda: texts(rig), "the answer to the follow-up")
    assert texts(rig) == [REPLY], gateway_log(rig)
    ran = {path.name for path in rig.homes.root.rglob(f"call-{ignored}-*")}
    # Three replies are refused at most, and nothing of a refused call happened.
    late = {"call-4-3"} if ignored == 4 else set()
    assert ran == late | {f"call-{ignored}-last"}, gateway_log(rig)
    assert "has not received an answer" in results(rig)
    rig.model.release("final")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [REPLY, FINAL], gateway_log(rig)


@pytest.mark.parametrize("announced", [True, False], ids=["announced", "at-once"])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_finished_answer_arrives_while_the_run_goes_on(
    rig: HermesRig, announced: bool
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
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await asyncio.to_thread(rig.model.wait_held, "first")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    rig.model.release("first")
    await asyncio.to_thread(rig.model.wait_held, "final")
    expected = [REPLY] * announced + [f"{summary} dev"]
    assert texts(rig) == expected, gateway_log(rig)
    assert not rig.finished(triggered.run_id)
    assert "has not received an answer" not in results(rig)
    rig.model.release("final")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert texts(rig) == [*expected, FINAL], gateway_log(rig)
    assert {m["run_id"] for m in rig.fake.messages} == {str(triggered.run_id)}


@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_message_of_the_tool_hides_no_answer_of_a_later_turn(rig: HermesRig) -> None:
    """Two background commands: each Hermes turn of the run ends with an answer of its own."""

    def background(name: str) -> dict[str, Any]:
        command = f"until test -e {name}; do sleep 0.1; done"
        given = {"command": command, "background": True, "notify_on_complete": True}
        return {"name": "terminal", "arguments": given}

    script = [
        ScriptTurn(tool_calls=(message_call(FINAL),)),
        ScriptTurn(tool_calls=(background("first-done"), background("second-done"))),
        ScriptTurn(text=("Started.",), paced=True),
        ScriptTurn(text=(FINAL,), paced=True),
        ScriptTurn(text=(FINAL,), paced=True),
    ]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await until(rig, lambda: "Started." in texts(rig), "the first answer")
    for n, name in enumerate(("first-done", "second-done")):
        (rig.homes.home / name).touch()
        await until(rig, lambda n=n: len(texts(rig)) == 3 + n, "the answer of the turn")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert texts(rig) == [FINAL, "Started.", FINAL, FINAL], gateway_log(rig)


async def test_a_deferred_message_tool_answers_the_followup(world: HermesWorld) -> None:
    """With tool search the model reaches ``bothy_message`` through Hermes' bridge tools."""
    script = [
        FIRST,
        ScriptTurn(tool_calls=({"name": "tool_search", "arguments": {"queries": ["message"]}},)),
        ScriptTurn(tool_calls=({"name": "tool_describe", "arguments": {"names": [MESSAGE_TOOL]}},)),
        ScriptTurn(
            tool_calls=({"name": "tool_call", "arguments": {"calls": [message_call(REPLY)]}},)
        ),
        WORKS,
        LAST,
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
        await until(rig, lambda: delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await asyncio.to_thread(rig.model.wait_held, "final")
        assert texts(rig) == [REPLY], gateway_log(rig)
        assert "has not received an answer" not in results(rig), results(rig)
        rig.model.release("final")
        await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert texts(rig) == [REPLY, FINAL], gateway_log(rig)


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
    def on_followup_read(self, thread, opens=False): self.read = True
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
        await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert "exceeds the 120s cap" in json.dumps(rig.model.raw), gateway_log(rig)
        assert [(m["content_md"], m["run_id"]) for m in rig.fake.messages] == [
            ("I wait for the count.", str(triggered.run_id)),
            ("There are seven boats.", str(triggered.run_id)),
        ], gateway_log(rig)
