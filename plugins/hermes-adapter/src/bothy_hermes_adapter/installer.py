# SPDX-License-Identifier: Apache-2.0
"""Install the adapter into a Hermes profile and switch its billing mode (09 17.2, 17.5, 17.7).

Three commands (``python -m bothy_hermes_adapter``, run with the profile's own Python, so no
module of the package starts a process; docs/DECISIONS.md D-M2-33-12):

* ``install``: places the plugin entry where the pinned version discovers it
  (``<home>/plugins/<platform key>``) as a self-contained directory (``packages.json`` names the
  directory of each package the plugin needs, a package that lay inside the installing Python
  environment is copied into ``vendor/``, because Hermes replaces that environment; 09 17.2),
  writes the platform section with the adapter's keys, the
  own access policy (``dm_policy: allowlist``), the adapter's control sender as slash-command
  admin, ``display.busy_input_mode`` (``steer`` or ``queue``; ``interrupt`` is refused) and
  ``busy_ack_enabled: false``, ``tool_progress: off`` and ``busy_steer_ack_enabled: false`` for
  the platform, and the home channel: the report channel of ``--report-channel`` (with an
  optional fixed ``--report-thread``), the target Hermes names for ``deliver=<key>`` cron jobs
  (the adapter collects them, 09 17.9), or a placeholder that refuses every report (Hermes
  would otherwise ask for one in the first turn's thread); it refuses to change an existing
  platform key (D-AG-19), because every thread would lose its Hermes session. It switches the
  platform on only in a new section or with ``--enable``: an operator's ``enabled: false`` (a
  parked profile) stays, and the summary says so. It builds the plugin directory in a staging
  directory (`STAGING_PREFIX`), switches it in by rename and writes ``config.yaml`` last, so a
  failed copy never leaves an enabled plugin without its packages. It sets
  ``TERMINAL_MAX_FOREGROUND_TIMEOUT`` in the profile environment unless the operator did: Hermes
  reads a follow-up only between two tool calls, so a long command must not hold the turn (09 17.5).
* ``switch-mode``: ``organization`` requires the API-key variable of the profile environment to
  be set (judged by its name), empties the OAuth variables and Hermes's allow list of the
  platform, refuses a login file of another tool in the profile's home and sets
  ``auth.adopt_external_logins: false``; ``personal`` empties the API-key variable and writes
  Hermes's allow list (``<KEY>_ALLOWED_USERS``) with exactly the credential holder and the
  adapter's control sender (17.7 layer 3): Hermes judges every sender by that list, also the
  control sender of ``/stop``, ``/new``, ``/resume`` and the control commands (17.4).
* ``check``: the same reads and the prediction without a change, whether the gateway can
  load the adapter (``adapter: loadable`` or ``adapter: not loadable: <reasons>``) and one line
  ``problem: <reason>`` per reason ``connect`` would fail (`connect_problems`); with either the
  command exits with ``1``.

Every command reads the configuration with Hermes's own reader before and after, prints a summary
without any value (no URL, no path, no token, no key) and the mode Hermes would now resolve; it
never restarts a process and names the restart the operator must do (17.8, 10 10.1).

Examples:
    >>> plugin_entry("bothy")["plugin.yaml"].splitlines()[1]
    'name: bothy'
"""

from __future__ import annotations

import copy
import importlib.metadata
import importlib.util
import json
import re
import shutil
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol
from uuid import UUID

from bothy_sdk.auth import FileDpopKey, require_safe_url

from bothy_hermes_adapter import __version__
from bothy_hermes_adapter.actual_mode import ActualMode, determine
from bothy_hermes_adapter.cloud import cloud_problem
from bothy_hermes_adapter.config import ConfigError, load_settings, load_token, platform_extra
from bothy_hermes_adapter.runtime import ResolvedCredential

__all__ = [
    "ADAPTER_LOADABLE",
    "ADAPTER_NOT_LOADABLE",
    "ADDED_PACKAGES",
    "CHECK_PROBLEM",
    "CONTROL_SENDER",
    "HERMES_PACKAGES",
    "OWN_PACKAGES",
    "PACKAGES_FILE",
    "SDK_DEPENDENCIES",
    "STAGING_PREFIX",
    "STARTER_FILE",
    "InstallError",
    "InstallRequest",
    "PackageSource",
    "ProfileBridge",
    "adapter_problems",
    "check",
    "connect_problems",
    "hermes_bool",
    "install",
    "loadable",
    "locate_packages",
    "packages_manifest",
    "plugin_entry",
    "switch_mode",
    "version_fits",
]

