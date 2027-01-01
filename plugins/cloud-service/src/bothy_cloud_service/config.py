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

from bothy_cloud_service.settings import ClientSettings, Silence
from bothy_cloud_service.workrepo import WorkRepoSettings

__all__ = ["REPOSITORY_NAME", "ConfigError", "Limits", "ServiceConfig", "load_config"]


class ConfigError(Exception):
    """The configuration cannot be used; the message names the key, never a value."""


@dataclass(frozen=True)
class Limits:
    """What the service enforces and how often it looks; the names are those of section 12."""

    places_per_account: int = 15
    orders_per_run: int = 200
    orders_per_day: int = 0
    order_max_depth: int = 1
    order_wrap_up_after: float = 7200.0
    order_stop_after: float = 14400.0
    order_text_max_bytes: int = 32768
    report_max_bytes: int = 1048576
    file_max_bytes: int = 99614720
    order_max_files: int = 200
    order_files_max_bytes: int = 268435456
    launch_attempts: int = 2
    start_headroom: float = 10.0
    usage_max_age: float = 600.0
    usage_timeout: float = 60.0
    read_interval: float = 60.0
    read_interval_longest: float = 300.0
    reads_per_minute: int = 40
    retry_min: float = 15.0
    retry_max: float = 900.0
    send_start_attempts: int = 5
    agent_silent_after: float = 1800.0
    limit_wait_longest: float = 691200.0
    stop_quiet: float = 1800.0
    stop_longest: float = 3600.0
    order_retention: float = 2592000.0
    workers: int = 8
    client_processes: int = 4
    server_interval: float = 30.0


