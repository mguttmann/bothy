# SPDX-License-Identifier: Apache-2.0
"""The adapter's configuration from ``PlatformConfig.extra`` (docs/spec/09-agents.md 17.2, 21).

Hermes hands every platform its section of the profile configuration; the installer writes the
adapter's keys there flat, with their full names. `load_settings` validates them into the frozen
`AdapterSettings` and fails with a message that names the key and never the value. A key with a
dot that is not one of `KNOWN_KEYS` is refused (a typo must not fall back to a default); keys
without a dot are Hermes's own platform settings (for example ``dm_policy``) and are left to
Hermes. The adapter never reads the process environment (17.2): the API token comes from the
file `hermes_adapter.token_file` names.

Examples:
    >>> s = load_settings({
    ...     "hermes_adapter.server_url": "https://example.com/api/v1",
    ...     "hermes_adapter.instance_id": "0192f4a0-7b1c-7000-8000-000000000001",
    ...     "hermes_adapter.token_file": "/srv/hermes/bothy/token",
    ... })
    >>> (s.platform_key, s.consumer, s.max_message_bytes)
    ('bothy', 'default', 262144)
"""

from __future__ import annotations

import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from bothy_sdk.auth import Secret
from bothy_sdk.settings import SdkSettings, parse_duration

from bothy_hermes_adapter.defaults import (
    DEFAULT_ATTACHMENT_TEXT_MAX_BYTES,
    DEFAULT_BACKGROUND_POLL_INTERVAL,
    DEFAULT_BACKGROUND_PROGRESS_INTERVAL,
    DEFAULT_BACKGROUND_SETTLE,
    DEFAULT_COMPUTER_CALL_TIMEOUT,
    DEFAULT_COMPUTER_REQUEST_TIMEOUT,
    DEFAULT_FOLLOWUP_FILE_WAIT,
    DEFAULT_INBOUND_FILE_MAX_BYTES,
    DEFAULT_MAX_MESSAGE_BYTES,
    DEFAULT_MODE_CHECK_TIMEOUT,
    DEFAULT_READY_TIMEOUT,
    DEFAULT_TURN_CHECK_INTERVAL,
)

__all__ = [
    "DEFAULT_ATTACHMENT_TEXT_MAX_BYTES",
    "DEFAULT_INBOUND_FILE_MAX_BYTES",
    "DEFAULT_MAX_MESSAGE_BYTES",
    "KNOWN_KEYS",
    "AdapterSettings",
    "ComputerKeys",
    "ConfigError",
    "load_settings",
    "load_token",
    "platform_extra",
]


_SDK_KEYS: Final = (
    "adapter.invocation_token_leeway",
    "adapter.jwks_refresh_min_interval",
    "sdk.http_timeout",
    "sdk.retry_max_attempts",
    "sdk.retry_backoff_base",
    "sdk.retry_backoff_cap",
)
_OWN_KEYS: Final = (
    "hermes_adapter.platform_key",
    "hermes_adapter.consumer",
    "hermes_adapter.server_url",
    "hermes_adapter.instance_id",
    "hermes_adapter.token_file",
    "hermes_adapter.dpop_key_file",
    "hermes_adapter.max_message_bytes",
    "hermes_adapter.attachment_text_max_bytes",
    "hermes_adapter.inbound_file_max_bytes",
    "hermes_adapter.background_poll_interval",
    "hermes_adapter.background_settle",
    "hermes_adapter.background_progress_interval",
    "hermes_adapter.followup_file_wait",
    "hermes_adapter.ready_timeout",
    "hermes_adapter.turn_check_interval",
    "hermes_adapter.mode_check_timeout",
    "hermes_adapter.mirror_channel",
    "hermes_adapter.mirror_platforms",
    "hermes_adapter.cron_channel",
    "hermes_adapter.computer_use",
    "hermes_adapter.computer_mcp_bin",
    "hermes_adapter.computer_request_timeout",
    "hermes_adapter.computer_call_timeout",
    "hermes_adapter.computer_ca_file",
    "hermes_adapter.cloud_state_dir",
)
KNOWN_KEYS: Final = frozenset((*_OWN_KEYS, *_SDK_KEYS))
"""Every dotted key the adapter reads from ``PlatformConfig.extra``."""