CONTROL_SENDER: Final = "bothy-adapter-control"
"""The adapter's control sender (``platform.CONTROL_SENDER``); a test holds both equal."""

FOREGROUND_VARIABLE: Final = "TERMINAL_MAX_FOREGROUND_TIMEOUT"
FOREGROUND_SECONDS: Final = "120"
"""Hermes' longest foreground command in seconds (its default: 600) as `install` writes it to the
profile environment; Hermes starts a command that asks for more as a background process."""

_LOGIN_FILE: Final = Path(".claude") / ".credentials.json"

HOME_CHANNEL_UNASSIGNED: Final = "unassigned"
"""``chat_id`` of the platform's home channel without a report channel (09 17.9): Hermes stops
asking for a home channel in the first turn's thread, and a report to it is refused."""


OWN_PACKAGES: Final = ("bothy_hermes_adapter", "bothy_sdk")
"""The adapter's own import packages: found before anything of Hermes' environment."""

ADDED_PACKAGES: Final = ("attr", "attrs")
"""Import packages the SDK needs beyond Hermes' environment (``attrs``): used only when the
environment lacks them."""

HERMES_PACKAGES: Final = ("cryptography", "httpx", "jwt", "websockets")
"""Import packages of the SDK's other dependencies, which Hermes' environment ships (11 11.3)."""

PACKAGES_FILE: Final = "packages.json"
"""File of the plugin directory naming the directory of each package (``first``, ``last``)."""

VENDOR_DIR: Final = "vendor"
"""Directory of the plugin directory with the copied packages."""

STAGING_PREFIX: Final = ".install-"
"""Name prefix of the staging directory `install` builds the plugin directory in; Hermes' plugin
discovery skips directories with this prefix (``_STAGING_PREFIXES`` of the pinned version)."""

STARTER_FILE: Final = "run.py"
"""The plugin directory's starter of ``python -m bothy_hermes_adapter`` (09 17.12 point 8)."""

ADAPTER_LOADABLE: Final = "adapter: loadable"
ADAPTER_NOT_LOADABLE: Final = "adapter: not loadable"
CHECK_PROBLEM: Final = "problem"
"""Prefix of a line of `check` that names one reason why ``connect`` would fail (exit ``1``)."""

SDK_DEPENDENCIES: Final = {
    "cryptography": ">=50.0.0",
    "httpx": ">=0.28.1,<0.29",
    "pyjwt": ">=2.13.0,<3",
    "websockets": ">=15.0.1",
}
"""The SDK's version ranges of the distributions Hermes' environment ships (`HERMES_PACKAGES`),
as ``sdk/python/pyproject.toml`` states them (a test holds both equal); `check` compares."""

_TRUTHY: Final = frozenset({"1", "true", "yes", "on"})
_FALSY: Final = frozenset({"0", "false", "no", "off"})


class InstallError(ValueError):
    """A command refused the change; the text names the reason, never a value."""


class ProfileBridge(Protocol):
    """Hermes's own reader and writer for one profile home (``hermes_config``)."""

    home: Path

    def read_config(self) -> dict[str, Any]:
        """``config.yaml`` as written."""
        ...

    def write_config(self, config: Mapping[str, Any]) -> None:
        """Write ``config.yaml``."""
        ...

    def env_defines(self, name: str) -> bool:
        """Whether ``.env`` sets the variable (judged by name)."""
        ...

    def set_env(self, name: str, value: str) -> None:
        """Set a variable in ``.env``."""
        ...

    def remove_env(self, name: str) -> None:
        """Remove a variable from ``.env``."""
        ...

    def predict(self) -> ResolvedCredential:
        """The credential kind a fresh gateway of the profile resolves."""
        ...

    def account_home(self) -> Path:
        """The ``HOME`` the profile's gateway runs with."""
        ...

    def api_key_variable(self) -> str:
        """The API-key variable name of the record."""
        ...

    def oauth_variables(self) -> tuple[str, ...]:
        """The OAuth variable names of the record."""
        ...


