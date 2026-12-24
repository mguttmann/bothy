# SPDX-License-Identifier: Apache-2.0
"""Background work of the pinned Hermes through the adapter (09 17.12, R-AG-44).

The pinned version runs every top-level ``delegate_task`` in the background and starts a turn of
its own with the result, past the platform's ``handle_message``. These scenarios hold that the
run covers that work: it stays running with a ``subagent`` step, the result turn runs inside it,
and stop interrupts the delegation, whose late result starts no turn.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import sqlite3
from typing import Any

import pytest
from fake_hermes_kit import (
    BoundTurn,
    HermesRig,
    HermesWorld,
    Profile,
    _start_gateway,
    gateway_log,
    hermes_rig,
    new_environment,
)
from hermes_harness.fake_model import ScriptTurn

from bothy_hermes_adapter.handler import TOOL_REFUSED

pytestmark = pytest.mark.anyio

GOAL = "Count the boats on the lake."
DELEGATE = {"name": "delegate_task", "arguments": {"tasks": [{"goal": GOAL, "context": "none"}]}}
TODO = {
    "name": "todo_list",
    "arguments": {"todos": [{"content": "Report", "id": "1", "status": "pending"}]},
}
STARTED = "Started a team."
RESULT = "The team counted seven boats."
PROFILE = Profile(toolsets=("todo", "delegation", "terminal"))


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _steps(rig: HermesRig, run_id: Any, kind: str) -> list[dict[str, Any]]:
    return [s for s in rig.fake.run(run_id)["steps"].values() if s["kind"] == kind]


def _hermes_log(rig: HermesRig) -> str:
    logs = rig.home / "logs"
    if not logs.exists():
        return ""
    return "\n".join(
        p.read_text(encoding="utf-8", errors="replace") for p in sorted(logs.glob("*.log"))
    )


async def test_delegation_keeps_the_run_and_its_result_turn_runs_inside(
    world: HermesWorld,
) -> None:
    script = [
        BoundTurn(tool_calls=(DELEGATE,), requires_tool="delegate_task"),
        BoundTurn(text=(STARTED,), paced=True, requires_tool="delegate_task"),
        BoundTurn(text=("Seven boats.",), hold="child", without_tool="delegate_task"),
        BoundTurn(tool_calls=(TODO,), requires_tool="delegate_task"),
        BoundTurn(text=(RESULT,), paced=True, requires_tool="delegate_task"),
    ]
    async with hermes_rig(world, script, profile=PROFILE, tool_class="host") as rig:
        triggered = await rig.fake.trigger("Count the boats with a team.", session_mode="new")
        try:
            await rig.until(lambda: rig.fake.messages, "the first answer")
            await asyncio.to_thread(rig.model.wait_held, "child")
            await rig.until(lambda: _steps(rig, triggered.run_id, "subagent"), "the subagent step")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        # The turn has ended, the subagent works: the run stays open with its step.
        assert rig.fake.run_state(triggered.run_id).state == "running", gateway_log(rig)
        [step] = _steps(rig, triggered.run_id, "subagent")
        assert (step["title"], step["status"]) == (GOAL, "running")
        rig.model.release("child")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        view = rig.fake.run_state(triggered.run_id)
        assert view.state == "completed", gateway_log(rig)
        # The result turn ran inside the run: its answer is a message of the run.
        assert [(m["content_md"], m["run_id"]) for m in rig.fake.messages] == [
            (STARTED, str(triggered.run_id)),
            (RESULT, str(triggered.run_id)),
        ], gateway_log(rig)
        [step] = _steps(rig, triggered.run_id, "subagent")
        assert step["status"] == "completed"
        # Its tool call ran (the run was open) and is a step of the run.
        assert TOOL_REFUSED not in str(rig.model_requests())
        assert len(_steps(rig, triggered.run_id, "tool_call")) >= 2


async def test_clicked_card_then_delegation_keeps_the_run_and_ends_with_costs(
    world: HermesWorld,
) -> None:
    """A card answered by a click, then a delegation: the run holds the work (AUD-HA1/1).

    The SDK ends a resumed run ``completed`` without costs as soon as the handler of the click
    returns, so that handler waits for the run's own end; the platform reads Hermes' registries
    in a worker thread, which gave the SDK that chance before.
    """
    clarify = {
        "name": "clarify",
        "arguments": {"questions": [{"question": "Which lake?", "choices": ["North", "South"]}]},
    }
    script = [
        BoundTurn(tool_calls=(clarify,), requires_tool="delegate_task"),
        BoundTurn(tool_calls=(DELEGATE,), requires_tool="delegate_task"),
        BoundTurn(text=(STARTED,), paced=True, requires_tool="delegate_task"),
        BoundTurn(text=("Seven boats.",), hold="child", without_tool="delegate_task"),
        BoundTurn(tool_calls=(TODO,), requires_tool="delegate_task"),
        BoundTurn(text=(RESULT,), paced=True, requires_tool="delegate_task"),
    ]
    profile = Profile(toolsets=("todo", "delegation", "clarify"))
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        fake = rig.fake
        fake.enable_costs()
        triggered = await fake.trigger("Count the boats with a team.", session_mode="new")
        run_id = triggered.run_id
        try:
            await rig.until(lambda: fake.run_state(run_id).state == "waiting_input", "the card")
            card = next(m for m in fake.messages if m["kind"] == "card")
            assert await fake.click(run_id, card["components"][0]["custom_id"]) is not None
            await rig.until(
                lambda: any(m["content_md"] == STARTED for m in fake.messages), "the first answer"
            )
            await asyncio.to_thread(rig.model.wait_held, "child")
            await rig.until(
                lambda: _steps(rig, run_id, "subagent") or rig.finished(run_id),
                "the subagent step",
            )
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        # The click resumed the run and its turn has ended; the subagent works: the run stays.
        assert fake.run_state(run_id).state == "running", gateway_log(rig)
        assert rig.requests("finishRun") == []
        rig.model.release("child")
        try:
            await rig.until(lambda: rig.finished(run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert fake.run_state(run_id).state == "completed", gateway_log(rig)
        [finish] = [q.json for q in rig.requests("finishRun")]
        assert finish["state"] == "completed"
        assert finish["costs"]
        assert finish["metrics"]["tokens_in"] > 0
        texts = [(m["content_md"], m["run_id"]) for m in fake.messages if m["kind"] == "text"]
        assert texts == [(STARTED, str(run_id)), (RESULT, str(run_id))], gateway_log(rig)
        assert [s["status"] for s in _steps(rig, run_id, "subagent")] == ["completed"]


async def test_stop_interrupts_the_delegation_and_its_late_result_starts_no_turn(
    world: HermesWorld,
) -> None:
    """17.12 points 6 and 7: stop interrupts the delegation, and its late result wakes nobody.

    Since ``v1.0.5`` (upstream 32609941d7, "retain late outcomes without promising retries or
    waking a stopped session") Hermes records the outcome of a delegation a session stop
    interrupted with the delivery ``dropped`` and starts no turn with it; before, it ran a turn
    without a run whose tool call ``pre_tool_call`` refused (D-HERMES-V1-9).
    """
    script = [
        BoundTurn(tool_calls=(DELEGATE,), requires_tool="delegate_task"),
        BoundTurn(text=(STARTED,), paced=True, requires_tool="delegate_task"),
        BoundTurn(text=("Partial count.",), hold="child", without_tool="delegate_task"),
    ]
    async with hermes_rig(world, script, profile=PROFILE, tool_class="host") as rig:
        triggered = await rig.fake.trigger("Count the boats with a team.", session_mode="new")
        try:
            await asyncio.to_thread(rig.model.wait_held, "child")
            await rig.until(lambda: _steps(rig, triggered.run_id, "subagent"), "the subagent step")
            await rig.fake.cancel(triggered.run_id)
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        view = rig.fake.run_state(triggered.run_id)
        assert (view.state, view.state_reason) == ("cancelled", "user_cancelled")
        await rig.until(
            lambda: "Interrupted 1 async delegation" in _hermes_log(rig),
            "the interrupt of the delegation",
        )
        rig.model.release("child")
        # Hermes records the interrupted unit's outcome and withholds it: no turn follows.
        try:
            await rig.until(
                lambda: _delegations(rig) and all(d[0] != "running" for d in _delegations(rig)),
                "the recorded outcome of the delegation",
            )
        except AssertionError:
            raise AssertionError(gateway_log(rig) + _hermes_log(rig)[-6000:]) from None
        assert [d[1] for d in _delegations(rig)] == ["dropped"], _delegations(rig)
        assert [(m["content_md"], m["run_id"]) for m in rig.fake.messages] == [
            (STARTED, str(triggered.run_id))
        ], gateway_log(rig)
        # The parent asked the model twice (the delegation, its answer), never with the result.
        parent = [r for r in rig.model_requests() if "delegate_task" in (r.get("tools") or [])]
        assert len(parent) == 2, rig.model_requests()


def _delegations(rig: HermesRig) -> list[tuple[str, str]]:
    """``(state, delivery_state)`` of each async delegation in Hermes' own store."""
    db = rig.home / "state.db"
    if not db.exists():
        return []
    try:
        with contextlib.closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True)) as conn:
            rows = conn.execute("SELECT state, delivery_state FROM async_delegations").fetchall()
    except sqlite3.OperationalError:  # busy or not created yet: look again
        return []
    return [(str(state), str(delivery)) for state, delivery in rows]


