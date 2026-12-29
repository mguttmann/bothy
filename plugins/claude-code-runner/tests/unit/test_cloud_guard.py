# SPDX-License-Identifier: Apache-2.0
"""The hook on local agents (docs/spec/28-cloud-agents.md 19.4, CA-10)."""

from __future__ import annotations

import io
import json
import socket
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fake_cloud import FakeCloud
from scenarios import conftest as scenarios

from claude_code_runner import cloudguard
from claude_code_runner.cloudguard import decide, free_places, local_reason, main, starts_agent

short_dir = scenarios.short_dir


@pytest.fixture
def cloud(short_dir: Path) -> Iterator[FakeCloud]:
    fake = FakeCloud(short_dir / "c", lambda run: "thread").start()
    yield fake
    fake.stop()


def _call(tool: str = "Agent", **given: Any) -> dict[str, Any]:
    return {"tool_name": tool, "tool_input": given or {"prompt": "Review it"}}


def _order(cloud: FakeCloud, count: int = 1) -> None:
    given = {"title": "t", "text": "x", "repository": "r", "base": "main", "want": "report"}
    for _ in range(count):
        cloud.op_start_agent(run="run", key=str(len(cloud.orders)), **given)


# CA-T70
@pytest.mark.parametrize("tool", ["Agent", "Task", "Workflow"])
def test_the_three_stages(cloud: FakeCloud, tool: str) -> None:
    found = {
        stage: decide(_call(tool), stage=stage, state=cloud.folder, run="run")
        for stage in cloudguard.STAGES
    }
    assert {k: v and v["refused"] for k, v in found.items()} == {
        "log": False,
        "prefer": True,
        "always": True,
    }


def test_prefer_lets_a_call_through_while_no_place_is_free(cloud: FakeCloud) -> None:
    _order(cloud, 2)
    account = {"label": "one", "hold": None, "places": 2}
    cloud.health(accounts=[{**account, "free": 0}])
    call = _call()
    assert decide(call, stage="prefer", state=cloud.folder, run="run") == {
        "tool": "Agent",
        "stage": "prefer",
        "refused": False,
        "free": 0,
        "why": "no_place",
    }
    always = decide(call, stage="always", state=cloud.folder, run="run")
    assert always is not None
    assert always["refused"]
    cloud.end(cloud.orders[0]["order"])
    cloud.health(accounts=[{**account, "free": 1}])
    again = decide(call, stage="prefer", state=cloud.folder, run="run")
    assert again is not None
    assert again["refused"]


@pytest.mark.parametrize("stage", ["prefer", "always"])
def test_without_the_service_every_call_passes(cloud: FakeCloud, stage: str) -> None:
    cloud.stop()
    note = decide(_call(), stage=stage, state=cloud.folder, run="run")
    assert note is not None
    assert (note["refused"], note["why"]) == (False, "service_silent")


def test_a_service_that_hangs_does_not_hold_the_session(
    short_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloudguard, "ASK_SECONDS", 0.2)
    with socket.socket(socket.AF_UNIX) as deaf:
        deaf.bind(str(short_dir / "service.sock"))
        deaf.listen()
        note = decide(_call(), stage="always", state=short_dir, run="run")
    assert note is not None
    assert not note["refused"]


def test_subagents_pass(cloud: FakeCloud) -> None:
    call = {**_call(), "agent_id": "a0123456789abcdef"}
    note = decide(call, stage="always", state=cloud.folder, run="run")
    assert note is not None
    assert (note["refused"], note["why"]) == (False, "subagent")


@pytest.mark.parametrize(
    ("command", "agent"),
    [
        ("claude -p 'review'", True),
        ("cd /x && FOO=1 /opt/bin/claude --model m --print < in", True),
        ("nohup claude --bg 'x' &", True),
        ("timeout -k 5 600 claude -p x", True),
        ("echo x | claude -p", True),
        ("zsh -lc 'claude -p x'", True),
        ("claude --version", False),
        ("claude agents --json", False),
        ("grep -rn 'claude -p' docs", False),
        ('git commit -m "docs: claude -p"', False),
        ("ls claude; mkdir -p x", False),
        ("cat <<'E'\nit's\nE\nclaude -p x", True),
        ("cat <<'E' > note.md\nclaude -p x\nE", False),
        ("cat <<-E | tee note.md\n\tclaude --bg it's\n\tE\nls", False),
        ("git commit -F - <<E\nclaude -p\nE\nclaude -p x", True),
        ("bash <<'E'\nclaude -p x\nE", True),
        ("cd /x && zsh -s <<E\nls\nE", False),
        ("grep x <<< 'claude -p'", False),
        ("echo '<<E'\nclaude -p x", True),
    ],
)
def test_which_shell_lines_start_an_agent(command: str, agent: bool) -> None:
    assert starts_agent(command) is agent


