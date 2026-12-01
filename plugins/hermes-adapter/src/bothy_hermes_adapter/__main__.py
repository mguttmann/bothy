# SPDX-License-Identifier: Apache-2.0
"""Command line: ``python -m bothy_hermes_adapter install|switch-mode|check|thread|job|stages``.

Run it with the Python of the Hermes profile (the one that runs the gateway), so Hermes's own
reader and writer see the profile (09 17.2, 17.5, 17.7). The installer commands print a summary
without values and name the restart the operator must do; they never restart a process (Design
note 17). ``thread close|reopen|title`` runs one thread action as the profile's agent
(`bothy_hermes_adapter.threads`) and prints its result as one JSON line. ``job
register|deregister|list`` registers a process a tool call started outside Hermes' registries as
a job of a thread (`bothy_hermes_adapter.jobs`, 09 17.12 point 8). ``stages
register|deregister|list`` registers a stage file whose lines the run of the thread shows as steps
and status line (`bothy_hermes_adapter.stages`, 09 17.12 point 9).

Examples:
    >>> build_parser().parse_args(["check", "--profile-home", "/srv/hermes"]).command
    'check'
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from bothy_hermes_adapter.config import platform_extra
from bothy_hermes_adapter.installer import (
    InstallError,
    InstallRequest,
    check,
    install,
    loadable,
    locate_packages,
    switch_mode,
)

__all__ = [
    "build_parser",
    "copy_package",
    "locate",
    "main",
    "place_file",
    "platform_extra",
    "run_thread_action",
]


def build_parser() -> argparse.ArgumentParser:
    """The argument parser of the four commands.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser(prog="python -m bothy_hermes_adapter")
    sub = parser.add_subparsers(dest="command", required=True)
    inst = sub.add_parser("install", help="install the adapter into a Hermes profile")
    inst.add_argument("--profile-home", type=Path, required=True)
    inst.add_argument("--server-url", required=True)
    inst.add_argument("--instance-id", type=UUID, required=True)
    inst.add_argument("--token-file", type=Path, required=True)
    inst.add_argument("--dpop-key-file", type=Path)
    inst.add_argument("--create-dpop-key", action="store_true")
    inst.add_argument("--busy-input-mode", required=True)
    inst.add_argument("--platform-key", default="bothy")
    inst.add_argument("--consumer", default="default")
    inst.add_argument("--report-channel", type=UUID)
    inst.add_argument("--report-thread", type=UUID)
    inst.add_argument(
        "--enable",
        action="store_true",
        help="switch the platform on also when the profile has it parked (enabled: false)",
    )
    switch = sub.add_parser("switch-mode", help="switch the billing mode of the profile")
    switch.add_argument("mode", choices=("organization", "personal"))
    switch.add_argument("--profile-home", type=Path, required=True)
    switch.add_argument("--credential-holder", type=UUID)
    chk = sub.add_parser("check", help="show the profile's state and the predicted mode")
    chk.add_argument("--profile-home", type=Path, required=True)
    thread = sub.add_parser("thread", help="set a thread's title, mark it done or reopen it")
    thread.add_argument("action", choices=("close", "reopen", "title"))
    thread.add_argument("thread_id")
    thread.add_argument("--title")
    thread.add_argument("--profile-home", type=Path, required=True)
    thread.add_argument("--platform-key", default="bothy")
    return parser


class _Bridge:
    """`bothy_hermes_adapter.installer.ProfileBridge` over ``hermes_config``."""

    def __init__(self, home: Path) -> None:
        from bothy_hermes_adapter import hermes_config  # noqa: PLC0415 - Hermes only here

        self.home = home
        self._hc = hermes_config

    def read_config(self) -> dict[str, Any]:
        with self._hc.profile_home(self.home):
            return self._hc.read_config()

    def write_config(self, config: Any) -> None:
        with self._hc.profile_home(self.home):
            self._hc.write_config(config)

    def env_defines(self, name: str) -> bool:
        return self._hc.env_defines(self.home, name)

    def set_env(self, name: str, value: str) -> None:
        with self._hc.profile_home(self.home):
            self._hc.set_env(name, value)

    def remove_env(self, name: str) -> None:
        with self._hc.profile_home(self.home):
            self._hc.remove_env(name)

    def predict(self) -> Any:
        return self._hc.predict(self.home)

    def account_home(self) -> Path:
        return Path.home()

    def api_key_variable(self) -> str:
        return str(self._hc.API_KEY_VARIABLE)

    def oauth_variables(self) -> tuple[str, ...]:
        return tuple(self._hc.OAUTH_VARIABLES)


