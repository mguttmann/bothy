# SPDX-License-Identifier: Apache-2.0
"""The hook on local agents (docs/spec/28-cloud-agents.md 19.4, CA-10)."""

from __future__ import annotations

import fcntl
import io
import json
import os
import socket
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from bothy_sdk.testing.fake_cloud import FakeCloud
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
        ({"prompt": "Look.\r\n\r\n \t * \tlocal: a list"}, "a list"),
        ({"prompt": "#\n\nlocal: below"}, "below"),
    ],
)
def test_the_reason_of_the_owner(given: dict[str, Any], reason: str | None) -> None:
    assert local_reason(given) == reason


# CA-T147
@pytest.mark.parametrize("blank", ["\n", " ", " \n", "#\n", " #", "\r\n"])
def test_many_blanks_take_no_time(blank: str) -> None:
    started = time.process_time()
    assert local_reason({"prompt": blank * 20000 + "x"}) is None
    assert local_reason({"prompt": blank * 20000 + "\nlocal: here"}) == "here"
    assert time.process_time() - started < 1.0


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
    for old in (now - 120, float("nan"), float("inf"), float("-inf"), None):
        assert free_places({"at": old, "accounts": [good]}, [], now) == 0
    assert free(good, orders=[{"run_state": "queued", "ended": False}]) == 4
    # An order that began after the file was written; the file knows of the first one.
    began = [{"run_state": "running", "ended": False, "account": "a"}] * 3
    assert free(good, orders=began, places_taken={"a": 1}) == 3
    # A limit over all accounts gave its rest to one of them; an order on another uses it up too.
    full = {**good, "label": "b", "free": 0}
    other = [{**began[0], "account": "b"}]
    assert free(full, good, orders=other, places_left=5) == 4
    assert free(good, {**good, "label": "b"}, places_left=3) == 3
    assert free(good, places_left=None) == 5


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


def _hooks(cloud: FakeCloud, count: int, log: Path) -> list[int]:
    """So many hooks at once, each a process of its own as the client starts them."""
    words = ["--stage", "prefer", "--state", str(cloud.folder), "--log", str(log), "--run", "r"]
    hooks = [
        subprocess.Popen(
            [sys.executable, "-I", "-m", "claude_code_runner.cloudguard", *words],
            stdin=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(count)
    ]
    for hook in hooks:
        assert hook.stdin is not None
        hook.stdin.write(json.dumps(_call()).encode())
        hook.stdin.close()
    return sorted(hook.wait(30) for hook in hooks)


# CA-T144
def test_calls_at_the_same_time_share_the_free_places(cloud: FakeCloud, tmp_path: Path) -> None:
    """A team starts its agents at once; only as many go to the cloud as it has places."""
    account = {"label": "one", "hold": None, "places": 15, "free": 2}
    cloud.health(accounts=[account])
    assert _hooks(cloud, 5, tmp_path / "log") == [0, 0, 0, 2, 2]
    lines = [json.loads(line) for line in (tmp_path / "log").read_text().splitlines()]
    assert Counter(line["why"] for line in lines) == {"no_place": 3, "cloud_has_room": 2}
    assert _hooks(cloud, 1, tmp_path / "log") == [0]
    cloud.health(accounts=[account])  # newer, but the orders may not be there yet
    assert _hooks(cloud, 2, tmp_path / "log") == [0, 0]
    claims = cloud.folder / cloudguard.CLAIMS_NAME
    first, second = json.loads(claims.read_text())
    claims.write_text(json.dumps([first - 31, second - 31]))
    assert _hooks(cloud, 3, tmp_path / "log") == [0, 2, 2]
    # After that time a refusal still counts while the health file is older than it.
    now = time.time()
    claims.write_text(json.dumps([now - 35, now - 35]))
    cloud.health(accounts=[account], at=now - 40)
    assert _hooks(cloud, 1, tmp_path / "log") == [0]


# CA-T144
@pytest.mark.parametrize(
    "fault", ["locked", "broken", "huge", "folder", "link", "pipe", "unwritable"]
)
def test_a_count_that_cannot_be_kept_lets_the_call_pass(
    cloud: FakeCloud, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    monkeypatch.setattr(cloudguard, "_LOCK_SECONDS", 0.1)
    path = cloud.folder / cloudguard.CLAIMS_NAME

    def note(stage: str = "prefer") -> Any:
        return decide(_call(), stage=stage, state=cloud.folder, run="run")

    held = None
    if fault == "locked":
        held = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(held, fcntl.LOCK_EX)
    elif fault == "broken":
        path.write_text("[1, ")
    elif fault == "huge":
        path.write_text(f"[{'9' * 400}]")
    elif fault == "folder":
        path.mkdir()
    elif fault == "link":
        path.symlink_to(tmp_path / "elsewhere")
    elif fault == "pipe":
        os.mkfifo(path)
    else:
        path.touch()
        path.chmod(0o400)
    began = time.monotonic()
    found = note()
    assert (found["refused"], found["why"]) == (False, "not_counted")
    assert time.monotonic() - began < 2
    assert note("always")["refused"]  # that stage needs no count
    assert not (tmp_path / "elsewhere").exists()
    if held is not None:
        os.close(held)
    if fault in ("locked", "broken", "huge"):  # it does not stay so
        assert note()["refused"]


# CA-T144
def test_what_a_clock_that_ran_ahead_left_does_not_count(cloud: FakeCloud) -> None:
    ahead = json.dumps([time.time() + 4000] * 9)
    (cloud.folder / cloudguard.CLAIMS_NAME).write_text(ahead)
    note = decide(_call(), stage="prefer", state=cloud.folder, run="run")
    assert note is not None
    assert note["refused"]
