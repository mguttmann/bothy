# SPDX-License-Identifier: Apache-2.0
"""The world of a test: a fake client, the service behind it and a clock the test moves."""

from __future__ import annotations

import json
import os
import signal
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import entries
import pytest

from bothy_cloud_service.conversation import Conversation
from bothy_cloud_service.settings import ClientSettings

FAKE = Path(__file__).with_name("fake_client.py")
SESSION = "session_01ExampleExampleExample99"


class Clock:
    """A wall clock that only the test moves on, starting at the real time."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class World:
    """One fake client with its plan, its transcript and the record of its starts."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir()
        self.client = folder / "client"
        self.client.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" -I "{FAKE}" "{folder}" "$@"\n', encoding="utf-8"
        )
        self.client.chmod(0o755)
        self.write([])
        self.plan()
        self.settings = ClientSettings(
            client=self.client,
            config_dir=folder / "login",
            work_dir=folder / "work",
            launch_timeout=30.0,
            send_timeout=30.0,
            read_timeout=30.0,
            kill_grace=5.0,
        )

    def plan(self, **plan: Any) -> None:
        (self.folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")

    def write(self, entries: list[dict[str, Any]]) -> None:
        text = "".join(json.dumps(entry) + "\n" for entry in entries)
        (self.folder / "entries.jsonl").write_text(text, encoding="utf-8")

    def entries(self) -> list[dict[str, Any]]:
        return self._lines("entries.jsonl")

    def add(self, *entries: dict[str, Any]) -> None:
        self.write([*self.entries(), *entries])

    def release(self) -> None:
        """The busy session comes to its queue: the late messages enter the transcript."""
        for line in self._lines("late.jsonl"):
            self.add(entries.queued(line))
        (self.folder / "late.jsonl").unlink()

    def finish_turn(self, clock: Clock) -> None:
        """A turn ends long after the last hand-over, and the clock moves on behind it."""
        clock.now += 300
        self.add(entries.says("Done."), entries.stop(timestamp=entries.moment(clock.now)))
        clock.now += 61

    def calls(self, kind: str) -> list[dict[str, Any]]:
        return [call for call in self._lines("calls.jsonl") if call["kind"] == kind]

    def keys(self) -> bytes:
        path = self.folder / "keys"
        return path.read_bytes() if path.exists() else b""

    def _lines(self, name: str) -> list[dict[str, Any]]:
        path = self.folder / name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    """A world whose left-over fake clients are killed at the end."""
    made = World(tmp_path / "world")
    yield made
    for kind in ("launch", "send", "read"):
        for call in made.calls(kind):
            try:
                os.kill(call["pid"], signal.SIGKILL)
            except ProcessLookupError:
                continue


@pytest.fixture
def clock() -> Clock:
    """A wall clock that stands still until the test moves it."""
    import time

    return Clock(time.time())


@pytest.fixture
def conversation(world: World, clock: Clock, tmp_path: Path) -> Conversation:
    """A conversation whose session is already known."""
    made = Conversation(world.settings, tmp_path / "conversation", wall=clock, steady=clock)
    made.adopt(SESSION)
    return made
