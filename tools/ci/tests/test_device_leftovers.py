# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/ci/device_leftovers.py, a run's leftover device processes (FIX-no-adb-host)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import device_leftovers
import pytest
from device_leftovers import Proc

ADB_SERVER = "adb -L tcp:5037 fork-server server --reply-fd 4"


@pytest.mark.parametrize(
    ("value", "seconds"),
    [("00:07", 7), ("01:02", 62), ("01:00:00", 3600), ("13-01:02:03", 13 * 86400 + 3723)],
)
def test_parse_etime(value: str, seconds: int) -> None:
    assert device_leftovers.parse_etime(value) == seconds


@pytest.mark.parametrize(
    ("command", "tool"),
    [
        (ADB_SERVER, "adb"),
        ("/opt/android-sdk/platform-tools/adb devices", "adb"),
        ("/opt/flutter/bin/cache/artifacts/engine/darwin-x64/flutter_tester --x", "flutter_tester"),
        ("/sdk/emulator/emulator -avd e2e -port 5560", "emulator"),
        ("/sdk/emulator/qemu/darwin-aarch64/qemu-system-aarch64-headless -avd e2e", "emulator"),
        # A qemu VM without -avd is no Android emulator (a Windows test VM on the same host).
        ("/VMs/qemu/bin/qemu-system-aarch64 -name win11-test -machine virt", None),
        ("/usr/bin/python3 adb.py", None),
        ("adbd", None),
        ("", None),
    ],
)
def test_tool_of(command: str, tool: str | None) -> None:
    assert device_leftovers.tool_of(command) == tool


def _check(
    tmp_path: Path, procs: list[Proc], cwds: dict[int, Path], *, kill: bool = True
) -> tuple[int, list[int], list[str]]:
    ended: list[int] = []
    lines: list[str] = []

    def terminate(pid: int) -> bool:
        ended.append(pid)
        return True

    rc = device_leftovers.check(
        1000.0,
        tmp_path / "run",
        kill=kill,
        own_pgid=50,
        table=lambda: procs,
        cwd=cwds.get,
        terminate=terminate,
        say=lines.append,
    )
    return rc, ended, lines


def test_only_processes_of_the_run_are_ended(tmp_path: Path) -> None:
    run = tmp_path / "run"
    other = tmp_path / "other"
    procs = [
        # Older than the run, though in its tree (the server of CU-04 seen on 2026-12-09).
        Proc(11, 11, 900.0, ADB_SERVER),
        # Started by the run: a session of its own, but its cwd is in the run's tree.
        Proc(12, 12, 1001.0, ADB_SERVER),
        # Started by the run in its process group, cwd elsewhere.
        Proc(13, 50, 1002.0, "/f/flutter_tester --enable-vm-service"),
        # Started during the run by someone else: another tree and another process group.
        Proc(14, 14, 1003.0, "/sdk/emulator/emulator -avd x"),
        # Not a device tool.
        Proc(15, 50, 1004.0, "/usr/bin/sleep 100"),
    ]
    cwds = {11: run, 12: run / "packages" / "device_key", 13: other, 14: other}
    rc, ended, lines = _check(tmp_path, procs, cwds)
    assert rc == 0
    assert ended == [12, 13]
    text = "\n".join(lines)
    assert "left running adb pid 11 (older than the run" in text
    assert "ended adb pid 12 of this run" in text
    assert "ended flutter_tester pid 13 of this run" in text
    assert "left running emulator pid 14 (not of this run" in text
    assert "pid 15" not in text


def test_no_kill_reports_the_run_s_processes_and_fails(tmp_path: Path) -> None:
    rc, ended, lines = _check(
        tmp_path, [Proc(12, 12, 1001.0, ADB_SERVER)], {12: tmp_path / "run"}, kill=False
    )
    assert rc == 1
    assert ended == []
    assert "adb pid 12 of this run running (--no-kill)" in lines[0]


