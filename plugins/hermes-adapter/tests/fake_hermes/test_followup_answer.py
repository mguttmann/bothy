# SPDX-License-Identifier: Apache-2.0
"""A person who writes during a turn of the pinned Hermes gets an answer while it works.

FIX-HERMES-ANSWER-FIRST: the follow-up reaches the model with the adapter's note, the text of the
next model reply becomes one message of the run, and a long foreground command goes to the
background, so the person waits for no long command.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from fake_hermes_kit import BoundTurn, HermesRig, HermesWorld, Profile, gateway_log, hermes_rig
from hermes_harness.fake_model import ScriptTurn

from bothy_hermes_adapter.defaults import FOLLOWUP_NOTE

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
