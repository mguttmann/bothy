# SPDX-License-Identifier: Apache-2.0
"""One Fake-Claude scenario per row of 09 18.9 "Error paths" (exit criterion 5 of M2).

The rows "Crash of the runner" run in `test_crash.py`, because the runner there is a process of
its own and the FakeServer clock follows the real time.
"""

from __future__ import annotations

import json
import os
from typing import Any
from uuid import UUID

import pytest
from bothy_sdk.adapter import unexpected_error_summary
from bothy_sdk.runs import RunHandle
from bothy_sdk.testing._fake_tokens import Issuer
from bothy_sdk.testing._patience import PATIENCE
from bothy_sdk.testing.faults import Fault, HoldGate

from claude_code_runner.heartbeat import (
    MIN_CLAUDE_CODE_VERSION,
    PINNED_CLAUDE_CODE_VERSION,
    raised_minimum,
)
from claude_code_runner.recovery import RETRY_HINT

from .conftest import LogLines, World, fail_turn_records

pytestmark = pytest.mark.anyio

# The version the API names in the fixture cli_too_old (one past the pin) and a later one.
REQUIRED = raised_minimum(
    MIN_CLAUDE_CODE_VERSION, current=PINNED_CLAUDE_CODE_VERSION, required=None
)
UPDATED = raised_minimum(MIN_CLAUDE_CODE_VERSION, current=REQUIRED, required=None)


@pytest.fixture
def world_timings() -> dict[str, float]:
    # The server never ends a run on its own timers inside a scenario.
    return {"agent.cancel_grace": 100 * PATIENCE}


def finishes(world: World, run_id: UUID) -> list[dict[str, Any]]:
    return [r.json for r in world.requests("finishRun") if str(run_id) in r.path]


def status_steps(world: World, run_id: UUID) -> list[dict[str, Any]]:
    steps = sorted(world.fake.run(run_id)["steps"].values(), key=lambda s: s["ordinal"])
    return [s for s in steps if s["kind"] == "status"]


def lotse_messages(world: World) -> list[dict[str, Any]]:
    """The bodies of the runner's ``createMessage`` calls (its answers)."""
    return list(world.fake.messages)


