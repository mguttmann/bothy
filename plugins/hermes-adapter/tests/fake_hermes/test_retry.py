# SPDX-License-Identifier: Apache-2.0
"""Retry of a failed or cancelled run: a turn of its own in Hermes (FIX-hermes-retry-turn).

``retryRun`` (09 5.7) opens a new run for the same triggering message. Hermes admits an event once
per message ID and session for good, so an event with the ID of the first run's was taken as a
redelivery: no turn ran, and the run answered that the conversation is paused.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sqlite3
from typing import Any

import pytest
from fake_hermes_kit import (
    PLATFORM_KEY,
    HermesRig,
    HermesWorld,
    _start_gateway,
    gateway_log,
    hermes_rig,
    retry_run,
)
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

STOPPED = "Answer of the stopped turn."
ANSWER = "Answer of the retry."
AGAIN = "Answer of the second retry."
FOLLOW_UP = "Also bring the red tent."
SECOND_TURN = "Answer of a turn that must not run."


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _end(rig: HermesRig, run_id: Any) -> None:
    try:
        await rig.until(lambda: rig.finished(run_id), "the end of the run")
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


def _answers(rig: HermesRig, run_id: Any) -> list[dict[str, Any]]:
    return [m for m in rig.fake.messages if m.get("run_id") == str(run_id)]


def _turns(rig: HermesRig) -> int:
    return len(rig.model_requests(scripted=True))


async def _held(rig: HermesRig, name: str, turns: int) -> None:
    await rig.until(lambda: _turns(rig) == turns, f"model request {turns}")
    await asyncio.to_thread(rig.model.wait_held, name)


def _deliveries(rig: HermesRig, run_id: Any) -> int:
    """How often the adapter's inbox saw the run's ``agent.invocation``."""
    path = rig.home / PLATFORM_KEY / "inbox.sqlite3"
    with contextlib.closing(sqlite3.connect(path)) as conn:
        row = conn.execute(
            "SELECT deliveries FROM inbox WHERE type = 'agent.invocation' AND run_id = ?",
            (str(run_id),),
        ).fetchone()
    return 0 if row is None else int(row[0])


def _admitted(rig: HermesRig, message_id: Any) -> bool:
    """Whether Hermes stored an event with this message ID."""
    with contextlib.closing(sqlite3.connect(rig.home / "state.db")) as conn:
        row = conn.execute(
            "SELECT 1 FROM session_admissions WHERE request_id = ?", (str(message_id),)
        ).fetchone()
    return row is not None


async def _kill(rig: HermesRig) -> None:
    assert rig.gateway is not None
    assert rig.gateway.pgid is not None
    os.killpg(rig.gateway.pgid, signal.SIGKILL)
    # macOS answers a later killpg on a group of exited members with EPERM.
    with contextlib.suppress(PermissionError):
        rig.gateway.stop()


async def _deliver_all_again(rig: HermesRig) -> None:
    """The server restarts and has lost every acknowledgement of the adapter."""
    (consumer,) = rig.fake.hub.cursors
    await rig.fake.restart(consumer, 0)


async def test_retry_runs_a_turn_and_a_redelivery_does_not(world: HermesWorld) -> None:
    """Every retry of a stopped run runs one turn and shows its answer.

    The invocation of a running retry delivered again, on a new connection and after a crash of
    Hermes, runs nothing: only a new run is a new turn.
    """
    script = [
        ScriptTurn(text=(STOPPED,), hold="stop", paced=True),
        ScriptTurn(text=(ANSWER,)),
        ScriptTurn(text=(AGAIN,), hold="again"),
        ScriptTurn(text=(STOPPED,), hold="crash"),
        ScriptTurn(text=(SECOND_TURN,)),
    ]
    async with hermes_rig(world, script) as rig:
        stopped = await rig.fake.trigger("Migrate the host.", author="robin")
        await _held(rig, "stop", 1)
        await rig.fake.cancel(stopped.run_id)
        await _end(rig, stopped.run_id)
        assert rig.fake.run_state(stopped.run_id).state == "cancelled"
        rig.model.release("stop")

        retried = retry_run(rig, stopped)
        await _end(rig, retried.run_id)
        answers = _answers(rig, retried.run_id)
        assert [m["content_md"] for m in answers] == [ANSWER], gateway_log(rig)
        # The answer quotes the triggering message, not the ID Hermes got for the turn.
        assert answers[0].get("reply_to_message_id") == str(stopped.message_id)
        assert rig.fake.run_state(retried.run_id).state == "completed"

        # The retry's invocation comes again while its turn runs: one turn, one answer.
        again = retry_run(rig, retried)
        await _held(rig, "again", 3)
        await _deliver_all_again(rig)
        await rig.until(lambda: _deliveries(rig, again.run_id) >= 2, "the redelivery")
        rig.model.release("again")
        await _end(rig, again.run_id)
        assert [m["content_md"] for m in _answers(rig, again.run_id)] == [AGAIN], gateway_log(rig)
        assert _turns(rig) == 3, gateway_log(rig)

        # Hermes dies during a retry's turn, and the invocation comes again to the new process.
        crashed = retry_run(rig, again)
        await _held(rig, "crash", 4)
        await _kill(rig)
        rig.model.release("crash")
        seen = _deliveries(rig, crashed.run_id)
        await _deliver_all_again(rig)
        await _start_gateway(rig)
        await rig.until(lambda: _deliveries(rig, crashed.run_id) > seen, "the redelivery")
        await asyncio.sleep(2)
        assert _turns(rig) == 4, gateway_log(rig)
        assert not [m for m in rig.fake.messages if m["content_md"] == SECOND_TURN]


async def test_follow_on_run_of_a_queued_follow_up_runs_it_once(world: HermesWorld) -> None:
    """A follow-up Hermes still held when it died runs once, not again in the follow-on run.

    A follow-up sent before the turn's model request waits in Hermes' own queue, and Hermes runs
    it after its restart (``v1.0.8`` and newer). The server opens a follow-on run for it as well
    (09 7), which is no retry.
    """
    script = [
        ScriptTurn(text=(STOPPED,), hold="first"),
        *[ScriptTurn(text=(ANSWER,)) for _ in range(3)],
    ]
    async with hermes_rig(world, script, texts=[FOLLOW_UP]) as rig:
        first = await rig.fake.trigger("Plan the trip.", author="robin")
        await rig.until(lambda: rig.fake.run_state(first.run_id).state == "running", "running")
        followup = await rig.fake.deliver_followup(first.run_id, FOLLOW_UP, author="robin")
        await _held(rig, "first", 1)
        await rig.until(lambda: _admitted(rig, followup), "the follow-up in Hermes' queue")
        await _kill(rig)
        rig.model.release("first")
        rig.fake.set_run_state(first.run_id, "failed", "interrupted")
        follow_on = retry_run(rig, first, message_id=followup)
        await _start_gateway(rig)
        await _end(rig, follow_on.run_id)
        await asyncio.sleep(3)
        asked = [r for r in rig.model_requests(scripted=True) if FOLLOW_UP in r["scenario_texts"]]
        assert len(asked) <= 1, gateway_log(rig)