@dataclass(frozen=True)
class InstallRequest:
    """The arguments of ``install``.

    Attributes:
        server_url: `hermes_adapter.server_url`.
        instance_id: `hermes_adapter.instance_id`.
        token_file: `hermes_adapter.token_file`.
        busy_input_mode: ``steer`` or ``queue``.
        platform_key: `hermes_adapter.platform_key`.
        consumer: `hermes_adapter.consumer`.
        dpop_key_file: `hermes_adapter.dpop_key_file`, if any.
        report_channel: The report channel (Hermes' home channel, 09 14, 17.9), if any.
        report_thread: A fixed thread of the report channel for every report, if any.
        enable: Switch the platform on also when the section says ``enabled: false``.
    """

    server_url: str = field(repr=False)
    instance_id: UUID
    token_file: Path = field(repr=False)
    busy_input_mode: str
    platform_key: str = "bothy"
    consumer: str = "default"
    dpop_key_file: Path | None = field(default=None, repr=False)
    report_channel: UUID | None = None
    report_thread: UUID | None = None
    enable: bool = False


@dataclass(frozen=True)
class PackageSource:
    """Where the installing Python found one package the plugin needs.

    Attributes:
        name: The import name (``bothy_sdk``).
        directory: The package's directory.
        copy: The installer copies it into the plugin directory: an added package always, an
            own package when it lies inside the installing Python environment, which Hermes
            replaces; an own package outside it (a source tree) is named by its directory.
        first: An own package, found before Hermes' environment; otherwise found only when the
            environment lacks it.
    """

    name: str
    directory: Path
    copy: bool
    first: bool


def locate_packages(locate: Callable[[str], Path | None], environment: Path) -> list[PackageSource]:
    """Find every package the plugin needs (`OWN_PACKAGES`, `ADDED_PACKAGES`) and its placement.

    Args:
        locate: The directory of an import package in the installing Python, or ``None``.
        environment: The installing Python's environment (``sys.prefix``).

    Returns:
        One source per package.

    Raises:
        InstallError: A package is not importable in the installing Python.
    """
    root = environment.resolve()
    found = []
    for name in (*OWN_PACKAGES, *ADDED_PACKAGES):
        directory = locate(name)
        if directory is None:
            raise InstallError(f"{name} is not importable in this Python (see the README)")
        directory = directory.resolve()
        own = name in OWN_PACKAGES
        # An added package is always copied: wherever the operator put it for the install
        # (Hermes' environment, a directory of its own) need not outlive the install.
        copied = directory.is_relative_to(root) or not own
        found.append(PackageSource(name, directory, copy=copied, first=own))
    return found


def packages_manifest(packages: Sequence[PackageSource]) -> str:
    """``packages.json``: a copied package relative to the plugin directory, others absolute.

    Args:
        packages: The packages of `locate_packages`.

    Returns:
        The JSON text.

    Examples:
        >>> text = packages_manifest([PackageSource("attrs", Path("/e/attrs"), True, False)])
        >>> json.loads(text)
        {'first': {}, 'last': {'attrs': 'vendor/attrs'}}
    """
    data: dict[str, dict[str, str]] = {"first": {}, "last": {}}
    for package in packages:
        where = f"{VENDOR_DIR}/{package.name}" if package.copy else str(package.directory)
        data["first" if package.first else "last"][package.name] = where
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


_PLUGIN_MODULE = """\
# SPDX-License-Identifier: Apache-2.0
\"\"\"Plugin entry written by the installer of bothy_hermes_adapter (09 17.2).

Hermes replaces the Python environment of a profile on many of its commands, so nothing of the
adapter lives there: packages.json names the directory of each package, and a finder serves
exactly those names, the adapter's own before the environment and the added dependencies only
when the environment lacks them. A missing package is named in the gateway log.
\"\"\"

import importlib.abc
import importlib.util
import json
import logging
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_FIX = "run `python -m bothy_hermes_adapter install` for this profile again"


class _Packages(importlib.abc.MetaPathFinder):
    bothy_plugin_packages = True

    def __init__(self, packages):
        self.packages = packages

    def find_spec(self, name, path=None, target=None):
        directory = self.packages.get(name)
        if directory is None:
            return None
        return importlib.util.spec_from_file_location(
            name, directory / "__init__.py", submodule_search_locations=[str(directory)]
        )


def _install_finders():
    try:
        listed = json.loads((_HERE / "packages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        message = f"bothy_hermes_adapter: packages.json of the plugin is unreadable ({exc}); {_FIX}"
        logging.getLogger("bothy_hermes_adapter").error(message)
        raise ImportError(message) from exc
    groups = {}
    missing = []
    for group in ("first", "last"):
        groups[group] = {}
        for name, where in sorted(listed.get(group, {}).items()):
            directory = (_HERE / where).resolve()
            if (directory / "__init__.py").is_file():
                groups[group][name] = directory
            else:
                missing.append(name)
    if missing:
        message = f"bothy_hermes_adapter: missing package(s) {', '.join(missing)}; {_FIX}"
        logging.getLogger("bothy_hermes_adapter").error(message)
        raise ImportError(message)
    sys.meta_path[:] = [
        f for f in sys.meta_path if not getattr(f, "bothy_plugin_packages", False)
    ]
    sys.meta_path.insert(0, _Packages(groups["first"]))
    sys.meta_path.append(_Packages(groups["last"]))


_install_finders()

from bothy_hermes_adapter.entry import make_register  # noqa: E402

register = make_register("{platform_key}")
"""


