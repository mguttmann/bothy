# SPDX-License-Identifier: Apache-2.0
"""Switch, roll back and check the adapter of one Hermes profile (``install-profile`` and friends).

The stable interface for an operator's update runbook (docs/operations/hermes-update.md):

* ``install-profile --profile P --path A --commit C [--python PY]`` points the profile's plugin
  (``<home>/plugins/<key>/packages.json``, written by ``python -m bothy_hermes_adapter install``)
  at the adapter checkout ``A``, which must be a clean checkout of commit ``C``. It keeps the
  state before as ``packages.json.previous``, runs the install doctor
  (``python -m bothy_hermes_adapter check``) when an interpreter is known (``--python`` or
  ``BOTHY_HERMES_PYTHON``) and puts the previous state back when the doctor fails.
* ``rollback-profile --profile P`` puts ``packages.json.previous`` back.
* ``check-profile --profile P [--since T] [--wait S] [--python PY]`` reads the gateway logs after
  the operator restarted the gateway: the newest gateway start since ``T`` (default: the last
  ``install-profile`` or ``rollback-profile``) connected the platform, and no line since that
  start names missing Hermes internals, a failed connect, an untested runtime or a lost
  connection.

None of them restarts a gateway: the restart belongs to the operator's runbook. All are
idempotent. Exit codes: 0 success, 1 failure (for ``install-profile``: the previous state is
back), 2 usage or environment error. The profile home is ``$BOTHY_HERMES_PROFILES/<P>``, by
default ``~/.hermes/profiles/<P>``. Rulings: docs/decisions.d/HERMES-FAST-UPDATE.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess  # nosec B404 - argument lists, never a shell
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2
PACKAGES = "packages.json"
PREVIOUS = "packages.json.previous"
STATE = "bothy-deploy.json"
ADAPTER_SRC = Path("plugins/hermes-adapter/src/bothy_hermes_adapter")
SDK_SRC = Path("sdk/python/src/bothy_sdk")
_PROFILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_COMMIT = re.compile(r"[0-9a-f]{7,40}")
_STAMP = "%Y-%m-%d %H:%M:%S"
#: Lines of the gateway logs that fail ``check-profile`` (09 17.1, 17.3; the runbook).
BAD_LINES = (
    "Hermes internals missing",
    "connect failed",
    "runtime_version_untested",
    "not connected",
)
# An error record of the adapter or the SDK (its level), or an exception they name.
_ADAPTER_ERROR = re.compile(
    r"\b(ERROR|CRITICAL) bothy_(hermes_adapter|sdk)\b"
    r"|bothy_(hermes_adapter|sdk)\S*.*(Error|Traceback)"
)
DOCTOR_TIMEOUT_S = 120
#: Hermes' log line at the start of a gateway (``gateway.run``).
GATEWAY_START = "Starting Hermes Gateway"
#: Hermes' file with the state of the gateway and its platforms, in the profile home.
GATEWAY_STATE = "gateway_state.json"


class OpsError(Exception):
    """A usage or environment error (exit 2)."""


def profile_home(profile: str) -> Path:
    """The Hermes home of ``profile``."""
    if not _PROFILE.fullmatch(profile):
        raise OpsError(f"invalid profile name: {profile!r}")
    root = os.environ.get("BOTHY_HERMES_PROFILES") or str(Path.home() / ".hermes" / "profiles")
    home = Path(root) / profile
    if not home.is_dir():
        raise OpsError(f"no profile home: {home}")
    return home


def _plugin_dir(home: Path, key: str) -> Path:
    plugin = home / "plugins" / key
    if not (plugin / PACKAGES).is_file():
        raise OpsError(f"{plugin / PACKAGES} is missing: install the adapter first (README)")
    return plugin


def _git(path: Path, *args: str) -> str:
    try:
        out = subprocess.run(  # nosec B603 B607 - fixed git argument list, no shell
            ["git", "--no-optional-locks", "-C", str(path), *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise OpsError(f"git {' '.join(args)} failed in {path}: {exc}") from exc
    return out.stdout.strip()


def verify_checkout(path: Path, commit: str) -> Path:
    """The resolved adapter checkout ``path``; it must be a clean checkout of ``commit``."""
    if not _COMMIT.fullmatch(commit):
        raise OpsError(f"--commit must be 7 to 40 hex digits: {commit!r}")
    path = path.resolve()
    for part in (ADAPTER_SRC, SDK_SRC):
        if not (path / part).is_dir():
            raise OpsError(
                f"{path / part} is missing: --path must be a checkout of this repository"
            )
    head = _git(path, "rev-parse", "HEAD")
    if not head.startswith(commit):
        raise OpsError(f"{path} is at {head}, not at {commit}")
    if _git(path, "status", "--porcelain", "--untracked-files=no"):
        raise OpsError(f"{path} has local changes; deploy a clean checkout")
    return path


def _write_json(path: Path, data: Any, mode: int = 0o600) -> None:
    text = json.dumps(data, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        Path(tmp).chmod(mode)
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OpsError(f"{path} is unreadable: {exc}") from exc


def _now() -> str:
    return dt.datetime.now().strftime(_STAMP)


def _python(given: str | None) -> str | None:
    return given or os.environ.get("BOTHY_HERMES_PYTHON") or None


def doctor(python: str, home: Path, packages: dict[str, Any]) -> list[str]:
    """Run the install doctor with the packages ``packages`` names; the problems, empty if none."""
    first = packages.get("first", {})
    paths = [str(Path(first["bothy_sdk"]).parent), str(Path(first["bothy_hermes_adapter"]).parent)]
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(Path.home()),
        "HERMES_HOME": str(home),
        "PYTHONPATH": os.pathsep.join(paths),
    }
    with tempfile.TemporaryDirectory() as cwd:
        try:
            # PYTHONPATH from the profile's own packages.json (D-HERMES-FAST-UPDATE-10).
            out = subprocess.run(  # nosec B603 B607 - the doctor, no shell  # NOSONAR
                [python, "-m", "bothy_hermes_adapter", "check", "--profile-home", str(home)],
                capture_output=True,
                text=True,
                cwd=cwd,
                env=env,
                timeout=DOCTOR_TIMEOUT_S,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return [f"doctor did not run: {exc}"]
    lines = (out.stdout + out.stderr).splitlines()
    problems = [ln for ln in lines if ln.startswith(("problem:", "adapter: not loadable"))]
    if out.returncode != 0 and not problems:
        problems = [f"doctor exited with {out.returncode}", *lines[-5:]]
    if not any(ln.startswith("adapter: loadable") for ln in lines) and not problems:
        problems = ["doctor printed no 'adapter: loadable'"]
    return problems


def _same_commit(a: str, b: str) -> bool:
    return a.startswith(b) or b.startswith(a)


def install(profile: str, path: Path, commit: str, key: str, python: str | None) -> int:
    """``install-profile``."""
    home = profile_home(profile)
    plugin = _plugin_dir(home, key)
    checkout = verify_checkout(path, commit)
    current = _read_json(plugin / PACKAGES)
    first = current.get("first") if isinstance(current, dict) else None
    if not isinstance(first, dict) or not {"bothy_hermes_adapter", "bothy_sdk"} <= set(first):
        raise OpsError(f"{plugin / PACKAGES} names no adapter source trees (an older install?)")
    wanted = json.loads(json.dumps(current))
    wanted["first"]["bothy_hermes_adapter"] = str(checkout / ADAPTER_SRC)
    wanted["first"]["bothy_sdk"] = str(checkout / SDK_SRC)
    changed = wanted != current
    state = _read_json(plugin / STATE) if (plugin / STATE).is_file() else {}
    installed = state.get("commit")
    if not changed and isinstance(installed, str) and not _same_commit(installed, commit):
        # The checkout moved to another commit under the profile: a rollback would skip the
        # commit it ran (one checkout per commit, D-HERMES-FAST-UPDATE-5).
        raise OpsError(
            f"{checkout} was installed at {installed} and is now at {commit}: "
            "use a checkout of its own per commit"
        )
    if changed:
        _write_json(plugin / PACKAGES, wanted)
        print(f"install-profile {profile}: packages.json points at {checkout} ({commit})")
    else:
        print(f"install-profile {profile}: already at {checkout} ({commit})")
    interpreter = _python(python)
    if interpreter is None:
        print(f"install-profile {profile}: doctor skipped (no --python, no BOTHY_HERMES_PYTHON)")
    else:
        problems = doctor(interpreter, home, wanted)
        if problems:
            for problem in problems:
                print(f"install-profile {profile}: {problem}")
            if changed:
                _write_json(plugin / PACKAGES, current)
                print(f"install-profile {profile}: doctor failed, previous packages.json is back")
            return EXIT_FAILED
        print(f"install-profile {profile}: doctor: adapter loadable, no problem")
    if changed:  # only now: a failed doctor keeps the older rollback target
        _write_json(plugin / PREVIOUS, current)
    # The time of the last successful call: check-profile reads the logs from here on.
    # The commit the rollback target ran, so a rollback records which commit is back.
    before = state.get("commit") if changed else state.get("previous_commit")
    record = {"commit": commit, "path": str(checkout), "installed_at": _now()}
    if isinstance(before, str):
        record["previous_commit"] = before
    _write_json(plugin / STATE, record)
    return EXIT_OK


def rollback(profile: str, key: str) -> int:
    """``rollback-profile``."""
    home = profile_home(profile)
    plugin = _plugin_dir(home, key)
    if not (plugin / PREVIOUS).is_file():
        print(f"rollback-profile {profile}: no {PREVIOUS}: nothing to roll back to")
        return EXIT_FAILED
    previous = _read_json(plugin / PREVIOUS)
    state = _read_json(plugin / STATE) if (plugin / STATE).is_file() else {}
    if _read_json(plugin / PACKAGES) == previous:
        print(f"rollback-profile {profile}: already at the previous packages.json")
        commit = state.get("commit")
    else:
        _write_json(plugin / PACKAGES, previous)
        print(f"rollback-profile {profile}: previous packages.json is back; restart the gateway")
        commit = state.get("previous_commit")
    record: dict[str, object] = {"rolled_back_at": _now(), "packages": previous}
    if isinstance(commit, str):  # install-profile refuses this checkout once it moved on
        record["commit"] = commit
    _write_json(plugin / STATE, record)
    return EXIT_OK


def _since(home: Path, key: str, given: str | None) -> str:
    if given:
        try:
            dt.datetime.strptime(given, _STAMP)
        except ValueError as exc:
            raise OpsError(f"--since must be 'YYYY-MM-DD HH:MM:SS': {given!r}") from exc
        return given
    state = home / "plugins" / key / STATE
    if state.is_file():
        data = _read_json(state)
        stamp = data.get("installed_at") or data.get("rolled_back_at")
        if isinstance(stamp, str):
            return stamp
    raise OpsError("no --since and no install-profile or rollback-profile time to start from")


def _lines_since(path: Path, since: str) -> list[str]:
    """The lines of a gateway log whose time stamp is at or after ``since``.

    A line without its own stamp (a traceback) belongs to the stamped line before it.
    """
    if not path.is_file():
        return []
    found: list[str] = []
    keep = False
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            stamp = line[:19]
            if re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", stamp):
                keep = stamp >= since
            if keep:
                found.append(line.rstrip("\n"))
    return found


def _platform_state(home: Path, key: str) -> Any:
    """The state of the platform in Hermes' state file; ``None`` without one."""
    path = home / GATEWAY_STATE
    if not path.is_file():
        return None
    return ((_read_json(path).get("platforms") or {}).get(key) or {}).get("state")