def test_a_process_that_survives_the_kill_fails_the_check(tmp_path: Path) -> None:
    lines: list[str] = []
    rc = device_leftovers.check(
        1000.0,
        tmp_path,
        own_pgid=12,
        table=lambda: [Proc(12, 12, 1001.0, ADB_SERVER)],
        cwd=lambda _pid: None,
        terminate=lambda _pid: False,
        say=lines.append,
    )
    assert rc == 1
    assert "adb pid 12 of this run still running" in lines[0]


def test_nothing_to_report(tmp_path: Path) -> None:
    rc, ended, lines = _check(tmp_path, [], {})
    assert (rc, ended) == (0, [])
    assert lines == ["device-leftovers: no adb, flutter_tester or emulator process"]


def _daemon(name: str, folder: Path, cwd: Path) -> subprocess.Popen[bytes]:
    """A real process whose command is `name` in a session of its own, like `adb fork-server`."""
    folder.mkdir(parents=True, exist_ok=True)
    cwd.mkdir(parents=True, exist_ok=True)
    exe = folder / name
    # A link keeps the signed binary (a copy of a macOS system binary is killed at exec) and
    # makes `name` the command that ps shows.
    exe.symlink_to(shutil.which("sleep") or "/bin/sleep")
    return subprocess.Popen([str(exe), "300"], cwd=cwd, start_new_session=True)


@pytest.mark.skipif(sys.platform == "win32", reason="ps and process groups of POSIX")
def test_real_processes_from_ps_and_the_working_directory(tmp_path: Path) -> None:
    """The real process table: the run's daemon is ended, another tree's daemon is left."""
    since = time.time() - 1
    run = tmp_path / "run"
    mine = _daemon("adb", tmp_path / "bin-a", run / "member")
    theirs = _daemon("flutter_tester", tmp_path / "bin-b", tmp_path / "elsewhere")
    lines: list[str] = []
    try:
        rc = device_leftovers.check(since, run, say=lines.append)
        assert rc == 0
        assert mine.wait(timeout=10) is not None
        assert theirs.poll() is None
        text = "\n".join(lines)
        assert f"ended adb pid {mine.pid} of this run" in text
        assert f"left running flutter_tester pid {theirs.pid} (not of this run" in text
    finally:
        for proc in (mine, theirs):
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


FAKE_ADB = """#!/bin/sh
echo "adb $*" >> "{log}"
"""


def _fake_sdk(tmp_path: Path) -> tuple[Path, Path]:
    sdk = tmp_path / "sdk"
    (sdk / "platform-tools").mkdir(parents=True)
    log = tmp_path / "adb.log"
    adb = sdk / "platform-tools" / "adb"
    adb.write_text(FAKE_ADB.format(log=log), encoding="utf-8")
    adb.chmod(0o755)
    return sdk, log


def test_end_adb_server_finds_the_sdk_adb_off_path(tmp_path: Path) -> None:
    sdk, log = _fake_sdk(tmp_path)
    lines: list[str] = []
    env = {"PATH": str(tmp_path / "empty"), "ANDROID_HOME": str(sdk)}
    device_leftovers.end_adb_server(env, say=lines.append)
    assert log.read_text(encoding="utf-8") == "adb kill-server\n"
    assert lines == ["device-leftovers: adb kill-server (exit 0)"]


def test_end_adb_server_without_adb(tmp_path: Path) -> None:
    lines: list[str] = []
    device_leftovers.end_adb_server({"PATH": str(tmp_path)}, say=lines.append)
    assert lines == ["device-leftovers: adb not found; no adb server to end"]


def test_adb_server_listening_asks_the_port_without_adb() -> None:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert device_leftovers.adb_server_listening({"ANDROID_ADB_SERVER_PORT": str(port)})
    assert not device_leftovers.adb_server_listening({"ANDROID_ADB_SERVER_PORT": str(port)})


def test_cli_reports_and_exits_zero(tmp_path: Path) -> None:
    done = subprocess.run(
        [
            sys.executable,
            str(Path(device_leftovers.__file__)),
            "--since",
            str(time.time()),
            "--root",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "device-leftovers:" in done.stdout