_STARTER_MODULE = """\
# SPDX-License-Identifier: Apache-2.0
\"\"\"Run ``python -m bothy_hermes_adapter`` with the packages of this plugin (09 17.12 point 8).

Written by the installer. Hermes' environment holds nothing of the adapter, so the module is not
importable there by itself: this starter loads the plugin entry (which serves the packages
packages.json names) and then runs the module, for example
``python <plugin directory>/run.py job register ...`` with the Python of the profile.
\"\"\"

import importlib.util
import runpy
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "_bothy_plugin_entry", Path(__file__).resolve().parent / "__init__.py"
)
_spec.loader.exec_module(importlib.util.module_from_spec(_spec))
sys.argv[0] = "bothy_hermes_adapter"
runpy.run_module("bothy_hermes_adapter", run_name="__main__", alter_sys=True)
"""


def plugin_entry(platform_key: str) -> dict[str, str]:
    """The files of the plugin directory the pinned version discovers (without the packages).

    Args:
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        File name to text: ``plugin.yaml`` (``kind: platform``), ``__init__.py``, which
        loads the packages ``packages.json`` names, and the starter `STARTER_FILE`.
    """
    manifest = (
        "# SPDX-License-Identifier: Apache-2.0\n"
        f"name: {platform_key}\n"
        "label: Chat server adapter\n"
        "kind: platform\n"
        f"version: {__version__}\n"
        "description: Connects this Hermes profile to the chat server as one agent.\n"
    )
    module = _PLUGIN_MODULE.replace("{platform_key}", platform_key)
    return {"plugin.yaml": manifest, "__init__.py": module, STARTER_FILE: _STARTER_MODULE}


def _platform_sections(config: Mapping[str, Any]) -> dict[str, Any]:
    gateway = config.get("gateway") or {}
    platforms = gateway.get("platforms") if isinstance(gateway, Mapping) else None
    return dict(platforms) if isinstance(platforms, Mapping) else {}


def _installed_key(config: Mapping[str, Any]) -> str | None:
    for section in _platform_sections(config).values():
        extra = section.get("extra") if isinstance(section, Mapping) else None
        if isinstance(extra, Mapping) and "hermes_adapter.platform_key" in extra:
            return str(extra["hermes_adapter.platform_key"])
    return None


def _nested(config: dict[str, Any], *path: str) -> dict[str, Any]:
    node = config
    for key in path:
        child = node.get(key)
        if not isinstance(child, dict):
            child = {}
            node[key] = child
        node = child
    return node


