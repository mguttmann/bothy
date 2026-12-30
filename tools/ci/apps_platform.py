# SPDX-License-Identifier: Apache-2.0
"""Platform tests of the apps and packages (brief M4-01, Design note 6; `make apps-platform`).

The pure gates run on Linux. Native code and desktop integration tests need macOS and Windows,
and Android code needs a device or emulator, so a member that has them lists them in
`platform-tests.json` next to its `pubspec.yaml`:

    {"macos": [["flutter", "test", "integration_test", "-d", "macos"]], "windows": [...],
     "android": [["sh", "android/run_instrumented_tests.sh"]]}

Each command is an argument list without a shell. On a host this script runs the commands for
its own system in the member folder, in order, and stops at the first failure; for the other
desktop system it prints a SKIP line. The system `android` is no host (brief M5-01, Design note
5): its commands run only with `--system android`, on any host, when `adb devices` lists exactly
one device or emulator; a missing device or a run in which no Android command ran fails (R-QA-02:
a missing precondition is an error, never a skip), so the emulator jobs cannot pass without a
test, and with two or more the run fails, because the target would be a guess. Without
`--system android` they print `SKIP ... android: not requested (--system android)` and no adb
command runs: the first one starts an adb server that outlives the run (FIX-no-adb-host). An
Android run ends its adb server with `adb kill-server` in its teardown, also after a failure or a
SIGTERM or SIGHUP (the time limit of a job), and every run ends the `adb`, `flutter_tester` and
emulator processes it started (tools/ci/device_leftovers.py). The system `ios`
(the iOS simulator) is no host either: its commands need a macOS host with Xcode and run with
`--system ios`, or on a Mac without `--system` after the `macos` ones; `--system macos` skips them
(PL/44). The system `ios-minimum` holds the commands for the simulator of the oldest iOS version
the app supports; they run only with `--system ios-minimum` on a macOS host, never otherwise,
because that runtime must be installed first (plan row V3-86). `--system ios --part <name>` runs
one part of the `ios` commands (IOS_PARTS, CI-APPS-SPLIT/3); all parts together run every command,
and without `--part` they all run. The CI jobs `apps-macos`
(`--system macos`), `apps-ios` (`--system ios`, one job per part), `apps-ios-minimum`
(`--system ios-minimum`, all three macos-15), `apps-windows` (windows-2025) and `apps-android`
(ubuntu-24.04 with an emulator) call it; it is not part of `make gates`, because it needs a
desktop session or a device.

Before the first command, the SQLite libraries of the system that the build hook of `sqlite3` would
download without a check go into the hook's cache (tools/ci/native_assets.py,
RED-RUNS-2026-12-01/7); a failed fetch fails the run before any command.
A command whose output reports a failed native assets build (a build hook of a package such as
`sqlite3` or `sodium`, which download their libraries) failed before any test ran: the script
prints the logs of the hook runs and runs that command once more (PL/41). A command whose output
reports a test file that failed to load (`Failed to load "<file>": ...`, for example when the Dart
Development Service did not start on the device) failed before any test of that file ran and also
runs once more (PL/44); every `flutter test` on a device runs one test file, so no test of the
command ran. A command that printed nothing for `SILENCE_SECONDS` after its output began is
stopped with its process tree; when its last line was the build or install of the app, it stalled
before its test file started (flutter waits without a limit for the VM service of an app on the
iOS simulator) and runs once more (PL/44). After such a line the shorter
`APP_START_SILENCE_SECONDS` applies, so a stalled start and its second run fit in the job
(PL/57). Before each attempt of an Android command the script restarts the adb server and
waits up to ANDROID_READY_SECONDS until the one device is listed in state `device` and reports
`sys.boot_completed` 1; otherwise that attempt fails with the reason and the command does not run
(PL/51); the device log is cleared then, and a failed Android attempt prints its last
ANDROID_LOG_LINES lines and the last ADB_SERVER_LOG_LINES lines of the adb server log
(FIX-android36-dds-start). A command that keeps failing before any test ran in one of these ways
(native assets, load, stalled start) starts at most `START_ATTEMPTS` times in all, an Android
command `ANDROID_START_ATTEMPTS` times, because the adb connection to the emulator drops now and
then while the app starts (FAPS/1). A failed test never runs again.

Usage: apps_platform.py [--root <repository>] [--system macos|windows|android|ios|ios-minimum]
                        [--part others|share]
Exit 0 when every command that was to run passed (or nothing was to run), 1 when one failed or
the Android target is ambiguous, 2 when a `platform-tests.json` is invalid.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import device_leftovers
import native_assets

SYSTEMS = ("macos", "windows", "android", "ios", "ios-minimum")
# Systems that are a host; `android` runs on any host with one attached device, `ios` and
# `ios-minimum` on macOS.
HOSTS = ("macos", "windows")
ANDROID = "android"
IOS = "ios"
# The entries that run on the simulator of the minimum iOS version (V3-86): only with
# `--system ios-minimum`, in the job apps-ios-minimum, which selects that runtime first.
IOS_MINIMUM = "ios-minimum"
# The parts of the `ios` commands, which the job apps-ios runs at the same time (CI-APPS-SPLIT/3):
# each part names the commands it runs, and OTHERS runs every command that no part names, so a new
# command needs no entry here. The commands of EVERY_PART (the Swift package lock before and after
# the builds) run in each part, because each part builds in a checkout of its own.
IOS_PARTS: dict[str, tuple[tuple[str, ...], ...]] = {
    "share": (
        ("sh", "tool/run_share_device_tests.sh", "ios"),
        ("sh", "darwin/run_ios_sim_tests.sh"),
    ),
}
OTHERS = "others"
EVERY_PART = (
    ("sh", "tool/swiftpm_locked.sh", "resolve", "ios"),
    ("sh", "tool/swiftpm_locked.sh", "unchanged", "ios"),
)
_PLATFORMS = {"darwin": "macos", "win32": "windows"}


class PlatformTestsError(Exception):
    """A `platform-tests.json` does not have the expected form."""


def host_system(platform: str = sys.platform) -> str | None:
    """The system name of `platform` (`sys.platform`), or None for a host without app tests."""
    return _PLATFORMS.get(platform)


def load(path: Path) -> dict[str, list[list[str]]]:
    """Read and validate one `platform-tests.json`."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise PlatformTestsError("must be an object keyed by system")
    for system, commands in data.items():
        if system not in SYSTEMS:
            raise PlatformTestsError(f"unknown system {system!r} (known: {', '.join(SYSTEMS)})")
        if not isinstance(commands, list):
            raise PlatformTestsError(f"{system}: must be a list of commands")
        for command in commands:
            if (
                not isinstance(command, list)
                or not command
                or not all(isinstance(a, str) for a in command)
            ):
                raise PlatformTestsError(
                    f"{system}: every command is a non-empty list of strings, not {command!r}"
                )
    return data