_PLATFORM_KEY: Final = re.compile(r"[a-z][a-z0-9_]{0,39}")
_CONSUMER: Final = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_REQUIRED: Final = (
    "hermes_adapter.server_url",
    "hermes_adapter.instance_id",
    "hermes_adapter.token_file",
)


@dataclass(frozen=True)
class ComputerKeys:
    """The computer keys (docs/spec/27-computer-use.md 10.6, 18), set only with computer use on.

    Attributes:
        mcp_bin: ``hermes_adapter.computer_mcp_bin``, the absolute path of
            ``bothy-computer-mcp``.
        request_timeout: ``hermes_adapter.computer_request_timeout`` in seconds.
        call_timeout: ``hermes_adapter.computer_call_timeout`` in seconds.
        ca_file: ``hermes_adapter.computer_ca_file``, a CA file ``bothy-computer-mcp`` trusts
            beside the system roots (``BOTHY_COMPUTER_CA_FILE``), ``None`` for the system roots.
    """

    mcp_bin: Path
    request_timeout: float
    call_timeout: float
    ca_file: Path | None = None


class ConfigError(ValueError):
    """A configuration key is missing, unknown or invalid; the text names the key only."""


@dataclass(frozen=True)
class AdapterSettings:
    """The validated configuration of one Hermes profile's adapter.

    Attributes:
        platform_key: ``hermes_adapter.platform_key``, the platform name in Hermes.
        consumer: ``hermes_adapter.consumer``, the consumer at the gateway.
        server_url: ``hermes_adapter.server_url``, the API base of the instance.
        instance_id: ``hermes_adapter.instance_id``, the expected ``iss`` of every token.
        token_file: ``hermes_adapter.token_file``, the file with the agent's API token.
        dpop_key_file: ``hermes_adapter.dpop_key_file``, the DPoP key, ``None`` without DPoP.
        max_message_bytes: ``hermes_adapter.max_message_bytes``, the longest answer
            and the longest text attachment of the trigger inlined into the turn.
        attachment_text_max_bytes: ``hermes_adapter.attachment_text_max_bytes``, the longest
            attachment text inlined into the context.
        inbound_file_max_bytes: ``hermes_adapter.inbound_file_max_bytes``, the largest
            attachment (audio too) the adapter loads into memory; a larger one becomes a note.
        background_poll_interval: ``hermes_adapter.background_poll_interval`` in seconds.
        background_settle: ``hermes_adapter.background_settle`` in seconds.
        background_progress_interval: ``hermes_adapter.background_progress_interval`` in
            seconds.
        followup_file_wait: ``hermes_adapter.followup_file_wait`` in seconds.
        ready_timeout: ``hermes_adapter.ready_timeout`` in seconds.
        turn_check_interval: ``hermes_adapter.turn_check_interval`` in seconds.
        mode_check_timeout: ``hermes_adapter.mode_check_timeout`` in seconds.
        mirror_channel: ``hermes_adapter.mirror_channel``, the forum of the session mirror
            (09 17.13), ``None`` without a mirror.
        mirror_platforms: ``hermes_adapter.mirror_platforms``, the foreign platform keys whose
            sessions are mirrored; empty without a mirror.
        cron_collect: ``False`` when ``hermes_adapter.cron_channel`` is ``off``: a cron job's
            delivery goes where Hermes names, one new forum post per run (09 17.9).
        cron_channel: ``hermes_adapter.cron_channel``, the channel that collects every cron
            delivery; ``None`` looks for the channel named ``Cronjobs`` (09 17.9).
        computer: The computer keys with ``hermes_adapter.computer_use`` on, else ``None``
            (27 10.6).
        cloud_state_dir: ``hermes_adapter.cloud_state_dir``, the state folder of the local cloud
            service; ``None`` leaves the tools for cloud agents off (28 19.6).
        sdk: The SDK settings of ``adapter.*`` and ``sdk.*``.
    """

    platform_key: str
    consumer: str
    server_url: str
    instance_id: UUID
    token_file: Path
    dpop_key_file: Path | None = None
    max_message_bytes: int = DEFAULT_MAX_MESSAGE_BYTES
    attachment_text_max_bytes: int = DEFAULT_ATTACHMENT_TEXT_MAX_BYTES
    inbound_file_max_bytes: int = DEFAULT_INBOUND_FILE_MAX_BYTES
    background_poll_interval: float = DEFAULT_BACKGROUND_POLL_INTERVAL
    background_settle: float = DEFAULT_BACKGROUND_SETTLE
    background_progress_interval: float = DEFAULT_BACKGROUND_PROGRESS_INTERVAL
    followup_file_wait: float = DEFAULT_FOLLOWUP_FILE_WAIT
    ready_timeout: float = DEFAULT_READY_TIMEOUT
    turn_check_interval: float = DEFAULT_TURN_CHECK_INTERVAL
    mode_check_timeout: float = DEFAULT_MODE_CHECK_TIMEOUT
    mirror_channel: UUID | None = None
    mirror_platforms: frozenset[str] = frozenset()
    cron_collect: bool = True
    cron_channel: UUID | None = None
    computer: ComputerKeys | None = None
    cloud_state_dir: Path | None = None
    sdk: SdkSettings = field(default_factory=SdkSettings)


