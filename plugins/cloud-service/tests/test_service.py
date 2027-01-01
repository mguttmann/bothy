# SPDX-License-Identifier: Apache-2.0
"""The program as a process: socket, lock, health file, log, kill and restart.

It runs only for the time of a test, in the folder of the test, against the fake client.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import plistlib
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from conftest import SESSION, World

from bothy_cloud_service import journal, server
from bothy_cloud_service.config import ConfigError, load_config
from bothy_cloud_service.hostclock import HostClock

TESTS = Path(__file__).parent
SECRET = "alex-secret-text"

PARTS = """
import json, os
from pathlib import Path
from bothy_cloud_service.launchtree import launch_files
from bothy_cloud_service.ports import OwnerRun, Refused
from bothy_cloud_service.workrepo import Imported, Prepared

DESCRIBED = {"base": "", "input": None}

class Runs:
    def confirm(self, run):
        return OwnerRun(run, "thread-1") if run == "run-1" else Refused("not_owner_run")

class Work:
    repository = Path("/nonexistent")
    def __init__(self, folder): self.folder = folder
    def prepare(self, order, base, files):
        folder = self.folder / order.id
        for name, data in launch_files(DESCRIBED | {"order": order.id}, "x", "").items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        return Prepared(order.id, base, folder, "", (), ())
    def publish(self, prepared): pass
    def renew(self, order): pass
    def import_result(self, order, commit, tree):
        return Imported(order, commit, tree, "refs/x", (), (), ())
    def read_file(self, commit, path, max_bytes): return None
    def set_stop(self, order, *, stopped): pass
    def cleanup(self, order, *, work=False): pass

