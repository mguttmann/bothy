# SPDX-License-Identifier: Apache-2.0
"""``install-profile``, ``rollback-profile`` and ``check-profile`` (D-HERMES-FAST-UPDATE-5, 6).

Fixtures only: a throwaway profiles root (``BOTHY_HERMES_PROFILES``), a throwaway git checkout of
the adapter, a fake doctor interpreter and gateway log files. No gateway is started or restarted.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

COMPONENT = Path(__file__).resolve().parents[2]
OPS = COMPONENT / "ops"
#: The default platform key of the installer.
KEY = "bothy"
CONNECTED = f"INFO gateway.run: \u2713 {KEY} connected"
START = "INFO gateway.run: Starting Hermes Gateway..."
OLD = {
    "first": {
        "bothy_hermes_adapter": "/opt/old/plugins/hermes-adapter/src/bothy_hermes_adapter",
        "bothy_sdk": "/opt/old/sdk/python/src/bothy_sdk",
    },
    "last": {"attr": "vendor/attr", "attrs": "vendor/attrs"},
}
LOADABLE = "#!/bin/sh\necho 'billing: api_key'\necho 'adapter: loadable'\n"
NOT_LOADABLE = "#!/bin/sh\necho 'adapter: not loadable: plugin not enabled'\nexit 1\n"
PROBLEM = "#!/bin/sh\necho 'adapter: loadable'\necho 'problem: token file is missing'\nexit 1\n"


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Path]:
    profiles = tmp_path / "profiles"
    plugin = profiles / "alex" / "plugins" / "bothy"
    plugin.mkdir(parents=True)
    (profiles / "alex" / "logs").mkdir()
    (plugin / "packages.json").write_text(json.dumps(OLD), encoding="utf-8")
    checkout = tmp_path / "adapter"
    (checkout / "plugins/hermes-adapter/src/bothy_hermes_adapter").mkdir(parents=True)
    (checkout / "sdk/python/src/bothy_sdk").mkdir(parents=True)
    for d in ("plugins/hermes-adapter/src/bothy_hermes_adapter", "sdk/python/src/bothy_sdk"):
        (checkout / d / "__init__.py").write_text("", encoding="utf-8")
    git = ["git", "-C", str(checkout), "-c", "user.name=Alex", "-c", "user.email=a@example.com"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "x", "--no-gpg-sign"], check=True)
    return {"profiles": profiles, "plugin": plugin, "checkout": checkout, "root": tmp_path}


def _commit(world: dict[str, Path]) -> str:
    out = subprocess.run(
        ["git", "-C", str(world["checkout"]), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def _doctor(world: dict[str, Path], script: str) -> str:
    path = world["root"] / "python"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def _run(world: dict[str, Path], command: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(world["root"]),
        "BOTHY_HERMES_PROFILES": str(world["profiles"]),
        "BOTHY_OPS_PYTHON": sys.executable,
    }
    return subprocess.run(
        [str(OPS / command), *args], capture_output=True, text=True, env=env, check=False
    )


def _packages(world: dict[str, Path]) -> dict[str, object]:
    return json.loads((world["plugin"] / "packages.json").read_text(encoding="utf-8"))


def _install(world: dict[str, Path], *extra: str) -> subprocess.CompletedProcess[str]:
    path, commit = str(world["checkout"]), _commit(world)
    return _run(
        world, "install-profile", "--profile", "alex", "--path", path, "--commit", commit, *extra
    )


def test_install_points_the_profile_at_the_checkout_and_keeps_the_previous(
    world: dict[str, Path],
) -> None:
    result = _install(world, "--python", _doctor(world, LOADABLE))
    assert result.returncode == 0, result.stdout + result.stderr
    first = _packages(world)["first"]
    assert first == {
        "bothy_hermes_adapter": str(
            world["checkout"].resolve() / "plugins/hermes-adapter/src/bothy_hermes_adapter"
        ),
        "bothy_sdk": str(world["checkout"].resolve() / "sdk/python/src/bothy_sdk"),
    }
    assert _packages(world)["last"] == OLD["last"]
    previous = json.loads((world["plugin"] / "packages.json.previous").read_text(encoding="utf-8"))
    assert previous == OLD
    assert oct((world["plugin"] / "packages.json").stat().st_mode & 0o777) == "0o600"
    state = json.loads((world["plugin"] / "bothy-deploy.json").read_text(encoding="utf-8"))
    assert state["commit"] == _commit(world)
    # Idempotent: a second call changes nothing and keeps the previous state.
    again = _install(world, "--python", _doctor(world, LOADABLE))
    assert again.returncode == 0
    assert "already at" in again.stdout
    assert (
        json.loads((world["plugin"] / "packages.json.previous").read_text(encoding="utf-8")) == OLD
    )


@pytest.mark.parametrize("doctor", [NOT_LOADABLE, PROBLEM])
def test_a_failed_doctor_puts_the_previous_state_back(world: dict[str, Path], doctor: str) -> None:
    result = _install(world, "--python", _doctor(world, doctor))
    assert result.returncode == 1
    assert _packages(world) == OLD
    assert "previous packages.json is back" in result.stdout


def test_a_failed_doctor_keeps_the_older_rollback_target(world: dict[str, Path]) -> None:
    assert _install(world, "--python", _doctor(world, LOADABLE)).returncode == 0
    installed = _packages(world)
    other = world["root"] / "other"
    subprocess.run(["git", "clone", "-q", str(world["checkout"]), str(other)], check=True)
    commit = _commit(world)
    result = _run(
        world,
        "install-profile",
        "--profile",
        "alex",
        "--path",
        str(other),
        "--commit",
        commit,
        "--python",
        _doctor(world, NOT_LOADABLE),
    )
    assert result.returncode == 1
    assert _packages(world) == installed
    previous = json.loads((world["plugin"] / "packages.json.previous").read_text(encoding="utf-8"))
    assert previous == OLD


def test_install_refuses_a_checkout_moved_to_another_commit(world: dict[str, Path]) -> None:
    assert _install(world).returncode == 0
    git = [
        "git",
        "-C",
        str(world["checkout"]),
        "-c",
        "user.name=Alex",
        "-c",
        "user.email=a@example.com",
    ]
    subprocess.run(
        [*git, "commit", "-q", "--allow-empty", "-m", "next", "--no-gpg-sign"], check=True
    )
    moved = _install(world)
    assert moved.returncode == 2
    assert "checkout of its own per commit" in moved.stderr
    previous = json.loads((world["plugin"] / "packages.json.previous").read_text(encoding="utf-8"))
    assert previous == OLD


def test_install_refuses_a_moved_checkout_also_after_a_rollback(world: dict[str, Path]) -> None:
    git = ["git", "-c", "user.name=Alex", "-c", "user.email=a@example.com"]
    assert _install(world).returncode == 0  # checkout A
    other = world["root"] / "other"
    subprocess.run([*git, "clone", "-q", str(world["checkout"]), str(other)], check=True)
    subprocess.run(
        [*git, "-C", str(other), "commit", "-q", "--allow-empty", "-m", "b", "--no-gpg-sign"],
        check=True,
    )
    head = subprocess.run(
        ["git", "-C", str(other), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    b = _run(world, "install-profile", "--profile", "alex", "--path", str(other), "--commit", head)
    assert b.returncode == 0, b.stdout + b.stderr
    assert _run(world, "rollback-profile", "--profile", "alex").returncode == 0  # A is back
    subprocess.run(
        [
            *git,
            "-C",
            str(world["checkout"]),
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "c",
            "--no-gpg-sign",
        ],
        check=True,
    )
    moved = _install(world)
    assert moved.returncode == 2, moved.stdout
    assert "checkout of its own per commit" in moved.stderr


def test_install_without_an_interpreter_skips_the_doctor_and_says_so(
    world: dict[str, Path],
) -> None:
    result = _install(world)
    assert result.returncode == 0
    assert "doctor skipped" in result.stdout


def test_install_refuses_a_wrong_commit_or_a_dirty_checkout(world: dict[str, Path]) -> None:
    path = str(world["checkout"])
    wrong = _run(
        world, "install-profile", "--profile", "alex", "--path", path, "--commit", "0" * 40
    )
    assert wrong.returncode == 2
    (world["checkout"] / "sdk/python/src/bothy_sdk/__init__.py").write_text(
        "x = 1\n", encoding="utf-8"
    )
    dirty = _install(world)
    assert dirty.returncode == 2
    assert "local changes" in dirty.stderr
    assert _packages(world) == OLD


@pytest.mark.parametrize("profile", ["../alex", "", "nobody"])
def test_install_refuses_an_unknown_or_invalid_profile(
    world: dict[str, Path], profile: str
) -> None:
    path, commit = str(world["checkout"]), _commit(world)
    result = _run(
        world, "install-profile", "--profile", profile, "--path", path, "--commit", commit
    )
    assert result.returncode == 2


def test_rollback_restores_the_previous_state_idempotently(world: dict[str, Path]) -> None:
    assert _run(world, "rollback-profile", "--profile", "alex").returncode == 1  # nothing yet
    assert _install(world).returncode == 0
    assert _run(world, "rollback-profile", "--profile", "alex").returncode == 0
    assert _packages(world) == OLD
    again = _run(world, "rollback-profile", "--profile", "alex")
    assert again.returncode == 0
    assert "already at the previous" in again.stdout


def _logs(world: dict[str, Path], gateway: list[str], error: list[str] | None = None) -> None:
    logs = world["profiles"] / "alex" / "logs"
    (logs / "gateway.log").write_text("".join(f"{x}\n" for x in gateway), encoding="utf-8")
    (logs / "gateway.error.log").write_text(
        "".join(f"{x}\n" for x in error or []), encoding="utf-8"
    )


def _state(world: dict[str, Path], state: str) -> None:
    data = {"gateway_state": "running", "platforms": {"bothy": {"state": state}}}
    path = world["profiles"] / "alex" / "gateway_state.json"
    path.with_suffix(".tmp").write_text(json.dumps(data), encoding="utf-8")
    path.with_suffix(".tmp").replace(path)  # in one step, as Hermes writes it


def _check(world: dict[str, Path], *extra: str) -> subprocess.CompletedProcess[str]:
    since = ("--since", "2026-12-18 10:00:00")
    return _run(world, "check-profile", "--profile", "alex", *since, "--wait", "0", *extra)


def test_check_passes_a_connected_clean_start(world: dict[str, Path]) -> None:
    _logs(
        world,
        [
            "2026-12-18 09:00:00,000 WARNING bothy_hermes_adapter: Hermes internals missing: x",
            f"2026-12-18 10:00:01,000 {START}",
            "2026-12-18 10:00:01,500 INFO gateway.run: Connecting...",
            f"2026-12-18 10:00:02,000 {CONNECTED} (degraded)",
        ],
    )
    _state(world, "connected")
    result = _check(world, "--python", _doctor(world, LOADABLE))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "line",
    [
        "2026-12-18 10:00:03,000 WARNING bothy_hermes_adapter: Hermes internals missing: a",
        "2026-12-18 10:00:03,000 WARNING x: heartbeat runtime_version_untested",
        f"2026-12-18 10:00:03,000 ERROR gateway.run: {KEY} connect failed: refused",
        "2026-12-18 10:00:03,000 WARNING bothy_hermes_adapter: not connected",
        "2026-12-18 10:00:03,000 ERROR bothy_hermes_adapter.platform: ValueError in turn",
        "2026-12-18 10:00:03,000 ERROR bothy_hermes_adapter.mirror: turned off for this process",
    ],
)
def test_check_fails_on_a_bad_log_line(world: dict[str, Path], line: str) -> None:
    _logs(
        world, [f"2026-12-18 10:00:01,000 {START}", f"2026-12-18 10:00:02,000 {CONNECTED}"], [line]
    )
    _state(world, "connected")
    result = _check(world)
    assert result.returncode == 1
    assert line[:60] in result.stdout


def test_check_fails_without_a_connect_or_with_a_platform_not_connected(
    world: dict[str, Path],
) -> None:
    _logs(world, [f"2026-12-18 09:59:58,000 {START}", f"2026-12-18 09:59:59,000 {CONNECTED}"])
    _state(world, "connected")
    assert _check(world).returncode == 1  # the start and connect are older than --since
    # A restart after --since that did not connect: the connect of the earlier start
    # in between counts for nothing.
    restarted = [
        f"2026-12-18 10:00:01,000 {START}",
        f"2026-12-18 10:00:02,000 {CONNECTED}",
        f"2026-12-18 10:05:00,000 {START}",
    ]
    _logs(world, restarted)
    failed = _check(world)
    assert failed.returncode == 1
    assert "since the start at 2026-12-18 10:05:00" in failed.stdout
    # Two starts in the same second: the connect belongs to the first one.
    same_second = [
        f"2026-12-18 10:05:00,100 {START}",
        f"2026-12-18 10:05:00,200 {CONNECTED}",
        f"2026-12-18 10:05:00,900 {START}",
    ]
    _logs(world, same_second)
    assert _check(world).returncode == 1
    # No restart since --since at all: an old connected line does not pass.
    _logs(world, [f"2026-12-18 10:00:02,000 {CONNECTED}"])
    assert "no gateway start" in _check(world).stdout
    _logs(world, [f"2026-12-18 10:00:01,000 {START}", f"2026-12-18 10:00:02,000 {CONNECTED}"])
    _state(world, "retrying")
    assert _check(world).returncode == 1
    _state(world, "connected")
    assert _check(world, "--python", _doctor(world, PROBLEM)).returncode == 1
    (world["profiles"] / "alex" / "gateway_state.json").unlink()
    missing = _check(world)
    assert missing.returncode == 1
    assert "gateway_state.json is missing" in missing.stdout


def test_check_waits_while_the_platform_is_retrying(world: dict[str, Path]) -> None:
    # Hermes shows the platform `retrying` right after `bothy connected (degraded)`, until the
    # server's event source is ready.
    _logs(
        world,
        [f"2026-12-18 10:00:01,000 {START}", f"2026-12-18 10:00:02,000 {CONNECTED} (degraded)"],
    )
    _state(world, "retrying")
    ready = threading.Timer(1.0, _state, (world, "connected"))
    ready.start()
    try:
        result = _check(world, "--wait", "60")
    finally:
        ready.join()
    assert result.returncode == 0, result.stdout + result.stderr


def test_check_starts_from_the_last_install_without_since(world: dict[str, Path]) -> None:
    assert _install(world).returncode == 0
    _logs(world, [f"2099-01-01 00:00:00,000 {START}", f"2099-01-01 00:00:01,000 {CONNECTED}"])
    _state(world, "connected")
    assert _run(world, "check-profile", "--profile", "alex", "--wait", "0").returncode == 0


def test_check_needs_a_start_time(world: dict[str, Path]) -> None:
    assert _run(world, "check-profile", "--profile", "alex", "--wait", "0").returncode == 2
    bad = _run(world, "check-profile", "--profile", "alex", "--since", "yesterday")
    assert bad.returncode == 2
