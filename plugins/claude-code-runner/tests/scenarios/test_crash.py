# SPDX-License-Identifier: Apache-2.0
"""Row "Crash of the runner" of 09 18.9 and its variants (design note 12, AG-10 runner side).

The first runner runs as a process of its own and is killed with SIGKILL; its turn keeps
running in its own process group and session. A second runner on the same ``runner.state_dir``
takes the turn over or ends it, and never starts a process or ``run.start`` for its run. The
FakeServer clock follows the real time here, because the first runner uses the system clock.
"""

from __future__ import annotations

import json
import os
import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from bothy_sdk.adapter import unexpected_error_summary
from bothy_sdk.testing._patience import PATIENCE
from bothy_sdk.testing.faults import Fault

from claude_code_runner.keeper import STATE_FORMAT
from claude_code_runner.statedir import ensure_private_dir

from .conftest import (
    ERROR_CANARY,
    LogLines,
    World,
    _group_alive,
    debug_tracebacks,
    fail_turn_records,
    runner_output,
)
from .test_baseline import _amounts, _bind, _run, _usage

pytestmark = pytest.mark.anyio


@pytest.fixture
def world_real_time() -> bool:
    return True


@pytest.fixture
def world_timings() -> dict[str, float]:
    # The server never ends a run on its own timers inside a scenario.
    return {"agent.cancel_grace": 100 * PATIENCE, "agent.invocation_token_ttl": 100 * PATIENCE}


def record_path(world: World, run_id: UUID) -> Path:
    return world.state / "turns" / f"{run_id}.json"


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def finishes(world: World, run_id: UUID) -> list[dict[str, Any]]:
    return [r.json for r in world.requests("finishRun") if str(run_id) in r.path]


async def crashed_turn(
    world: World, *, before_kill: Callable[[UUID], bool] | None = None, **scenario: Any
) -> tuple[UUID, int, Path]:
    """A turn paused on its gate whose runner was killed; returns run, turn PID and gate.

    ``before_kill`` is a condition on the run the first runner must reach before the kill.
    """
    gate = world.gate("turn_gate")
    world.scenario(fixture="happy", turn_gate=str(gate), **scenario)
    first = world.spawn()
    # The consumer's cursor starts at its first connection: trigger only after it is ready.
    await world.until(
        lambda: any(h.get("details", {}).get("adapter") for h in world.fake.heartbeats)
    )
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    await world.until(lambda: record_path(world, run.run_id).exists())
    await world.until(lambda: "pid" in json.loads(record_path(world, run.run_id).read_text()))
    if before_kill is not None:
        await world.until(lambda: before_kill(run.run_id))
    pid = world.turns()[0]["pid"]
    first.send_signal(signal.SIGKILL)
    await world.exited(first)
    assert alive(pid)
    return run.run_id, pid, gate


def beats_after(world: World, count: int) -> list[dict[str, Any]]:
    return world.fake.heartbeats[count:]


async def test_runner_crash_turn_survives_and_is_adopted(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world)
    seen = len(world.fake.heartbeats)
    await world.start()
    await world.until(
        lambda: any(
            str(run_id) in h.get("details", {}).get("active_runs", [])
            for h in beats_after(world, seen)
        )
    )
    assert world.turns()[0]["pid"] == pid
    assert alive(pid)
    world.release(gate)
    assert await world.ended(run_id) == "completed"
    assert len(world.turns()) == 1
    assert len(world.requests("startRun")) == 1
    assert len(finishes(world, run_id)) == 1
    assert [m["content_md"] for m in world.fake.messages] == [
        "The form validates the email twice; I removed the second check."
    ]
    steps = world.fake.run(run_id)["steps"].values()
    assert any(s["kind"] == "tool_call" for s in steps)
    await world.until(lambda: not record_path(world, run_id).exists())