def part_commands(commands: list[list[str]], part: str | None) -> list[list[str]]:
    """The `ios` commands of `part` in their order; every command when `part` is None."""
    if part is None:
        return commands
    named = {command for own in IOS_PARTS.values() for command in own}
    return [
        command
        for command in commands
        if tuple(command) in EVERY_PART
        or (tuple(command) not in named if part == OTHERS else tuple(command) in IOS_PARTS[part])
    ]


def android_devices() -> int:
    """The number of devices and emulators `adb devices` lists as ready (state `device`).

    0 when `adb` is not on PATH or fails: a host without the Android tools has no device.
    """
    adb = shutil.which("adb")
    if adb is None:
        return 0
    result = subprocess.run([adb, "devices"], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return 0
    lines = result.stdout.splitlines()[1:]
    return sum(1 for line in lines if line.split("\t")[1:2] == ["device"])


# How long a device may take after a restart of the adb server until it is listed in state
# `device` and reports sys.boot_completed 1 (PL/51); the emulator of the CI job has booted
# before the script starts, so a healthy one is ready within seconds.
ANDROID_READY_SECONDS = 5 * 60
# The pause between two questions to adb while it waits, and the limit of one adb call.
ANDROID_READY_POLL_SECONDS = 2.0
ADB_CALL_SECONDS = 60
# The clock of android_ready; the tests replace it.
_monotonic = time.monotonic
_sleep = time.sleep


def _adb(adb: str, *args: str) -> subprocess.CompletedProcess[str] | None:
    """Run one adb command; None when it did not end within ADB_CALL_SECONDS."""
    try:
        return subprocess.run(
            [adb, *args], capture_output=True, text=True, check=False, timeout=ADB_CALL_SECONDS
        )
    except subprocess.TimeoutExpired:
        return None


def _android_state(adb: str) -> str | None:
    """None when exactly one device is in state `device` and has booted, else what is missing."""
    listed = _adb(adb, "devices")
    if listed is None or listed.returncode != 0:
        return "adb devices failed"
    entries = [line.split("\t") for line in listed.stdout.splitlines()[1:] if "\t" in line]
    ready = [entry[0] for entry in entries if entry[1:2] == ["device"]]
    if len(ready) != 1:
        others = ", ".join(" ".join(entry) for entry in entries) or "none listed"
        return f"no device in state device: {others}" if not ready else "more than one device"
    boot = _adb(adb, "-s", ready[0], "shell", "getprop", "sys.boot_completed")
    if boot is None or boot.returncode != 0 or boot.stdout.strip() != "1":
        return f"{ready[0]}: sys.boot_completed is not 1"
    return None


def android_ready() -> str | None:
    """Restart the adb server and wait until its one device is ready (PL/51).

    A device that the adb server lost (main run 40318886842: the VM service of the test app
    disappeared, then `adb devices` listed nothing in state `device`) comes back only through a
    new server. Returns None when the device is listed in state `device` and reports
    sys.boot_completed 1 within ANDROID_READY_SECONDS, else the reason it is not ready.
    """
    adb = shutil.which("adb")
    if adb is None:
        return "adb is not on PATH"
    _adb(adb, "kill-server")
    started = _adb(adb, "start-server")
    if started is None or started.returncode != 0:
        code = "a timeout" if started is None else f"exit code {started.returncode}"
        return f"adb start-server failed with {code}"
    deadline = _monotonic() + ANDROID_READY_SECONDS
    while True:
        state = _android_state(adb)
        if state is None:
            # The attempt starts with an empty device log, so a failed one prints its own.
            _adb(adb, "logcat", "-b", "all", "-c")
            return None
        if _monotonic() >= deadline:
            return state
        _sleep(ANDROID_READY_POLL_SECONDS)


# The lines of the device log (logcat, priority info and above of the main, system and crash
# buffers) printed after a failed Android attempt: the job log shows nothing of the device
# otherwise, so a test app that crashed or was killed looked like a lost VM service.
ANDROID_LOG_LINES = 400


def print_android_log(label: str) -> None:
    """Print the end of the device log after a failed Android attempt (or why it is missing)."""
    adb = shutil.which("adb")
    dump = None
    if adb is not None:
        argv = [adb, "logcat", "-d", "-b", "main,system,crash", "-t", str(ANDROID_LOG_LINES), "*:I"]
        # Bytes, not text: the log of an app may hold anything, and _emit passes it on unchanged.
        with contextlib.suppress(subprocess.TimeoutExpired):
            dump = subprocess.run(argv, capture_output=True, check=False, timeout=ADB_CALL_SECONDS)
    if dump is None or dump.returncode != 0:
        print(f"apps-platform {label}: no device log (adb logcat failed)", file=sys.stderr)
        return
    header = f"apps-platform {label}: device log of the failed attempt (adb logcat):\n"
    _emit(header.encode() + dump.stdout)


# The lines of the adb server log printed after a failed Android attempt (FIX-android36-dds-start):
# adbd on the device logs only that the host ended its connection; why, the host side tells.
ADB_SERVER_LOG_LINES = 200


def adb_server_log_path() -> Path | None:
    """Where the adb server writes its log: $ANDROID_ADB_LOG_PATH, else $TMPDIR/adb.<uid>.log.

    None on a host without user IDs (Windows), where adb keeps it elsewhere.
    """
    explicit = os.environ.get("ANDROID_ADB_LOG_PATH")
    if explicit:
        return Path(explicit)
    if not hasattr(os, "getuid"):
        return None
    # Only read: the default place where adb itself writes the log.
    tmp = os.environ.get("TMPDIR") or "/tmp"  # noqa: S108  # nosec B108
    return Path(tmp) / f"adb.{os.getuid()}.log"


def print_adb_server_log(label: str) -> None:
    """Print the end of the adb server log after a failed Android attempt (or why it is missing).

    The next attempt restarts the adb server (android_ready), so this runs before it.
    """
    path = adb_server_log_path()
    if path is None:
        return
    try:
        lines = path.read_bytes().splitlines(keepends=True)
    except OSError:
        print(f"apps-platform {label}: no adb server log at {path}", file=sys.stderr)
        return
    header = f"apps-platform {label}: adb server log of the failed attempt ({path}):\n"
    _emit(header.encode() + b"".join(lines[-ADB_SERVER_LOG_LINES:]))


# The line flutter prints when a build hook of a package (native assets: sqlite3, sodium) failed.
# The build runs before the test file loads, so no test ran and one more build is safe.
NATIVE_ASSETS_FAILED = b"Building native assets failed"
# The line flutter prints when a test file did not load, so none of its tests ran (PL/44).
LOAD_FAILED = b'Failed to load "'
# A command that prints nothing for this long after its output began is stopped (PL/44). The
# longest silence of a passing command is the Xcode build of the iOS app with its Swift package
# fetch (more than 7 minutes in main run 40213460068).
SILENCE_SECONDS = 15 * 60
# The last lines flutter prints before the app starts the test file on a device: the end of the
# iOS build, the end of a desktop or Android build, the Android install. A command that stalls
# right after one of them stalled before its test file started (PL/44).
APP_STARTING = re.compile(rb"^(?:Xcode build done\.|\xe2\x9c\x93 Built |Installing )")
# The silence after a line of APP_STARTING that stops a command (PL/57). The passing starts of
# the main runs 40574981313 to 40631541184 printed their next line after at most 212 s on iOS;
# a start that stalls never prints again (five of seven iOS runs before stalled once).
APP_START_SILENCE_SECONDS = 8 * 60
# How many times a command starts in all when no test of it ran in the attempts before (a failed
# native assets build, a test file that failed to load, a stall while the app started; PL/44).
START_ATTEMPTS = 2
# Android starts once more (FAPS/1): the adb connection to the emulator drops now and then while
# the app starts (main runs 41314844744 and 41308492022), and in main run 41308492022 it did so in
# two starts in a row. Three stalled starts of APP_START_SILENCE_SECONDS fit in the 60 minute jobs.
ANDROID_START_ATTEMPTS = 3
# Where the hooks runner keeps the output of each hook run of the workspace.
HOOK_LOGS = ".dart_tool/hooks_runner"
# The lines of each hook log that are printed.
HOOK_LOG_LINES = 40


def _emit(data: bytes) -> None:
    """Write data unchanged to stdout: no decoding and no re-encoding.

    On the Windows runner Python's stdout is a pipe in the ANSI code page, which cannot encode the
    marks flutter prints (for example the check mark of "Built"), so text would crash the script.
    """
    sys.stdout.flush()
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


@dataclass
class Outcome:
    """What one run of a command showed."""

    code: int
    native_failed: bool = False
    load_failed: bool = False
    stalled: bool = False
    # The silence that stopped a stalled command.
    silence: float = 0.0
    # The last line printed before the end or the stall.
    last_line: bytes = b""


def _stop_tree(proc: subprocess.Popen[bytes]) -> None:
    """Kill the command and every process it started (it runs in its own process group)."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False
        )
    else:
        # The group may have ended between the last look and the kill.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(proc.pid, signal.SIGKILL)


def _execute(argv: list[str], folder: Path) -> Outcome:
    """Run argv in folder, echo its output, and report what it showed.

    Once the command printed its first line, a silence of SILENCE_SECONDS (after a line of
    APP_STARTING: APP_START_SILENCE_SECONDS) stops it with its process tree. A command whose
    own process ended while a process it started still holds the output open is done, not
    stalled.
    """
    group: dict[str, Any]
    if sys.platform == "win32":
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        group = {"start_new_session": True}
    proc = subprocess.Popen(
        argv, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **group
    )
    lines: queue.Queue[bytes | None] = queue.Queue()

    def pump() -> None:
        for line in proc.stdout or ():
            lines.put(line)
        lines.put(None)

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    outcome = Outcome(code=0)
    last: float | None = None
    try:
        while True:
            try:
                line = lines.get(timeout=SILENCE_SECONDS if last is None else 1.0)
            except queue.Empty:
                if proc.poll() is not None:
                    break
                limit = (
                    APP_START_SILENCE_SECONDS
                    if APP_STARTING.match(outcome.last_line)
                    else SILENCE_SECONDS
                )
                if last is not None and time.monotonic() - last >= limit:
                    outcome.stalled = True
                    outcome.silence = limit
                    _stop_tree(proc)
                    break
                continue
            if line is None:
                break
            last = time.monotonic()
            _emit(line)
            outcome.native_failed = outcome.native_failed or NATIVE_ASSETS_FAILED in line
            outcome.load_failed = outcome.load_failed or LOAD_FAILED in line
            outcome.last_line = line
    except BaseException:
        # SIGTERM or SIGHUP of the run (SystemExit) or Ctrl-C: the command and its tree end too.
        _stop_tree(proc)
        proc.wait()
        reader.join(timeout=5)
        if not reader.is_alive() and proc.stdout is not None:
            proc.stdout.close()
        raise
    outcome.code = proc.wait()
    # A process the command started and that left its group may still hold the output open;
    # then the reader stays behind and the pipe is left to the end of this script.
    reader.join(timeout=5)
    if not reader.is_alive() and proc.stdout is not None:
        proc.stdout.close()
    if outcome.stalled and outcome.code == 0:
        outcome.code = 1
    return outcome


def _attempt(name: str, system: str, command: list[str], program: str, folder: Path) -> Outcome:
    """Run command once with its resolved program and say when it was stopped as stalled.

    On Android the device is made ready first (android_ready); a device that does not become
    ready fails the attempt with the reason, before the command runs.
    """
    label = f"{name} {system}"
    if system == ANDROID:
        reason = android_ready()
        if reason is not None:
            print(
                f"apps-platform {label}: the device did not become ready within"
                f" {ANDROID_READY_SECONDS:g} s after an adb server restart ({reason})",
                file=sys.stderr,
            )
            return Outcome(code=1)
    outcome = _execute([program, *command[1:]], folder)
    if system == ANDROID and outcome.code != 0:
        print_android_log(label)
        print_adb_server_log(label)
    if outcome.stalled:
        print(
            f"apps-platform {label}: {' '.join(command)} printed nothing for"
            f" {outcome.silence:g} s; stopped",
            file=sys.stderr,
        )
    return outcome


def _print_hook_logs(root: Path) -> None:
    """Print the end of every non-empty log of a hook run, the details flutter only points to."""
    for log in sorted((root / HOOK_LOGS).glob("*/*/std*.txt")):
        lines = log.read_bytes().strip().splitlines()
        if lines:
            header = f"apps-platform hook log {log.relative_to(root).as_posix()}:\n"
            _emit(header.encode() + b"\n".join(lines[-HOOK_LOG_LINES:]) + b"\n")


def _before_any_test(outcome: Outcome) -> str | None:
    """Why a failed attempt ran no test, so it may start again; None when a test may have run."""
    if outcome.code == 0:
        return None
    if outcome.native_failed:
        return "the native assets build failed before any test ran; building once more"
    if outcome.load_failed:
        return "a test file failed to load before any test ran; running once more"
    if outcome.stalled and APP_STARTING.match(outcome.last_line):
        return "it stalled while the app started, before its test file ran; running once more"
    return None


def _run(name: str, folder: Path, system: str, commands: list[list[str]], root: Path) -> bool:
    attempts = ANDROID_START_ATTEMPTS if system == ANDROID else START_ATTEMPTS
    for command in commands:
        # Without a shell, Windows does not resolve `flutter` to `flutter.bat`; which does.
        program = shutil.which(command[0])
        if program is None:
            print(f"apps-platform {name} {system}: {command[0]} is not on PATH", file=sys.stderr)
            return False
        outcome = _attempt(name, system, command, program, folder)
        attempt = 1
        while attempt < attempts and (reason := _before_any_test(outcome)) is not None:
            if outcome.native_failed:
                _print_hook_logs(root)
            attempt += 1
            print(
                f"apps-platform {name} {system}: {reason} (attempt {attempt} of {attempts})",
                file=sys.stderr,
            )
            outcome = _attempt(name, system, command, program, folder)
        code = outcome.code
        if code != 0:
            print(
                f"apps-platform {name} {system}: {' '.join(command)} failed with exit code {code}",
                file=sys.stderr,
            )
            return False
    if commands:
        print(f"apps-platform {name} {system}: {len(commands)} commands ok")
    return True


def _members(root: Path) -> list[Path]:
    # One level under apps/ and packages/, plus the nested harness members (packages/*/harness,
    # docs/DECISIONS.md D-M6-11-6), as the workspace lists them.
    files = [
        *root.glob("apps/*/platform-tests.json"),
        *root.glob("packages/*/platform-tests.json"),
        *root.glob("packages/*/harness/platform-tests.json"),
    ]
    return sorted(f for f in files if (f.parent / "pubspec.yaml").is_file())


def _simulators(
    name: str,
    folder: Path,
    tests: dict[str, list[list[str]]],
    system: str,
    explicit: bool,
    root: Path,
) -> bool | None:
    """Run the iOS simulator entries a run of `system` takes; None when one failed.

    Returns whether an `ios-minimum` command ran. `ios` runs with `--system ios` or on a Mac
    without `--system`; `ios-minimum` only with `--system ios-minimum` (V3-86).
    """
    host = host_system()
    if IOS in tests:
        if system != IOS and (explicit or host != "macos"):
            if system == "macos":
                print(f"SKIP apps-platform {name} {IOS}: own job (--system ios)")
        elif host != "macos":
            print(f"SKIP apps-platform {name} {IOS}: needs a macOS host")
        elif not _run(name, folder, IOS, tests[IOS], root):
            return None
    if IOS_MINIMUM not in tests or system != IOS_MINIMUM:
        return False
    if host != "macos":
        print(f"SKIP apps-platform {name} {IOS_MINIMUM}: needs a macOS host")
        return False
    if not _run(name, folder, IOS_MINIMUM, tests[IOS_MINIMUM], root):
        return None
    return bool(tests[IOS_MINIMUM])


# The leftover check of the teardown; the tests replace it.
check_leftovers = device_leftovers.check


def _terminate(signum: int, _frame: object) -> None:
    """Turn SIGTERM and SIGHUP into SystemExit, so the teardown of main runs."""
    raise SystemExit(128 + signum)


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module documentation."""
    parser = argparse.ArgumentParser(description="Run the platform tests of the host system.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--system", choices=[*SYSTEMS, "linux"], default=None)
    parser.add_argument("--part", choices=[OTHERS, *IOS_PARTS], default=None)
    args = parser.parse_args(argv)
    if args.part is not None and args.system != IOS:
        parser.error(f"--part needs --system {IOS}")
    since = time.time()
    names = ("SIGTERM", "SIGHUP")
    signals = [getattr(signal, n) for n in names if hasattr(signal, n)]
    previous = {s: signal.signal(s, _terminate) for s in signals}
    try:
        return _main(args)
    finally:
        # android_ready restarts the adb server before each attempt, so the server that runs now
        # is the run's own: it ends with the run (FIX-no-adb-host).
        if args.system == ANDROID:
            device_leftovers.end_adb_server()
        check_leftovers(since, args.root)
        for s, handler in previous.items():
            signal.signal(s, handler)


def _main(args: argparse.Namespace) -> int:
    """The run of main without its teardown."""
    host = host_system()
    system = args.system or host or sys.platform
    files = _members(args.root)
    if not files and system == ANDROID:
        print("apps-platform android: no Android command ran", file=sys.stderr)
        return 1
    if not files:
        print("SKIP apps-platform: no member with platform tests")
        return 0
    plans: list[tuple[str, Path, dict[str, list[list[str]]]]] = []
    for file in files:
        rel = file.relative_to(args.root).as_posix()
        try:
            tests = load(file)
            if IOS in tests:
                tests[IOS] = part_commands(tests[IOS], args.part)
            plans.append((file.parent.relative_to(args.root).as_posix(), file.parent, tests))
        except (PlatformTestsError, json.JSONDecodeError) as exc:
            print(f"apps-platform: {rel}: {exc}", file=sys.stderr)
            return 2
    # The libraries the sqlite3 build hook would download unchecked (RED-RUNS-2026-12-01/7).
    if native_assets.locked(args.root):
        target = IOS if system == IOS_MINIMUM else system
        if target not in native_assets.SYSTEMS:
            target = native_assets.host_system()
        if native_assets.ensure(args.root, [target]) != 0:
            return 1
    devices: int | None = None
    android_ran = False
    minimum_ran = False
    for name, folder, tests in plans:
        for other in (s for s in HOSTS if s in tests and s != system):
            print(f"SKIP apps-platform {name} {other}: other host")
        if not _run(
            name, folder, system, tests.get(system, []) if system in HOSTS else [], args.root
        ):
            return 1
        simulators = _simulators(name, folder, tests, system, args.system is not None, args.root)
        if simulators is None:
            return 1
        minimum_ran = minimum_ran or simulators
        if ANDROID not in tests or system in (IOS, IOS_MINIMUM):
            continue
        if system != ANDROID:
            print(f"SKIP apps-platform {name} {ANDROID}: not requested (--system android)")
            continue
        if devices is None:
            devices = android_devices()
        if devices == 0:
            print(f"apps-platform {name} {ANDROID}: no device", file=sys.stderr)
            return 1
        if devices > 1:
            print(
                f"apps-platform {name} {ANDROID}: {devices} devices attached; attach exactly one",
                file=sys.stderr,
            )
            return 1
        if not _run(name, folder, ANDROID, tests[ANDROID], args.root):
            return 1
        android_ran = android_ran or bool(tests[ANDROID])
    if system == ANDROID and not android_ran:
        print("apps-platform android: no Android command ran", file=sys.stderr)
        return 1
    if system == IOS_MINIMUM and host == "macos" and not minimum_ran:
        print(f"apps-platform {IOS_MINIMUM}: no command ran", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
