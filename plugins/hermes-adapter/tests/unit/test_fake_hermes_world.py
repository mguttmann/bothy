# SPDX-License-Identifier: Apache-2.0
"""What the Fake-Hermes kit does around every test and at the end of a session.

A gateway start waits for the adapter's first heartbeat and a gateway stop for the adapter's
close, so both stay short (docs/decisions.d/CI-TEST-SHARDS.md). CI runs the files of
tests/fake_hermes in shards, each with a Hermes of its own, so every session checks its own.
"""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import fake_hermes_kit
import pytest
from bothy_sdk.testing._fake_base import DEFAULT_TIMINGS
from fake_hermes_kit import HermesRig, HermesWorld, hermes_rig, provision_world
from hermes_harness.integrity import IntegrityError

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    done = subprocess.CompletedProcess([], 0, "installed", "")
    monkeypatch.setattr(HermesRig, "installer", lambda *_: done)
    coverage_dir = tmp_path / "cov"
    coverage_dir.mkdir()
    return SimpleNamespace(
        next_dir=lambda: tmp_path / "01",
        install=SimpleNamespace(venv=tmp_path / "venv"),
        coverage_rc=tmp_path / "coveragerc",
        coverage_dir=coverage_dir,
    )


async def test_the_fake_server_answers_while_the_gateway_stops(world: Any) -> None:
    """The adapter closes its connection on SIGTERM and waits for the server's answer; the
    FakeServer runs on the test's event loop, so the stop must not hold that loop."""
    loop = asyncio.get_running_loop()
    answered: list[bool] = []

    async def answer() -> bool:
        return True

    class Gateway:
        def stop(self) -> None:
            future = asyncio.run_coroutine_threadsafe(answer(), loop)
            try:
                answered.append(future.result(timeout=5))
            except TimeoutError:
                answered.append(False)

    async with hermes_rig(world, [], start=False) as rig:
        rig.gateway = Gateway()  # type: ignore[assignment]
    assert answered == [True]


async def test_a_gateway_start_waits_seconds_for_the_first_heartbeat(world: Any) -> None:
    """The first heartbeat comes after a random part of the interval; the server's deadline for
    a missing one stays the one of the defaults."""

    def deadline(timings: Any) -> float:
        misses: float = timings["sync.heartbeat_miss_limit"] + 1
        return misses * float(timings["sync.heartbeat_interval"])

    async with hermes_rig(world, [], start=False) as rig:
        timings = rig.fake.world.timings
        assert timings["sync.heartbeat_interval"] <= 10
        assert deadline(timings) == deadline(dict(DEFAULT_TIMINGS))


@pytest.mark.parametrize("changed", [None, "checkout", "installed"])
def test_every_session_ends_with_the_integrity_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str | None
) -> None:
    install = SimpleNamespace(venv=tmp_path / "venv", checkout=tmp_path / "checkout")
    state = {"checkout": "a", "installed": "a"}
    released: list[Any] = []
    for name, stand_in in {
        "make_root": lambda: tmp_path / "root",
        "provision": lambda _pin, _root: install,
        "release": released.append,
        "_freeze": lambda _python: {},
        "_add_adapter": lambda _install, root: (root / "rc", root / "cov"),
        "snapshot_checkout": lambda _checkout: state["checkout"],
        "installed_digest": lambda _venv: state["installed"],
    }.items():
        monkeypatch.setattr(fake_hermes_kit, name, stand_in)
    options = {"--hermes-version": "pin", "--hermes-canary": None}
    request: Any = SimpleNamespace(config=SimpleNamespace(getoption=options.get))
    session = provision_world(request)
    world: HermesWorld = next(session)
    assert world.checkout == "a"  # type: ignore[comparison-overlap]
    if changed is None:
        with pytest.raises(StopIteration):
            next(session)
    else:
        state[changed] = "b"
        with pytest.raises(IntegrityError):
            next(session)
    # The throwaway installation is removed either way.
    assert released == [install]