def runs(config): return Runs()
def work(config): return Work(config.state_dir)
"""


class Program:
    """One state folder and the process that works on it."""

    def __init__(self, world: World, folder: Path) -> None:
        self.world, self.folder, self.state = world, folder, folder / "s"
        source = folder / "source"
        source.mkdir()
        git = ["/usr/bin/git", "-C", str(source), "-c", "user.name=Alex"]
        git += ["-c", "user.email=alex@example.com"]
        for arguments in (
            ["init", "-q", "-b", "main"],
            ["commit", "-q", "--allow-empty", "-m", "x"],
        ):
            subprocess.run([*git, *arguments], check=True, env={"PATH": "/usr/bin:/bin"})
        (folder / "parts.py").write_text(PARTS, encoding="utf-8")
        self.config = folder / "config.toml"
        self.config.write_text(
            f'''[cloud]
client = "{world.client}"
state_dir = "{self.state}"
model = "model-large"
account_label = "main"
account_login = "{world.settings.config_dir}"
environment = "env_example1"
run_check = "parts:runs"
work_repository = "parts:work"
read_interval = 0.2
retry_min = 0.2
turn_settle = 0.1
send_timeout = 3
kill_grace = 1

[repositories]
example = "{source}"
''',
            encoding="utf-8",
        )
        self.config.chmod(0o600)
        self.process: subprocess.Popen[bytes] | None = None

    def spawn(self) -> subprocess.Popen[bytes]:
        paths = os.pathsep.join([str(TESTS.parent / "src"), str(self.folder)])
        return subprocess.Popen(
            [sys.executable, "-m", "bothy_cloud_service", "run", "--config", str(self.config)],
            env={"PATH": "/usr/bin:/bin", "PYTHONPATH": paths, "FOREIGN": SECRET},
            stderr=subprocess.PIPE,
        )

    def start(self) -> None:
        self.process = self.spawn()
        self.until(lambda: self.asks({"op": "list"})["ok"])

    def end(self, number: int = signal.SIGTERM) -> int:
        assert self.process is not None
        self.process.send_signal(number)
        code = self.process.wait(20)
        assert self.process.stderr is not None
        self.process.stderr.close()
        self.process = None
        return code

    def raw(self, data: bytes) -> bytes:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(20)
            connection.connect(str(self.state / "service.sock"))
            connection.sendall(data)
            with connection.makefile("rb") as answer:
                return answer.readline()

    def asks(self, request: dict[str, Any]) -> dict[str, Any]:
        return dict(json.loads(self.raw(json.dumps(request).encode() + b"\n")))

    def until(self, reached: Any, seconds: float = 25) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                if reached():
                    return
            except OSError:
                pass  # it does not listen yet
            time.sleep(0.05)
        raise AssertionError((self.state / "service.log").read_text())


@pytest.fixture
def program(world: World) -> Iterator[Program]:
    # The path of a socket is short, and the temporary folder of pytest is not.
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="bcs-") as folder:
        made = Program(world, Path(folder))
        yield made
        if made.process is not None:
            made.end(signal.SIGKILL)


START = {
    "op": "start_agent",
    "run": "run-1",
    "key": "one",
    "text": SECRET,
    "repository": "example",
    "base": "main",
    "want": "branch",
    "title": "Audit",
}


# CA-T42
def test_killed_in_the_middle_of_a_sending_and_started_again(
    program: Program, world: World
) -> None:
    import entries as e
    from test_launch import draw

    world.plan(launch={"steps": [{"take": True}, draw("created.txt")]}, send=["take-hang"])
    program.start()
    order = program.asks(START)["order"]

    def state() -> str:
        return str(program.asks({"op": "status", "order": order})["state"])

    program.until(lambda: state() == "starting")
    world.add(e.says("Working."))
    follow_up = {"op": "send", "order": order, "run": "run-1", "key": "two", "text": "And?"}
    program.asks(follow_up)
    program.until((world.folder / "taken").exists)
    program.end(signal.SIGKILL)

    program.start()
    assert program.asks(START)["order"] == order
    assert program.asks(follow_up)["order"] == order
    line = f"[bothy-result order={order} commit={'c' * 40} tree={'d' * 40}]"
    program.until(lambda: state() == "working")
    world.add(
        e.calls("Bash", "c1", command="python3 .bothy/order.py finish"),
        e.returns("c1", line),
        e.says("Done."),
        e.stop(),
    )
    program.until(lambda: state() == "finished")
    result = program.asks({"op": "result", "order": order})
    assert (result["commit"], result["text"]) == ("c" * 40, "Done.")
    assert result["session_url"].endswith(SESSION)
    assert len(world.calls("send")) == 1
    assert len(world.calls("launch")) == 1
    assert all(SECRET not in json.dumps(call["env"]) for call in world.calls("read"))

    assert program.end() == 0
    assert not (program.state / "service.sock").exists()
    health = json.loads((program.state / "health.json").read_text())
    assert health["running"] is False
    assert health["orders"] == {"finished": 1}
    assert health["starts"] == {"blocked": None, "runs": {}}
    log = (program.state / "service.log").read_text()
    assert {json.loads(line)["event"] for line in log.splitlines()} >= {
        "started",
        "launch",
        "ended",
    }
    for text in (SECRET, "And?", "Done.", str(world.settings.config_dir), str(program.folder)):
        assert text not in log
        assert text not in json.dumps(health)
    for path in (program.state, *program.state.rglob("*")):
        assert path.stat().st_mode & 0o077 == 0, path


# CA-T169
def test_the_program_answers_others_while_it_takes_a_repository(program: Program) -> None:
    """With the real times: the caller hears in time, well below the 30 seconds of Hermes."""
    command, go = program.folder / "find", program.folder / "go"
    found = json.dumps({"name": "website", "path": str(program.folder / "source")})
    command.write_text(f"#!/bin/sh\nwhile [ ! -e '{go}' ]; do sleep 0.05; done\necho '{found}'\n")
    command.chmod(0o755)
    text = program.config.read_text().replace(
        "[cloud]", f'[cloud]\nrepository_command = "{command}"'
    )
    program.config.write_text(text[: text.index("[repositories]")])
    program.start()
    order = START | {"repository": "Website"}
    with ThreadPoolExecutor(1) as pool:
        began = time.monotonic()
        first = pool.submit(program.asks, order)
        assert program.asks({"op": "list"}) == {"ok": True, "orders": []}
        assert not first.done()
        assert first.result(20)["error"]["code"] == "repository_checking"
        assert 9 < time.monotonic() - began < 15
    go.touch()
    assert program.asks(order)["ok"]
    program.end()
    kept = json.loads((program.state / "repositories.json").read_text())
    assert list(kept["taken"]) == ["website"]


# CA-T43
def test_one_service_per_state_folder(program: Program) -> None:
    program.start()
    second = program.spawn()
    _, errors = second.communicate(timeout=20)
    assert second.returncode == 2
    assert b"another service" in errors
    assert program.asks({"op": "list"})["ok"]  # the first one keeps its socket
    program.end(signal.SIGKILL)
    program.start()  # neither the lock nor the old socket is in the way


# CA-T44
def test_the_socket_is_for_this_user_and_for_whole_requests(program: Program) -> None:
    program.start()
    place = program.state / "service.sock"
    assert place.stat().st_mode & 0o777 == 0o600
    with socket.socket(socket.AF_UNIX) as connection:
        connection.connect(str(place))
        assert server.peer_uid(connection) == os.getuid()
    for data in (b"no json\n", b"[1]\n", b'{"op": 1}\n', b"x" * 262145 + b"\n"):
        answer = json.loads(program.raw(data) or b'{"ok": false}')
        assert answer["ok"] is False
    assert program.asks(START | {"run": "run-9"})["error"]["code"] == "not_owner_run"


def test_another_user_gets_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "peer_uid", lambda _: os.getuid() + 1)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="bcs-") as folder:
        path = Path(folder) / "s"
        requests: list[Any] = []  # `answer` catches what the handler raises, so it records

        def record(request: Any) -> dict[str, Any]:
            requests.append(request)
            return {}

        made = server.SocketServer(path, record)
        ours, theirs = socket.socketpair()
        with made, ours, theirs:
            theirs.sendall(b'{"op": "list"}\n')
            made.finish_request(ours, "")  # type: ignore[arg-type]
            ours.close()
            # The request stays unread. Linux then resets the connection, macOS ends it.
            with contextlib.suppress(ConnectionResetError):
                assert theirs.recv(10) == b""
        assert requests == []


def test_an_error_inside_does_not_show_its_text() -> None:
    def broken(_: Any) -> dict[str, Any]:
        raise OSError(SECRET)

    with (
        tempfile.TemporaryDirectory(dir="/tmp", prefix="bcs-") as folder,
        server.SocketServer(Path(folder) / "s", broken) as made,
    ):
        assert SECRET not in json.dumps(made.answer(b"{}\n"))


# ---- configuration, log, clock, plist ----------------------------------------------------------


def test_configuration(program: Program) -> None:
    config = load_config(program.config)
    assert config.limits.places_per_account == 15
    assert config.client_settings(Path("/srv/x")).send_timeout == 3.0
    text = program.config.read_text()
    for old, new in (
        ("read_interval = 0.2", "read_interval = 0"),
        ("read_interval = 0.2", "read_intervall = 1"),
        ("read_interval = 0.2", "places_per_account = 2.5"),
        ("read_interval = 0.2", "places_per_account = 0"),
        ("read_interval = 0.2", "places_per_account = true"),
        ("read_interval = 0.2", "orders_per_day = -1"),
        ("read_interval = 0.2", "read_interval = nan"),
        ("read_interval = 0.2", 'starts_paused = "no"'),
        ("read_interval = 0.2", "order_wrap_up_after = 14400"),
        ("read_interval = 0.2", "order_retention = 86400"),
        ('model = "model-large"', ""),
        ("[repositories]", "[other]"),
        ('example = "/', 'example = "'),
        ("[cloud]", "[cloud"),
    ):
        assert old in text
        program.config.write_text(text.replace(old, new))
        with pytest.raises(ConfigError):
            load_config(program.config)
    program.config.write_text(text.replace("read_interval = 0.2", "places_per_account = 500"))
    assert load_config(program.config).limits.places_per_account == 500
    program.config.write_text(text.replace("read_interval = 0.2", "orders_per_day = 0"))
    assert load_config(program.config).limits.orders_per_day == 0
    program.config.chmod(0o620)
    with pytest.raises(ConfigError):
        load_config(program.config)
    with pytest.raises(ConfigError):
        load_config(program.folder / "missing.toml")


def example(folder: Path) -> Path:
    """The configuration of the README as a file."""
    readme = (TESTS.parent / "README.md").read_text(encoding="utf-8")
    path = folder / "example.toml"
    path.write_text(readme.split("```toml\n")[1].split("```")[0], encoding="utf-8")
    path.chmod(0o600)
    return path


def test_the_work_repository_of_the_example(tmp_path: Path) -> None:
    path = example(tmp_path)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("[cloud]", "[cloud]\nfile_max_bytes = 5\nresult_max_commits = 7"))
    work = load_config(path).work_settings()
    assert (work.file_max_bytes, work.result_max_commits) == (5, 7)
    assert work.repository.parent == work.folder.parent == Path("/path/to/state")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('"https://code', '"https://alex:token@code'),
        ('"https://code', '"http://code'),
        ('"git@code.example.com:alex/', '"--upload-pack=x '),
        ('"/path/to/working-rules.md"', '"rules.md"'),
        ('"/path/to/working-rules.md"', '""'),
        ("work_session_url", "work_repository"),
        ("[repositories]", 'work_repository = "parts:work"\n[repositories]'),
    ],
)
def test_a_work_repository_that_is_refused(tmp_path: Path, old: str, new: str) -> None:
    path = example(tmp_path)
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match="work_"):
        load_config(path)


@pytest.mark.parametrize(
    ("old", "new", "said"),
    [
        (
            'work_repository = "parts:work"',
            'work_host_url = "/w"\nwork_session_url = "/w"\nwork_rules_file = "/nonexistent/x"',
            b"work_rules_file",
        ),
        ('"parts:runs"', '"parts:missing"', b"module:function"),
        ('account_label = "main"', "", b"account_label"),
        ('"env_example1"', '""', b"environment"),
    ],
)
def test_a_start_that_fails_says_why(program: Program, old: str, new: str, said: bytes) -> None:
    program.config.write_text(program.config.read_text().replace(old, new))
    process = program.spawn()
    _, errors = process.communicate(timeout=20)
    assert process.returncode == 2
    assert said in errors
    line = json.loads((program.state / "service.log").read_text().splitlines()[-1])
    assert (line["event"], line["level"]) == ("not_started", "error")
    assert line["code"] in ("part_missing", "account_missing", "work_file_missing")


def test_a_broken_order_is_named_in_log_and_health_file(program: Program) -> None:
    folder = program.state / "orders" / ("a" * 16)
    folder.mkdir(parents=True)
    (folder / "order.json").write_text("{")
    (program.state / "health.json").write_text('{"at": 1, "running": true}')
    process = program.spawn()
    process.communicate(timeout=20)
    assert process.returncode == 2
    line = json.loads((program.state / "service.log").read_text().splitlines()[-1])
    assert (line["code"], line["order"]) == ("order_broken", "a" * 16)
    health = json.loads((program.state / "health.json").read_text())
    assert (health["running"], health["reason"]) == (False, "order_broken")
    assert health["at"] > 1


def test_the_log_takes_names_only(tmp_path: Path) -> None:
    handler = journal.log_to(tmp_path / "log")
    try:
        journal.note("event", code="a text with spaces", order="abc", other="x")
        try:
            raise ValueError(SECRET)
        except ValueError as error:
            journal.failure("broken", error, order="abc")
    finally:
        logging.getLogger("bothy_cloud_service").removeHandler(handler)
        handler.close()
    first, second = [json.loads(line) for line in (tmp_path / "log").read_text().splitlines()]
    assert (first["code"], first["order"], "other" in first) == ("withheld", "abc", False)
    assert second["error"] == "ValueError"
    assert second["where"].startswith("test_service.py:")
    assert SECRET not in json.dumps(second)


def test_the_clock() -> None:
    wall, steady = [1798550000.0], [0.0]
    clock = HostClock(lambda: wall[0], lambda: steady[0])
    clock.saw(1798550000.0)
    assert clock.trusted()
    wall[0] -= 59
    assert clock.trusted()
    wall[0] -= 3600
    assert not clock.trusted()
    wall[0] += 3600
    assert clock.trusted()
    wall[0] += 7200  # ahead of the steady clock: somebody moved it
    assert not clock.trusted()
    wall[0] -= 7200
    assert clock.trusted()
    wall[0] += 7200
    steady[0] += 7200  # the host slept
    assert clock.trusted()
    wall[0] = 0.0
    for _ in range(3):
        assert not clock.trusted()  # before this program existed, however long it runs evenly
        wall[0] += 700
        steady[0] += 700


def test_the_launchd_template_is_whole() -> None:
    path = TESTS.parent / "launchd" / "com.example.bothy-cloud-service.plist"
    data = plistlib.loads(path.read_bytes())
    assert data["Label"] == path.stem
    assert data["ProgramArguments"][1:3] == ["run", "--config"]
    assert data["KeepAlive"] == {"SuccessfulExit": False}
    # Longer than a reading of the usage and a launch, each with its grace period.
    assert data["ExitTimeOut"] >= 260
    assert "EnvironmentVariables" not in data