async def test_crash_run_ended_meanwhile_stops_turn(world: World) -> None:
    run_id, pid, _ = await crashed_turn(world)
    world.fake.set_run_state(run_id, "failed", "stale")
    await world.start()
    await world.until(lambda: not alive(pid))
    await world.until(lambda: not record_path(world, run_id).exists())
    assert finishes(world, run_id) == []
    ends = [c for c in world.calls("turn_end") if c["pid"] == pid]
    assert [e.get("signal") for e in ends] == ["SIGINT"]
    assert len(world.turns()) == 1


async def test_crash_turn_finished_while_down_finishes_from_log(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world)
    world.release(gate)
    await world.until(lambda: not alive(pid))
    await world.start()
    assert await world.ended(run_id) == "completed"
    assert len(finishes(world, run_id)) == 1
    assert len(world.fake.messages) == 1
    assert len(world.turns()) == 1
    assert len(world.requests("startRun")) == 1


async def test_crash_turn_died_without_result_left_to_server(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world, no_result=True, exit_without_eof=True)
    world.release(gate)
    await world.until(lambda: not alive(pid))
    seen = len(world.fake.heartbeats)
    await world.start()
    await world.until(lambda: not record_path(world, run_id).exists())
    await world.until(lambda: len(beats_after(world, seen)) >= 1)
    assert all(
        str(run_id) not in h.get("details", {}).get("active_runs", [])
        for h in beats_after(world, seen)
    )
    assert finishes(world, run_id) == []
    assert world.fake.run_state(run_id).state == "running"  # the server ends it interrupted
    assert len(world.turns()) == 1


async def test_crash_identity_mismatch_never_signals(world: World, logs: LogLines) -> None:
    run_id, pid, gate = await crashed_turn(world)
    path = record_path(world, run_id)
    record = json.loads(path.read_text())
    record["identity"]["lstart"] = "Thu Jan  1 00:00:00 1970"
    path.write_text(json.dumps(record))
    world.fake.set_run_state(run_id, "failed", "stale")  # a live match would be stopped
    await world.start()
    await world.until(lambda: "adoption_lock_busy" in logs.text)
    assert alive(pid)
    assert not [c for c in world.calls("turn_end") if c["pid"] == pid]
    assert finishes(world, run_id) == []
    assert path.exists()  # kept for the next start
    world.release(gate)  # the turn ends on its own; the scenario leaves no process behind
    await world.until(lambda: not alive(pid))
    ends = [c for c in world.calls("turn_end") if c["pid"] == pid]
    assert [e.get("signal") for e in ends] == [None]


async def test_a_forged_record_takes_no_lock_outside_the_lock_folder(
    world: World, logs: LogLines
) -> None:
    # A file in the place of a record that no runner wrote. A lock named after its "session
    # reference" would lie outside the lock folder: the record is unreadable, so the runner
    # takes no lock for it and leaves it where it is.
    run_id = "0192f4a0-7b1c-7d07-84b0-000000000001"
    forged = ensure_private_dir(world.state / "turns") / f"{run_id}.json"
    forged.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "thread_id": "0192f4a0-7b1c-7d07-84b0-000000000002",
                "session_ref": "x/../../escape/evil",
            }
        )
    )
    await world.start()
    assert not (world.state / "escape").exists()
    assert not (world.state / "locks").exists()
    assert forged.exists()
    unreadable = [json.loads(m) for m in logs.text.splitlines() if "turn_record_unreadable" in m]
    assert [m["record"] for m in unreadable] == [run_id]


async def test_a_record_with_a_process_id_out_of_range_does_not_stop_the_start(
    world: World, logs: LogLines
) -> None:
    # No process ID of the system is this large (``os.getpgid`` refuses the number): the
    # record names no process, so it is settled like the record of a turn that is gone.
    run_id = "0192f4a0-7b1c-7d07-84b0-000000000001"
    thread_id = "0192f4a0-7b1c-7d07-84b0-000000000002"
    session = "0192d3a0-0000-4000-8000-0000000000dd"
    forged = ensure_private_dir(world.state / "turns") / f"{run_id}.json"
    forged.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "thread_id": thread_id,
                "session_ref": session,
                "pid": 2**40,
                "pgid": 2**40,
                "identity": {"lstart": "Thu Jan  1 00:00:00 1970", "command": "claude"},
            }
        )
    )
    await world.start()
    assert not forged.exists()
    adopted = [json.loads(m) for m in logs.text.splitlines() if '"turn_adopted"' in m]
    assert [(m["action"], m["run_id"]) for m in adopted] == [("leave", run_id)]
    # Its locks were taken inside the lock folder, under the names of its two UUIDs.
    assert sorted(p.name for p in (world.state / "locks").iterdir()) == [
        f"session-{session}.lock",
        f"thread-{thread_id}.lock",
    ]


