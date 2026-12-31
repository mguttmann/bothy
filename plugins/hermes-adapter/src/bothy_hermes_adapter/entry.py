# SPDX-License-Identifier: Apache-2.0
"""The plugin entry: ``register(ctx)`` without importing Hermes or the SDK at load time.

Hermes loads plugins in a background thread while its main thread still imports the gateway
(``hermes gateway run``), and it waits only a bounded time for that discovery. A plugin that
imports gateway modules at load time races those imports (CPython then fails one of them with a
``KeyError`` in ``_load_unlocked``), and a slow load lets Hermes start without the platform.
So this module imports neither Hermes nor the SDK; `bothy_hermes_adapter.platform`, which
imports both, is imported when Hermes builds the adapter (docs/DECISIONS.md D-M2-33-13), and
`bothy_hermes_adapter.reports` when a process without the gateway sends a report.

Session mirror (09 17.13): the hooks of a session of another platform (``acp``, ``cli``,
``cron``, ...) go to `bothy_hermes_adapter.mirror`, imported at the first such hook; it does
nothing unless the profile turned the mirror on.

Cron delivery (09 17.9): ``cron_deliver_env_var`` makes ``deliver=<platform key>`` a valid cron
target (the platform's home channel), ``parse_target_ref_fn`` reads the explicit targets
``<platform key>:<channel ID>`` and ``<platform key>:<channel ID>:<thread ID>``
(`parse_target_ref`), and ``standalone_sender_fn`` sends a report from a process that runs no
gateway (``hermes cron run``, ``hermes send``).

Computer use (27 10.6): ``register`` adds one Hermes tool ``bothy_computer_<name>`` per tool of
``bothy-computer-mcp`` in the toolset ``bothy_computer``, with the schemas of
``computer_tools.json`` (read as a file, no import). The tools show only while the platform runs
with ``hermes_adapter.computer_use`` (``check_fn``); each call goes to
`bothy_hermes_adapter.platform.dispatch_computer`, which binds it to the calling thread's run.

Cloud agents (28 19.6): the tools ``bothy_cloud_<name>`` of the toolset ``bothy_cloud`` come from
``cloud_tools.json`` in the same way and show only with ``hermes_adapter.cloud_state_dir``.

Messages during a run (09 17.5): the tool ``bothy_message`` shows in every profile while the
platform is connected.

Examples:
    >>> callable(make_register("bothy"))
    True
"""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from bothy_hermes_adapter.defaults import (
    CLOUD_NOT_OWNER_RUN,
    CLOUD_TOOL_PREFIX,
    CLOUD_TOOLSET,
    COMPUTER_NOT_OWNER_RUN,
    COMPUTER_TOOL_PREFIX,
    COMPUTER_TOOLSET,
    MESSAGE_NO_RUN,
    MESSAGE_TOOL,
    MESSAGE_TOOLSET,
    NO_SPLIT_LENGTH,
)

__all__ = [
    "HOOKS",
    "cloud_schemas",
    "computer_schemas",
    "make_register",
    "message_schema",
    "parse_target_ref",
    "standalone_send",
]

HOOKS: Final = (
    "pre_llm_call",
    "on_session_reset",
    "post_api_request",
    "on_session_end",
    "pre_tool_call",
    "post_llm_call",
    "post_tool_call",
    "on_steer_drained",
)
"""The Hermes plugin hooks the platform and the session mirror listen to."""

_SESSION_SCOPED: Final = frozenset({"pre_tool_call"})
"""Hooks without a ``platform`` argument: the platform tells its own sessions apart itself."""

_MIRROR_ONLY: Final = frozenset({"post_llm_call", "post_tool_call"})
"""Hooks only the session mirror uses (09 17.13); ``post_tool_call`` has no ``platform``, the
mirror tells its sessions apart by their ID."""

_PLATFORM_MODULE: Final = "bothy_hermes_adapter.platform"
_COMPUTER_TOOLS: Final = Path(__file__).with_name("computer_tools.json")
_CLOUD_TOOLS: Final = Path(__file__).with_name("cloud_tools.json")


