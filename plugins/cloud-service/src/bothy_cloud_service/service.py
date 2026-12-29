# SPDX-License-Identifier: Apache-2.0
"""The program: one per state folder, with loop, socket, log and health file (17)."""

from __future__ import annotations

import fcntl
import importlib
import logging
import os
import threading
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from bothy_cloud_service import __version__
from bothy_cloud_service.account import OneAccount
from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.desk import Desk
from bothy_cloud_service.engine import Engine
from bothy_cloud_service.hostclock import HostClock
from bothy_cloud_service.journal import failure, log_to, note
from bothy_cloud_service.orders import BrokenOrderError, Orders
from bothy_cloud_service.ports import (
    Accounts,
    Grant,
    NoRunCheck,
    NoWorkRepository,
    RunCheck,
)
from bothy_cloud_service.server import SocketServer
from bothy_cloud_service.store import private_folder, write_private
from bothy_cloud_service.usage import read_usage
from bothy_cloud_service.workrepo import WorkRepoError, WorkRepository

__all__ = ["StartError", "serve"]

_HEALTH_SECONDS = 15.0
Part = TypeVar("Part")


class StartError(Exception):
    """The service cannot start; the message says why, without any value of the configuration."""

    def __init__(self, code: str, message: str, order: str | None = None) -> None:
        """Name the reason for the log, say it in one sentence, and name the order it is about."""
        super().__init__(message)
        self.code, self.order = code, order


def serve(config: ServiceConfig, stop: threading.Event) -> None:
    """Run the service until `stop` is set. Steps under way are finished first.

    Raises:
        StartError: another service has the folder, a part is missing, or a file is broken.
    """
    folder = private_folder(config.state_dir)
    folder.chmod(0o700)
    lock = os.open(folder / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            # The one writer of all conversations (section 11). The system frees it with the
            # process, and no client inherits it.
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise StartError("folder_taken", "another service works on this state folder") from None
        handler = log_to(folder / "service.log")
        try:
            _serve(config, stop)
        except StartError as error:
            note("not_started", level=logging.ERROR, code=error.code, order=error.order)
            _write_health(config, running=False, reason=error.code, order=error.order)
            raise
        except Exception as error:
            failure("crashed", error)
            _write_health(config, running=False, reason="crashed")
            raise
        finally:
            handler.close()
    finally:
        os.close(lock)


def _serve(config: ServiceConfig, stop: threading.Event) -> None:
    clock = HostClock()
    try:
        orders = Orders(config.state_dir / "orders", clock.now)
    except BrokenOrderError as error:
        raise StartError("order_broken", str(error), error.order) from None
    engine = Engine(
        config,
        orders,
        _part(config, config.accounts, _one_account),
        _part(config, config.work_repository, _shipped_work_repository),
        clock,
    )
    runs: RunCheck = _part(config, config.run_check, _no_run_check)
    desk = Desk(config, orders, runs, clock, engine.wake)
    try:
        server = SocketServer(config.socket, desk.handle)
    except (OSError, ValueError):
        text = "the socket cannot be made; is the path of the folder too long?"
        raise StartError("no_socket", text) from None
    threads = [
        threading.Thread(target=server.serve_forever, name="socket", daemon=True),
        threading.Thread(target=_health, args=(config, engine, stop), name="health", daemon=True),
    ]
    note("started", count=len(orders.all()))
    try:
        for thread in threads:
            thread.start()
        engine.run(stop)
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
        config.socket.unlink(missing_ok=True)
        threads[1].join(5.0)
        note("stopped")


def _health(config: ServiceConfig, engine: Engine, stop: threading.Event) -> None:
    """Write the health file; whoever reads it takes an old `at` for a dead service."""
    while True:
        running = not stop.is_set()
        try:
            loop = engine.health()
        except Exception as error:
            failure("health_failed", error)
        else:
            _write_health(config, running=running, **loop)
        if not running:
            return
        stop.wait(_HEALTH_SECONDS)


def _write_health(config: ServiceConfig, **members: Any) -> None:
    head = {"at": HostClock().now(), "version": __version__, "pid": os.getpid()}
    try:
        write_private(config.state_dir / "health.json", head | members)
    except OSError as error:
        failure("health_failed", error)


def _part(config: ServiceConfig, name: str, default: Callable[[ServiceConfig], Part]) -> Any | Part:
    """Make a part of the service with the `module:function` of the configuration."""
    if not name:
        return default(config)
    module, _, function = name.partition(":")
    try:
        make = getattr(importlib.import_module(module), function)
    except (ImportError, AttributeError, ValueError):
        text = "a part named as module:function cannot be loaded"
        raise StartError("part_missing", text) from None
    return make(config)


def _one_account(config: ServiceConfig) -> Accounts:
    login = Path(config.account_login)
    if not (config.account_label and config.environment and login.is_absolute()):
        text = "account_label, account_login and environment are needed for the account"
        raise StartError("account_missing", text)
    settings, limits = config.client_settings(login), config.limits
    return OneAccount(
        Grant(config.account_label, login, config.environment, _account_id(config.account_label)),
        lambda: read_usage(settings, limits.usage_timeout),
        max_age=limits.usage_max_age,
        start_headroom=limits.start_headroom,
    )


def _account_id(label: str) -> str:
    """The same UUID for the same label, also on a new state folder."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bothy-cloud-account:{label}"))


def _shipped_work_repository(config: ServiceConfig) -> WorkRepository | NoWorkRepository:
    if not config.work_host_url:
        return NoWorkRepository()
    settings = config.work_settings()
    for path in (settings.rules_file, settings.ssh_key):
        if path is not None and not path.is_file():
            text = "work_rules_file or work_ssh_key is no file"
            raise StartError("work_file_missing", text)
    try:
        return WorkRepository(settings)
    except (OSError, WorkRepoError):
        text = "the local folders of the work repository cannot be made"
        raise StartError("work_folder", text) from None


def _no_run_check(config: ServiceConfig) -> RunCheck:
    del config
    return NoRunCheck()