@pytest.mark.parametrize("written", ["current", "older"])
async def test_a_record_of_the_current_format_is_adopted(world: World, written: str) -> None:
    # Issue 1238: the record carries its format; one without it is a record of an older
    # runner, of the current format.
    run_id, pid, gate = await crashed_turn(world)
    path = record_path(world, run_id)
    record = json.loads(path.read_text())
    assert record["format"] == STATE_FORMAT
    if written == "older":
        del record["format"]
        path.write_text(json.dumps(record))
    second = await world.start()
    await world.until(lambda: run_id in second.handler.adopted)
    world.release(gate)
    assert await world.ended(run_id) == "completed"
    assert len(world.turns()) == 1
    await world.until(lambda: not alive(pid))


async def test_a_record_of_an_unknown_format_is_left_untouched(
    world: World, logs: LogLines
) -> None:
    # Issue 1238: a record a newer runner wrote is not guessed at. Like an unreadable record
    # it is left where it is, its process is not signalled and its run is not finished.
    run_id, pid, gate = await crashed_turn(world)
    path = record_path(world, run_id)
    record = json.loads(path.read_text())
    record["format"] = STATE_FORMAT + 1
    path.write_text(json.dumps(record))
    seen = len(world.fake.heartbeats)
    second = await world.start()
    await world.until(lambda: len(beats_after(world, seen)) >= 1)  # the start adopted first
    refused = [json.loads(m) for m in logs.text.splitlines() if "turn_record_format_unknown" in m]
    assert refused == [
        {
            "event": "turn_record_format_unknown",
            "record": str(run_id),
            "format": str(STATE_FORMAT + 1),
        }
    ]
    assert run_id not in second.handler.adopted
    assert alive(pid)
    assert path.exists()
    assert finishes(world, run_id) == []
    world.release(gate)  # the turn ends on its own; the scenario leaves no process behind
    await world.until(lambda: not alive(pid))
    assert [c.get("signal") for c in world.calls("turn_end") if c["pid"] == pid] == [None]


async def test_crash_orderly_stop_keeps_adopted_record(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world)
    second = await world.start()
    await world.until(lambda: run_id in second.handler.adopted)
    await world.stop(second)  # a deploy: the adopted turn keeps running, its record stays
    assert alive(pid)
    assert record_path(world, run_id).exists()
    world.release(gate)
    await world.until(lambda: not alive(pid))
    await world.start()
    assert await world.ended(run_id) == "completed"
    assert len(finishes(world, run_id)) == 1
    assert len(world.turns()) == 1


def child_of(world: World) -> int:
    return int(world.calls("child")[0]["child_pid"])


async def test_crash_adopted_turn_leaves_no_job_of_its_group(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world, spawn_child=True, child_ignores_sigint=True)
    second = await world.start()
    await world.until(lambda: run_id in second.handler.adopted)
    world.release(gate)  # the leader answers and exits; its background job lives on
    assert await world.ended(run_id) == "completed"
    await world.until(lambda: not alive(child_of(world)))
    assert not alive(pid)


async def test_crash_finish_from_log_does_not_wait_for_leftover_jobs(world: World) -> None:
    run_id, pid, gate = await crashed_turn(world, spawn_child=True, child_ignores_sigint=True)
    world.release(gate)
    await world.until(lambda: not alive(pid))
    child = child_of(world)
    await world.start()
    assert await world.ended(run_id) == "completed"
    # The group never matched its record after the restart: the runner sends it no signal.
    assert alive(child)
    os.kill(child, signal.SIGKILL)  # this test's own cleanup of the leftover job
    await world.until(lambda: not alive(child))