def computer_schemas() -> list[tuple[str, dict[str, Any]]]:
    """The computer tools as Hermes registers them: C1's name and the Hermes schema.

    Returns:
        ``(name, {"name", "description", "parameters"})`` per tool of ``computer_tools.json``.

    Examples:
        >>> computer_schemas()[0][1]["name"]
        'bothy_computer_list_desktops'
    """
    return _schemas(_COMPUTER_TOOLS, COMPUTER_TOOL_PREFIX)


def cloud_schemas() -> list[tuple[str, dict[str, Any]]]:
    """The tools for cloud agents in the same form, from ``cloud_tools.json``.

    Examples:
        >>> [schema["name"] for _, schema in cloud_schemas()][:2]
        ['bothy_cloud_start', 'bothy_cloud_send']
    """
    return _schemas(_CLOUD_TOOLS, CLOUD_TOOL_PREFIX)


def message_schema() -> dict[str, Any]:
    """The tool that sends a finished answer during a run (09 17.5), as Hermes registers it.

    Examples:
        >>> message_schema()["name"]
        'bothy_message'
    """
    return {
        "name": MESSAGE_TOOL,
        "description": (
            "Send a message to the person in this chat now, while your run goes on. Use it in a"
            " long run to send a finished answer or result the person asked for, instead of"
            " keeping it for the end. It is not for progress notes. An @ in it addresses nobody."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The whole message, in Markdown."}
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    }


def _schemas(path: Path, prefix: str) -> list[tuple[str, dict[str, Any]]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    return [
        (
            tool["name"],
            {
                "name": f"{prefix}{tool['name']}",
                "description": tool["description"],
                "parameters": tool["inputSchema"],
            },
        )
        for tool in document["tools"]
    ]


_MIRROR_MODULE: Final = "bothy_hermes_adapter.mirror"


def parse_target_ref(target_ref: str) -> tuple[str, str | None] | None:
    """Hermes' ``parse_target_ref_fn``: ``<channel ID>`` or ``<channel ID>:<thread ID>``.

    Args:
        target_ref: The part of a target after ``<platform key>:``.

    Returns:
        Channel and thread in canonical form, or ``None`` for anything else (Hermes then
        reports the target as not resolvable).

    Examples:
        >>> parse_target_ref("0192F4A0-7B1C-7000-8000-000000000001")
        ('0192f4a0-7b1c-7000-8000-000000000001', None)
        >>> parse_target_ref("#general") is None
        True
    """
    parts = str(target_ref or "").strip().split(":")
    if len(parts) > 2:
        return None
    try:
        ids = [str(UUID(part.strip())) for part in parts]
    except ValueError:
        return None
    return ids[0], ids[1] if len(ids) == 2 else None


async def standalone_send(pconfig: Any, chat_id: str, message: str, **kwargs: Any) -> Any:
    """Hermes' ``standalone_sender_fn``: `bothy_hermes_adapter.reports.standalone_send`.

    Args:
        pconfig: Hermes' platform configuration.
        chat_id: The channel.
        message: The report.
        **kwargs: ``thread_id``, ``media_files`` and what else Hermes passes.

    Returns:
        Hermes' result dict.
    """
    from bothy_hermes_adapter.reports import standalone_send as send  # noqa: PLC0415 - see doc

    return await send(pconfig, chat_id, message, **kwargs)


def _to_mirror(platform_key: str, name: str, kwargs: dict[str, Any]) -> None:
    """Pass a hook of a foreign session to the session mirror (09 17.13); never raises.

    The mirror module (and with it the SDK) is imported at the first such hook, never at load.
    """
    try:
        from bothy_hermes_adapter import mirror  # noqa: PLC0415 - see the docstring

        mirror.mirror_hook(platform_key, name, kwargs)
    except Exception as exc:  # the foreign session never fails because of the mirror
        logging.getLogger("bothy_hermes_adapter").warning(
            "mirror: hook %s not passed on: %s", name, type(exc).__name__
        )


def make_register(platform_key: str) -> Any:
    """Build the plugin's ``register(ctx)`` for a platform key (the installer's entry calls it).

    Args:
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        ``register(ctx)``: registers the platform, the hooks and the tools.
    """

    def factory(config: Any) -> Any:
        from bothy_hermes_adapter.platform import ServerPlatform  # noqa: PLC0415 - see module doc

        return ServerPlatform(config, platform_key)

    def hook(name: str) -> Any:
        def callback(**kwargs: Any) -> Any:
            own = str(kwargs.get("platform") or "") == platform_key
            foreign = not own and name not in _SESSION_SCOPED
            if name == "post_tool_call":
                # Counts only for a session whose turn already reached the mirror, which then
                # is imported; a tool call never imports it.
                if _MIRROR_MODULE in sys.modules:
                    _to_mirror(platform_key, name, kwargs)
            elif foreign:
                _to_mirror(platform_key, name, kwargs)
            if foreign or name in _MIRROR_ONLY:
                return None
            # No platform exists before the factory imported its module; a hook never imports it.
            module = sys.modules.get(_PLATFORM_MODULE)
            if module is None:
                return None
            # pre_llm_call answers with the turn's user side (D-FHUSC-1), pre_tool_call with a
            # refusal (R-AG-44, D-HAF-6); the others with None.
            return module.dispatch_hook(platform_key, name, kwargs)

        return callback

    def when(function: str) -> Callable[[], bool]:
        def on() -> bool:
            # Hermes asks this before it offers the tools; no platform module, no tools.
            # While the gateway still imports the platform module, it has no function yet.
            enabled = getattr(sys.modules.get(_PLATFORM_MODULE), function, None)
            return enabled is not None and bool(enabled(platform_key))

        return on

    def passed(function: str, refusal: str, tool: str) -> Any:
        def handle(args: dict[str, Any], **kwargs: Any) -> Any:
            dispatch = getattr(sys.modules.get(_PLATFORM_MODULE), function, None)
            if dispatch is None:
                return refusal
            return dispatch(platform_key, tool, args or {}, kwargs)

        return handle

    computer_on, cloud_on = when("computer_enabled"), when("cloud_enabled")
    message_on = when("message_enabled")

    def register(ctx: Any) -> None:
        ctx.register_platform(
            name=platform_key,
            label="Chat server adapter",
            adapter_factory=factory,
            check_fn=lambda: True,
            allowed_users_env=f"{platform_key.upper()}_ALLOWED_USERS",
            allow_all_env=f"{platform_key.upper()}_ALLOW_ALL_USERS",
            # Hermes never splits an answer; the adapter keeps one message (M4-47).
            max_message_length=NO_SPLIT_LENGTH,
            cron_deliver_env_var=f"{platform_key.upper()}_HOME_CHANNEL",
            parse_target_ref_fn=parse_target_ref,
            standalone_sender_fn=standalone_send,
        )
        for name in HOOKS:
            ctx.register_hook(name, hook(name))
        register_tool = getattr(ctx, "register_tool", None)
        if register_tool is None:
            return  # a Hermes without plugin tools: none of the tools below
        for tool, schema in computer_schemas():
            register_tool(
                name=schema["name"],
                toolset=COMPUTER_TOOLSET,
                schema=schema,
                handler=passed("dispatch_computer", COMPUTER_NOT_OWNER_RUN, tool),
                check_fn=computer_on,
            )
        for tool, schema in cloud_schemas():
            register_tool(
                name=schema["name"],
                toolset=CLOUD_TOOLSET,
                schema=schema,
                handler=passed("dispatch_cloud", CLOUD_NOT_OWNER_RUN, tool),
                check_fn=cloud_on,
            )
        register_tool(
            name=MESSAGE_TOOL,
            toolset=MESSAGE_TOOLSET,
            schema=message_schema(),
            handler=passed("dispatch_message", MESSAGE_NO_RUN, MESSAGE_TOOL),
            check_fn=message_on,
        )
        # Hermes caches a check for 30 s, and its first answer comes before the platform connects;
        # the check only reads the platform's state, so it runs uncached (Hermes' own mark for a
        # config-backed check; the registry is loaded once a tool is registered).
        uncached = getattr(sys.modules.get("tools.registry"), "no_cache_check_fn", None)
        if uncached is not None:
            uncached(computer_on)
            uncached(cloud_on)
            uncached(message_on)

    return register
