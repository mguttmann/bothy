# SPDX-License-Identifier: Apache-2.0
"""Open approval cards against a real gateway: what the run shows and what the command does agree.

D-HERMES-PIN-064c0c9df2d1-6. The unit tests in ``tests/unit/test_open_cards.py`` hold most cells
of the matrix; here run the cells that depend on Hermes: a stop, an expiry and a lost connection
with two cards open at once (delegated tasks) or one after the other (a background command, then a
second command). Every command ticks into a file while it lives, so the file tells whether it runs.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from fake_hermes_kit import BoundTurn, HermesRig, HermesWorld, Profile, gateway_log, hermes_rig

pytestmark = pytest.mark.anyio

ONE, AT_ONCE, IN_TURN = "one", "at_once", "in_turn"
QUIET = 4.0
"""Seconds without a tick (one per 0.2 s) after which a command counts as dead."""


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class _Commands:
    """The commands of the scenario, each with its tick file."""

    def __init__(self, world: HermesWorld) -> None:
        # A folder of the world, which the gateway's sandbox may write; ``tmp_path`` follows TMPDIR.
        self.root = world.next_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def call(self, name: str, *, background: bool = False) -> dict[str, Any]:
        loop = f"for i in $(seq 1 600); do echo $i > {self.root}/{name}; sleep 0.2; done"
        arguments: dict[str, Any] = {"command": f"rm -r {self.root}/missing-{name}; {loop}"}
        # At most the installer's TERMINAL_MAX_FOREGROUND_TIMEOUT: above it Hermes starts the
        # command in the background and kills it with the subagent that asked for it.
        arguments |= {"background": True} if background else {"timeout": 120}
        return {"name": "terminal", "arguments": arguments}

    def ticks(self, name: str) -> str:
        path = self.root / name
        return path.read_text(encoding="utf-8") if path.exists() else ""

    async def alive(self, name: str) -> bool:
        before = self.ticks(name)
        await asyncio.sleep(QUIET)
        return self.ticks(name) != before

    async def ends(self, name: str) -> bool:
        """Whether the command dies soon: Hermes gives a stopped process a few seconds."""
        for _ in range(4):
            if not await self.alive(name):
                return True
        return False


def _script(shape: str, commands: _Commands) -> list[BoundTurn]:
    done = BoundTurn(text=("Done.",))
    if shape == ONE:
        return [BoundTurn(tool_calls=(commands.call("a"),)), done]
    if shape == IN_TURN:
        return [
            BoundTurn(tool_calls=(commands.call("a", background=True),)),
            BoundTurn(tool_calls=(commands.call("b"),)),
            done,
            done,
        ]
    goals = [{"goal": f"Remove the {n} probe folder", "context": "none"} for n in ("a", "b")]
    delegate = {"name": "delegate_task", "arguments": {"tasks": goals}}
    parent, child = {"requires_tool": "delegate_task"}, {"without_tool": "delegate_task"}
    return [
        BoundTurn(tool_calls=(delegate,), **parent),
        BoundTurn(text=("Started.",), **parent),
        BoundTurn(tool_calls=(commands.call("a"),), **child),
        BoundTurn(tool_calls=(commands.call("b"),), **child),
        BoundTurn(text=("Child done.",), **child),
        BoundTurn(text=("Child done.",), **child),
        BoundTurn(text=("Done.",), **parent),
        BoundTurn(text=("Done.",), **parent),
    ]


class _Case:
    def __init__(self, rig: HermesRig, commands: _Commands) -> None:
        self.rig, self.commands = rig, commands
        self.run_id: Any = None

    @property
    def state(self) -> str:
        return str(self.rig.fake.run_state(self.run_id).state)

    async def until(self, predicate: Any, what: str) -> None:
        try:
            await self.rig.until(predicate, what)
        except AssertionError as exc:
            raise AssertionError(f"{exc}\n{gateway_log(self.rig)}") from None

    def cards(self) -> list[dict[str, Any]]:
        return [m for m in self.rig.fake.messages if m["kind"] == "card"]

    async def waits(self, cards: int) -> None:
        await self.until(
            lambda: len(self.cards()) == cards and self.state == "waiting_input", f"{cards} cards"
        )

    async def click(self, card: int, choice: str) -> str:
        """Answer a card; returns its command's name once the adapter reported the answer."""
        shown = self.cards()[card]
        ids = [str(c["custom_id"]) for c in shown["components"]]
        clicked = await self.rig.fake.click(
            self.run_id, next(i for i in ids if i.endswith(f":{choice}"))
        )
        assert clicked is not None
        answer = self.rig.fake.world.interactions[clicked]
        await self.until(lambda: answer["state"] in ("acknowledged", "rejected"), "the answer")
        return "a" if "missing-a" in shown["content_md"] else "b"

    async def runs(self, name: str) -> None:
        await self.until(lambda: self.commands.ticks(name), f"command {name}")

    async def stop(self) -> None:
        await self.rig.fake.cancel(self.run_id)
        await self.until(lambda: self.state == "cancelled", "the stop")