async def _crashed_bound_turn(world: World) -> tuple[UUID, int, Path, UUID]:
    """The first run after an import binding, paused on its gate, its runner killed."""
    thread = _bind(world, 15000)
    gate = world.gate("turn_gate")
    world.scenario(
        fixture="resume", turn_gate=str(gate), result_override=_usage({"model-large": (5000, 0.02)})
    )
    first = world.spawn()
    await world.until(
        lambda: any(h.get("details", {}).get("adapter") for h in world.fake.heartbeats)
    )
    run = await world.fake.trigger("Go on", thread_id=thread, session_mode="bind")
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    await world.until(lambda: record_path(world, run.run_id).exists())
    await world.until(lambda: "pid" in json.loads(record_path(world, run.run_id).read_text()))
    pid = world.turns()[0]["pid"]
    first.send_signal(signal.SIGKILL)
    await world.exited(first)
    return run.run_id, pid, gate, thread


@pytest.mark.parametrize("live", [True, False])
async def test_adopted_first_run_after_an_import_keeps_the_baseline(
    world: World, live: bool
) -> None:
    # The baseline travels in the turn record: an adopted run and the next one book together
    # only the part above it (09 18.7, RK-75).
    run_id, pid, gate, thread = await _crashed_bound_turn(world)
    if live:
        second = await world.start()
        await world.until(lambda: run_id in second.handler.adopted)
        world.release(gate)
    else:
        world.release(gate)
        await world.until(lambda: not alive(pid))
        await world.start()
    assert await world.ended(run_id) == "completed"
    adopted = _amounts(finishes(world, run_id)[-1]["costs"])
    assert adopted == {"model-large": 5000}
    following = _amounts(await _run(world, thread, {"model-large": (6000, 0.026)}, "resume"))
    assert following == {"model-large": 6000}


def tool_calls(world: World, run_id: UUID) -> list[str]:
    steps = world.fake.run(run_id)["steps"].values()
    return [s["status"] for s in steps if s["kind"] == "tool_call"]


async def test_adopted_turn_keeps_the_step_ids_of_its_tool_calls(world: World) -> None:
    # The runner dies between a tool call and its result: the adopting runner reads the call
    # again with the step id of the record and ends that step with the result (note 12 b, d).
    def calls(run_id: UUID) -> list[str]:
        return tool_calls(world, run_id)

    run_id, _, gate = await crashed_turn(
        world, before_kill=lambda r: calls(r) == ["running"], gate_after_lines=1
    )
    await world.start()
    world.release(gate)
    assert await world.ended(run_id) == "completed"
    assert calls(run_id) == ["completed"]


async def test_adopted_turn_adds_a_step_whose_patch_never_went_out(world: World) -> None:
    # The record kept the step id of a tool call, but no patch reached the server before the
    # runner died: the adopting runner adds the step again and ends it (note 12 b, d).
    def recorded(run_id: UUID) -> bool:
        steps = json.loads(record_path(world, run_id).read_text()).get("steps") or {}
        return bool(steps.get("tools"))

    world.fake.inject("patchRun", Fault.disconnect(), times=10_000)
    run_id, _, gate = await crashed_turn(world, before_kill=recorded, gate_after_lines=1)
    world.fake._faults["patchRun"].clear()  # the server works again
    assert tool_calls(world, run_id) == []
    await world.start()
    world.release(gate)
    assert await world.ended(run_id) == "completed"
    assert tool_calls(world, run_id) == ["completed"]