_LIMITS = {f.name: f for f in dataclasses.fields(Limits)}
_OFF_AT_ZERO = frozenset({"orders_per_day"})
_CLIENT = {
    f.name: f for f in dataclasses.fields(ClientSettings) if isinstance(f.default, int | float)
}
_SILENCE = {f"{f.name}_silence": f for f in dataclasses.fields(Silence)}
# `file_max_bytes` is a limit of the service; both sides get that one value.
_WORK = {
    f.name: f
    for f in dataclasses.fields(WorkRepoSettings)
    if isinstance(f.default, int | float) and f.name not in _LIMITS
}
_WORK_TEXTS = ("work_host_url", "work_session_url", "work_rules_file", "work_ssh_key")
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
    "repository_command": "",
    **dict.fromkeys(_WORK_TEXTS, ""),
}
_NEEDED = ("client", "state_dir", "model")
# An https address with a name in front of the host could hold a token.
_ADDRESS = re.compile(r"https://[^@\s]+|ssh://\S+|[A-Za-z0-9._-]+@[^\s:]+:\S+|/\S+")
REPOSITORY_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
"""The name of a repository, in the configuration and from `cloud.repository_command`."""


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
        server_url: address of the server; empty: no check of a run, no report, no wishes.
        server_token_file: private file with the token of the app that checks and reports.
        accounts: `module:function` that makes the `Accounts`; empty is the one account.
        work_repository: `module:function` that makes the `WorkRepository`; empty: the shipped.
        work_host_url: address of the work repository for this host; empty refuses every order.
        work_session_url: its address for the sessions.
        work_rules_file: file with the working rules of the operator.
        work_ssh_key: key of the host for `work_host_url`, empty when it needs none.
        repository_command: absolute path of the program that finds and checks a repository that is
            not in `repositories`; empty: only those can be ordered.
        starts_paused: whether no new session is started.
        limits: the limits of the service.
        client_values: the values of the client layer that the file sets.
        work_values: the values of the work repository that the file sets.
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
    work_host_url: str = ""
    work_session_url: str = ""
    work_rules_file: str = ""
    work_ssh_key: str = ""
    repository_command: str = ""
    starts_paused: bool = False
    limits: Limits = field(default_factory=Limits)
    client_values: Mapping[str, Any] = field(default_factory=dict)
    work_values: Mapping[str, Any] = field(default_factory=dict)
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

    def work_settings(self) -> WorkRepoSettings:
        """The settings of the shipped work repository; its local folders lie in `state_dir`."""
        return WorkRepoSettings(
            host_url=self.work_host_url,
            session_url=self.work_session_url,
            repository=self.state_dir / "results.git",
            folder=self.state_dir / "launch",
            rules_file=Path(self.work_rules_file),
            ssh_key=Path(self.work_ssh_key) if self.work_ssh_key else None,
            file_max_bytes=self.limits.file_max_bytes,
            **self.work_values,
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
    silence = {
        _SILENCE[name].name: _number(name, cloud.pop(name), _SILENCE)
        for name in _SILENCE
        if name in cloud
    }
    work = {name: _number(name, cloud.pop(name), _WORK) for name in _WORK if name in cloud}
    if cloud:
        raise ConfigError(f"cloud.{min(cloud)} is not known")
    made = Limits(**limits)
    if made.order_wrap_up_after >= made.order_stop_after or made.retry_min > made.retry_max:
        raise ConfigError("cloud.order_wrap_up_after and cloud.retry_min must be the lower values")
    if made.order_retention < 2 * 86400:
        raise ConfigError("cloud.order_retention must be at least two days (cloud.orders_per_day)")
    _check_work(texts)
    for name in ("client", "state_dir", "repository_command"):
        if texts[name] and not Path(texts[name]).is_absolute():
            raise ConfigError(f"cloud.{name} must be an absolute path")
    for name, place in repositories.items():
        if not REPOSITORY_NAME.fullmatch(name) or not isinstance(place, str) or place[:1] != "/":
            raise ConfigError("a repository needs a short lower case name and an absolute path")
    return ServiceConfig(
        **(texts | {"client": Path(texts["client"]), "state_dir": Path(texts["state_dir"])}),
        starts_paused=paused,
        limits=made,
        client_values=client | {"silence": Silence(**silence)},
        work_values=work,
        repositories={name: Path(place) for name, place in repositories.items()},
    )


def _check_work(texts: Mapping[str, str]) -> None:
    """All of the work repository or nothing, and no secret in an address."""
    given = [name for name in _WORK_TEXTS if texts[name]]
    if not given:
        return
    if texts["work_repository"]:
        raise ConfigError("cloud.work_repository and cloud.work_host_url exclude each other")
    for name in _WORK_TEXTS[:3]:
        if not texts[name]:
            raise ConfigError(f"cloud.{name} is needed for the work repository")
    for name in ("work_rules_file", "work_ssh_key"):
        if texts[name] and not Path(texts[name]).is_absolute():
            raise ConfigError(f"cloud.{name} must be an absolute path")
    for name in ("work_host_url", "work_session_url"):
        if not _ADDRESS.fullmatch(texts[name]):
            raise ConfigError(f"cloud.{name} must be an address without a login in it")
    if texts["work_session_url"][0] != "/" and not texts["work_session_url"].startswith("https:"):
        raise ConfigError("cloud.work_session_url must be an https address")


def _read(path: Path) -> dict[str, Any]:
    try:
        # The path of --config comes from the operator's start command, never from a model
        # (D-CA-06-67).
        with path.open("rb") as file:  # NOSONAR
            found = os.fstat(file.fileno())
            if found.st_uid != os.getuid() or found.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                raise ConfigError("the file must belong to this user, and only they may write it")
            return tomllib.load(file)
    except OSError as error:
        raise ConfigError(f"the file cannot be read: {error.strerror}") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        raise ConfigError("the file is not TOML") from None


def _number(name: str, value: Any, known: Mapping[str, dataclasses.Field[Any]]) -> int | float:
    whole = isinstance(known[name].default, int)
    kinds = int if whole else (int, float)
    good = isinstance(value, kinds) and not isinstance(value, bool)
    if not isinstance(value, int | float) or not good or not math.isfinite(value):
        good = False
    elif value <= 0:
        good = value == 0 and name in _OFF_AT_ZERO
    if not good:
        least = "from zero on" if name in _OFF_AT_ZERO else "above zero"
        raise ConfigError(f"cloud.{name} must be a {'whole ' if whole else ''}number {least}")
    return value if whole else float(value)
