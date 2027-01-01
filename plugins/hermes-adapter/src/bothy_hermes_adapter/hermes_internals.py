# SPDX-License-Identifier: Apache-2.0
"""The one place for every Hermes internal the adapter uses.

Rulings: docs/decisions.d/HERMES-FAST-UPDATE.md.

`INTERNALS` declares each Hermes symbol the adapter reads, with the names it had in older
Hermes releases as fallbacks, newest first. ``hermes_config`` and ``platform`` take every Hermes
symbol through `resolve` or `resolve_optional` at the same moment they imported it before (at
module load, or inside the function for the lazy ones), so the behaviour is the one of the
former import statements; those two modules import Hermes only for the type checker.

Public or private: Hermes publishes the modules and names a plugin may import
(``hermes_cli/data/plugin_api.json``, its "public plugin API"; an underscore name is never
public). `is_public` classifies a declared internal by that list of the Hermes at hand, so a
report says whether a break is covered by Hermes' deprecation policy (public) or not (private).
The classification is read from Hermes each time, never stored here, so it cannot go stale.

Loud reporting: a symbol found only under a fallback name logs a warning that names both names,
and `missing` lists every declared symbol this Hermes lacks, with the reason, without importing
the adapter's platform. `hermes-compat` (``ops/hermes_compat.py``) runs `missing` against a
Hermes checkout before an update; the platform keeps its own connect check
(``platform.hermes_internals_missing``, 09 17.1), whose names `CONNECT_RUNNER_ATTRS` and
`CONNECT_MODULE_NAMES` list.

`TESTED_HERMES_VERSIONS` names the Hermes releases this adapter was run against: the pin of the
Fake-Hermes tests (``tests/hermes_pin.toml``), the releases pinned before it and the oldest
release the fallbacks keep (D-HERMES-V1-8). A test holds the pin's tag in it.

`NEWER_PARAMETERS` names parameters of the pin that an older Hermes lacks and the adapter never
passes, so the stubs follow the pin and `hermes-compat` still accepts the older Hermes
(docs/decisions.d/HERMES-PIN-064c0c9df2d1.md).
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

__all__ = [
    "CONNECT_MODULE_NAMES",
    "CONNECT_RUNNER_ATTRS",
    "INTERNALS",
    "NEWER_PARAMETERS",
    "TESTED_HERMES_VERSIONS",
    "HermesInternalMissingError",
    "Internal",
    "base_method",
    "connect_missing",
    "fallbacks_used",
    "gateway_accepted",
    "is_public",
    "is_silence_notice",
    "missing",
    "plugin_api_entries",
    "resolve",
    "resolve_optional",
    "restore_in_progress",
    "session_running",
    "session_tasks",
    "transcribe",
    "visible_text",
    "without_silence_marker",
]

_LOG = logging.getLogger("bothy_hermes_adapter.hermes_internals")

TESTED_HERMES_VERSIONS: Final = ("v1.0.0", "v1.0.6", "v1.0.8", "v1.1.0", "v1.1.1", "v1.1.2")
"""Hermes Agent releases the adapter was run against, the oldest kept one first, the pin last."""


@dataclass(frozen=True)
class Internal:
    """One Hermes symbol the adapter uses.

    Attributes:
        name: The current name, ``module:attribute`` (``module`` alone for a module).
        fallbacks: Older names of the same symbol, newest first.
        required: Whether the adapter cannot load without it (the former plain import); an
            optional one leaves a documented degraded path (the former ``except ImportError``).
        alternative: The name of another internal that stands in for this one when this one is
            missing (an older Hermes' store); `missing` names the pair only when both are gone.
        user: The adapter module that uses it.
        instance: An attribute Hermes sets on each instance in ``__init__`` (``Class.attr``):
            found when the class's ``__init__`` source assigns ``self.attr``.
    """

    name: str
    fallbacks: tuple[str, ...] = ()
    required: bool = True
    alternative: str | None = None
    user: str = "platform"
    instance: bool = False


def _i(name: str, *fallbacks: str, **kw: Any) -> Internal:
    return Internal(name, tuple(fallbacks), **kw)


_CONFIG: Final = {"user": "hermes_config"}

INTERNALS: Final[tuple[Internal, ...]] = (
    # hermes_config: Hermes' own configuration, credential and secret scope code.
    _i("agent.anthropic_credentials:anthropic_route_is_oauth", **_CONFIG),
    _i("hermes_cli.auth:PROVIDER_REGISTRY", **_CONFIG),
    _i("hermes_cli.config:load_config", **_CONFIG),
    _i("hermes_cli.config:read_user_config_raw", **_CONFIG),
    _i("hermes_cli.config:remove_env_value", **_CONFIG),
    _i("hermes_cli.config:save_config", **_CONFIG),
    _i("hermes_cli.config:save_env_value", **_CONFIG),
    _i("hermes_cli.env_loader:load_hermes_dotenv", **_CONFIG),
    _i("hermes_cli.runtime_provider:resolve_runtime_provider", **_CONFIG),
    _i("hermes_cli.tools_config:_get_platform_tools", **_CONFIG),
    _i("hermes_constants:get_hermes_home", **_CONFIG),
    _i("hermes_constants:reset_hermes_home_override", **_CONFIG),
    _i("hermes_constants:set_hermes_home_override", **_CONFIG),
    # A Hermes before profile-scoped secrets has none of the four: nothing to bind.
    _i("agent.secret_scope:build_profile_secret_scope", required=False, **_CONFIG),
    _i("agent.secret_scope:current_secret_scope", required=False, **_CONFIG),
    _i("agent.secret_scope:reset_secret_scope", required=False, **_CONFIG),
    _i("agent.secret_scope:set_secret_scope", required=False, **_CONFIG),
    # The owner scope binding (D-HERMES-V1-7); moved in v1.0.1 (D-HERMES-V1-8).
    _i(
        "hermes_cli.profile_env:is_process_home",
        "agent.secret_scope:_is_process_home",
        required=False,
        **_CONFIG,
    ),
    _i("tui_gateway.launch_profile_policy:owner_secret_scope", required=False, **_CONFIG),
    # Moved by main 2a99d9c5d743 (compat/moves.py).
    _i(
        "agent.hook_output_spill:get_spill_config",
        "tools.hook_output_spill:get_spill_config",
        **_CONFIG,
    ),
    # platform: the gateway surfaces of 09 17.
    _i("gateway.config:Platform"),
    _i("gateway.config:PlatformConfig"),
    _i("gateway.platforms._shared:platform_gate_env"),
    _i("gateway.platforms.base:BasePlatformAdapter"),
    _i("gateway.platforms.base:ExecApprovalPrompt"),
    _i("gateway.platforms.base:SendResult"),
    _i("gateway.platforms.base:cache_audio_from_bytes_async"),
    _i("gateway.platforms.base:cache_media_bytes_async"),
    _i("gateway.platforms.base:get_inbound_media_max_bytes"),
    _i("gateway.platforms.base:resolve_channel_prompt"),
    _i("gateway.platforms.base:resolve_channel_skills"),
    _i("gateway.platforms.event:MessageEvent"),
    _i("gateway.platforms.event:MessageType"),
    _i("gateway.platforms.event:ProcessingOutcome"),
    _i("gateway.session_context:get_session_env"),
    _i("hermes_cli:__version__"),
    _i("hermes_constants:get_hermes_home"),
    _i("tools.slash_confirm"),
    _i("tools.approval:resolve_gateway_approval"),
    _i("tools.approval:has_pending_request", required=False),
    _i("tools.clarify_gateway:get_clarify_timeout"),
    _i("tools.clarify_gateway:get_pending", required=False),
    _i("tools.clarify_gateway:resolve_gateway_clarify"),
    _i("tools.process_registry:process_registry"),
    # Moved by main 68a579f098e5 (compat/moves.py).
    _i(
        "agent.subagents.background:get_durable_delegation",
        "tools.async_delegation:get_durable_delegation",
    ),
    _i(
        "agent.subagents.background:interrupt_for_session",
        "tools.async_delegation:interrupt_for_session",
    ),
    _i(
        "agent.subagents.background:list_async_delegations",
        "tools.async_delegation:list_async_delegations",
    ),
    _i("speech.transcription.transcriber:_get_provider", "tools.transcription_tools:_get_provider"),
    _i(
        "speech.transcription.transcriber:_load_stt_config",
        "tools.transcription_tools:_load_stt_config",
    ),
    _i(
        "speech.transcription.transcriber:is_stt_enabled",
        "tools.transcription_tools:is_stt_enabled",
    ),
    # Loaded inside the functions that use them (a bind, a title, a computer call, skills).
    _i(
        "persistence_assembly:open_persistence",
        required=False,
        alternative="hermes_state:SessionDB",
    ),
    _i("persistence_assembly:profile_scope", required=False, alternative="hermes_state:SessionDB"),
    _i(
        "hermes_state:SessionDB",
        required=False,
        alternative="persistence_assembly:open_persistence",
    ),
    _i("agent.skill_commands:_build_skill_message"),
    _i("agent.skill_commands:_load_skill_payload"),
    _i("agent.skill_commands:get_skill_commands"),
    _i("agent.skill_commands:build_skill_invocation_message"),
    _i("agent.skill_utils:get_disabled_skill_names"),
    # What every text passes before it leaves Hermes (`visible_text`, D-HAF-9), checked at connect.
    _i("gateway.stream_consumer:GatewayStreamConsumer._clean_for_display"),
    _i("agent.redact_phone_policy:redact_for_chat_egress"),
    _i("agent.redact:REDACTION_UNAVAILABLE"),
    # What Hermes takes out of a final text before it sends it (D-ADAPTER-INTERIM-3).
    _i("gateway.response_filters:is_intentional_silence_response", required=False),
    _i("gateway.response_filters:strip_trailing_silence_marker", required=False),
    _i("agent.notification_presentation:event_presentation_muted", required=False),
    # The notice Hermes sends instead of a silence marker on a message that needs a reply, in the
    # language of the profile (D-FIX-CLOUD-RESULT-SPAM-13); without it that notice is posted.
    _i("gateway.run_turn:_unexpected_silence_reply", required=False),
    # How Hermes shows a model reply (an answer to a follow-up, D-HAF-2); without them the handler
    # removes the usual thinking tags.
    _i("agent.agent_runtime_helpers:strip_think_blocks", required=False),
    _i("agent.memory_context:fence_recalled_context", required=False),
    _i("agent.stream_delivery:ECHOED_FRAMES", required=False),
    # Attributes the platform reads through the accessors below and checks at connect
    # (`connect_missing`).
    _i("gateway.run:GatewayRunner._startup_restore_in_progress"),
    _i("gateway.run:GatewayRunner._session_key_for_source"),
    _i("gateway.run:GatewayRunner._is_session_running"),
    # Takes a steered text from an idle agent (D-HAF-10); without it Hermes may read it again.
    _i("gateway.run:GatewayRunner._take_steer_before_eviction", required=False),
    _i("gateway.run:GatewayRunner._enrich_message_with_transcription"),
    _i("gateway.platforms.event:MessageEvent._gateway_accepted"),
    _i("gateway.platforms.base:BasePlatformAdapter._session_tasks", instance=True),
    # Methods of Hermes' platform base class the platform calls on itself (`base_method`);
    # _mark_connected and _mark_disconnected are in Hermes' platform adapter guide.
    _i("gateway.platforms.base:BasePlatformAdapter._event_session_key"),
    _i("gateway.platforms.base:BasePlatformAdapter._set_fatal_error"),
    _i("gateway.platforms.base:BasePlatformAdapter._notify_fatal_error"),
    _i("gateway.platforms.base:BasePlatformAdapter._exec_approval_cmd_budget"),
    _i("gateway.platforms.base:BasePlatformAdapter._mark_connected"),
    _i("gateway.platforms.base:BasePlatformAdapter._mark_disconnected"),
)
"""Every Hermes symbol the adapter uses; a static test holds the type-only imports to it."""

NEWER_PARAMETERS: Final[dict[str, frozenset[str]]] = {
    "agent.hook_output_spill:get_spill_config": frozenset({"default_max_chars"}),
    "agent.subagents.background:get_durable_delegation": frozenset({"home"}),
    "gateway.platforms.base:ExecApprovalPrompt.__init__": frozenset({"kind"}),
    "hermes_cli.config:remove_env_value": frozenset({"only_if_stored"}),
    "hermes_cli.config:save_config": frozenset({"edit_base"}),
    "tools.approval:resolve_gateway_approval": frozenset({"include"}),
}
"""Parameters added after ``v1.0.8`` that the adapter never passes (a static test holds that)."""

CONNECT_RUNNER_ATTRS: Final[tuple[str, ...]] = (
    "_startup_restore_in_progress",
    "_session_key_for_source",
    "_is_session_running",
    "_enrich_message_with_transcription",
)
"""``GatewayRunner`` attributes the platform names at connect when missing (09 17.1)."""

CONNECT_MODULE_NAMES: Final[tuple[tuple[str, str], ...]] = (
    ("agent.skill_commands", "_load_skill_payload"),
    ("agent.skill_commands", "_build_skill_message"),
    ("gateway.stream_consumer", "GatewayStreamConsumer._clean_for_display"),
    ("agent.redact_phone_policy", "redact_for_chat_egress"),
    ("agent.redact", "REDACTION_UNAVAILABLE"),
)
"""What the platform names at connect besides the import (09 17.1; AUD-PKG-Q20/4)."""

_BY_NAME: Final = {internal.name: internal for internal in INTERNALS}
_FALLBACKS: dict[str, str] = {}
_ABSENT: Final = object()


def _lookup(spec: str) -> Any:
    """The object ``module:attr.attr`` names (``module`` alone: the module); `_ABSENT` if not."""
    module_name, _, path = spec.partition(":")
    try:
        obj: Any = importlib.import_module(module_name)
    except ImportError:
        return _ABSENT
    for part in path.split(".") if path else ():
        obj = getattr(obj, part, _ABSENT)
        if obj is _ABSENT:
            return _ABSENT
    return obj


def _lookup_instance(spec: str) -> Any:
    """``module:Class.attr`` set as ``self.attr`` in ``Class.__init__``: True, or `_ABSENT`."""
    owner, _, attr = spec.rpartition(".")
    cls = _lookup(owner)
    if cls is _ABSENT:
        return _ABSENT
    try:
        source = inspect.getsource(cls.__init__)
    except (OSError, TypeError):
        return _ABSENT
    assigned = re.search(rf"self\.{re.escape(attr)}\s*(:[^=\n]*)?=(?!=)", source)
    return True if assigned else _ABSENT


def _find(name: str) -> tuple[str, Any] | None:
    internal = _BY_NAME.get(name)
    if internal is None:
        raise KeyError(f"{name} is not a declared Hermes internal (hermes_internals.INTERNALS)")
    for spec in (internal.name, *internal.fallbacks):
        found = _lookup_instance(spec) if internal.instance else _lookup(spec)
        if found is not _ABSENT:
            return spec, found
    return None


def _record(name: str, spec: str) -> None:
    if spec != name and _FALLBACKS.get(name) != spec:
        _FALLBACKS[name] = spec
        _LOG.warning("Hermes internal %s found under its older name %s", name, spec)


def resolve(name: str) -> Any:
    """The Hermes symbol ``name`` of `INTERNALS`, under its current or an older name.

    Raises:
        ImportError: Under no declared name (as the former plain import did).
        KeyError: ``name`` is not declared.
    """
    found = _find(name)
    if found is None:
        names = ", ".join((name, *_BY_NAME[name].fallbacks))
        raise ImportError(f"Hermes internal missing: {names}")
    _record(name, found[0])
    return found[1]


def resolve_optional(name: str) -> Any:
    """`resolve`, but ``None`` when this Hermes has the symbol under no declared name."""
    found = _find(name)
    if found is None:
        return None
    _record(name, found[0])
    return found[1]


def fallbacks_used() -> dict[str, str]:
    """The internals resolved so far through an older name: current name to the name found."""
    return dict(_FALLBACKS)


def plugin_api_entries() -> frozenset[str] | None:
    """The entries of this Hermes' public plugin API list, or ``None`` when it has none."""
    spec = importlib.util.find_spec("hermes_cli")
    for base in (spec.submodule_search_locations or []) if spec else []:
        path = Path(base) / "data" / "plugin_api.json"
        try:
            groups = json.loads(path.read_text(encoding="utf-8"))["groups"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        return frozenset(str(e) for group in groups for e in group.get("entries", ()))
    return None


def is_public(name: str, entries: frozenset[str]) -> bool:
    """Whether ``name`` (``module:attr``) is on Hermes' public plugin API list ``entries``.

    A ``module`` entry allows the module and its names without a leading underscore, a
    ``module:Name`` entry that one name; an underscore anywhere in the attribute path is private.
    """
    module, _, attr = name.partition(":")
    parts = attr.split(".") if attr else []
    if any(p.startswith("_") for p in parts):
        return False
    if not parts:  # a module: listed itself, or as a name of its listed parent
        parent, _, child = module.rpartition(".")
        return (
            module in entries
            or f"{parent}:{child}" in entries
            or (bool(parent) and parent in entries and not child.startswith("_"))
        )
    return module in entries or f"{module}:{parts[0]}" in entries


def missing() -> list[dict[str, Any]]:
    """Every declared internal this Hermes lacks, as ``{module, name, reason, public}``.

    An internal with an `Internal.alternative` counts only when the alternative is missing too.
    Optional internals count: the adapter loads without them, but on a degraded path. ``public``
    is `is_public` against this Hermes' list, ``None`` when it publishes none.
    """
    entries = plugin_api_entries()
    absent = {i.name for i in INTERNALS if _find(i.name) is None}
    found: list[dict[str, Any]] = []
    for internal in INTERNALS:
        if internal.name not in absent:
            continue
        if internal.alternative is not None and internal.alternative not in absent:
            continue
        module, _, attr = internal.name.partition(":")
        tried = ", ".join((internal.name, *internal.fallbacks))
        kind = "required" if internal.required else "optional (degraded path)"
        found.append(
            {
                "module": module,
                "name": attr,
                "reason": f"{kind}; not found as {tried}",
                "public": None if entries is None else is_public(internal.name, entries),
            }
        )
    return found


class HermesInternalMissingError(AttributeError):
    """A Hermes object lacks an internal the adapter reads; the message names the symbol."""

    def __init__(self, symbol: str) -> None:
        """Name the missing ``symbol`` (``Class.attr``)."""
        super().__init__(f"Hermes internal missing: {symbol}")
        self.symbol = symbol


def _attr(obj: Any, owner: str, name: str) -> Any:
    found = getattr(obj, name, _ABSENT)
    if found is _ABSENT:
        raise HermesInternalMissingError(f"{owner}.{name}")
    return found


# Accessors of the internals Hermes keeps on its live objects (the gateway runner, the platform
# adapter, an event). Each behaves as the former direct attribute access, with a message naming
# the symbol when it is gone.


def restore_in_progress(runner: Any) -> bool:
    """``GatewayRunner._startup_restore_in_progress``; True (not ready) when Hermes lacks it."""
    return bool(getattr(runner, "_startup_restore_in_progress", True))


def session_running(runner: Any, source: Any) -> bool:
    """Whether the runner's session of ``source`` runs a turn.

    Through ``_session_key_for_source`` and ``_is_session_running``.

    Raises:
        HermesInternalMissingError: The runner lacks one of the two.
    """
    key = _attr(runner, "GatewayRunner", "_session_key_for_source")(source)
    return bool(_attr(runner, "GatewayRunner", "_is_session_running")(key))


def drop_steer(runner: Any, source: Any) -> None:
    """Empty the steer buffer of the cached agent of ``source``'s session, if it has one.

    Raises:
        HermesInternalMissingError: The runner lacks ``_take_steer_before_eviction``.
    """
    key = _attr(runner, "GatewayRunner", "_session_key_for_source")(source)
    _attr(runner, "GatewayRunner", "_take_steer_before_eviction")(key, source)


async def transcribe(runner: Any, paths: list[str]) -> tuple[Any, list[Any]]:
    """``GatewayRunner._enrich_message_with_transcription("", paths)``.

    Raises:
        HermesInternalMissingError: The runner lacks it.
    """
    enrich = _attr(runner, "GatewayRunner", "_enrich_message_with_transcription")
    text, transcripts = await enrich("", paths)
    return text, transcripts


def session_tasks(adapter: Any) -> dict[Any, Any]:
    """``BasePlatformAdapter._session_tasks``: the processing task Hermes keeps per session.

    Raises:
        HermesInternalMissingError: The adapter has no such dict.
    """
    tasks = getattr(adapter, "_session_tasks", None)
    if not isinstance(tasks, dict):
        raise HermesInternalMissingError("BasePlatformAdapter._session_tasks")
    return tasks


def base_method(obj: Any, name: str) -> Any:
    """The method ``name`` of Hermes' platform base class, bound to ``obj``.

    ``obj`` is the platform adapter, or ``super()`` inside one of its overrides.

    Raises:
        HermesInternalMissingError: This Hermes' base class lacks it.
    """
    return _attr(obj, "BasePlatformAdapter", name)


def gateway_accepted(event: Any) -> bool:
    """``MessageEvent._gateway_accepted``; False (dropped, fail closed) when Hermes lacks it."""
    return bool(getattr(event, "_gateway_accepted", False))


def visible_text(text: str) -> str | None:
    """A text as Hermes sends it during a run: without file tags, with every secret masked.

    Hermes' display clean-up and its forced redaction, which also holds with
    ``security.redact_secrets`` off (D-HAF-9).

    Args:
        text: The text.

    Returns:
        The text that may leave, ``None`` when Hermes could not clean it (fail closed).
    """
    try:
        clean = resolve("gateway.stream_consumer:GatewayStreamConsumer._clean_for_display")
        redact = resolve("agent.redact_phone_policy:redact_for_chat_egress")
        gave_up = resolve("agent.redact:REDACTION_UNAVAILABLE")
        shown = str(redact(clean(text)))
    except Exception as exc:  # the message may hold the text, so only the type is logged
        _LOG.warning("a text was not cleaned: %s", type(exc).__name__)
        return None
    if shown == gave_up:  # Hermes caught the error of its redaction itself
        _LOG.warning("a text was not cleaned: %s", "REDACTION_UNAVAILABLE")
        return None
    return shown


def without_silence_marker(text: str) -> str:
    """A final text without Hermes' silence marker behind it; empty when it is only a marker.

    Args:
        text: The text Hermes ends a turn with.
    """
    silent = resolve_optional("gateway.response_filters:is_intentional_silence_response")
    strip = resolve_optional("gateway.response_filters:strip_trailing_silence_marker")
    if silent is not None and silent(text):
        return ""
    return text if strip is None else str(strip(text))


def reply_muted(session_id: str) -> bool:
    """Whether Hermes hides the reply of the running turn on purpose; read in the turn's hooks.

    It does so for a turn that only reports a diagnostic, when the owner suppresses warnings.

    Args:
        session_id: The turn's Hermes session.
    """
    muted = resolve_optional("agent.notification_presentation:event_presentation_muted")
    return muted is not None and bool(muted("message.complete", session_id))


def is_silence_notice(text: str) -> bool:
    """Whether a text is the notice Hermes sends when the model returned only a silence marker.

    Args:
        text: The text Hermes sends; its runtime footer may stand behind the notice.
    """
    reply = resolve_optional("gateway.run_turn:_unexpected_silence_reply")
    notice = "" if reply is None else str(reply()).strip()
    return bool(notice) and text.strip().startswith(notice)


def connect_missing(runner_type: Any, adapter: Any) -> list[str]:
    """The internals of the accessors and the connect check this Hermes lacks (09 17.1).

    Args:
        runner_type: The class of the gateway runner (``None`` without a runner).
        adapter: The platform adapter.
    """
    found = [
        f"GatewayRunner.{name}"
        for name in CONNECT_RUNNER_ATTRS
        if runner_type is None or not hasattr(runner_type, name)
    ]
    if resolve_optional("gateway.platforms.event:MessageEvent._gateway_accepted") is None:
        found.append("MessageEvent._gateway_accepted")
    if not isinstance(getattr(adapter, "_session_tasks", None), dict):
        found.append("BasePlatformAdapter._session_tasks")
    for module, name in CONNECT_MODULE_NAMES:
        if resolve_optional(f"{module}:{name}") is None:
            found.append(f"{module}.{name}")
    return found