def _text(extra: Mapping[str, Any], key: str, default: str | None = None) -> str:
    value = extra.get(key, default)
    if value is None:
        raise ConfigError(f"{key}: required")
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key}: must be a non-empty text")
    return value.strip()


def _positive(extra: Mapping[str, Any], key: str, default: int) -> int:
    value = extra.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise ConfigError(f"{key}: must be a positive integer")
    try:
        number = int(value)
    except ValueError:
        raise ConfigError(f"{key}: must be a positive integer") from None
    if number < 1:
        raise ConfigError(f"{key}: must be a positive integer")
    return number


def _duration(extra: Mapping[str, Any], key: str, default: float) -> float:
    """A positive duration: a number of seconds or a text such as ``2s``, ``500ms`` or ``2m``."""
    value = extra.get(key, default)
    if isinstance(value, bool):
        raise ConfigError(f"{key}: must be a positive duration")
    try:
        seconds = float(value) if isinstance(value, int | float) else parse_duration(str(value))
    except ValueError:
        raise ConfigError(f"{key}: must be a positive duration") from None
    if not seconds > 0:
        raise ConfigError(f"{key}: must be a positive duration")
    return seconds


def _mirror(extra: Mapping[str, Any], platform_key: str) -> tuple[UUID | None, frozenset[str]]:
    """``hermes_adapter.mirror_channel`` and ``hermes_adapter.mirror_platforms`` (09 17.13).

    Both or neither: half a mirror configuration is a typo, never a default.
    """
    channel_key, platforms_key = "hermes_adapter.mirror_channel", "hermes_adapter.mirror_platforms"
    raw_channel, raw_platforms = extra.get(channel_key), extra.get(platforms_key)
    if raw_channel is None and raw_platforms is None:
        return None, frozenset()
    if raw_platforms is None:
        raise ConfigError(f"{platforms_key}: required with {channel_key}")
    if raw_channel is None:
        raise ConfigError(f"{channel_key}: required with {platforms_key}")
    try:
        channel = UUID(str(raw_channel).strip())
    except ValueError:
        raise ConfigError(f"{channel_key}: must be a UUID") from None
    items = raw_platforms.split(",") if isinstance(raw_platforms, str) else raw_platforms
    if not isinstance(items, list | tuple):
        raise ConfigError(f"{platforms_key}: must be platform keys")
    platforms = frozenset(str(item).strip().lower() for item in items)
    if not platforms or not all(_PLATFORM_KEY.fullmatch(p) for p in platforms):
        raise ConfigError(f"{platforms_key}: must be platform keys")
    if platform_key in platforms:
        raise ConfigError(f"{platforms_key}: the adapter's own platform is never mirrored")
    return channel, platforms