@pytest.mark.parametrize(
    ("given", "reason"),
    [
        ({"prompt": "Look.\nlocal: the simulator"}, "the simulator"),
        ({"description": "Local: keychain", "prompt": "x"}, "keychain"),
        ({"script": "// local: reads the screen\nrun()"}, "reads the screen"),
        ({"command": "claude -p x  # local: probe"}, "probe"),
        ({"prompt": "local:"}, None),
        ({"prompt": "the local: part"}, None),
    ],
)
def test_the_reason_of_the_owner(given: dict[str, Any], reason: str | None) -> None:
    assert local_reason(given) == reason


# CA-T142
def test_which_health_leaves_places() -> None:
    now = 1000.0

    def free(*accounts: dict[str, Any], orders: Any = (), **members: Any) -> int:
        return free_places({"at": now, "accounts": list(accounts), **members}, orders, now)

    good = {"label": "a", "hold": None, "places": 15, "free": 5}
    assert free(good, {"label": "b", "free": 2}) == 7
    assert free(good, {"label": "b", "hold": None, "places": 15, "free": 0}) == 5
    # The service alone decides: every account full, and one that does not say what is free.
    assert free({**good, "free": 0}, {**good, "label": "b", "free": 0}) == 0
    for unknown in (None, True, "5", -3):
        assert free({**good, "free": unknown}) == 0
    assert free({k: v for k, v in good.items() if k != "free"}) == 0
    assert free(good, clock_trusted=False) == 0
    assert free(good, running=False) == 0
    assert free_places({"at": now - 120, "accounts": [good]}, [], now) == 0
    assert free(good, orders=[{"run_state": "queued", "ended": False}]) == 4
    # An order that began after the file was written; the file knows of the first one.
    began = [{"run_state": "running", "ended": False, "account": "a"}] * 3
    assert free(good, orders=began, places_taken={"a": 1}) == 3


# CA-T70
def test_prefer_lets_a_call_through_while_nothing_can_start(cloud: FakeCloud) -> None:
    def note(stage: str = "prefer") -> Any:
        return decide(_call(), stage=stage, state=cloud.folder, run="run")

    assert note()["refused"]
    for starts in (
        {"blocked": "starts_paused", "runs": {}},
        {"blocked": None, "runs": {"run": "run_limit"}},
    ):
        cloud.health(starts=starts)
        found = note()
        assert (found["refused"], found["why"]) == (False, "cannot_start")
        assert found["cause"] in ("starts_paused", "run_limit")
        assert note("always")["refused"]
    cloud.health(starts={"blocked": None, "runs": {"other": "run_limit"}})
    assert note()["refused"]
    cloud.health()
    cloud.refuse = "run_not_confirmed_now"
    order = {"title": "t", "text": "x", "repository": "r", "base": "main", "want": "report"}
    cloud.answer({"op": "start_agent", "run": "run", "key": "k", **order})
    assert note()["cause"] == "run_not_confirmed_now"


def _main(
    cloud: FakeCloud, log: Path, text: str, monkeypatch: pytest.MonkeyPatch, stage: str = "always"
) -> int:
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    words = ["--stage", stage, "--state", str(cloud.folder)]
    return main([*words, "--log", str(log), "--run", "r1"])


def test_the_log_names_the_call_and_not_its_text(
    cloud: FakeCloud,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = tmp_path / "guard.jsonl"
    assert _main(cloud, log, json.dumps(_call(prompt="secret text")), monkeypatch) == 2
    assert "start_agent" in capsys.readouterr().err
    assert _main(cloud, log, json.dumps(_call("Bash", command="ls")), monkeypatch) == 0
    [line] = log.read_text().splitlines()
    assert "secret text" not in line
    entry = json.loads(line)
    assert abs(entry.pop("at") - time.time()) < 60
    assert entry["run"] == "r1"
    assert log.stat().st_mode & 0o777 == 0o600
    monkeypatch.setattr(cloudguard, "_LOG_BYTES", 1)
    assert _main(cloud, log, json.dumps(_call()), monkeypatch, "log") == 0
    assert (tmp_path / "guard.jsonl.1").exists()


@pytest.mark.parametrize("text", ["", "no json", "[]", '{"tool_name": "Agent", "tool_input": 3}'])
def test_a_broken_call_never_stops_the_session(
    cloud: FakeCloud, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    assert _main(cloud, tmp_path / "missing" / "log", text, monkeypatch) == 0
