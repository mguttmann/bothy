# SPDX-License-Identifier: Apache-2.0
"""A run with one or more open approval cards: what the run shows and what Hermes does agree.

D-HERMES-PIN-064c0c9df2d1-6. The matrix is the number of cards (one, two at once, two one after the
other) against the event (allow, deny, stop, expiry, a lost connection, the end of the run). The
runtime here keeps each command like Hermes' gate: it starts with "once", never with "deny" or
without an answer, and a stop kills what runs and drops what waits. The same cases against a real
gateway are in ``tests/fake_hermes/test_open_approval_cards.py``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from adapter_kit import FakeRuntime, Rig, answer_script, rig

from bothy_hermes_adapter.runtime import (
    CardKind,
    CardRequest,
    OpenCard,
    TurnOutcome,
    TurnRequest,
)

pytestmark = pytest.mark.anyio

ONE, AT_ONCE, IN_TURN = "one", "at_once", "in_turn"
SHAPES = {ONE: ("a",), AT_ONCE: ("a", "b"), IN_TURN: ("a", "b")}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass
class GateRuntime(FakeRuntime):
    """Hermes' approval gate and the commands behind it.

    ``fate`` of a command: ``asked``, then ``running``, ``refused`` or ``expired``; ``running``
    becomes ``done`` (`finish`) or ``killed`` (a stop), and ``asked`` becomes ``dropped`` by a stop.
    """

    shape: str = ONE
    fate: dict[str, str] = field(default_factory=dict)
    changed: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self) -> None:
        self.script = _commands

    def set(self, name: str, fate: str) -> None:
        self.fate[name] = fate
        self.changed.set()
        self.changed = asyncio.Event()

    def expire(self, name: str) -> None:
        self.set(name, "expired")

    def finish(self, name: str) -> None:
        assert self.fate[name] == "running"
        self.set(name, "done")

    async def resolve_callback(
        self, card: OpenCard, custom_id: str, values: Mapping[str, Any]
    ) -> str | None:
        name, choice = custom_id.split(":")[1:]
        self.resolved.append((custom_id, choice))
        if self.fate[name] != "asked":
            return None
        self.set(name, "running" if choice == "once" else "refused")
        return choice

    async def answer_card(self, card: OpenCard, text: str) -> str | None:
        name = card.request.hermes_id
        if self.fate[name] != "asked":
            return None
        self.set(name, "refused")
        return "deny"

    def card_waits(self, card: OpenCard) -> bool:
        return self.fate[card.request.hermes_id] == "asked"

    async def interrupt(self, thread_id: UUID) -> None:
        for name, fate in list(self.fate.items()):
            if fate in ("asked", "running"):
                self.set(name, "killed" if fate == "running" else "dropped")
        await super().interrupt(thread_id)


async def _commands(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
    assert isinstance(rt, GateRuntime)
    names = SHAPES[rt.shape]

    async def ask(name: str) -> None:
        rt.fate[name] = "asked"
        request = CardRequest(
            CardKind.APPROVAL, name, f"Run {name}?", ("once", "deny"), "k", request_id=name
        )
        assert await rt.events.on_card(turn.thread_id, request)

    async def settled(*fates: str) -> None:
        while any(f in fates for f in rt.fate.values()):
            await rt.changed.wait()

    for name in names:
        await ask(name)
        if rt.shape == IN_TURN and name != names[-1]:
            await settled("asked")
        if rt.stop_event(turn.thread_id).is_set():
            return TurnOutcome.CANCELLED
    await settled("asked", "running")
    if rt.stop_event(turn.thread_id).is_set():
        return TurnOutcome.CANCELLED
    await rt.events.on_answer(turn.thread_id, "Done.", None)
    return TurnOutcome.COMPLETED


class _Case:
    def __init__(self, r: Rig, rt: GateRuntime) -> None:
        self.r, self.rt = r, rt
        self.run_id: Any = None
        self.thread_id: Any = None

    async def begin(self) -> None:
        triggered = await self.r.fake.trigger()
        self.run_id, self.thread_id = triggered.run_id, triggered.thread_id
        first = 2 if self.rt.shape == AT_ONCE else 1
        await self.waits(first)

    @property
    def state(self) -> str:
        return str(self.r.fake.run_state(self.run_id).state)

    async def waits(self, cards: int) -> None:
        """Until ``cards`` cards are shown and the run waits for the newest."""

        def ready() -> bool:
            shown = [m for m in self.r.fake.messages if m["kind"] == "card"]
            newest = f"Run {'ab'[cards - 1]}?"
            lines = [q.json["status_line"] for q in self.r.requests("awaitRunInput")]
            return len(shown) == cards and newest in lines and self.state == "waiting_input"

        await self.r.until(ready, f"{cards} card(s)")

    async def click(self, name: str, choice: str) -> None:
        answers = len(self.r.requests("respondToInteraction"))
        assert await self.r.fake.click(self.run_id, f"appr:{name}:{choice}") is not None
        await self.r.until(lambda: len(self.r.requests("respondToInteraction")) > answers)

    async def stop(self) -> None:
        await self.r.fake.cancel(self.run_id)
        await self.r.until(lambda: self.state == "cancelled", "the stop")
        await self.r.until(lambda: self.thread_id not in self.r.handler._turns, "the end")

    async def ended(self) -> None:
        await self.r.until(lambda: self.r.finished(self.run_id), "the end of the run")


def _open(tmp_path: Path, shape: str) -> tuple[Any, GateRuntime]:
    rt = GateRuntime(shape=shape)
    return rig(tmp_path, runtime=rt), rt


@pytest.mark.parametrize("shape", list(SHAPES))
@pytest.mark.parametrize("choice", ["once", "deny"])
async def test_every_answer_reaches_its_command(tmp_path: Path, shape: str, choice: str) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        names = SHAPES[shape]
        for i, name in enumerate(names):
            await case.click(name, choice)
            if i + 1 < len(names):
                await case.waits(2)
        if choice == "once":
            assert set(rt.fate.values()) == {"running"}
            assert case.state == "running"
            for name in names:
                rt.finish(name)
        await case.ended()
        assert case.state == "completed"
    assert set(rt.fate.values()) == {"done" if choice == "once" else "refused"}
    assert rt.interrupted == []


@pytest.mark.parametrize("shape", list(SHAPES))
async def test_a_stop_before_any_answer_drops_every_command(tmp_path: Path, shape: str) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await case.stop()
    assert set(rt.fate.values()) == {"dropped"}
    assert len(rt.interrupted) == 1


@pytest.mark.parametrize("shape", [AT_ONCE, IN_TURN])
async def test_a_stop_with_one_card_still_open_kills_the_allowed_command(
    tmp_path: Path, shape: str
) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await case.click("a", "once")
        await case.waits(2)
        assert rt.fate == {"a": "running", "b": "asked"}
        await case.stop()
        assert r.handler._by_run == {}
    assert rt.fate == {"a": "killed", "b": "dropped"}
    assert len(rt.interrupted) == 1
    assert len(rt.cancelled_background) == 1


@pytest.mark.parametrize("shape", list(SHAPES))
async def test_a_stop_after_the_last_answer_kills_what_runs(tmp_path: Path, shape: str) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        names = SHAPES[shape]
        for i, name in enumerate(names):
            await case.click(name, "once")
            if i + 1 < len(names):
                await case.waits(2)
        assert set(rt.fate.values()) == {"running"}
        await case.stop()
    assert set(rt.fate.values()) == {"killed"}
    assert len(rt.interrupted) == 1


async def test_a_click_that_meets_the_stop_starts_nothing(tmp_path: Path) -> None:
    """The click is on its way when the stop arrives; the card is still active on the server."""
    opened, rt = _open(tmp_path, AT_ONCE)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await case.click("a", "once")
        await case.waits(2)
        turn = r.handler._by_run[case.run_id]
        r.fake.world.cancel(r.fake.world.runs[case.run_id], "user_cancelled")
        turn.handle.cancelled.set()
        await r.fake.click(case.run_id, "appr:b:once")
        await r.until(lambda: case.state == "cancelled")
    assert rt.fate == {"a": "killed", "b": "dropped"}


@pytest.mark.parametrize("shape", list(SHAPES))
async def test_an_expired_card_runs_nothing_and_a_late_click_says_so(
    tmp_path: Path, shape: str
) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        if shape == IN_TURN:
            rt.expire("a")
            await case.waits(2)
        if shape != ONE:
            if shape == AT_ONCE:
                rt.expire("a")
            await case.click("a", "once")
            assert rt.fate == {"a": "expired", "b": "asked"}
            await r.until(lambda: case.state == "waiting_input", "the wait for the other card")
            states = [q.json["state"] for q in r.requests("respondToInteraction")]
            assert states == ["rejected"]
            await case.click("b", "once")
            assert rt.fate["b"] == "running"
            rt.finish("b")
            await case.ended()
        else:
            rt.expire("a")
            await case.ended()
        assert case.state == "completed"
    assert rt.fate["a"] == "expired"


@pytest.mark.parametrize("shape", [AT_ONCE, IN_TURN])
async def test_answers_and_a_stop_after_a_lost_connection(tmp_path: Path, shape: str) -> None:
    opened, rt = _open(tmp_path, shape)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await r.fake.close_connections(1012)
        await case.click("a", "once")
        await case.waits(2)
        assert rt.fate == {"a": "running", "b": "asked"}
        await r.fake.close_connections(1012)
        await case.stop()
    assert rt.fate == {"a": "killed", "b": "dropped"}


async def test_a_run_that_ends_with_a_card_open_leaves_nothing_to_answer(tmp_path: Path) -> None:
    """Hermes gave the prompt up and answered; the card is inactive with the run (09 11.3)."""
    opened, rt = _open(tmp_path, AT_ONCE)
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await case.click("a", "deny")
        await case.waits(2)
        rt.expire("b")
        await case.ended()
        assert case.state == "completed"
        await r.until(lambda: case.thread_id not in r.handler._turns)
        assert r.handler._by_run == {}
    assert rt.fate == {"a": "refused", "b": "expired"}
    assert rt.interrupted == []


async def test_the_next_run_of_the_thread_waits_until_the_stop_is_done(tmp_path: Path) -> None:
    """The server ends the stopped run at once; its stop must not reach the next run's turn."""
    opened, rt = _open(tmp_path, AT_ONCE)
    gate = asyncio.Event()
    cancel = rt.cancel_background

    async def slow(thread_id: UUID) -> None:
        await gate.wait()
        await cancel(thread_id)

    rt.cancel_background = slow  # type: ignore[method-assign] # the stop takes its time
    async with opened as r:
        case = _Case(r, rt)
        await case.begin()
        await case.click("a", "once")
        await case.waits(2)
        await r.fake.cancel(case.run_id)
        await r.until(lambda: case.state == "cancelled")
        rt.script = answer_script
        following = await r.fake.trigger("Next.", thread_id=case.thread_id)
        await r.until(lambda: r.fake.run_state(following.run_id).state == "running")
        await r.fake.pass_time(0.5)
        started = len(rt.turns)
        gate.set()
        await r.until(lambda: r.finished(following.run_id))
        assert r.fake.run_state(following.run_id).state == "completed"
    assert (started, len(rt.turns)) == (1, 2)
    assert len(rt.interrupted) == 1