def plan_install(config: Mapping[str, Any], request: InstallRequest) -> dict[str, Any]:
    """The configuration after ``install`` (pure; the bridge writes it).

    Args:
        config: ``config.yaml`` before.
        request: The arguments.

    Returns:
        The new configuration.

    Raises:
        InstallError: ``interrupt`` or an unknown busy mode, or a different platform key is
            installed already.
    """
    if request.busy_input_mode not in ("steer", "queue"):
        raise InstallError("busy input mode must be steer or queue (interrupt is refused)")
    if request.report_thread is not None and request.report_channel is None:
        raise InstallError("--report-thread needs --report-channel")
    existing = _installed_key(config)
    if existing is not None and existing != request.platform_key:
        raise InstallError("the platform key is fixed after commissioning (D-AG-19)")
    extra: dict[str, Any] = {
        "hermes_adapter.platform_key": request.platform_key,
        "hermes_adapter.consumer": request.consumer,
        "hermes_adapter.server_url": request.server_url,
        "hermes_adapter.instance_id": str(request.instance_id),
        "hermes_adapter.token_file": str(request.token_file),
        "dm_policy": "allowlist",
        "allow_admin_from": [CONTROL_SENDER],
        "group_allow_admin_from": [CONTROL_SENDER],
    }
    if request.dpop_key_file is not None:
        extra["hermes_adapter.dpop_key_file"] = str(request.dpop_key_file)
    load_settings(extra)  # the same validation the plugin applies at connect
    try:
        require_safe_url(request.server_url)  # the SDK client refuses it at connect otherwise
    except ValueError as exc:
        raise InstallError(f"--server-url: {exc}") from None
    new = copy.deepcopy(dict(config))
    section = _nested(new, "gateway", "platforms", request.platform_key)
    if request.enable or "enabled" not in section:
        # A section without the switch is a first install; an existing `false` is the
        # operator's parked profile and stays off unless `--enable` asks otherwise.
        section["enabled"] = True
    if request.report_channel is not None:
        # Hermes' home channel is the target of `deliver=<key>` cron jobs and `hermes send
        # --to <key>` (09 14, 17.9); a thread makes every report go into that one thread.
        home: dict[str, Any] = {
            "platform": request.platform_key,
            "chat_id": str(request.report_channel),
            "name": "Reports",
        }
        if request.report_thread is not None:
            home["thread_id"] = str(request.report_thread)
        section["home_channel"] = home
    elif not isinstance(section.get("home_channel"), dict):
        # Hermes asks every platform without a home channel to set one, in the first turn's
        # thread; without a report channel the placeholder only stops the notice.
        section["home_channel"] = {
            "platform": request.platform_key,
            "chat_id": HOME_CHANNEL_UNASSIGNED,
            "name": "Not assigned",
        }
    old_extra = section.get("extra")
    section["extra"] = {**(old_extra if isinstance(old_extra, dict) else {}), **extra}
    plugins = _nested(new, "plugins")
    listed = plugins.get("enabled")
    enabled: list[Any] = list(listed) if isinstance(listed, list) else []
    if request.platform_key not in enabled:
        enabled.append(request.platform_key)
    plugins["enabled"] = enabled
    _nested(new, "display")["busy_input_mode"] = request.busy_input_mode
    # Hermes' own busy notices ("queued for the next turn") would become messages of the run;
    # the profile serves only this platform (09 17.5), so the global switch is right here.
    _nested(new, "display")["busy_ack_enabled"] = False
    display = _nested(new, "display", "platforms", request.platform_key)
    display["tool_progress"] = "off"
    # Hermes would answer a steered follow-up with a notice of its own in the thread; the run's
    # live box already shows the follow-up's state (09 7), so the notice stays off.
    display["busy_steer_ack_enabled"] = False
    return new


def _summary(bridge: ProfileBridge, config: Mapping[str, Any], key: str | None) -> list[str]:
    lines = []
    platform = _platform_sections(config).get(key or "", {}) if key else {}
    extra = platform.get("extra") if isinstance(platform, Mapping) else None
    lines.append(f"platform: {'installed' if extra else 'not installed'}")
    if extra:
        # Hermes reads the switch with its `_coerce_bool` (gateway/config.py), default off.
        if isinstance(platform, Mapping) and hermes_bool(platform.get("enabled"), default=False):
            lines.append("platform enabled: yes")
        else:
            lines.append("platform enabled: no (kept off; install --enable switches it on)")
    if isinstance(extra, Mapping):
        for name in sorted(k for k in extra if str(k).startswith("hermes_adapter.")):
            lines.append(f"{name}: set")
    display = config.get("display") if isinstance(config.get("display"), Mapping) else {}
    busy = str((display or {}).get("busy_input_mode") or "interrupt")
    lines.append(f"busy_input_mode: {busy}")
    api_key = bridge.api_key_variable()
    lines.append(f"{api_key}: {'set' if bridge.env_defines(api_key) else 'empty'}")
    for name in bridge.oauth_variables():
        lines.append(f"{name}: {'set' if bridge.env_defines(name) else 'empty'}")
    lines.append(
        f"{FOREGROUND_VARIABLE}: {'set' if bridge.env_defines(FOREGROUND_VARIABLE) else 'empty'}"
    )
    if key:
        allowed = f"{key.upper()}_ALLOWED_USERS"
        lines.append(f"{allowed}: {'set' if bridge.env_defines(allowed) else 'empty'}")
    return lines