def _cron(extra: Mapping[str, Any]) -> tuple[bool, UUID | None]:
    """``hermes_adapter.cron_channel`` (09 17.9): unset, a channel ID, or ``off``."""
    key = "hermes_adapter.cron_channel"
    raw = extra.get(key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return True, None
    # Hermes reads its YAML as 1.1: an unquoted `off` arrives as False.
    text = str(raw).strip()
    if raw is False or text.lower() in ("off", "false"):
        return False, None
    try:
        return True, UUID(text)
    except ValueError:
        raise ConfigError(f"{key}: must be a UUID or off") from None


def _computer(extra: Mapping[str, Any]) -> ComputerKeys | None:
    """``hermes_adapter.computer_use`` and its keys (27 10.6); off unless set to ``true``."""
    key = "hermes_adapter.computer_use"
    raw = extra.get(key, False)
    if isinstance(raw, str) and raw.strip().lower() in ("true", "false"):
        raw = raw.strip().lower() == "true"
    if not isinstance(raw, bool):
        raise ConfigError(f"{key}: must be true or false")
    if not raw:
        return None
    bin_key = "hermes_adapter.computer_mcp_bin"
    mcp_bin = Path(_text(extra, bin_key))
    if not mcp_bin.is_absolute():
        raise ConfigError(f"{bin_key}: must be an absolute path")
    ca_key = "hermes_adapter.computer_ca_file"
    ca_file = Path(_text(extra, ca_key)) if extra.get(ca_key) else None
    if ca_file is not None and not ca_file.is_absolute():
        raise ConfigError(f"{ca_key}: must be an absolute path")
    return ComputerKeys(
        mcp_bin=mcp_bin,
        ca_file=ca_file,
        request_timeout=_duration(
            extra, "hermes_adapter.computer_request_timeout", DEFAULT_COMPUTER_REQUEST_TIMEOUT
        ),
        call_timeout=_duration(
            extra, "hermes_adapter.computer_call_timeout", DEFAULT_COMPUTER_CALL_TIMEOUT
        ),
    )


def _cloud(extra: Mapping[str, Any]) -> Path | None:
    """``hermes_adapter.cloud_state_dir`` (28 19.6); off without a value."""
    key = "hermes_adapter.cloud_state_dir"
    if extra.get(key) in (None, ""):
        return None
    folder = Path(_text(extra, key))
    if not folder.is_absolute():
        raise ConfigError(f"{key}: must be an absolute path")
    return folder


def load_settings(extra: Mapping[str, Any]) -> AdapterSettings:
    """Validate the adapter's keys of ``PlatformConfig.extra``.

    Args:
        extra: The platform's ``extra`` mapping as Hermes hands it to the plugin.

    Returns:
        The settings.

    Raises:
        ConfigError: A required key is missing, a dotted key is unknown, or a value does not
            parse; the message names the key and never the value.
    """
    unknown = sorted(k for k in extra if "." in str(k) and k not in KNOWN_KEYS)
    if unknown:
        raise ConfigError(f"{unknown[0]}: unknown configuration key")
    for key in _REQUIRED:
        _text(extra, key)
    platform_key = _text(extra, "hermes_adapter.platform_key", "bothy")
    if not _PLATFORM_KEY.fullmatch(platform_key):
        raise ConfigError("hermes_adapter.platform_key: must match [a-z][a-z0-9_]*")
    consumer = _text(extra, "hermes_adapter.consumer", "default")
    if not _CONSUMER.fullmatch(consumer):
        raise ConfigError("hermes_adapter.consumer: must match [a-z0-9][a-z0-9_-]*")
    try:
        instance_id = UUID(_text(extra, "hermes_adapter.instance_id"))
    except ValueError:
        raise ConfigError("hermes_adapter.instance_id: must be a UUID") from None
    dpop = extra.get("hermes_adapter.dpop_key_file")
    sdk_values = {k: str(extra[k]) for k in _SDK_KEYS if k in extra}
    try:
        sdk = SdkSettings.from_mapping(sdk_values)
    except ValueError as exc:
        # The SDK's message names the key; keep only the key part, never a value.
        name = next((k for k in sdk_values if k in str(exc)), "sdk")
        raise ConfigError(f"{name}: invalid value") from None
    mirror_channel, mirror_platforms = _mirror(extra, platform_key)
    cron_collect, cron_channel = _cron(extra)
    return AdapterSettings(
        platform_key=platform_key,
        consumer=consumer,
        server_url=_text(extra, "hermes_adapter.server_url"),
        instance_id=instance_id,
        token_file=Path(_text(extra, "hermes_adapter.token_file")),
        dpop_key_file=Path(_text(extra, "hermes_adapter.dpop_key_file")) if dpop else None,
        max_message_bytes=_positive(
            extra, "hermes_adapter.max_message_bytes", DEFAULT_MAX_MESSAGE_BYTES
        ),
        attachment_text_max_bytes=_positive(
            extra, "hermes_adapter.attachment_text_max_bytes", DEFAULT_ATTACHMENT_TEXT_MAX_BYTES
        ),
        inbound_file_max_bytes=_positive(
            extra, "hermes_adapter.inbound_file_max_bytes", DEFAULT_INBOUND_FILE_MAX_BYTES
        ),
        background_poll_interval=_duration(
            extra, "hermes_adapter.background_poll_interval", DEFAULT_BACKGROUND_POLL_INTERVAL
        ),
        background_settle=_duration(
            extra, "hermes_adapter.background_settle", DEFAULT_BACKGROUND_SETTLE
        ),
        background_progress_interval=_duration(
            extra,
            "hermes_adapter.background_progress_interval",
            DEFAULT_BACKGROUND_PROGRESS_INTERVAL,
        ),
        followup_file_wait=_duration(
            extra, "hermes_adapter.followup_file_wait", DEFAULT_FOLLOWUP_FILE_WAIT
        ),
        ready_timeout=_duration(extra, "hermes_adapter.ready_timeout", DEFAULT_READY_TIMEOUT),
        turn_check_interval=_duration(
            extra, "hermes_adapter.turn_check_interval", DEFAULT_TURN_CHECK_INTERVAL
        ),
        mode_check_timeout=_duration(
            extra, "hermes_adapter.mode_check_timeout", DEFAULT_MODE_CHECK_TIMEOUT
        ),
        mirror_channel=mirror_channel,
        mirror_platforms=mirror_platforms,
        cron_collect=cron_collect,
        cron_channel=cron_channel,
        computer=_computer(extra),
        cloud_state_dir=_cloud(extra),
        sdk=sdk,
    )


def platform_extra(config: Any, platform_key: str) -> dict[str, Any]:
    """The ``extra`` mapping of ``gateway.platforms.<platform_key>`` (empty when missing).

    Args:
        config: The profile's ``config.yaml`` as Hermes' reader returns it.
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        A copy of the mapping.

    Examples:
        >>> platform_extra({"gateway": {"platforms": {"bothy": {"extra": {"a": 1}}}}}, "bothy")
        {'a': 1}
    """
    node: Any = config
    for key in ("gateway", "platforms", platform_key, "extra"):
        node = node.get(key) if isinstance(node, dict) else None
    return dict(node) if isinstance(node, dict) else {}


def load_token(path: Path) -> Secret:
    """Read the agent's API token from its file.

    The file must be a regular file that neither the group nor others may read or write, like
    the SDK's state files (POSIX). The value is wrapped in `bothy_sdk.auth.Secret` at once and
    never appears in an error text.

    Args:
        path: `AdapterSettings.token_file`.

    Returns:
        The token.

    Raises:
        ConfigError: The file is missing, not a regular file, open to group or others, or empty.
    """
    key = "hermes_adapter.token_file"
    try:
        info = path.stat()
    except OSError:
        raise ConfigError(f"{key}: file not readable") from None
    if not stat.S_ISREG(info.st_mode):
        raise ConfigError(f"{key}: not a regular file")
    if os.name == "posix" and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ConfigError(f"{key}: readable or writable by group or others")
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise ConfigError(f"{key}: empty")
    return Secret(value)
