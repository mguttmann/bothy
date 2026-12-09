# SPDX-License-Identifier: Apache-2.0
"""Device tool processes a run left behind, and the end of a run's adb server (FIX-no-adb-host).

`adb` starts its server on the first client command (`adb devices`, `adb -s ... shell`, the
device discovery of `flutter drive` or `flutter run`) as `adb -L tcp:5037 fork-server server`:
a daemon in a session of its own that outlives the command, the test run and the agent run that
caused it, until someone calls `adb kill-server`. On a headless macOS host such a server kept
asking for access to removable volumes that nobody answered (docs/quality/gates.md,
`device-leftovers`; docs/decisions.d/FIX-no-adb-host.md).
So the runs that use adb end its server in their teardown (`end_adb_server`), and a run's
teardown can check for leftovers (`check`, `make device-leftovers`).

`check` lists the processes of `adb`, `flutter_tester` and the Android emulator (its launcher
`emulator` and its `qemu-system-*` with `-avd`). It ends only those that provably belong to the
run: started at or after the run began (`--since`, seconds since the epoch) and either in the
run's process group or with a working directory inside the run's tree (`--root`). Every other
one is listed and left running, because this run did not start it.

Usage: device_leftovers.py --since <epoch seconds> [--root <dir>] [--no-kill]
Exit 0 when the run left nothing running (after the kill), 1 when a process of the run survived
the kill, 2 for bad arguments.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

# The port of the adb server unless ANDROID_ADB_SERVER_PORT names another one.
ADB_DEFAULT_PORT = 5037
# The bound of one `adb kill-server` and of the wait for a process after SIGTERM.
ADB_KILL_SECONDS = 30
TERM_GRACE_SECONDS = 5.0


@dataclass(frozen=True)
class Proc:
    """One process of the process table."""

    pid: int
    pgid: int
    started: float
    command: str


def parse_etime(value: str) -> int:
    """Seconds of a `ps` elapsed time `[[dd-]hh:]mm:ss`."""
    days, _, rest = value.strip().rpartition("-")
    parts = [int(p) for p in rest.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    hours, minutes, seconds = parts
    return ((int(days or 0) * 24 + hours) * 60 + minutes) * 60 + seconds


def tool_of(command: str) -> str | None:
    """`adb`, `flutter_tester` or `emulator` when `command` is a process of that tool, else None."""
    argv = command.split()
    if not argv:
        return None
    name = Path(argv[0]).name
    if name in ("adb", "flutter_tester"):
        return name
    if name == "emulator" or (name.startswith("qemu-system-") and "-avd" in argv):
        return "emulator"
    return None


def processes(now: float | None = None) -> list[Proc]:
    """The process table of this host (`ps`; the elapsed time is free of the locale)."""
    out = subprocess.run(
        ["ps", "axww", "-o", "pid=,pgid=,etime=,command="],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"},
    ).stdout
    now = time.time() if now is None else now
    found = []
    for line in out.splitlines():
        fields = line.split(None, 3)
        if len(fields) < 4:
            continue
        pid, pgid, etime, command = fields
        found.append(Proc(int(pid), int(pgid), now - parse_etime(etime), command))
    return found


def cwd_of(pid: int) -> Path | None:
    """The working directory of `pid`, or None when it cannot be read."""
    proc = Path(f"/proc/{pid}/cwd")
    if proc.parent.is_dir():
        try:
            return proc.readlink()
        except OSError:
            return None
    lsof = shutil.which("lsof")
    if lsof is None:
        return None
    done = subprocess.run(
        [lsof, "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in done.stdout.splitlines():
        if line.startswith("n/"):
            return Path(line[1:])
    return None


def _inside(path: Path | None, root: Path) -> bool:
    if path is None:
        return False
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def _terminate(pid: int) -> bool:
    """SIGTERM, then SIGKILL after TERM_GRACE_SECONDS; True when the process is gone."""
    for sig, grace in ((signal.SIGTERM, TERM_GRACE_SECONDS), (signal.SIGKILL, 2.0)):
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            if _gone(pid):
                return True
            time.sleep(0.1)
    return False


def _gone(pid: int) -> bool:
    """Whether `pid` ended; a child of this process is reaped, so it is no zombie."""
    try:
        if os.waitpid(pid, os.WNOHANG)[0] == pid:
            return True
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def check(  # noqa: PLR0913 - the run and the seams of the tests
    since: float,
    root: Path,
    *,
    kill: bool = True,
    own_pgid: int | None = None,
    table: Callable[[], Iterable[Proc]] = processes,
    cwd: Callable[[int], Path | None] = cwd_of,
    terminate: Callable[[int], bool] = _terminate,
    say: Callable[[str], None] = print,
) -> int:
    """Report the device tool processes and end those of the run; see the module documentation.

    Returns 0 when no process of the run is left, 1 when one survived (or `kill` is off).
    """
    if not hasattr(os, "getpgrp"):
        say("device-leftovers: not checked on Windows (no ps, no process groups)")
        return 0
    own_pgid = os.getpgrp() if own_pgid is None else own_pgid
    me = os.getpid()
    left = 0
    seen = 0
    for proc in table():
        tool = tool_of(proc.command)
        if tool is None or proc.pid == me:
            continue
        seen += 1
        where = cwd(proc.pid)
        if proc.started < since:
            say(
                f"device-leftovers: left running {tool} pid {proc.pid} (older than the run,"
                f" not started by it; cwd {where or 'unknown'}): {proc.command}"
            )
            continue
        if proc.pgid != own_pgid and not _inside(where, root):
            say(
                f"device-leftovers: left running {tool} pid {proc.pid} (not of this run:"
                f" another process group and cwd {where or 'unknown'}): {proc.command}"
            )
            continue
        if kill and terminate(proc.pid):
            say(f"device-leftovers: ended {tool} pid {proc.pid} of this run: {proc.command}")
            continue
        left += 1
        state = "still running" if kill else "running (--no-kill)"
        say(f"device-leftovers: {tool} pid {proc.pid} of this run {state}: {proc.command}")
    if seen == 0:
        say("device-leftovers: no adb, flutter_tester or emulator process")
    return 1 if left else 0


def adb_port(env: Mapping[str, str] | None = None) -> int:
    """The port of the adb server (ANDROID_ADB_SERVER_PORT, else 5037)."""
    raw = (os.environ if env is None else env).get("ANDROID_ADB_SERVER_PORT", "")
    return int(raw) if raw.isdigit() else ADB_DEFAULT_PORT


def adb_server_listening(env: Mapping[str, str] | None = None) -> bool:
    """Whether an adb server listens on its loopback port now.

    Asked with a socket, never with adb, whose first command would start a server.
    """
    with socket.socket() as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", adb_port(env))) == 0


def find_adb(env: Mapping[str, str] | None = None) -> str | None:
    """`adb` on PATH, else the one of the SDK under ANDROID_HOME or ANDROID_SDK_ROOT."""
    env = os.environ if env is None else env
    found = shutil.which("adb", path=env.get("PATH"))
    if found:
        return found
    sdk = env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT")
    candidate = Path(sdk) / "platform-tools" / "adb" if sdk else None
    return str(candidate) if candidate is not None and candidate.is_file() else None


def end_adb_server(
    env: Mapping[str, str] | None = None, say: Callable[[str], None] = print
) -> None:
    """`adb kill-server`, bounded; a failure is reported, never raised (a teardown step)."""
    adb = find_adb(env)
    if adb is None:
        say("device-leftovers: adb not found; no adb server to end")
        return
    try:
        done = subprocess.run(
            [adb, "kill-server"],
            capture_output=True,
            text=True,
            check=False,
            timeout=ADB_KILL_SECONDS,
            env=None if env is None else dict(env),
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        say(f"device-leftovers: adb kill-server failed: {type(err).__name__}")
        return
    say(f"device-leftovers: adb kill-server (exit {done.returncode})")


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module documentation."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--since", type=float, required=True, help="run start, epoch seconds")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the run's tree")
    parser.add_argument("--no-kill", action="store_true", help="only report")
    args = parser.parse_args(argv)
    return check(args.since, args.root, kill=not args.no_kill)


if __name__ == "__main__":
    sys.exit(main())