async def test_second_crash_of_an_adopting_runner_keeps_the_unsent_step(world: World) -> None:
    # The adopting runner also dies before its patches went out: its record keeps the offset
    # before the unsent lines, so the third runner reads them again (D-M2-35-24).
    def steps(run_id: UUID) -> dict[str, Any]:
        record = json.loads(record_path(world, run_id).read_text())
        return dict(record.get("steps") or {})

    for operation in ("patchRun", "createMessage", "finishRun"):
        world.fake.inject(operation, Fault.disconnect(), times=10_000)
    run_id, pid, gate = await crashed_turn(
        world, before_kill=lambda r: bool(steps(r).get("tools")), gate_after_lines=1
    )
    first = steps(run_id)["tools"]
    second = world.spawn()
    # It added the step again under a new id (the server lacks it), then read the result.
    await world.until(lambda: steps(run_id).get("tools") not in (None, {}, first))
    world.release(gate)
    await world.until(lambda: bool(steps(run_id).get("ended")))
    second.send_signal(signal.SIGKILL)
    await world.exited(second)
    for operation in ("patchRun", "createMessage", "finishRun"):
        world.fake._faults[operation].clear()  # the server works again
    await world.until(lambda: not alive(pid))
    await world.start()
    assert await world.ended(run_id) == "completed"
    assert tool_calls(world, run_id) == ["completed"]


async def test_second_crash_during_an_adopted_compaction_keeps_its_kind(world: World) -> None:
    # Both runners are lost during the compaction: the adopting runner's saves keep the
    # record's kind, so the third runner never maps or answers the compaction's output and
    # ends the run like a failed compaction (D-M2-35-8, D-M2-35-24).
    gate = world.gate("compact_gate")
    error = {"api_error": "context_full", "api_error_after": 1}
    compaction = {"compact_gate": str(gate), "compact_fails": True}
    world.scenario(fixture="happy", per_process={"0": error, "1": compaction})
    first = world.spawn()
    await world.until(
        lambda: any(h.get("details", {}).get("adapter") for h in world.fake.heartbeats)
    )
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    path = record_path(world, run.run_id)

    def record() -> dict[str, Any]:
        return dict(json.loads(path.read_text())) if path.exists() else {}

    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    await world.until(lambda: record().get("kind") == "compaction" and "pid" in record())
    pid = record()["pid"]
    first.send_signal(signal.SIGKILL)
    await world.exited(first)
    written = path.stat().st_ino
    second = world.spawn()
    await world.until(lambda: path.stat().st_ino != written)  # the adopter saved the record
    second.send_signal(signal.SIGKILL)
    await world.exited(second)
    assert record()["kind"] == "compaction"
    world.release(gate)
    await world.until(lambda: not alive(pid))
    await world.start()
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    assert world.fake.messages == []


async def test_an_unexpected_error_while_following_an_adopted_turn_stops_it_and_fails_the_run(
    world: World, logs: LogLines, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The follow of an adopted turn is a task of the runner, not of the SDK's run loop: after
    # an unexpected error nothing followed the turn, finished its run or removed its record.
    run_id, pid, _ = await crashed_turn(world)
    runner = await world.start()
    await world.until(lambda: run_id in runner.handler.adopted)

    fail_turn_records(monkeypatch)

    assert await world.ended(run_id) == "failed"
    # Stopped before the run ended. The group is asked, as the stop asks it: on macOS the
    # ended process itself still answers until it is reaped.
    assert not _group_alive(pid)
    ends = [c for c in world.calls("turn_end") if c["pid"] == pid]
    assert [e.get("signal") for e in ends] == ["SIGINT"]
    [finish] = finishes(world, run_id)
    assert finish == {
        "state": "failed",
        "reason": "adapter_error",
        "summary": unexpected_error_summary(OSError()),
    }
    await world.until(lambda: run_id not in runner.handler.adopted)
    assert not record_path(world, run_id).exists()
    assert '"run_failed_unexpectedly", "error": "OSError"' in logs.text
    # The follow is logged by the kind of its error only: the message of an error may name a
    # path or a value. The traceback is a line of level debug.
    written = runner_output(logs)
    failed = [json.loads(m) for m in written.splitlines() if '"adopted_follow_failed"' in m]
    assert failed == [{"event": "adopted_follow_failed", "run_id": str(run_id), "error": "OSError"}]
    assert ERROR_CANARY not in written
    assert "Traceback" not in written
    assert debug_tracebacks(logs) == [f"the follow of the adopted run {run_id} failed"]