def _prediction(bridge: ProfileBridge) -> tuple[ActualMode, list[str]]:
    actual = determine(bridge.predict)
    mode = actual.mode or "not determinable (runs fail with billing_mode_mismatch)"
    return actual, [
        f"predicted mode: {mode} (key type {actual.key_type})",
        "restart the Hermes gateway of this profile for the change to take effect; a gateway "
        "that serves several profiles restarts all of them",
    ]


def install(
    bridge: ProfileBridge,
    request: InstallRequest,
    place: Callable[[Path, str], None],
    packages: Sequence[PackageSource],
    copy_package: Callable[[Path, Path], None],
) -> list[str]:
    """``install``: place the self-contained plugin directory, then write the platform section.

    The directory is built complete in a staging directory next to it (`STAGING_PREFIX`, which
    Hermes' plugin discovery skips) and switched in by a rename; ``config.yaml`` is written
    last. An error while the staging directory is built changes nothing; an error of the
    configuration write or its read-back puts the old plugin directory back, while
    ``config.yaml`` keeps what Hermes' writer left. So a failed copy never leaves an enabled
    plugin without its packages, and a running gateway never sees a package directory half
    deleted.

    Args:
        bridge: Hermes's reader and writer for the profile.
        request: The arguments.
        place: Writes one file of the plugin entry (path, text).
        packages: The packages of `locate_packages`.
        copy_package: Copies a package directory (source, target) to a new target.

    Returns:
        The printed summary (no values).

    Raises:
        InstallError: A refusal of `plan_install`, or the written configuration does not read
            back as written.
        OSError: The plugin directory or the configuration could not be written; the old
            plugin directory is back in place.
    """
    before = bridge.read_config()
    planned = plan_install(before, request)
    plugins = bridge.home / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f"{STAGING_PREFIX}{request.platform_key}-", dir=plugins))
    try:
        for package in packages:
            if package.copy:
                copy_package(package.directory, stage / VENDOR_DIR / package.name)
        place(stage / PACKAGES_FILE, packages_manifest(packages))
        for name, text in plugin_entry(request.platform_key).items():
            place(stage / name, text)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    directory = plugins / request.platform_key
    old = _switch_in(stage, directory)
    try:
        bridge.write_config(planned)
        after = bridge.read_config()
        section = _platform_sections(after).get(request.platform_key, {})
        display = after.get("display") if isinstance(after.get("display"), Mapping) else {}
        extra = (section or {}).get("extra", {})
        if extra.get("hermes_adapter.platform_key") != request.platform_key:
            raise InstallError("the platform section did not read back")
        if (display or {}).get("busy_input_mode") != request.busy_input_mode:
            raise InstallError("busy_input_mode did not read back")
    except BaseException:
        _switch_back(directory, old)
        raise
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)
    if not bridge.env_defines(FOREGROUND_VARIABLE):
        bridge.set_env(FOREGROUND_VARIABLE, FOREGROUND_SECONDS)
    _, lines = _prediction(bridge)
    return ["installed", *_summary(bridge, after, request.platform_key), *lines]


def _switch_in(stage: Path, directory: Path) -> Path | None:
    """Put the staged plugin directory in place; returns where the old one went (or ``None``)."""
    old = None
    if directory.exists():
        old = stage.with_name(f"{stage.name}.old")
        directory.rename(old)
    try:
        stage.rename(directory)
    except BaseException:
        if old is not None:
            old.rename(directory)
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return old


def _switch_back(directory: Path, old: Path | None) -> None:
    """Undo `_switch_in` after a failed configuration write: the old directory returns."""
    if old is None:
        shutil.rmtree(directory, ignore_errors=True)
        return
    new = old.with_name(f"{old.name}.new")
    directory.rename(new)
    old.rename(directory)
    shutil.rmtree(new, ignore_errors=True)


