# SPDX-License-Identifier: Apache-2.0
"""Every state root is swept at the start and each SWEEP_INTERVAL afterwards (issue 1232)."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from bothy_sdk.testing._patience import eventually
from unit.test_main import config as config_file

from claude_code_runner import app
from claude_code_runner.app import Runner, RunnerHandler
from claude_code_runner.config import load_config
from claude_code_runner.statedir import ensure_private_dir, hosted_dir

pytestmark = pytest.mark.anyio

AGENT = "0192d3a0-0000-7000-8000-0000000000b1"


def _old_stream(root: Path, name: str) -> Path:
    path = root / "sessions" / "s" / name
    ensure_private_dir(path.parent)
    path.write_text("x")
    past = time.time() - 365 * 24 * 3600
    os.utime(path, (past, past))
    return path


def test_the_start_sweeps_the_folder_of_a_hosted_agent_too(tmp_path: Path) -> None:
    # Before, a hosted agent's folder was swept only after a turn of that agent.
    config = load_config(config_file(tmp_path))
    ensure_private_dir(config.state_dir)
    own = _old_stream(config.state_dir, "own.stream.jsonl")
    hosted = _old_stream(hosted_dir(config.state_dir, AGENT), "hosted.stream.jsonl")
    Runner(config, {})._startup_files()
    assert not own.exists()
    assert not hosted.exists()


async def test_the_timer_sweeps_every_root_and_keeps_active_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_config(config_file(tmp_path))
    ensure_private_dir(config.state_dir)
    handler = RunnerHandler(config, {})
    monkeypatch.setattr(app, "SWEEP_INTERVAL", 0.01)
    hosted = hosted_dir(config.state_dir, AGENT)
    stream = _old_stream(hosted, "r.stream.jsonl")
    busy = hosted / "tmp" / "run-busy" / "old.txt"
    ensure_private_dir(busy.parent)
    busy.write_text("x")
    past = time.time() - 365 * 24 * 3600
    for path in (busy, busy.parent):
        os.utime(path, (past, past))
    monkeypatch.setattr(handler, "active_runs", lambda: {"run-busy"})
    handler.start_sweep()
    try:
        await eventually(lambda: not stream.exists(), "the hosted stream swept")
        assert busy.exists()
    finally:
        await handler.close()


async def test_the_timer_survives_a_state_folder_it_cannot_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_config(config_file(tmp_path))
    ensure_private_dir(config.state_dir)
    handler = RunnerHandler(config, {})
    monkeypatch.setattr(app, "SWEEP_INTERVAL", 0.01)
    calls: list[int] = []

    def roots(state_dir: Path) -> list[Path]:
        calls.append(1)
        if len(calls) == 1:
            raise PermissionError("hosted")
        return [state_dir]

    monkeypatch.setattr(app, "state_roots", roots)
    handler.start_sweep()
    try:
        await eventually(lambda: len(calls) >= 2, "a second interval after the error")
    finally:
        await handler.close()