def place_file(path: Path, text: str) -> None:
    """Write one file of the plugin entry, creating its directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_package(source: Path, target: Path) -> None:
    """Copy the package directory ``source`` to the new directory ``target`` (no byte code).

    ``install`` copies into its staging directory only, never over a directory a running
    gateway reads.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def locate(name: str) -> Path | None:
    """The directory of an import package in this Python, or ``None``."""
    spec = importlib.util.find_spec(name)
    if spec is None or not spec.submodule_search_locations:
        return None
    return Path(next(iter(spec.submodule_search_locations)))


def run_thread_action(bridge: Any, args: argparse.Namespace) -> int:
    """``thread``: one action with the profile's platform section; prints one JSON line.

    Returns:
        ``0`` when the server accepted it, ``1`` otherwise.
    """
    from bothy_hermes_adapter.threads import thread_action  # noqa: PLC0415 - SDK only here

    try:
        config = bridge.read_config()
    except Exception:  # any reader error of Hermes (its YAML library varies)
        # An unreadable config.yaml is an unusable configuration: thread_action answers it with
        # its own error, so the command still prints one JSON line.
        config = {}
    extra = platform_extra(config, args.platform_key)
    result = asyncio.run(thread_action(extra, args.action, args.thread_id, args.title))
    sys.stdout.write(json.dumps(result) + "\n")
    return 0 if result.get("ok") else 1


def _install(bridge: _Bridge, args: argparse.Namespace) -> list[str]:
    """Run ``install``: create the DPoP key when asked, then install; returns the summary."""
    if args.create_dpop_key:
        if args.dpop_key_file is None:
            raise InstallError("--create-dpop-key needs --dpop-key-file")
        if not args.dpop_key_file.exists():
            # Only the key option needs the SDK.
            from bothy_sdk.auth import FileDpopKey  # noqa: PLC0415

            FileDpopKey.generate(args.dpop_key_file)
    request = InstallRequest(
        server_url=args.server_url,
        instance_id=args.instance_id,
        token_file=args.token_file,
        busy_input_mode=args.busy_input_mode,
        platform_key=args.platform_key,
        consumer=args.consumer,
        dpop_key_file=args.dpop_key_file,
        report_channel=args.report_channel,
        report_thread=args.report_thread,
        enable=args.enable,
    )
    packages = locate_packages(locate, Path(sys.prefix))
    return install(bridge, request, place_file, packages, copy_package)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command.

    Args:
        argv: The arguments (default ``sys.argv[1:]``).

    Returns:
        ``0`` on success, ``1`` when ``check`` finds an adapter the gateway cannot load or a
        reason ``connect`` would fail, the server refuses a ``thread`` action or ``job
        deregister`` or ``stages deregister`` finds no record, ``2`` on a refusal or a file
        error (no change was made).
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["job"]:
        from bothy_hermes_adapter import jobs  # noqa: PLC0415 - the standard library only

        return jobs.main(argv[1:], prog="python -m bothy_hermes_adapter job")
    if argv[:1] == ["stages"]:
        from bothy_hermes_adapter import stages  # noqa: PLC0415 - the standard library only

        return stages.main(argv[1:], prog="python -m bothy_hermes_adapter stages")
    args = build_parser().parse_args(argv)
    home = args.profile_home.resolve()
    bridge = _Bridge(home)
    if args.command == "thread":
        return run_thread_action(bridge, args)
    try:
        if args.command == "install":
            lines = _install(bridge, args)
        elif args.command == "switch-mode":
            lines = switch_mode(bridge, args.mode, args.credential_holder)
        else:
            lines = check(bridge)
    except (InstallError, ValueError) as exc:
        sys.stderr.write(f"refused: {exc}\n")
        return 2
    except OSError as exc:
        # The text of an OSError names a path; the summary carries none (17.2). `install`
        # changed nothing on such an error.
        reason = exc.strerror or type(exc).__name__
        sys.stderr.write(f"failed: a file of the profile could not be written or read ({reason})\n")
        return 2
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if loadable(lines) else 1


if __name__ == "__main__":
    raise SystemExit(main())