def switch_mode(bridge: ProfileBridge, mode: str, credential_holder: UUID | None) -> list[str]:
    """``switch-mode``: change the profile environment for ``organization`` or ``personal``.

    Args:
        bridge: Hermes's reader and writer for the profile.
        mode: ``organization`` or ``personal``.
        credential_holder: The principal ID of the person whose login ``personal`` uses.

    Returns:
        The printed summary and prediction (no values).

    Raises:
        InstallError: An unknown mode, ``personal`` without a holder, ``organization`` without
            an API key or with a login file of another tool in the profile's home, or no adapter
            installed.
    """
    config = bridge.read_config()
    key = _installed_key(config)
    if key is None:
        raise InstallError("the adapter is not installed in this profile")
    allowed = f"{key.upper()}_ALLOWED_USERS"
    if mode == "organization":
        if not bridge.env_defines(bridge.api_key_variable()):
            raise InstallError(f"{bridge.api_key_variable()} must be set for organization")
        if (bridge.account_home() / _LOGIN_FILE).exists():
            raise InstallError("a login file of another tool lies in the profile's home")
        for name in bridge.oauth_variables():
            bridge.remove_env(name)
        bridge.remove_env(allowed)
        _nested(config, "auth")["adopt_external_logins"] = False
        bridge.write_config(config)
    elif mode == "personal":
        if credential_holder is None:
            raise InstallError("personal needs --credential-holder")
        bridge.remove_env(bridge.api_key_variable())
        # The control sender is the adapter's own: no person's event carries it (17.4). Without
        # it Hermes refuses ``/stop``, and a stopped run's turn goes on in the session.
        bridge.set_env(allowed, f"{credential_holder},{CONTROL_SENDER}")
    else:
        raise InstallError("mode must be organization or personal")
    after = bridge.read_config()
    _, lines = _prediction(bridge)
    return [f"switched to {mode}", *_summary(bridge, after, key), *lines]