def flag(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else None


def text_of(line: str) -> str:
    return str(json.loads(line)["message"]["content"][0]["text"])


async def test_context_full_compacts_once_and_retries(world: World) -> None:
    world.scenario(
        fixture="happy",
        per_process={"0": {"api_error": "context_full", "api_error_after": 1}},
    )
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "completed"
    first, compaction, retry = world.turns()
    ref = flag(first["argv"], "--session-id")
    assert flag(compaction["argv"], "--resume") == ref
    assert flag(retry["argv"], "--resume") == ref
    assert [text_of(x) for x in compaction["stdin"]] == ["/compact"]
    assert retry["stdin"][0] == first["stdin"][0]
    assert RETRY_HINT in retry["system_prompt"]
    assert RETRY_HINT not in first["system_prompt"]
    patches = json.dumps([r.json for r in world.requests("patchRun")])
    assert "COMPACTION-OUTPUT-NEVER-POSTED" not in patches
    assert all("COMPACTION-OUTPUT" not in m["content_md"] for m in world.fake.messages)
    notes = [(s["name"], s["status"]) for s in status_steps(world, run.run_id)]
    assert notes == [("context_compacted", "completed")]
    assert len(world.requests("startRun")) == 1
    assert len(lotse_messages(world)) == 1
    assert [f["state"] for f in finishes(world, run.run_id)] == ["completed"]


async def test_context_full_before_work_retries_without_hint(world: World) -> None:
    world.scenario(fixture="plain", per_process={"0": {"api_error": "context_full"}})
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "completed"
    first, _, retry = world.turns()
    assert RETRY_HINT not in retry["system_prompt"]
    assert retry["system_prompt"] == first["system_prompt"]


async def test_context_full_twice_fails_without_second_compaction(world: World) -> None:
    error = {"api_error": "context_full", "api_error_after": 1}
    world.scenario(fixture="happy", per_process={"0": error, "2": error})
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    assert len(world.turns()) == 3
    assert len(world.calls("compact")) == 1
    notes = status_steps(world, run.run_id)
    assert [(s["name"], s["status"]) for s in notes] == [
        ("context_compacted", "completed"),
        ("runtime_error", "failed"),
    ]
    assert notes[-1]["detail"] == {"errors": [], "exit": "1"}


async def test_failed_compaction_fails_the_run(world: World) -> None:
    # The pinned CLI ends a failed compaction with a success result but writes no
    # compact_boundary: the run fails runtime_error and no retry starts (D-M2-35-8).
    world.scenario(
        fixture="happy",
        per_process={
            "0": {"api_error": "context_full", "api_error_after": 1},
            "1": {"compact_fails": True},
        },
    )
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    assert len(world.turns()) == 2
    notes = [(s["name"], s["status"]) for s in status_steps(world, run.run_id)]
    assert notes == [("context_compacted", "failed"), ("runtime_error", "failed")]


async def _started_session(world: World) -> tuple[UUID, str, int]:
    """A first run in a thread; returns the thread, its session reference and row version."""
    world.scenario(fixture="plain")
    first = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(first.run_id) == "completed"
    [row] = world.fake.sessions(first.thread_id)
    assert row["started"] is True
    return first.thread_id, row["external_session_ref"], row["version"]


@pytest.mark.parametrize("mode", ["resume", "bind"])
async def test_session_missing_starts_new_session_fail_open(world: World, mode: str) -> None:
    await world.start()
    thread, old, version = await _started_session(world)
    world.scenario(fixture="resume", sessions=True)  # Claude Code knows no session at all
    run = await world.fake.trigger("Add a test", thread_id=thread, session_mode=mode)
    assert await world.ended(run.run_id) == "completed"
    missing, fresh = world.turns()[1:]
    assert flag(missing["argv"], "--resume") == old
    new = flag(fresh["argv"], "--session-id")
    assert new not in (None, old)
    assert "--resume" not in fresh["argv"]
    stored = world.state / "sessions" / str(old) / f"{run.run_id}.input.jsonl"
    assert fresh["stdin"][0] == stored.read_text().rstrip("\n")  # the same first line
    notes = status_steps(world, run.run_id)
    assert [(s["name"], s["status"], s["detail"]) for s in notes] == [
        ("session_missing", "completed", {"mode": mode})
    ]
    reports = world.requests("reportAgentSession")[1:]
    assert len(reports) == 1
    expected: dict[str, Any] = {
        "external_session_ref": new,
        "model": "model-large",
        "started": True,
    }
    if mode == "bind":
        expected["bind_failed"] = "session_missing"
    assert reports[0].json == expected
    assert reports[0].headers["if-match"] == f'"{version}"'
    current = [r for r in world.fake.sessions(thread) if r["is_current"]]
    assert [r["external_session_ref"] for r in current] == [new]


async def test_new_session_fails_too_ends_runtime_error(world: World) -> None:
    await world.start()
    thread, _, _ = await _started_session(world)
    world.scenario(fixture="resume", sessions=True, per_process={"2": {"fail_before_init": True}})
    run = await world.fake.trigger("Add a test", thread_id=thread)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    assert len(world.turns()) == 3  # the first run, the missing session, the new session
    notes = [s["name"] for s in status_steps(world, run.run_id)]
    assert notes == ["session_missing", "runtime_error"]


async def test_session_exists_on_first_turn_resumes(world: World) -> None:
    await world.start()
    thread, _, _ = await _started_session(world)
    ref = "0192d3a0-0000-4000-8000-0000000000e1"
    world.fake.world.session_for(thread, ref, started=False)  # current, not started: mode new
    world.scenario(fixture="resume", sessions=True, known_sessions=[ref])
    run = await world.fake.trigger("Add a test", thread_id=thread)
    assert await world.ended(run.run_id) == "completed"
    exists, resumed = world.turns()[1:]
    assert flag(exists["argv"], "--session-id") == ref
    assert flag(resumed["argv"], "--resume") == ref
    reports = world.requests("reportAgentSession")[1:]
    assert [r.json["started"] for r in reports] == [True]
    assert reports[0].headers["if-match"] == '"1"'
    assert len([r for r in world.requests("startRun") if str(run.run_id) in r.path]) == 1
    assert status_steps(world, run.run_id) == []


async def test_runtime_not_authenticated(world: World) -> None:
    world.scenario(fixture="plain", auth_method="none")
    await world.start()
    precheck = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(precheck.run_id) == "failed"
    assert world.fake.run_state(precheck.run_id).state_reason == "runtime_not_authenticated"
    assert world.requests("startRun") == []
    assert world.turns() == []
    world.scenario(fixture="plain", api_error="not_authenticated")
    late = await world.fake.trigger("Again", channel_id=world.forum_a)
    assert await world.ended(late.run_id) == "failed"
    assert world.fake.run_state(late.run_id).state_reason == "runtime_not_authenticated"
    assert len(world.turns()) == 1
    assert status_steps(world, late.run_id) == []


async def test_result_error_subtype_fails_with_texts(world: World) -> None:
    world.scenario(fixture="error_texts")
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    [note] = status_steps(world, run.run_id)
    assert (note["name"], note["status"]) == ("runtime_error", "failed")
    assert note["detail"] == {
        "errors": ["Upstream connection reset", "Tool runner stopped"],
        "exit": "0",
    }
    order = [r.operation_id for r in world.fake.requests if str(run.run_id) in r.path]
    note_patch = max(
        i
        for i, r in enumerate(r for r in world.fake.requests if str(run.run_id) in r.path)
        if r.operation_id == "patchRun" and "runtime_error" in json.dumps(r.json)
    )
    assert note_patch < order.index("finishRun")
    assert len(world.turns()) == 1
    assert lotse_messages(world) == []


async def test_quoted_error_text_is_not_an_error_path(world: World) -> None:
    # The model's own words quote the CLI's texts; only the CLI's API error counts (D-M2-35-18).
    world.scenario(fixture="quoted_error")
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    assert len(world.turns()) == 1
    assert world.calls("compact") == []
    [note] = status_steps(world, run.run_id)
    assert note["detail"]["errors"] == ["Reached the maximum number of turns"]


async def test_cli_too_old_for_the_model_degrades_until_updated(world: World) -> None:
    """The API refuses the model to an outdated CLI: a clear end and a blocking degraded state.

    Live on 2026-10-29: "API Error: 400 Claude Code 2.1.259 does not support this model; version
    2.1.280 or newer is required" ended a run as a bare ``runtime_error`` while the heartbeat
    stayed ``online`` (RUNNER-CLI-PIN).
    """
    world.scenario(fixture="plain", api_error="cli_too_old")
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run_state(run.run_id).state_reason == "runtime_error"
    [note] = status_steps(world, run.run_id)
    assert note["detail"]["errors"] == [
        f"Claude Code on the runner host is too old for the model: version {REQUIRED} or newer "
        "is required. Update Claude Code (the runner reports runtime_version_unsupported "
        "until it is updated)."
    ]
    assert len(world.turns()) == 1

    def degraded() -> bool:
        beat = world.fake.heartbeats[-1]
        return beat["details"]["degraded_reasons"] == ["runtime_version_unsupported"]

    await world.until(degraded)
    assert world.fake.heartbeats[-1]["state"] == "degraded"
    assert world.fake.heartbeats[-1]["runtime_version"] == PINNED_CLAUDE_CODE_VERSION
    # No turn for a model the CLI cannot serve: prepare refuses at once.
    refused = await world.fake.trigger("Again", channel_id=world.forum_a)
    assert await world.ended(refused.run_id) == "failed"
    assert world.fake.run_state(refused.run_id).state_reason == "runtime_error"
    assert len(world.turns()) == 1
    # The operator updates the CLI: the next probe clears the state, runs work again.
    world.scenario(fixture="plain", version=UPDATED)
    await world.until(
        lambda: (
            world.fake.heartbeats[-1]["details"]["degraded_reasons"] == ["runtime_version_untested"]
        )
    )
    late = await world.fake.trigger("Once more", channel_id=world.forum_a)
    assert await world.ended(late.run_id) == "completed"


def group_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except (ProcessLookupError, PermissionError):
        return True  # macOS answers EPERM for a group whose only member is a zombie
    return False


async def test_an_unexpected_error_stops_the_turn_before_the_run_fails(
    world: World, logs: LogLines, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An error the runner expects nowhere ends the run failed with adapter_error (18.9). The
    # turn must end with it: it once ran on with nobody following it, out of reach of a stop,
    # and kept its record and the thread's lock.
    gate = world.gate("turn_gate")
    world.scenario(fixture="plain", turn_gate=str(gate))
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    [turn] = world.turns()
    record = world.state / "turns" / f"{run.run_id}.json"
    assert record.exists()

    fail_turn_records(monkeypatch)

    assert await world.ended(run.run_id) == "failed"
    assert group_gone(turn["pid"])  # stopped before the run ended
    assert [c.get("signal") for c in world.calls("turn_end")] == ["SIGINT"]
    [finish] = finishes(world, run.run_id)
    assert finish == {
        "state": "failed",
        "reason": "adapter_error",
        "summary": unexpected_error_summary(OSError()),
    }
    await world.until(lambda: not record.exists())
    logged = [json.loads(m) for m in logs.text.splitlines() if '"run_failed_unexpectedly"' in m]
    assert [(m["error"], m["run_id"]) for m in logged] == [("OSError", str(run.run_id))]
    # The thread's lock went with the turn: the thread's next run is served.
    monkeypatch.undo()
    world.scenario(fixture="plain")
    again = await world.fake.trigger("Again", thread_id=run.thread_id)
    assert await world.ended(again.run_id) == "completed"


# A server outage at the end of a turn that outlasts the retries of the finish (issue 1230):
# more failed calls than `_finish` makes before it logs finish_not_stored.
_LONG_OUTAGE = 60


def _logged(logs: LogLines, event: str) -> bool:
    return f'"event": "{event}"' in logs.text


async def test_a_finish_not_stored_keeps_the_record_until_the_server_stores_it(
    world: World, logs: LogLines
) -> None:
    world.scenario(fixture="happy")
    world.fake.inject("finishRun", Fault.proxy_error(503), times=_LONG_OUTAGE)
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    record = world.state / "turns" / f"{run.run_id}.json"
    await world.until(lambda: _logged(logs, "finish_not_stored"))
    # The decided end stays in the record while the server has not stored it.
    assert json.loads(record.read_text())["finishing"]["state"] == "completed"
    assert await world.ended(run.run_id) == "completed"
    sent = finishes(world, run.run_id)
    assert len(sent) > _LONG_OUTAGE
    assert sent[0]["costs"]
    assert all(f["costs"] == sent[0]["costs"] for f in sent)
    await world.until(lambda: not record.exists())


async def test_a_finish_not_stored_goes_out_without_a_token_refused_for_good_meanwhile(
    world: World, logs: LogLines
) -> None:
    # The key of the run's token left the key set during the outage. The answer was stored
    # before it, and the run is active on the server: its end needs no token (09 4.5).
    world.scenario(fixture="happy")
    world.fake.inject("finishRun", Fault.proxy_error(503), times=100 * _LONG_OUTAGE)
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    record = world.state / "turns" / f"{run.run_id}.json"
    await world.until(lambda: _logged(logs, "finish_not_stored"))
    world.fake.world.issuer = Issuer(world.fake.world.issuer.instance_id)
    world.fake._faults["finishRun"].clear()  # the server works again
    await world.until(lambda: not record.exists())
    assert world.state_of(run.run_id) == "completed"


@pytest.mark.parametrize("found_by", ["answer", "last patch"])
async def test_an_end_after_a_refused_token_has_one_reason_everywhere(
    world: World, logs: LogLines, monkeypatch: pytest.MonkeyPatch, found_by: str
) -> None:
    world.scenario(fixture="happy")
    refused = Fault.problem("invocation_token_invalid", "invalid")
    if found_by == "answer":
        world.fake.inject("createMessage", refused, times=1000)
    else:
        finish = RunHandle.finish

        async def last_patch(handle: RunHandle, *args: Any, **kwargs: Any) -> None:
            if not handle.finish_pending:
                world.fake.inject("patchRun", refused, times=1000)
                handle.patch.set_model("m")
            await finish(handle, *args, **kwargs)

        monkeypatch.setattr(RunHandle, "finish", last_patch)
    world.fake.inject("finishRun", Fault.proxy_error(503), times=_LONG_OUTAGE)
    await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    record = world.state / "turns" / f"{run.run_id}.json"
    await world.until(lambda: _logged(logs, "finish_not_stored"))
    decided = json.loads(record.read_text())["finishing"]
    assert (decided["state"], decided["reason"]) == ("failed", "invalid_invocation_token")
    assert await world.ended(run.run_id) == "failed"
    sent = finishes(world, run.run_id)
    assert {(f["state"], f.get("reason")) for f in sent} == {("failed", "invalid_invocation_token")}
    assert all(f["costs"] == sent[0]["costs"] for f in sent)
    await world.until(lambda: not record.exists())
    [logged] = [json.loads(m) for m in logs.text.splitlines() if '"run_finished"' in m]
    assert (logged["state"], logged["reason"]) == ("failed", "invalid_invocation_token")


async def test_a_finish_not_stored_is_repeated_by_the_next_runner(
    world: World, logs: LogLines
) -> None:
    world.scenario(fixture="happy")
    world.fake.inject("finishRun", Fault.proxy_error(503), times=100 * _LONG_OUTAGE)
    runner = await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    record = world.state / "turns" / f"{run.run_id}.json"
    await world.until(lambda: _logged(logs, "finish_not_stored"))
    await world.stop(runner)
    assert json.loads(record.read_text())["finishing"]["state"] == "completed"
    assert world.state_of(run.run_id) == "running"
    world.fake._faults["finishRun"].clear()  # the server works again
    await world.start()
    assert await world.ended(run.run_id) == "completed"
    sent = finishes(world, run.run_id)
    assert sent[0]["costs"]
    assert sent[-1]["costs"] == sent[0]["costs"]
    await world.until(lambda: not record.exists())


async def test_a_stop_during_the_first_finish_keeps_the_record(world: World) -> None:
    # The stop cancels the first finishRun before any answer: the end is not stored, so the
    # record with the decided end stays for the next start (issue 1230).
    world.scenario(fixture="happy")
    gate = HoldGate()
    world.fake.inject("finishRun", Fault.hold(gate))
    runner = await world.start()
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    record = world.state / "turns" / f"{run.run_id}.json"
    await gate.reached.wait()
    await world.stop(runner)
    gate.open()
    assert json.loads(record.read_text())["finishing"]["state"] == "completed"
