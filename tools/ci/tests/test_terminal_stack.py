# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/ci/terminal_stack.py, the stack test of the app's terminal (brief M4-36)."""

from __future__ import annotations

import json
import os
import signal
from collections.abc import Callable
from pathlib import Path

import pytest
import terminal_stack


@pytest.fixture(autouse=True)
def leftover_checks(monkeypatch: pytest.MonkeyPatch) -> list[tuple[float, Path]]:
    """Record the leftover checks instead of asking the host's process table."""
    calls: list[tuple[float, Path]] = []
    monkeypatch.setattr(
        terminal_stack, "check_leftovers", lambda since, root: calls.append((since, root))
    )
    return calls


class _Helper:
    """A stand-in for the Go helper: writes the connection file or ends early."""

    def __init__(self, env: dict[str, str], write: bool, rc: int) -> None:
        self.out = Path(env["BOTHY_CLIENTSTACK_OUT"])
        self.write = write
        self.rc = rc
        if write:
            self.out.write_text(json.dumps({"origin": "https://chat.example.com"}))

    def poll(self) -> int | None:
        return None if self.write else self.rc

    def wait(self) -> int:
        return self.rc


def _run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    write: bool,
    helper_rc: int,
    dart_rc: int,
    mode: str | None = None,
    on_test: Callable[[], None] | None = None,
) -> tuple[int, dict[str, object]]:
    seen: dict[str, object] = {}

    def popen(args: list[str], cwd: Path, env: dict[str, str]) -> _Helper:
        seen["helper"] = args
        seen["out"] = Path(env["BOTHY_CLIENTSTACK_OUT"])
        seen["helper_mode"] = env["BOTHY_CLIENTSTACK_MODE"]
        return _Helper(env, write, helper_rc)

    def call(args: list[str], cwd: Path, env: dict[str, str]) -> int:
        seen["dart"] = args
        seen["dart_cwd"] = cwd
        seen["terminal_stack"] = env["TERMINAL_STACK"]
        if on_test:
            on_test()
        return dart_rc

    monkeypatch.setattr(terminal_stack.subprocess, "Popen", popen)
    monkeypatch.setattr(terminal_stack.subprocess, "call", call)
    monkeypatch.setattr(terminal_stack, "POLL_SECONDS", 0)
    monkeypatch.setattr(terminal_stack.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("TERMINAL_STACK_DEVICE", "emulator-5554")
    argv = ["--root", str(tmp_path)] + (["--mode", mode] if mode else [])
    return terminal_stack.main(argv), seen


def test_passes_when_test_and_helper_pass(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rc, seen = _run(monkeypatch, tmp_path, write=True, helper_rc=0, dart_rc=0)
    assert rc == 0
    assert "^TestClientStack$" in seen["helper"]
    assert seen["dart"] == ["flutter", "test", "terminal_stack_test/terminal_stack_test.dart"]
    # The work folder with the connection file and the stop file is gone.
    assert not Path(seen["out"]).parent.exists()


def test_fails_when_the_helper_ends_before_the_stack_is_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rc, seen = _run(monkeypatch, tmp_path, write=False, helper_rc=1, dart_rc=0)
    assert rc == 1
    assert "dart" not in seen
    assert not Path(seen["out"]).parent.exists()


def test_a_failed_removal_of_the_stack_fails_a_passing_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rc, _ = _run(monkeypatch, tmp_path, write=True, helper_rc=1, dart_rc=0)
    assert rc == 1


def test_a_failed_dart_test_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rc, _ = _run(monkeypatch, tmp_path, write=True, helper_rc=0, dart_rc=1)
    assert rc == 1


def test_the_stop_file_is_written_on_every_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    stops: list[str] = []
    real_touch = Path.touch

    def touch(self: Path, *args: object, **kwargs: object) -> None:
        stops.append(self.name)
        real_touch(self, *args, **kwargs)

    monkeypatch.setattr(Path, "touch", touch)
    for write in (True, False):
        _run(monkeypatch, tmp_path, write=write, helper_rc=1, dart_rc=1)
    assert stops == ["connection.json.stop", "connection.json.stop"]


@pytest.mark.parametrize(
    ("mode", "helper_mode", "command"),
    [
        (None, "", ["flutter", "test", "terminal_stack_test/terminal_stack_test.dart"]),
        ("e2e", "e2e", ["tool/e2e_suite.sh", "terminal"]),
        ("perf", "perf", ["tool/e2e_suite.sh", "terminal-perf"]),
        ("phone", "perf", ["tool/e2e_suite.sh", "terminal-phone"]),
    ],
)
def test_the_mode_selects_the_helper_and_the_test(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    mode: str | None,
    helper_mode: str,
    command: list[str],
) -> None:
    rc, seen = _run(monkeypatch, tmp_path, write=True, helper_rc=0, dart_rc=0, mode=mode)
    assert rc == 0
    assert seen["helper_mode"] == helper_mode
    assert seen["dart"] == command
    assert Path(str(seen["dart_cwd"])).name == "client"
    # The suite runner reads the connection file the helper wrote.
    assert seen["terminal_stack"] == str(seen["out"])


def test_an_unknown_mode_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, write=True, helper_rc=0, dart_rc=0, mode="other")


def test_the_phone_run_without_a_device_prints_a_skip_line_and_starts_no_stack(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    started: list[object] = []
    monkeypatch.setattr(terminal_stack.subprocess, "Popen", lambda *a, **k: started.append(a))
    monkeypatch.delenv("TERMINAL_STACK_DEVICE", raising=False)
    rc = terminal_stack.main(["--root", str(tmp_path), "--mode", "phone"])
    assert rc == 0
    assert started == []
    assert capsys.readouterr().out.startswith("SKIP terminal-stack phone:")


@pytest.mark.parametrize(("write", "dart_rc"), [(True, 0), (True, 1), (False, 0)])
def test_every_run_ends_with_the_leftover_check(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    leftover_checks: list[tuple[float, Path]],
    write: bool,
    dart_rc: int,
) -> None:
    """`flutter drive -d <device>` of the phone run asks adb (FIX-no-adb-host)."""
    _run(monkeypatch, tmp_path, write=write, helper_rc=0, dart_rc=dart_rc, mode="phone")
    assert [root for _, root in leftover_checks] == [tmp_path.resolve()]


def test_sigterm_still_removes_the_stack_and_checks_for_leftovers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, leftover_checks: list[tuple[float, Path]]
) -> None:
    stops: list[str] = []
    real_touch = Path.touch

    def touch(self: Path, *args: object, **kwargs: object) -> None:
        stops.append(self.name)
        real_touch(self, *args, **kwargs)

    monkeypatch.setattr(Path, "touch", touch)
    previous = signal.getsignal(signal.SIGTERM)
    with pytest.raises(SystemExit) as ended:
        _run(
            monkeypatch,
            tmp_path,
            write=True,
            helper_rc=0,
            dart_rc=0,
            mode="phone",
            on_test=lambda: os.kill(os.getpid(), signal.SIGTERM),
        )
    assert ended.value.code == 128 + signal.SIGTERM
    assert stops == ["connection.json.stop"]
    assert len(leftover_checks) == 1
    assert signal.getsignal(signal.SIGTERM) is previous
