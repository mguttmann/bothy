# SPDX-License-Identifier: Apache-2.0
"""The configuration file of the service (docs/spec/28-cloud-agents.md section 12).

One TOML file with the table `[cloud]` (names of section 12 without the prefix `cloud.`; times in
seconds) and the table `[repositories]` (name of a target repository = path of a local one). An
unknown key, a wrong type or a file that others may change ends the start.
"""

from __future__ import annotations

import dataclasses
import math
import os
import re
import stat
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bothy_cloud_service.settings import ClientSettings

__all__ = ["ConfigError", "Limits", "ServiceConfig", "load_config"]


class ConfigError(Exception):
    """The configuration cannot be used; the message names the key, never a value."""


@dataclass(frozen=True)
class Limits:
    """What the service enforces and how often it looks; the names are those of section 12."""

    places_per_account: int = 5
    orders_per_run: int = 40
    orders_per_day: int = 120
    order_max_depth: int = 1
    order_wrap_up_after: float = 7200.0
    order_stop_after: float = 14400.0
    order_text_max_bytes: int = 32768
    report_max_bytes: int = 1048576
    file_max_bytes: int = 99614720
    order_max_files: int = 20
    launch_attempts: int = 2
    start_headroom: float = 10.0
    usage_max_age: float = 600.0
    usage_timeout: float = 60.0
    read_interval: float = 60.0
    retry_min: float = 15.0
    retry_max: float = 900.0
    send_start_attempts: int = 5
    agent_silent_after: float = 1800.0
    limit_wait_longest: float = 691200.0
    stop_quiet: float = 1800.0
    stop_longest: float = 3600.0
    order_retention: float = 2592000.0
    workers: int = 8


_LIMITS = {f.name: f for f in dataclasses.fields(Limits)}
_CLIENT = {
    f.name: f for f in dataclasses.fields(ClientSettings) if f.default is not dataclasses.MISSING
}
_TEXTS = {
    "client": "",
    "state_dir": "",
    "account_label": "",
    "account_login": "",
    "environment": "",
    "model": "",
    "effort": "medium",
    "permission_mode": "auto",
    "run_check": "",
    "server_url": "",
    "server_token_file": "",  # nosec B105 - the name of a path, no secret
    "accounts": "",
    "work_repository": "",
}
_NEEDED = ("client", "state_dir", "model")
_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


@dataclass(frozen=True)
class ServiceConfig:
    """The whole configuration.

    Attributes:
        client: the installed client program.
        state_dir: private folder of the service; everything it writes lies there.
        model: model of every session; a caller cannot choose it.
        effort: effort of every session.
        permission_mode: permission mode of every session.
        account_label: label of the one account of the built-in provider.
        account_login: its login folder.
        environment: ID of its cloud environment.
        run_check: `module:function` that makes the `RunCheck`; empty refuses every order.
        server_url: address of the Bothy server for the check of a run.
        server_token_file: private file with the token of the app that checks.
        accounts: `module:function` that makes the `Accounts`; empty is the one account.
        work_repository: `module:function` that makes the `WorkRepository`; empty refuses.
        starts_paused: whether no new session is started.
        limits: the limits of the service.
        client_values: the values of the client layer that the file sets.
        repositories: local repository per name of a target repository.
    """

    client: Path
    state_dir: Path
    model: str
    effort: str = "medium"
    permission_mode: str = "auto"
    account_label: str = ""
    account_login: str = ""
    environment: str = ""
    run_check: str = ""
    server_url: str = ""
    server_token_file: str = ""
    accounts: str = ""
    work_repository: str = ""
    starts_paused: bool = False
    limits: Limits = field(default_factory=Limits)
    client_values: Mapping[str, Any] = field(default_factory=dict)
    repositories: Mapping[str, Path] = field(default_factory=dict)

    @property
    def socket(self) -> Path:
        """The socket of the service."""
        return self.state_dir / "service.sock"

    def client_settings(self, login: Path) -> ClientSettings:
        """The settings of the client layer for one login folder."""
        return ClientSettings(
            client=self.client,
            config_dir=login,
            work_dir=self.state_dir / "work",
            **self.client_values,
        )


def load_config(path: Path) -> ServiceConfig:
    """Read and check the file.

    Raises:
        ConfigError: it cannot be used.
    """
    data = _read(path)
    cloud, repositories = data.pop("cloud", {}), data.pop("repositories", {})
    if data or not isinstance(cloud, dict) or not isinstance(repositories, dict):
        raise ConfigError("only the tables [cloud] and [repositories] are known")
    texts = {name: cloud.pop(name, default) for name, default in _TEXTS.items()}
    for name, value in texts.items():
        if not isinstance(value, str) or (name in _NEEDED and not value):
            raise ConfigError(f"cloud.{name} must be a text")
    paused = cloud.pop("starts_paused", False)
    if not isinstance(paused, bool):
        raise ConfigError("cloud.starts_paused must be true or false")
    limits: dict[str, Any] = {
        name: _number(name, cloud.pop(name), _LIMITS) for name in _LIMITS if name in cloud
    }
    client = {name: _number(name, cloud.pop(name), _CLIENT) for name in _CLIENT if name in cloud}
    if cloud:
        raise ConfigError(f"cloud.{min(cloud)} is not known")
    made = Limits(**limits)
    if made.order_wrap_up_after >= made.order_stop_after or made.retry_min > made.retry_max:
        raise ConfigError("cloud.order_wrap_up_after and cloud.retry_min must be the lower values")
    if made.order_retention < 2 * 86400:
        raise ConfigError("cloud.order_retention must be at least two days (cloud.orders_per_day)")
    for name in ("client", "state_dir"):
        if not Path(texts[name]).is_absolute():
            raise ConfigError(f"cloud.{name} must be an absolute path")
    for name, place in repositories.items():
        if not _NAME.fullmatch(name) or not isinstance(place, str) or place[:1] != "/":
            raise ConfigError("a repository needs a short lower case name and an absolute path")
    return ServiceConfig(
        **(texts | {"client": Path(texts["client"]), "state_dir": Path(texts["state_dir"])}),
        starts_paused=paused,
        limits=made,
        client_values=client,
        repositories={name: Path(place) for name, place in repositories.items()},
    )


def _read(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as file:
            found = os.fstat(file.fileno())
            if found.st_uid != os.getuid() or found.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                raise ConfigError("the file must belong to this user, and only they may write it")
            return tomllib.load(file)
    except OSError as error:
        raise ConfigError(f"the file cannot be read: {error.strerror}") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        raise ConfigError("the file is not TOML") from None


def _number(name: str, value: object, known: Mapping[str, dataclasses.Field[Any]]) -> int | float:
    whole = isinstance(known[name].default, int)
    kinds = int if whole else (int, float)
    good = isinstance(value, kinds) and not isinstance(value, bool)
    if not isinstance(value, int | float) or not good or not math.isfinite(value) or value <= 0:
        raise ConfigError(f"cloud.{name} must be a {'whole ' if whole else ''}number above zero")
    return value if whole else float(value)