async def test_background_process_is_a_job_of_the_run(world: HermesWorld) -> None:
    sleep = {"name": "terminal", "arguments": {"command": "sleep 3", "background": True}}
    script = [
        ScriptTurn(tool_calls=(sleep,)),
        ScriptTurn(text=("The job runs.",), paced=True),
    ]
    async with hermes_rig(world, script, profile=PROFILE, tool_class="host") as rig:
        triggered = await rig.fake.trigger("Start the job.", session_mode="new")
        try:
            await rig.until(lambda: _steps(rig, triggered.run_id, "background_job"), "the job step")
            assert rig.fake.run_state(triggered.run_id).state == "running"
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        [step] = _steps(rig, triggered.run_id, "background_job")
        assert (step["title"], step["status"]) == ("sleep 3", "completed")
        assert [m["run_id"] for m in rig.fake.messages] == [str(triggered.run_id)]


async def test_a_detached_job_that_registers_is_a_job_of_the_run(world: HermesWorld) -> None:
    """09 17.12 point 8: a job a tool call detaches registers itself and holds the run.

    The ``terminal`` call starts a supervisor in a new session (its launcher exits at once, so
    Hermes' registry never sees it) and registers it with the helper, taking the thread and the
    profile home from the shell Hermes gives the tool. The helper runs through the plugin's
    starter in an environment without the adapter's additions, as in a durable install.
    """
    # The job lives long enough for the starter to import the adapter on a loaded machine (seen
    # taking more than four seconds), so the register call finds it running.
    launch = (
        "import subprocess, sys; p = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(20)'], start_new_session=True, stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print(p.pid)"
    )
    python = world.python
    command = (
        f'SUP=$({python} -c "{launch}") && '
        f'{python} "$HERMES_HOME/plugins/bothy/run.py" job register '
        '--profile-home "$HERMES_HOME" --thread "$HERMES_SESSION_THREAD_ID" --pid "$SUP" '
        '--title "Detached sleep"'
    )
    start = {"name": "terminal", "arguments": {"command": command}}
    script = [
        ScriptTurn(tool_calls=(start,)),
        ScriptTurn(text=("The job runs.",), paced=True),
    ]
    # No approval card for the shell command: the scenario is about the job, not the approval.
    profile = Profile(toolsets=PROFILE.toolsets, config={"approvals": {"mode": "off"}})
    async with hermes_rig(world, script, profile=profile, tool_class="host", start=False) as rig:
        with new_environment(world):
            await _start_gateway(rig)
            await _detached_job_holds_the_run(rig)