def _profile(**approvals: Any) -> Profile:
    return Profile(
        toolsets=("todo", "delegation", "terminal"),
        config={"approvals": approvals} if approvals else {},
    )


@pytest.mark.parametrize("shape", [ONE, AT_ONCE, IN_TURN])
async def test_a_stop_ends_every_command(world: HermesWorld, shape: str) -> None:
    """With one of two cards still open, or with the last command running."""
    commands = _Commands(world)
    async with hermes_rig(
        world, _script(shape, commands), profile=_profile(), tool_class="host"
    ) as rig:
        case = _Case(rig, commands)
        case.run_id = (await rig.fake.trigger("Go.")).run_id
        await case.waits(2 if shape == AT_ONCE else 1)
        first = await case.click(0, "once")
        await case.runs(first)
        if shape != ONE:
            await case.waits(2)
        assert await commands.alive(first)
        await case.stop()
        assert await commands.ends(first), gateway_log(rig)
        if shape != ONE:
            other = "b" if first == "a" else "a"
            assert commands.ticks(other) == "", gateway_log(rig)


async def test_a_stop_after_both_answers_ends_both_commands(world: HermesWorld) -> None:
    commands = _Commands(world)
    async with hermes_rig(
        world, _script(AT_ONCE, commands), profile=_profile(), tool_class="host"
    ) as rig:
        case = _Case(rig, commands)
        case.run_id = (await rig.fake.trigger("Go.")).run_id
        await case.waits(2)
        await case.runs(await case.click(0, "once"))
        await rig.fake.close_connections(1012)
        await case.waits(2)
        await case.runs(await case.click(1, "once"))
        assert await commands.alive("a")
        assert await commands.alive("b")
        await case.stop()
        assert await commands.ends("a"), gateway_log(rig)
        assert await commands.ends("b"), gateway_log(rig)


@pytest.mark.parametrize("shape", [AT_ONCE, IN_TURN])
async def test_a_stop_before_any_answer_starts_nothing(world: HermesWorld, shape: str) -> None:
    commands = _Commands(world)
    async with hermes_rig(
        world, _script(shape, commands), profile=_profile(), tool_class="host"
    ) as rig:
        case = _Case(rig, commands)
        case.run_id = (await rig.fake.trigger("Go.")).run_id
        await case.waits(2 if shape == AT_ONCE else 1)
        await case.stop()
        await asyncio.sleep(QUIET)
        assert (commands.ticks("a"), commands.ticks("b")) == ("", ""), gateway_log(rig)


async def test_expired_cards_start_nothing_and_the_run_ends(world: HermesWorld) -> None:
    """Nobody answers; the unit tests hold the answer after an expiry."""
    commands = _Commands(world)
    async with hermes_rig(
        world,
        _script(AT_ONCE, commands),
        profile=_profile(timeout=8, gateway_timeout=8),
        tool_class="host",
    ) as rig:
        case = _Case(rig, commands)
        case.run_id = (await rig.fake.trigger("Go.")).run_id
        await case.waits(2)
        await case.until(lambda: rig.finished(case.run_id), "the end of the run")
        assert case.state == "completed", gateway_log(rig)
        assert (commands.ticks("a"), commands.ticks("b")) == ("", ""), gateway_log(rig)