def check(profile: str, key: str, since: str | None, wait_s: float, python: str | None) -> int:
    """``check-profile``."""
    home = profile_home(profile)
    base = _since(home, key, since)
    logs = home / "logs"
    connected = f"{key} connected"
    deadline = time.monotonic() + wait_s
    while True:
        # The newest gateway start since the base: the old connect of an earlier start counts
        # for nothing (a restart that did not come up must fail).
        # By position, not by time: two starts in the same second stay apart.
        since_base = _lines_since(logs / "gateway.log", base)
        at = [i for i, ln in enumerate(since_base) if GATEWAY_START in ln]
        start = since_base[at[-1]][:19] if at else None
        lines = since_base[at[-1] :] if at else []
        # Hermes logs the connect while it still shows the platform `retrying`: it is connected
        # once the server's event source is ready (hermes-adapter README).
        up = any(connected in line for line in lines)
        if (up and _platform_state(home, key) != "retrying") or time.monotonic() >= deadline:
            break
        time.sleep(2)
    problems: list[str] = []
    if start is None:
        problems.append(f"no gateway start ('{GATEWAY_START}') in logs/gateway.log since {base}")
    elif not any(connected in line for line in lines):
        problems.append(f"no '{connected}' in logs/gateway.log since the start at {start}")
    errors = _lines_since(logs / "gateway.error.log", start) if start else []
    for line in lines + errors:
        if any(bad in line for bad in BAD_LINES) or _ADAPTER_ERROR.search(line):
            problems.append(f"log: {line[:300]}")
    if not (home / GATEWAY_STATE).is_file():
        problems.append(f"{GATEWAY_STATE} is missing")
    elif (state := _platform_state(home, key)) != "connected":
        problems.append(f"{GATEWAY_STATE}: platform {key} is {state!r}")
    interpreter = _python(python)
    if interpreter is not None:
        packages = _read_json(_plugin_dir(home, key) / PACKAGES)
        problems += [f"doctor: {p}" for p in doctor(interpreter, home, packages)]
    for problem in problems:
        print(f"check-profile {profile}: {problem}")
    if problems:
        return EXIT_FAILED
    print(f"check-profile {profile}: connected after the start at {start}, no bad log line")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    """Entry point: ``profile_ops.py install|rollback|check ...``."""
    parser = argparse.ArgumentParser(prog="profile_ops")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("install", "rollback", "check"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--profile", required=True)
        cmd.add_argument("--platform-key", default="bothy")
        if name == "install":
            cmd.add_argument("--path", type=Path, required=True)
            cmd.add_argument("--commit", required=True)
        if name == "check":
            cmd.add_argument("--since")
            cmd.add_argument("--wait", type=float, default=120.0)
        if name != "rollback":
            cmd.add_argument("--python")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_OK if exc.code == 0 else EXIT_USAGE
    try:
        if args.command == "install":
            return install(args.profile, args.path, args.commit, args.platform_key, args.python)
        if args.command == "rollback":
            return rollback(args.profile, args.platform_key)
        return check(args.profile, args.platform_key, args.since, args.wait, args.python)
    except OpsError as exc:
        print(f"{args.command}-profile: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
