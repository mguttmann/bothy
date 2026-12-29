# SPDX-License-Identifier: Apache-2.0
"""Every wait on a client process ends, and the client sees only the environment it is given."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

from bothy_cloud_service import clientenv, process
from bothy_cloud_service.clientenv import ConfigFolderError, client_environment

DUMP = "import json, os, signal; print(json.dumps([dict(os.environ), str(signal.getsignal(13))]))"
# What the operating system or the Python of the probe itself adds after the start.
ADDED = {"LC_CTYPE", "__CF_USER_TEXT_ENCODING", "__PYVENV_LAUNCHER__", "PWD", "SHLVL", "_"}


def gone(pid: int, seconds: float = 20.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


# CA-T01
def test_environment_is_built_from_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "CLAUDE_CODE_CHILD_SESSION",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_CODE_ENTRYPOINT",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
        "ANTHROPIC_API_KEY",
        "GIT_DIR",
        "SOME_SECRET",
    ):
        monkeypatch.setenv(name, "leak")
    monkeypatch.setenv("HOME", "/leak")
    environment = client_environment(tmp_path / "login", terminal=False)
    ended = process.run([sys.executable, "-I", "-c", DUMP], environment, tmp_path, timeout=30)
    seen, broken_pipe = json.loads(ended.output)
    assert {k: v for k, v in seen.items() if k not in ADDED} == environment
    assert "leak" not in json.dumps(seen)
    assert set(environment) == {
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "TERM",
        "DISABLE_AUTOUPDATER",
        "CLAUDE_CONFIG_DIR",
    }
    assert broken_pipe  # the probe could read its own handler
    launch = client_environment(tmp_path / "login", terminal=True)
    assert launch["TERM"] == "xterm-256color"
    assert launch["CLAUDE_CODE_ASK_BEFORE_CLOUD_UPLOAD"] == "0"


# CA-T01
def test_the_everyday_login_is_refused(tmp_path: Path) -> None:
    home = Path(client_environment(tmp_path, terminal=False)["HOME"])
    with pytest.raises(ConfigFolderError):
        client_environment(home / ".claude", terminal=False)
    link = tmp_path / "link"
    link.symlink_to(home / ".claude")
    with pytest.raises(ConfigFolderError):
        client_environment(link, terminal=False)
    with pytest.raises(ConfigFolderError):
        client_environment(Path("relative"), terminal=False)


def test_the_everyday_login_under_another_spelling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a file system without regard to case, `.Claude` is the same folder."""
    (tmp_path / ".claude").mkdir()
    if not (tmp_path / ".Claude").exists():
        pytest.skip("this file system tells upper and lower case apart")
    account = types.SimpleNamespace(pw_dir=str(tmp_path), pw_name="alex")
    monkeypatch.setattr(clientenv.pwd, "getpwuid", lambda _uid: account)
    with pytest.raises(ConfigFolderError):
        client_environment(tmp_path / ".Claude", terminal=False)


# CA-T02
def test_a_hanging_client_is_ended_with_its_group(tmp_path: Path) -> None:
    child = (
        "import pathlib, subprocess, time; p = subprocess.Popen(['/bin/sleep', '60']);"
        "pathlib.Path('child').write_text(str(p.pid)); time.sleep(60)"
    )
    started = time.monotonic()
    ended = process.run([sys.executable, "-I", "-c", child], {}, tmp_path, timeout=3, grace=10)
    assert ended.timed_out
    assert ended.left is None
    assert time.monotonic() - started < 30
    assert gone(int((tmp_path / "child").read_text(encoding="utf-8")))