def _importable(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def adapter_problems(directory: Path, enabled: bool, available: Callable[[str], bool]) -> list[str]:
    """Why a gateway of the profile could not load the adapter (empty: it can).

    Args:
        directory: The plugin directory (``<home>/plugins/<platform key>``).
        enabled: Whether ``plugins.enabled`` lists the platform key.
        available: Whether an import package is importable in Hermes' environment.

    Returns:
        The reasons, without a path or another value.
    """
    problems = []
    if not enabled:
        problems.append("the plugin is not enabled in plugins.enabled")
    entry = [name for name in ("plugin.yaml", "__init__.py") if not (directory / name).is_file()]
    if entry:
        problems.append(f"the plugin entry lacks {', '.join(entry)}")
    try:
        listed = json.loads((directory / PACKAGES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        problems.append(f"the plugin entry lacks a readable {PACKAGES_FILE}")
        listed = None
    if isinstance(listed, Mapping):
        named: dict[str, str] = {}
        for group in ("first", "last"):
            part = listed.get(group)
            named.update(part if isinstance(part, Mapping) else {})
        for name in (*OWN_PACKAGES, *ADDED_PACKAGES):
            where = named.get(name)
            if where is None or not (directory / where / "__init__.py").is_file():
                problems.append(f"package {name} is missing")
    problems.extend(
        f"package {name} is not in Hermes' environment"
        for name in HERMES_PACKAGES
        if not available(name)
    )
    if problems:
        problems.append("run install again")
    return problems


def loadable(lines: Sequence[str]) -> bool:
    """Whether `check` found the adapter loadable and no reason ``connect`` would fail.

    The exit status of ``check``.
    """
    return not any(line.startswith((ADAPTER_NOT_LOADABLE, f"{CHECK_PROBLEM}:")) for line in lines)


def hermes_bool(value: Any, *, default: bool) -> bool:
    """A switch of ``config.yaml`` as Hermes reads it (``_coerce_bool`` of gateway/config.py).

    Examples:
        >>> hermes_bool("yes", default=False), hermes_bool("maybe", default=False)
        (True, False)
        >>> hermes_bool(None, default=True), hermes_bool(0, default=True)
        (True, False)
    """
    if value is None:
        return default
    if isinstance(value, str):
        token = value.strip().lower()
        return True if token in _TRUTHY else False if token in _FALSY else default
    return bool(value)


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"[0-9]+", version.split("+", maxsplit=1)[0])[:3])


def version_fits(version: str, spec: str) -> bool:
    """Whether ``version`` lies in a range of ``>=`` and ``<`` bounds.

    Examples:
        >>> version_fits("0.28.1", ">=0.28.1,<0.29"), version_fits("0.29.0", ">=0.28.1,<0.29")
        (True, False)
    """
    found = _numbers(version)
    for part in spec.split(","):
        bound = part.strip()
        if bound.startswith(">=") and found < _numbers(bound[2:]):
            return False
        if bound.startswith("<") and not found < _numbers(bound[1:]):
            return False
    return True


def _distribution_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def connect_problems(
    config: Mapping[str, Any], key: str, version: Callable[[str], str | None]
) -> list[str]:
    """Why ``connect`` of the installed platform would fail, without a network call (09 17.2).

    The same reads ``connect`` makes: the platform section (`load_settings`), the URL rule of
    the SDK client (`require_safe_url`), the token file (`load_token`) and the DPoP key; then
    the versions of the SDK's dependencies in Hermes' environment against `SDK_DEPENDENCIES`,
    and Hermes' ``thread_sessions_per_user``, which would give each person of a thread a
    session of their own (17.4).

    Args:
        config: ``config.yaml``.
        key: The installed platform key.
        version: The installed version of a distribution, ``None`` when it is not installed.

    Returns:
        One reason per deviation, without a value of the configuration.
    """
    problems: list[str] = []
    try:
        settings = load_settings(platform_extra(config, key))
    except ConfigError as exc:
        problems.append(str(exc))
        settings = None
    if settings is not None:
        try:
            require_safe_url(settings.server_url)
        except ValueError as exc:
            problems.append(f"hermes_adapter.server_url: {exc}")
        try:
            load_token(settings.token_file)
        except ConfigError as exc:
            problems.append(str(exc))
        if settings.dpop_key_file is not None:
            try:
                FileDpopKey.load(settings.dpop_key_file)
            except OSError:
                problems.append(
                    "hermes_adapter.dpop_key_file: not readable, or open to group or others"
                )
            except ValueError:
                problems.append("hermes_adapter.dpop_key_file: not an unencrypted P-256 key")
    for name, spec in SDK_DEPENDENCIES.items():
        found = version(name)
        # A missing package is a line of `adapter_problems` already.
        if found is not None and not version_fits(found, spec):
            problems.append(f"package {name} {found} is outside the SDK's range {spec}")
    if hermes_bool(config.get("thread_sessions_per_user"), default=False):
        problems.append(
            "thread_sessions_per_user is on; the adapter needs one Hermes session per thread"
        )
    return problems


def _cloud_state(config: Mapping[str, Any], key: str, mode: str | None) -> list[str]:
    """One line on the tools for cloud agents, only when they are set up (28 19.6)."""
    try:
        folder = load_settings(platform_extra(config, key)).cloud_state_dir
    except ConfigError:
        return []  # `connect_problems` names it
    if folder is None:
        return []
    problem = cloud_problem(folder, mode)
    return [f"cloud agents: not ready: {problem}" if problem else "cloud agents: ready"]


def check(
    bridge: ProfileBridge,
    available: Callable[[str], bool] = _importable,
    version: Callable[[str], str | None] = _distribution_version,
) -> list[str]:
    """``check``: the reads and the prediction without a change, and the adapter's state.

    Args:
        bridge: Hermes's reader and writer for the profile.
        available: Whether an import package is importable in Hermes' environment (default:
            in this Python, which is the profile's).
        version: The installed version of a distribution in Hermes' environment (default: in
            this Python).

    Returns:
        The printed summary (no values): whether the gateway can load the adapter, and one
        `CHECK_PROBLEM` line per reason of `connect_problems`; `loadable` decides the exit
        status.
    """
    config = bridge.read_config()
    key = _installed_key(config)
    actual, lines = _prediction(bridge)
    state = []
    if key is not None:
        plugins = config.get("plugins") if isinstance(config.get("plugins"), Mapping) else {}
        listed = (plugins or {}).get("enabled")
        enabled = isinstance(listed, list) and key in listed
        problems = adapter_problems(bridge.home / "plugins" / key, enabled, available)
        state = [f"{ADAPTER_NOT_LOADABLE}: {'; '.join(problems)}" if problems else ADAPTER_LOADABLE]
        state += [f"{CHECK_PROBLEM}: {text}" for text in connect_problems(config, key, version)]
        state += _cloud_state(config, key, actual.mode)
    return ["check", *_summary(bridge, config, key), *state, *lines]
