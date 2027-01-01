# SPDX-License-Identifier: Apache-2.0
"""A run taken over by the next runner (docs/spec/09-agents.md 18.19.6).

No CLI ran for a run taken over in phase ``transcribing``, so the adopter starts it over after
the launch check. A stop that came first (``stop --turns`` or a cancel kept in the record)
finishes it ``cancelled`` instead: the launch check would return at once and leave the run
``running`` on the server. The replay of an adopted process keeps whether it worked.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from types import SimpleNamespace
from typing import Any

import pytest

from claude_code_runner.ledger import TurnLedger
from claude_code_runner.runturn import RunTurn

pytestmark = pytest.mark.anyio


def _turn(stop_reason: str | None, calls: list[str], during: str | None = None) -> RunTurn:
    turn = RunTurn.__new__(RunTurn)
    turn.stop_reason = stop_reason
    turn.ledger = TurnLedger.begin("turn", 0)
    turn.server_ended = False
    turn.left_for_next = False

    async def finish_cancelled() -> None:
        calls.append("finish_cancelled")

    async def launch_check() -> bool:
        calls.append("launch_check")
        turn.stop_reason = during
        return False

    turn._finish_cancelled = finish_cancelled  # type: ignore[method-assign]
    turn._launch_check = launch_check  # type: ignore[method-assign]
    return turn


@pytest.mark.parametrize("reason", ["adapter_stopped", "user_cancelled"])
async def test_a_stopped_transcribing_run_is_finished_cancelled(reason: str) -> None:
    calls: list[str] = []
    await _turn(reason, calls)._continue_phase("transcribing", {})
    assert calls == ["finish_cancelled"]


async def test_without_a_stop_the_transcribing_run_waits_for_the_launch_check() -> None:
    calls: list[str] = []
    await _turn(None, calls)._continue_phase("transcribing", {})
    assert calls == ["launch_check"]


@pytest.mark.parametrize(
    ("reason", "calls_after", "left"),
    [("user_cancelled", ["finish_cancelled"], False), ("adapter_stopped", [], True)],
)
async def test_a_stop_during_the_launch_check_leaves_no_transcribing_run_without_an_end(
    reason: str, calls_after: list[str], left: bool
) -> None:
    # The check cannot reach the server and returns without a finish: the owner's stop ends the
    # run here, a stop of the runner keeps the record for the next one.
    calls: list[str] = []
    turn = _turn(None, calls, during=reason)
    await turn._continue_phase("transcribing", {})
    assert calls == ["launch_check", *calls_after]
    assert turn.left_for_next is left


# CA-T163
async def test_a_run_started_over_gets_the_note_of_ended_orders_before_its_process() -> None:
    """The first input is made anew, so the note goes into it again (28 19.2)."""
    calls: list[str] = []
    turn = _turn(None, calls)
    turn.session, turn.state = SimpleNamespace(resume=True), SimpleNamespace(left_cloud=False)  # type: ignore[assignment]

    def step(name: str) -> Callable[..., Awaitable[bool]]:
        async def done(*_: object, **__: object) -> bool:
            calls.append(name)
            return True

        return done

    for name in ("launch_check", "precheck_again", "reload_context", "open_turn", "cloud_note"):
        setattr(turn, f"_{name}", step(name))
    turn._drive = step("drive")  # type: ignore[method-assign, assignment]
    await turn._continue_phase("transcribing", {})
    assert calls[-3:] == ["open_turn", "cloud_note", "drive"]


def _replaying_turn() -> RunTurn:
    turn = RunTurn.__new__(RunTurn)
    turn.ledger = TurnLedger.begin("turn", 0)
    return turn


_INIT = {"type": "system", "subtype": "init"}
_ANSWER = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Done"}]}}
_API_ERROR = {**_ANSWER, "is_api_error_message": True}


@pytest.mark.parametrize(
    ("messages", "worked"),
    [
        ([_INIT, _ANSWER], True),
        ([_INIT, _API_ERROR], False),
        ([_ANSWER, _INIT], False),
        ([_INIT], False),
    ],
)
def test_the_replay_keeps_whether_the_process_worked(
    messages: list[dict[str, Any]], worked: bool
) -> None:
    # Lines before the handover point: a retry after the handover still knows the earlier
    # attempt may have changed files (the evidence _read takes over for an adopted process).
    lines = [(m, i * 10, i * 10 + 10) for i, m in enumerate(messages)]
    assert _replaying_turn()._replay_ledger(lines) is worked