# CA-T02
def test_a_client_that_cannot_be_ended_is_left_and_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started = process.start(["/bin/sleep", "60"], {}, tmp_path, timeout=60)
    real = subprocess.Popen.wait

    def never(self: subprocess.Popen[bytes], timeout: float | None = None) -> int:
        assert timeout is not None, "a wait without a bound"
        raise subprocess.TimeoutExpired("client", timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", never)
    assert process.end(started, grace=0.1) == started.pid
    monkeypatch.setattr(subprocess.Popen, "wait", real)
    started.wait(timeout=20)


# CA-T02
def test_the_limit_holds_without_the_service(tmp_path: Path) -> None:
    """A service that dies leaves no client behind that can still send after the limit."""
    script = (
        "import os, sys; from pathlib import Path; from bothy_cloud_service import process;"
        "p = process.start(['/bin/sleep', '60'], {}, Path('/'), timeout=2);"
        "print(p.pid, flush=True); os._exit(0)"
    )
    out = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        check=True,
        timeout=60,
        env={"PYTHONPATH": str(Path(process.__file__).parents[1]), "PATH": os.environ["PATH"]},
    )
    assert gone(int(out.stdout))


# CA-T17
def test_a_limit_that_is_over_before_the_start(tmp_path: Path) -> None:
    ended = process.run(["/usr/bin/touch", "ran"], {}, tmp_path, timeout=-1, grace=5)
    assert not (tmp_path / "ran").exists()
    assert ended.never_started or ended.timed_out
    child = process.start(["/usr/bin/touch", "ran"], {}, tmp_path, timeout=-1, stderr=-1)
    _, errors = child.communicate(timeout=30)
    assert process.NEVER_STARTED in errors.decode()
    assert not (tmp_path / "ran").exists()


# CA-T17
@pytest.mark.parametrize("code", [0, 124, 127])
def test_a_program_that_ran_did_start(tmp_path: Path, code: int) -> None:
    ended = process.run(["/bin/sh", "-c", f"exit {code}"], {}, tmp_path, timeout=30)
    assert (ended.code, ended.never_started) == (code, False)


# CA-T17
def test_a_program_that_is_missing_is_no_exception(tmp_path: Path) -> None:
    ended = process.run([str(tmp_path / "missing")], {}, tmp_path, timeout=30)
    assert ended.never_started
    assert process.NEVER_STARTED not in ended.errors
    assert "missing" in ended.errors
    assert signal.getsignal(signal.SIGALRM) == signal.SIG_DFL  # nothing leaks into this process


# CA-T02
def test_no_child_survives_a_program_that_ended(tmp_path: Path) -> None:
    child = (
        "import pathlib, subprocess; n = subprocess.DEVNULL;"
        "p = subprocess.Popen(['/bin/sleep', '60'], stdin=n, stdout=n, stderr=n);"
        "pathlib.Path('child').write_text(str(p.pid))"
    )
    ended = process.run([sys.executable, "-I", "-c", child], {}, tmp_path, timeout=30)
    assert ended.code == 0
    assert gone(int((tmp_path / "child").read_text(encoding="utf-8")))


# CA-T02
def test_an_endless_output_ends_the_program(tmp_path: Path) -> None:
    started = time.monotonic()
    ended = process.run(["/usr/bin/yes"], {}, tmp_path, timeout=30, limit=100000)
    assert (ended.too_large, ended.code, ended.output, ended.left) == (True, None, b"", None)
    assert time.monotonic() - started < 20


def test_a_long_input_and_output_pass_at_the_same_time(tmp_path: Path) -> None:
    text = "0123456789\n" * 100000
    ended = process.run(["/bin/cat"], {}, tmp_path, timeout=30, text=text)
    assert ended.output.decode() == text
    # A program that does not read its input is no error.
    assert process.run(["/usr/bin/true"], {}, tmp_path, timeout=30, text=text).code == 0


# CA-T02
def test_a_client_on_a_terminal_ends_with_the_service(tmp_path: Path) -> None:
    """Also when the service was started so that it ignores a hang-up, as `nohup` does."""
    before = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    ours, theirs = os.openpty()
    try:
        client = process.start(
            ["/bin/sleep", "60"], {}, tmp_path, timeout=60, stdin=theirs, terminal=True
        )
    finally:
        signal.signal(signal.SIGHUP, before)
        os.close(theirs)
    time.sleep(1.0)
    os.close(ours)  # what the system does for a service that is gone
    try:
        assert client.wait(timeout=20) == -signal.SIGHUP
    finally:
        process.end(client, grace=5)