async def _detached_job_holds_the_run(rig: HermesRig) -> None:
    triggered = await rig.fake.trigger("Start the long job.", session_mode="new")
    try:
        await rig.until(lambda: _steps(rig, triggered.run_id, "background_job"), "the job step")
        assert rig.fake.run_state(triggered.run_id).state == "running"
        [step] = _steps(rig, triggered.run_id, "background_job")
        assert (step["name"], step["title"]) == ("external_job", "Detached sleep")
        await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
    except AssertionError:
        raise AssertionError(gateway_log(rig) + _hermes_log(rig)[-6000:]) from None
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    [step] = _steps(rig, triggered.run_id, "background_job")
    assert step["status"] == "completed"
    assert [m["run_id"] for m in rig.fake.messages] == [str(triggered.run_id)]


async def test_two_delegated_commands_each_get_their_own_approval(world: HermesWorld) -> None:
    """Both cards are open at once; each answer reaches its command (HERMES-PIN-064c0c9df2d1).

    The shell computes the printed number, so it appears only when the command ran.
    """

    def remove(name: str, number: int) -> dict[str, Any]:
        command = f"rm -r /tmp/bothy-probe-{name}; echo ran-$(({number} * 111))"
        return {"name": "terminal", "arguments": {"command": command}}

    goals = [{"goal": f"Remove the {n} probe folder", "context": "none"} for n in ("one", "two")]
    delegate = {"name": "delegate_task", "arguments": {"tasks": goals}}
    script = [
        BoundTurn(tool_calls=(delegate,), requires_tool="delegate_task"),
        BoundTurn(text=(STARTED,), requires_tool="delegate_task"),
        BoundTurn(tool_calls=(remove("one", 3),), without_tool="delegate_task"),
        BoundTurn(tool_calls=(remove("two", 7),), without_tool="delegate_task"),
        BoundTurn(text=("Removed.",), without_tool="delegate_task"),
        BoundTurn(text=("Removed.",), without_tool="delegate_task"),
        BoundTurn(text=(RESULT,), requires_tool="delegate_task"),
        BoundTurn(text=(RESULT,), requires_tool="delegate_task"),
    ]
    async with hermes_rig(world, script, profile=PROFILE, tool_class="host") as rig:
        fake = rig.fake
        run_id = (await fake.trigger("Clean both.")).run_id

        def shown() -> list[dict[str, Any]]:
            return [m for m in fake.messages if m["kind"] == "card"]

        await rig.until(lambda: len(shown()) == 2, "both cards")
        await rig.until(lambda: fake.run_state(run_id).state == "waiting_input", "the wait")
        for card, choice in zip(shown(), ("once", "deny"), strict=True):
            await rig.until(lambda: fake.run_state(run_id).state == "waiting_input", "the wait")
            ids = [str(c["custom_id"]) for c in card["components"]]
            clicked = await fake.click(run_id, next(i for i in ids if i.endswith(f":{choice}")))
            # A second answer before the adapter took up the first replaces its token (09 4.5).
            assert clicked is not None
            answer = fake.world.interactions[clicked]
            await rig.until(lambda a=answer: a["state"] == "acknowledged", "the answer")
        allowed, denied = (
            ("333", "777") if "probe-one" in shown()[0]["content_md"] else ("777", "333")
        )
        await rig.until(lambda: rig.finished(run_id), "the end of the run")
        assert fake.run_state(run_id).state == "completed", gateway_log(rig)
        bodies = json.dumps(list(rig.model.raw))
        assert f"ran-{allowed}" in bodies, gateway_log(rig)
        assert f"ran-{denied}" not in bodies, gateway_log(rig)
        assert "timed out without user response" not in bodies
