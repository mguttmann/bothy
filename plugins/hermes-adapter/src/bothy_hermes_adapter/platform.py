# SPDX-License-Identifier: Apache-2.0
"""The Hermes platform plugin: the only runtime module that imports Hermes (09 17.2, 17.3).

`ServerPlatform` subclasses Hermes's ``BasePlatformAdapter``. It implements
`bothy_hermes_adapter.runtime.Runtime` for the adapter logic and forwards every Hermes callback
of 17.3 to `bothy_hermes_adapter.handler.HermesHandler` on the adapter's event loop:

* ``connect`` loads the configuration from ``PlatformConfig.extra``, the token file and the DPoP
  key, reads the agent's ID with ``getMe`` (a principal of kind ``agent``, else no connect), and
  starts the SDK loop with the Hermes heartbeat (`bothy_hermes_adapter.heartbeat`); a ``4015``
  close (another process took the consumer over) reports the platform disconnected without a
  reconnect. ``disconnect`` stops the loop.
* A turn is ``handle_message`` with a ``MessageEvent`` whose source is built with
  ``build_source`` and the thread ID (one Hermes session per thread, 17.4); it ends with
  ``on_processing_complete``. The event carries no ephemeral ``channel_prompt``: the format
  rules, the channel instructions and the run context ride the user side of the turn as the
  ``context`` this platform returns from Hermes' ``pre_llm_call`` hook, within Hermes'
  ``hooks.output_spill.max_chars`` (docs/decisions.d/FIX-hermes-user-side-context.md). The
  profile's ``channel_skill_bindings`` and ``channel_prompts`` of the platform section apply with
  Hermes' Discord semantics, keyed by channel or thread ID: the bound skills are loaded at the
  start of a thread's session and the channel prompt joins the channel instructions.
* Steering, stop and session switches are the commands and busy inputs the M2-32 record proved:
  a follow-up as busy input (``display.busy_input_mode``), ``/stop``, ``/new`` with its
  confirmation answered through ``tools.slash_confirm.resolve``, and ``/resume <id> --all`` from
  the adapter's control sender.
* Files Hermes sends with an answer (``send_document``, ``send_image_file``, ``send_voice``,
  ``send_video``) pass Hermes's own media delivery policy again and go to the handler, which
  uploads each one and sends it attached; an image Hermes names by a web address is sent as the
  address (the adapter downloads nothing from the web). Voice input is transcribed with Hermes's
  own speech to text (``_enrich_message_with_transcription`` of the gateway, the function its
  other platforms use). Every other attachment of the triggering message goes into Hermes's
  media cache with ``cache_media_bytes_async`` and into the turn's ``media_urls`` and
  ``media_types`` with the message type of the first one, as Hermes's Discord platform passes
  attachments: images reach its vision, other files its note with the cached path. A text file
  whose text the handler put into the turn's text is marked in ``media_text_inlined``.
* A control command (09 10.4) is ``handle_message`` with ``/<name>`` from the control sender;
  Hermes' reply (``send`` with the command's message as ``reply_to``) is collected for the
  handler instead of being sent. A skill command is a turn whose text is Hermes' own skill
  invocation message. At connect the adapter declares its commands
  (`bothy_hermes_adapter.hermes_commands`), the SDK reconciles them.
* A ``send`` outside a turn of its thread (a cron job of the gateway's scheduler, a send into
  another channel, the answer of a turn Hermes ran without an open run) is a report without a
  run (09 14): `bothy_hermes_adapter.handler.HermesHandler.on_report`.
* Background work (09 17.12, R-AG-44): the delegation units of ``agent.subagents.background``
  and the background processes of ``tools.process_registry`` of a thread's session are read for the
  handler, which keeps the run open while they run; stop interrupts and kills them. The hooks
  ``pre_llm_call`` and ``on_session_end`` tell the start and end of a turn of a thread, also of
  one Hermes starts by itself with a result; the gateway's running-turn slot of the session
  (``turn_running``) tells its end also where a failed turn skips ``on_session_end`` (Hermes
  before ``v1.0.5``); and
  ``pre_tool_call`` refuses every tool call of a thread without an open run, and those of a model
  reply that leaves a person without an answer (17.5). External jobs a
  tool call registered (`bothy_hermes_adapter.jobs`, 17.12 point 8) live in ``jobs`` of the state
  directory; the handler reads them with the registries and watches them for jobs without a run.
* ``post_llm_call`` names the text a turn ends with (`HermesHandler.on_final_text`).
* Session IDs and usage come from the plugin hooks ``pre_llm_call``, ``on_session_reset`` and
  ``post_api_request`` (``pre_llm_call`` also answers with the turn's user side); the thread of
  a hook or of ``set_status_text`` is the session's thread variable of the turn
  (``gateway.session_context``).

Settings come only from ``PlatformConfig.extra`` (never from the environment, 17.2); the state
lives in the directory named like the platform key below the profile home (mode ``0700``).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import functools
import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from bothy_sdk.adapter import AdapterConfig
from bothy_sdk.auth import Credentials, FileDpopKey
from bothy_sdk.client import Client
from bothy_sdk.errors import ProblemError
from bothy_sdk.generated.api.me import get_me
from bothy_sdk.generated.models import Me

from bothy_hermes_adapter import hermes_internals as _hi

# Every Hermes symbol comes through hermes_internals (its fallbacks and warnings); the imports
# below are for the type checker only (docs/decisions.d/HERMES-FAST-UPDATE.md).
if TYPE_CHECKING:
    from agent.subagents.background import (
        get_durable_delegation,
        interrupt_for_session,
        list_async_delegations,
    )
    from gateway.config import Platform, PlatformConfig
    from gateway.platforms._shared import platform_gate_env
    from gateway.platforms.base import (
        BasePlatformAdapter,
        ExecApprovalPrompt,
        SendResult,
        cache_audio_from_bytes_async,
        cache_media_bytes_async,
        get_inbound_media_max_bytes,
        resolve_channel_prompt,
        resolve_channel_skills,
    )
    from gateway.platforms.event import MessageEvent, MessageType, ProcessingOutcome
    from gateway.session_context import get_session_env
    from hermes_cli import __version__ as hermes_version
    from hermes_constants import get_hermes_home
    from speech.transcription.transcriber import _get_provider, _load_stt_config, is_stt_enabled
    from tools import slash_confirm
    from tools.approval import has_pending_request, resolve_gateway_approval
    from tools.clarify_gateway import (
        get_clarify_timeout,
        get_pending,
        resolve_gateway_clarify,
    )
    from tools.process_registry import process_registry
else:
    Platform = _hi.resolve("gateway.config:Platform")
    PlatformConfig = _hi.resolve("gateway.config:PlatformConfig")
    platform_gate_env = _hi.resolve("gateway.platforms._shared:platform_gate_env")
    BasePlatformAdapter = _hi.resolve("gateway.platforms.base:BasePlatformAdapter")
    ExecApprovalPrompt = _hi.resolve("gateway.platforms.base:ExecApprovalPrompt")
    SendResult = _hi.resolve("gateway.platforms.base:SendResult")
    cache_audio_from_bytes_async = _hi.resolve(
        "gateway.platforms.base:cache_audio_from_bytes_async"
    )
    cache_media_bytes_async = _hi.resolve("gateway.platforms.base:cache_media_bytes_async")
    get_inbound_media_max_bytes = _hi.resolve("gateway.platforms.base:get_inbound_media_max_bytes")
    resolve_channel_prompt = _hi.resolve("gateway.platforms.base:resolve_channel_prompt")
    resolve_channel_skills = _hi.resolve("gateway.platforms.base:resolve_channel_skills")
    MessageEvent = _hi.resolve("gateway.platforms.event:MessageEvent")
    MessageType = _hi.resolve("gateway.platforms.event:MessageType")
    ProcessingOutcome = _hi.resolve("gateway.platforms.event:ProcessingOutcome")
    get_session_env = _hi.resolve("gateway.session_context:get_session_env")
    hermes_version = _hi.resolve("hermes_cli:__version__")
    get_hermes_home = _hi.resolve("hermes_constants:get_hermes_home")
    slash_confirm = _hi.resolve("tools.slash_confirm")
    resolve_gateway_approval = _hi.resolve("tools.approval:resolve_gateway_approval")
    has_pending_request = _hi.resolve_optional("tools.approval:has_pending_request")
    get_clarify_timeout = _hi.resolve("tools.clarify_gateway:get_clarify_timeout")
    get_pending = _hi.resolve_optional("tools.clarify_gateway:get_pending")
    resolve_gateway_clarify = _hi.resolve("tools.clarify_gateway:resolve_gateway_clarify")
    process_registry = _hi.resolve("tools.process_registry:process_registry")
    get_durable_delegation = _hi.resolve("agent.subagents.background:get_durable_delegation")
    interrupt_for_session = _hi.resolve("agent.subagents.background:interrupt_for_session")
    list_async_delegations = _hi.resolve("agent.subagents.background:list_async_delegations")
    _get_provider = _hi.resolve("speech.transcription.transcriber:_get_provider")
    _load_stt_config = _hi.resolve("speech.transcription.transcriber:_load_stt_config")
    is_stt_enabled = _hi.resolve("speech.transcription.transcriber:is_stt_enabled")

from bothy_hermes_adapter import __version__, cards, cloud, computer, hermes_config
from bothy_hermes_adapter.config import (
    AdapterSettings,
    ConfigError,
    load_settings,
    load_token,
)
from bothy_hermes_adapter.context_format import ComposedUserSide
from bothy_hermes_adapter.defaults import (
    DEFAULT_MAX_MESSAGE_BYTES,
    FOLLOWUP_NOTE,
    MESSAGE_NO_RUN,
    MESSAGE_TOOL,
    MESSAGE_TOOLSET,
    NO_SPLIT_LENGTH,
)
from bothy_hermes_adapter.handler import (
    MESSAGE_FAILED,
    MESSAGE_PENDING,
    TOOL_REFUSED,
    TOOL_UNANSWERED,
    HermesHandler,
    stack_of,
)
from bothy_hermes_adapter.heartbeat import ADAPTER_NAME, RUNTIME_NAME, HermesAdapterLoop
from bothy_hermes_adapter.hermes_commands import declared_commands
from bothy_hermes_adapter.installer import CONTROL_SENDER
from bothy_hermes_adapter.jobs import JOBS_DIR, JobError, JobRegistry
from bothy_hermes_adapter.media import audio_cache_ext
from bothy_hermes_adapter.mirror import MIRROR_DB, MirrorMap
from bothy_hermes_adapter.reports import ReportError
from bothy_hermes_adapter.runtime import (
    BackgroundKind,
    BackgroundTask,
    CardKind,
    CardRequest,
    CommandRequest,
    InboundMedia,
    MediaKind,
    OpenCard,
    ResolvedCredential,
    SessionSwitch,
    Transcription,
    TurnOutcome,
    TurnRequest,
    Usage,
)
from bothy_hermes_adapter.stages import STAGES_DIR, StageRegistry
from bothy_hermes_adapter.store import CallbackStore

__all__ = [
    "CONTROL_SENDER",
    "FATAL_LOOP_FAILED",
    "ServerPlatform",
    "dispatch_hook",
    "hermes_internals_missing",
]

_LOG = logging.getLogger("bothy_hermes_adapter")

_THREAD_VAR: Final = "HERMES_SESSION_THREAD_ID"
_PLATFORM_VAR: Final = "HERMES_SESSION_PLATFORM"
# Delegation unit states of the pinned version (agent/subagents/background.py): live ones hold the
# run, ended ones map to a step status; any other ended state is a failure.
_LIVE_DELEGATION: Final = frozenset({"running", "stalling", "finalizing"})
_ENDED_DELEGATION: Final = {"completed": "completed", "interrupted": "cancelled"}
_OUTCOMES: Final = {
    ProcessingOutcome.SUCCESS: TurnOutcome.COMPLETED,
    ProcessingOutcome.FAILURE: TurnOutcome.FAILED,
    ProcessingOutcome.CANCELLED: TurnOutcome.CANCELLED,
}
_NO_RUN: Final = "no active run in this thread"
# A send of a turn that is progress (D-ADAPTER-INTERIM-1): shown as the draft, never a message. A
# failure, so Hermes never counts the text as delivered and still sends the turn's final answer.
_INTERIM: Final = "interim text is shown as the run's progress"
# How often the adapter looks at the gateway's startup restore before it connects; the wait ends
# at `hermes_adapter.ready_timeout` (09 17.3).
_READY_POLL_S: Final = 0.1
# The longest wait of a tool call for the adapter's loop (well below Hermes' 30 seconds for a
# hook, which refuses the call), also while an answer is on its way to the server (longer than
# the handler waits for it), and of ``bothy_message`` for the server.
_LOOP_SECONDS: Final = 5.0
_REFUSAL_SECONDS: Final = 15.0
_MESSAGE_SECONDS: Final = 30.0
# Tools a person's follow-up never holds up: the answer itself, and the bridge tools with which the
# model finds it when Hermes defers it (``tools.tool_search``).
_UNGATED: Final = frozenset({MESSAGE_TOOL, "tool_search", "tool_describe"})
FATAL_LOOP_FAILED: Final = "bothy_adapter_loop_failed"
"""Hermes' fatal error code of a platform whose SDK loop failed (retryable, 09 17.3)."""
# Bytes of an approval card that are not the command: Hermes' header, fences, reason label,
# deadline and smart-deny lines and the cut notice of a longer command (D-HAM-3).
_EA_CARD_RESERVE: Final = 4096
_PLATFORMS: dict[str, ServerPlatform] = {}


def _stored_session(session_id: str, *, title_only: bool) -> tuple[bool, str | None]:
    """Whether Hermes's session store has ``session_id``, and the session's title.

    Hermes after the old session store (be3d6affc8) answers through its storage interface: a
    handle on the profile's process-shared store, released at once (D-HAM-1). An older Hermes
    has no ``persistence_assembly``; there ``hermes_state.SessionDB`` reads the row and its
    context manager closes it. With ``title_only`` the storage interface reads the title alone
    (``(False, None)`` then means no title, not an unknown session).

    Raises:
        Exception: The store cannot be read (the caller decides what that means).
    """
    open_persistence = _hi.resolve_optional("persistence_assembly:open_persistence")
    profile_scope = _hi.resolve_optional("persistence_assembly:profile_scope")
    if open_persistence is None or profile_scope is None:
        session_db = _hi.resolve("hermes_state:SessionDB")  # Hermes before the storage interface

        with session_db() as db:
            row = db.get_session(session_id)
        if row is None:
            return False, None
        title = row.get("title")
        return True, str(title) if title else None
    with open_persistence(profile_scope()) as store:
        if title_only:
            title = store.sessions.get_title(session_id)
            return bool(title), str(title) if title else None
        record = store.sessions.get(session_id)
    if record is None:
        return False, None
    title = record.title
    return True, str(title) if title else None


def _shown(content: str) -> str:
    """What of a model reply is meant for a person (Hermes' ``_interim_assistant_visible_text``).

    Without thinking and recalled memory, and empty for a compaction summary the model repeats,
    which Hermes discards. The handler cleans the text before it posts it (D-HAF-2, D-HAF-9).
    """
    strip = _hi.resolve_optional("agent.agent_runtime_helpers:strip_think_blocks")
    fence = _hi.resolve_optional("agent.memory_context:fence_recalled_context")
    frames = _hi.resolve_optional("agent.stream_delivery:ECHOED_FRAMES")
    text = strip(None, content).strip() if strip is not None else content.strip()
    text = fence(text) if fence is not None else text
    return "" if frames and text.startswith(tuple(frames)) else str(text)


def _compression_tip(session_id: str) -> str | None:
    """The live end of the compression chain of ``session_id`` (itself without a compression).

    Hermes' context compression gives a turn's agent a new session ID in the middle of the turn
    and fires no plugin hook for it; the chain follows compression only, never a subagent's
    session (Hermes' ``lineage.tip`` of its storage interface).

    Returns:
        The tip, or ``None`` when the store cannot be read or this Hermes has no storage
        interface (the caller refuses then).
    """
    try:
        open_persistence = _hi.resolve("persistence_assembly:open_persistence")
        profile_scope = _hi.resolve("persistence_assembly:profile_scope")

        with open_persistence(profile_scope()) as store:
            tip = store.lineage.tip(session_id)
    except Exception as exc:  # unreadable: the call is refused (fail closed)
        _LOG.info("session chain not readable: %s", type(exc).__name__)
        return None
    return str(tip) if tip else None


def _clarify_timeout() -> int | None:
    """Seconds Hermes waits for a clarify answer; ``None`` without limit or when unreadable.

    Hermes reads the same setting for the wait (``clarify.timeout``, else
    ``agent.clarify_timeout``; 3600 by default before Hermes main lowered it to 90).
    """
    try:
        seconds = int(get_clarify_timeout())
    except Exception as exc:  # the card is shown without the line
        _LOG.info("clarify timeout not readable: %s", type(exc).__name__)
        return None
    return seconds if seconds > 0 else None


def _session_known(session_id: str) -> bool:
    """Whether Hermes's session store has ``session_id`` (``True`` when it cannot be read)."""
    try:
        return _stored_session(session_id, title_only=False)[0]
    except Exception as exc:  # unreadable: let Hermes's /resume decide as before
        _LOG.info("session store not readable: %s", type(exc).__name__)
        return True


class ServerPlatform(BasePlatformAdapter):
    """The platform adapter of one Hermes profile (one agent principal).

    Args:
        config: The platform section Hermes hands to the plugin.
        platform_key: `hermes_adapter.platform_key`, fixed by the plugin entry.
    """

    # M4-47: Hermes hands every answer whole to `send` (no split, no cut of cron output); the
    # handler keeps a run's answer one message and attaches the rest above
    # hermes_adapter.max_message_bytes, and cuts a report there with a closing note (09 17.9).
    splits_long_messages = True
    MAX_MESSAGE_LENGTH = NO_SPLIT_LENGTH
    supports_status_text = True

    def __init__(self, config: PlatformConfig, platform_key: str) -> None:
        """Validate the configuration; nothing connects yet."""
        super().__init__(config, Platform(platform_key))
        self.platform_key = platform_key
        # The profile's Hermes home, bound again for reads outside a turn (D-HERMES-V1-7).
        self._home = Path(get_hermes_home())
        self.settings: AdapterSettings | None = None
        self.config_error: str | None = None
        # The platform section's ``extra`` as Hermes handed it over (channel bindings and prompts).
        self._platform_extra: dict[str, Any] = dict(getattr(config, "extra", None) or {})
        try:
            extra = dict(self._platform_extra)
            self.settings = load_settings(extra)
        except ConfigError as exc:
            self.config_error = str(exc)
        # Hermes's own allow list of the platform (09 17.7 layer 3, the name entry.py registers).
        self._allow_list_variable = f"{platform_key.upper()}_ALLOWED_USERS"
        self._loop: asyncio.AbstractEventLoop | None = None
        self._serve_task: asyncio.Task[Any] | None = None
        # Set by `disconnect`: an end of the SDK loop after it is no failure to report.
        self._closing = False
        # True from a successful `connect` until the server's event source is ready: Hermes then
        # publishes the platform as retrying, not connected (`send_path_degraded`).
        self._awaiting_source = False
        # The task that reports a failed SDK loop to Hermes (kept: asyncio holds weak refs).
        self._fatal_task: asyncio.Task[Any] | None = None
        self._sdk: HermesAdapterLoop | None = None
        self.handler: HermesHandler | None = None
        self._turns: dict[str, asyncio.Future[TurnOutcome]] = {}
        # The source of each thread a turn or command of this process used, at most
        # `_KNOWN_MESSAGES` of the most recent threads.
        self._sources: dict[uuid.UUID, tuple[str, str, str]] = {}
        # The session of each thread as the store keeps it: threads without a turn for
        # `store.SESSION_RETENTION_SECONDS` leave both maps with their row.
        self._sessions: dict[uuid.UUID, str] = {}
        self._parents: dict[uuid.UUID, str] = {}
        # Session ID to the thread whose turn ran on it in this process (09 17.4): Hermes v0.22
        # keeps such a session live on that thread's route until the gateway restarts. At most
        # `_KNOWN_MESSAGES` of the most recent sessions.
        self._ran_here: dict[str, uuid.UUID] = {}
        self._control: dict[uuid.UUID, int] = {}
        # Threads whose running typed session command Hermes may confirm: the adapter answers
        # "once", collects the confirmed command's reply into that command's replies and keeps
        # the command's own resolver tasks, which it waits for (17.3).
        self._confirming: dict[uuid.UUID, tuple[list[str], set[asyncio.Task[Any]]]] = {}
        self._confirms: set[asyncio.Task[Any]] = set()
        self._store: CallbackStore | None = None
        # Replies of a running control command by the command's message ID, and the IDs given
        # back to Hermes for them (an edit replaces the collected text).
        self._replies: dict[str, list[str]] = {}
        self._reply_ids: dict[str, tuple[list[str], int]] = {}
        # Message IDs this process handed to Hermes, so a ``send`` that replies to one of them is
        # known after Hermes cleared its session variable (09 14 versus 17.3): a turn's message to
        # the run it started or steered, an adapter command's message to nothing.
        self._turn_messages: dict[str, uuid.UUID | None] = {}
        self._control_messages: dict[str, None] = {}
        # The user side of each thread's current run, and whether its first turn took the
        # context (D-FHUSC-4). Written on the adapter's loop, read by Hermes' agent thread. Once
        # the first turn took the context or ended, only the rules stay (no message or file text).
        self._user_sides: dict[uuid.UUID, tuple[ComposedUserSide, bool, str]] = {}

    # ---- lifecycle ---------------------------------------------------------------------------

    @property
    def enforces_own_access_policy(self) -> bool:
        """The adapter enforces its own access policy (09 17.7 layer 2)."""
        return True

    @property
    def authorization_is_upstream(self) -> bool:
        """The server authorized the person and the adapter checked its token (09 17.7).

        Hermes v0.22 checks every message again at admission and trusts an own access policy
        there only through this declaration. It holds only while Hermes has no allow list of
        its own for the platform: with the list of ``personal`` (layer 3) Hermes keeps judging
        each person by it. The list is read on every call with the reader Hermes's admission
        check uses, so it covers the process environment and a list written without a restart.
        """
        return not platform_gate_env(self._allow_list_variable)

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        """Connect as the agent and start the SDK loop (09 17.3).

        Args:
            is_reconnect: Whether Hermes reconnects.

        Returns:
            Whether the platform is connected.
        """
        if self.settings is None:
            _LOG.error("configuration refused: %s", self.config_error)
            return False
        settings = self.settings
        self._loop = asyncio.get_running_loop()
        self._closing = False
        try:
            credentials = Credentials(
                load_token(settings.token_file),
                FileDpopKey.load(settings.dpop_key_file) if settings.dpop_key_file else None,
            )
            agent_id = await self._agent_id(settings, credentials)
        except ConfigError as exc:
            _LOG.error("configuration refused: %s", exc)
            return False
        except (ProblemError, OSError, ValueError) as exc:
            _LOG.error("connect failed: %s", type(exc).__name__)
            return False
        if agent_id is None:
            _LOG.error("the API token does not belong to an agent; not connected")
            return False
        state_dir = _state_dir(settings.platform_key)
        busy = self.busy_input_mode()
        store = CallbackStore(state_dir / "hermes.sqlite3")
        self._store = store
        for thread, (session_id, parent) in (await store.sessions()).items():
            self._sessions[thread] = session_id
            if parent:
                self._parents[thread] = parent
        jobs = JobRegistry(state_dir / JOBS_DIR)
        try:
            jobs.prepare()
        except (JobError, OSError) as exc:  # no folder: a helper's registration is refused
            _LOG.exception("jobs folder refused: %s", exc)
        stages = StageRegistry(state_dir / STAGES_DIR)
        try:
            stages.prepare()
        except (JobError, OSError) as exc:  # no folder: a registration is refused
            _LOG.exception("stages folder refused: %s", exc)
        self.handler = HermesHandler(
            self,
            settings,
            store,
            busy_mode=busy,
            jobs=jobs,
            mirror=MirrorMap(state_dir / MIRROR_DB),
            stages=stages,
            on_ready=self._source_ready,
        )
        if settings.computer is not None:
            # No MCP server outlives its gateway process: every request folder is left over.
            computer.sweep(state_dir)
            self.handler.computer = computer.ComputerTools(
                settings.computer, state_dir, settings.server_url, self._loop
            )
        if settings.cloud_state_dir is not None:
            self.handler.cloud = cloud.Cloud(
                settings.cloud_state_dir,
                state_dir / "cloud",
                self._loop,
                self.handler.open_runs,
            )
        config = AdapterConfig(
            base_url=settings.server_url,
            instance_id=settings.instance_id,
            agent_id=agent_id,
            credentials=credentials,
            consumer=settings.consumer,
            state_dir=state_dir,
            allowlist=True,
            adapter_name=ADAPTER_NAME,
            adapter_version=__version__,
            runtime_name=RUNTIME_NAME,
            runtime_version=str(hermes_version),
            capabilities=self.handler.capabilities(),
            settings=settings.sdk,
            commands=declared_commands(self._skills_or_none()),
        )
        missing = hermes_internals_missing(type(getattr(self, "gateway_runner", None)), self)
        if missing:
            _LOG.warning("Hermes internals missing: %s", ", ".join(missing))
        self._sdk = HermesAdapterLoop(config, self.handler, runtime_untested=bool(missing))
        self._serve_task = asyncio.ensure_future(self._serve(store))
        _PLATFORMS[self.platform_key] = self
        # Connected is reported once the server's event source is ready (`_source_ready`); until
        # then Hermes publishes the platform as retrying (`send_path_degraded`).
        self._awaiting_source = True
        return True

    @property
    def send_path_degraded(self) -> bool:
        """Whether `connect` returned but the server's event source is not ready yet (09 17.3).

        Hermes stamps a platform ``connected`` once ``connect`` returns, at the start and at a
        reconnect, unless this is true; then it stamps ``retrying`` with its
        ``DEGRADED_STATUS_MESSAGE``, as for Telegram's unconfirmed receive path.
        """
        return self._awaiting_source

    def _source_ready(self) -> None:
        """The SDK's event source is ready: only now Hermes shows the platform connected."""
        if not self._closing:
            self._awaiting_source = False
            self._mark_connected()
            if self.handler is not None and self.handler.cloud is not None:
                self.handler.cloud.start()

    def _skills_or_none(self) -> Mapping[str, str]:
        """The skill commands to declare; an unreadable skill list declares none (logged)."""
        try:
            return self.skill_commands()
        except Exception as exc:
            _LOG.warning("skill commands not readable: %s", type(exc).__name__)
            return {}

    async def _agent_id(
        self, settings: AdapterSettings, credentials: Credentials
    ) -> uuid.UUID | None:
        async with Client(settings.server_url, credentials, settings=settings.sdk) as client:
            me = await client.call_as(Me, get_me.asyncio_detailed)
        kind = str(me.principal.kind)
        return me.principal.id if kind == "agent" else None

    async def _hermes_ready(self) -> None:
        """Wait until the gateway finished its startup restore (17.10 record, harness note).

        While Hermes restores sessions after a start it queues every inbound message and reports
        the queued event as processed; a run started then would end without a turn. The adapter
        therefore connects to the server only after the restore, so nothing is delivered before.
        A runner without the restore flag counts as restoring (fail closed). The wait ends at
        ``hermes_adapter.ready_timeout`` with a warning and a `TimeoutError`, which `_serve`
        reports to Hermes as a retryable fatal error; a `disconnect` ends it at once.

        Raises:
            TimeoutError: Hermes was not ready within ``hermes_adapter.ready_timeout``.
        """
        limit = self.settings.ready_timeout if self.settings else 0.0
        deadline = asyncio.get_running_loop().time() + limit
        while not self._closing:  # a disconnect ends the wait (`_serve` then stops)
            runner = getattr(self, "gateway_runner", None)
            if runner is not None and not _hi.restore_in_progress(runner):
                return
            if asyncio.get_running_loop().time() >= deadline:
                _LOG.warning("Hermes not ready within hermes_adapter.ready_timeout; not connected")
                raise TimeoutError("hermes_adapter.ready_timeout")
            await asyncio.sleep(_READY_POLL_S)

    async def _serve(self, store: CallbackStore) -> None:
        loop = self._sdk
        if loop is None:
            return
        watch: asyncio.Task[None] | None = None
        try:
            await self._hermes_ready()
            if self._closing:
                return
            if self.handler is not None:
                # The first determination of the mode before any intake (09 17.8).
                await self.handler.refresh_detection()
                watch = self.handler.start_job_watch()
            reason = await loop.run()
            if reason.code == 4015:
                _LOG.warning("another process took the consumer over; disconnected")
            elif not self._closing:
                _LOG.warning("adapter loop stopped code=%s", reason.code)
        except Exception as exc:
            _LOG.error("adapter loop failed: %s\n%s", type(exc).__name__, stack_of(exc))
            if not self._closing:
                # Hermes reconnects a platform only after a fatal error it was told about; a
                # loop that ended on a failure (discovery, keys, a defect) would otherwise
                # leave the agent offline until the gateway restarts (09 17.3).
                _hi.base_method(self, "_set_fatal_error")(
                    FATAL_LOOP_FAILED, f"adapter loop failed: {type(exc).__name__}", retryable=True
                )
                # Not awaited here: Hermes' handler calls `disconnect`, which awaits the task
                # that runs this method; it reports once this task has left `_serve`.
                self._fatal_task = asyncio.ensure_future(
                    _hi.base_method(self, "_notify_fatal_error")()
                )
        finally:
            if watch is not None:
                watch.cancel()
            if self.handler is not None and self.handler.cloud is not None:
                await self.handler.cloud.close()
            await store.close()
            self._awaiting_source = False
            self._mark_disconnected()

    async def disconnect(self) -> None:
        """Stop the SDK loop (close ``1000``); the server ends open runs ``interrupted``."""
        self._closing = True
        if self._sdk is not None:
            await self._sdk.stop()
        if self.handler is not None and self.handler.computer is not None:
            await asyncio.to_thread(self.handler.computer.close_all)
        if self._serve_task is not None:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._serve_task
        _PLATFORMS.pop(self.platform_key, None)
        self._awaiting_source = False
        self._mark_disconnected()

    # ---- Runtime -----------------------------------------------------------------------------

    def _event(
        self,
        thread_id: uuid.UUID,
        text: str,
        *,
        user: tuple[str, str] | None = None,
        message_id: str | None = None,
        control: bool = True,
    ) -> MessageEvent:
        """A message of a thread for Hermes.

        ``control`` is True only for the adapter's own commands (``/stop``, ``/new``,
        ``/resume``): a person's text never runs a Hermes command or answers a Hermes prompt by
        itself (09 10.4, 11.5), so it reaches Hermes with ``allow_gateway_control`` off.
        """
        channel, user_id, user_name = self._sources[thread_id]
        if user is not None:
            user_id, user_name = user
        mid = message_id or f"ctl-{uuid.uuid4().hex}"
        if control:
            _remember(self._control_messages, mid, None)
        source = self.build_source(
            chat_id=channel,
            chat_type="thread",
            thread_id=str(thread_id),
            user_id=user_id,
            user_name=user_name,
            message_id=mid,
        )
        return MessageEvent(
            text=text,
            message_type=MessageType.TEXT,
            source=source,
            message_id=mid,
            allow_gateway_control=control,
        )

    @staticmethod
    def _attach(event: MessageEvent, media: tuple[InboundMedia, ...]) -> None:
        """Put cached attachments on a turn's event as Hermes's Discord platform does.

        ``media_text_inlined`` is true for a file whose text the turn's text carries; Hermes's
        note then says its content is included. That note speaks of a text document only for a
        ``text/*`` type, so such a file of another text type (``application/json``) is passed
        as ``text/plain`` (D-FHTAI-1).
        """
        if not media:
            return
        event.media_urls = [m.path for m in media]
        event.media_types = [
            "text/plain"
            if m.text_inlined and not m.media_type.startswith("text/")
            else m.media_type
            for m in media
        ]
        event.media_text_inlined = [m.text_inlined for m in media]
        first = media[0].media_type
        if first.startswith("image/"):
            event.message_type = MessageType.PHOTO
        elif first.startswith("video/"):
            event.message_type = MessageType.VIDEO
        else:
            event.message_type = MessageType.DOCUMENT

    async def _dispatch(self, event: MessageEvent) -> TurnOutcome:
        if self._loop is None:
            return TurnOutcome.FAILED
        future: asyncio.Future[TurnOutcome] = self._loop.create_future()
        self._turns[str(event.message_id)] = future
        key = _hi.base_method(self, "_event_session_key")(event)
        before = _hi.session_tasks(self).get(key)
        try:
            await self.handle_message(event)
            # A Hermes without the accepted flag counts as having dropped the event (fail closed).
            if not _hi.gateway_accepted(event) and not future.done():
                # Hermes dropped the event (busy lane, policy); no completion will come.
                return TurnOutcome.FAILED
            task = _hi.session_tasks(self).get(key)
            if task is not None and task is not before and not future.done():
                # The event's own processing task: Hermes main skips the processing hooks for a
                # sender its allow list refuses, so the task can end without a completion
                # (D-HAM-5).
                await asyncio.wait({future, task}, return_when=asyncio.FIRST_COMPLETED)
                if not future.done():
                    _LOG.info("turn ended without a completion from Hermes (refused sender)")
                    return TurnOutcome.FAILED
            return await self._completion(event, future)
        finally:
            self._turns.pop(str(event.message_id), None)

    async def _completion(
        self, event: MessageEvent, future: asyncio.Future[TurnOutcome]
    ) -> TurnOutcome:
        """Hermes' end of a turn or command, or a failure once Hermes runs nothing for it.

        An event Hermes queued into a busy session or took over by its session authority has
        no processing task of its own. Every ``hermes_adapter.turn_check_interval`` the adapter
        looks whether Hermes still processes the thread's session (its processing task or the
        gateway's running-turn slot); idle at two looks in a row ends the wait as a failed turn
        with a warning. While the state cannot be read the wait goes on.
        """
        interval = self.settings.turn_check_interval if self.settings else 30.0
        thread = _uuid_of(getattr(event.source, "thread_id", None))
        idle_before = False
        while True:
            done, _ = await asyncio.wait({future}, timeout=interval)
            if done:
                return future.result()
            idle = thread is not None and self._session_idle(thread)
            if idle and idle_before:
                _LOG.warning("thread %s: turn ended without a completion from Hermes", thread)
                return TurnOutcome.FAILED
            idle_before = idle

    def _session_idle(self, thread_id: uuid.UUID) -> bool:
        """Whether Hermes surely runs nothing on the thread's session (unknown is not idle)."""
        key = self._session_key(thread_id)
        task = _hi.session_tasks(self).get(key) if key is not None else None
        if task is not None and not task.done():
            return False
        return self.turn_running(thread_id) is False

    def _remember_source(self, turn: TurnRequest) -> None:
        source = (str(turn.channel_id), str(turn.user_id), turn.user_name)
        _remember(self._sources, turn.thread_id, source)

    async def start_turn(self, turn: TurnRequest) -> TurnOutcome:
        """Start a Hermes turn for a run and wait for ``on_processing_complete`` (17.6)."""
        self._remember_source(turn)
        event_id = _event_id(turn)
        _remember(self._turn_messages, event_id, turn.run_id)
        event = self._event(turn.thread_id, turn.user_text, message_id=event_id, control=False)
        side = self._user_side(turn)
        # The rules of a later turn of the run, once a person writes into it (D-HERMES-V1-12).
        rules = side if turn.person else self._user_side(replace(turn, person=True))
        person = rules.instructions
        _remember(self._user_sides, turn.thread_id, (side, turn.context_taken, person))
        if turn.new_session:
            event.text = self._with_bound_skills(turn, event)
        self._attach(event, turn.media)
        event.user_id = str(turn.user_id)
        event.user_name = turn.user_name
        try:
            return await self._dispatch(event)
        finally:
            # Later turns of the run take the rules only: the context leaves the process.
            entry = self._user_sides.get(turn.thread_id)
            if entry is not None and entry[0] is side:
                self._user_sides[turn.thread_id] = (_rules_only(side), True, person)

    def _user_side(self, turn: TurnRequest) -> ComposedUserSide:
        """The turn's user side with the profile's ``channel_prompts`` entry of the thread.

        Hermes' own reader resolves the entry as for Discord: the thread's ID first, then its
        channel's, so every thread of a bound channel inherits the channel's prompt. It joins the
        channel instructions after the operator's (D-FHUSC-2); the context is shortened to
        stay within Hermes' limit for a hook's context as far as leaving parts out allows
        (D-FHUSC-3).
        """
        prompt = resolve_channel_prompt(self._extra(), str(turn.thread_id), str(turn.channel_id))
        limit = hermes_config.hook_context_limit()
        message = turn.person and self._message_tool_on()
        # What the tools of the adapter need the model to know joins the rules of every turn
        # (27 10.6, 28 19.6).
        parts = []
        if self.settings is not None and self.settings.computer is not None:
            parts.append(computer.COMPUTER_INSTRUCTIONS.strip())
        if self.settings is not None and self.settings.cloud_state_dir is not None:
            parts.append(cloud.CLOUD_INSTRUCTIONS.strip())
        if not parts:
            return turn.user_side.compose(prompt or "", limit, message_tool=message)
        extra = "\n\n".join(parts)
        room = None if limit is None else limit - len(extra) - 2
        side = turn.user_side.compose(prompt or "", room, message_tool=message)
        return ComposedUserSide(f"{side.instructions}\n\n{extra}", side.context)

    def _message_tool_on(self) -> bool:
        """Whether Hermes offers ``bothy_message`` to this platform (a profile can disable it)."""
        try:
            return MESSAGE_TOOLSET in self.loaded_toolsets()
        except Exception as exc:  # an unreadable list never stops the turn
            _LOG.warning("toolsets not readable: %s", type(exc).__name__)
            return False

    def _user_side_context(self, thread: uuid.UUID) -> dict[str, str] | None:
        """``pre_llm_call``'s answer: the run's first turn gets the context, each turn the rules."""
        entry = self._user_sides.get(thread)
        if entry is None:
            return None
        side, taken, person = entry
        if taken:
            waits = (
                person != side.instructions
                and self.handler is not None
                and self._ask_loop(self.handler.person_waits, thread)
            )
            return {"context": person if waits else side.instructions}
        self._user_sides[thread] = (_rules_only(side), True, person)
        return {"context": side.first_turn}

    def _with_bound_skills(self, turn: TurnRequest, event: MessageEvent) -> str:
        """The turn's text after the skills ``channel_skill_bindings`` binds to the thread.

        Hermes' own reader resolves the binding as for Discord (the thread's ID first, then its
        channel's), and the skills are loaded as Hermes' gateway auto-loads a Discord channel's
        skills: each one with Hermes' own payload and note, before the person's text, once at the
        start of the thread's session. The adapter loads them itself instead of setting the
        event's ``auto_skill``, because Hermes' check for a new session never holds for a turn of
        this platform: its admission registers the session's route before the turn touches it
        (docs/decisions.d/FEAT-hermes-channel-skills.md).
        """
        _build_skill_message = _hi.resolve("agent.skill_commands:_build_skill_message")
        _load_skill_payload = _hi.resolve("agent.skill_commands:_load_skill_payload")
        get_disabled_skill_names = _hi.resolve("agent.skill_utils:get_disabled_skill_names")

        names = resolve_channel_skills(self._extra(), str(turn.thread_id), str(turn.channel_id))
        # The load runs before Hermes sets the turn's session platform, so its loader cannot
        # apply ``skills.platform_disabled`` of this platform itself: the adapter does.
        disabled = get_disabled_skill_names(platform=self.platform_key) if names else set()
        parts: list[str] = []
        task = _hi.base_method(self, "_event_session_key")(event)
        for name in names or ():
            if name in disabled:
                _LOG.warning("bound skill disabled on this platform: %s", name)
                continue
            try:
                loaded = _load_skill_payload(name, task_id=task)
            except Exception as exc:  # an unreadable skill is skipped like a missing one
                _LOG.warning("bound skill not readable: %s", type(exc).__name__)
                loaded = None
            if not loaded:
                _LOG.warning("bound skill not found: %s", name)
                continue
            skill, skill_dir, display = loaded
            if str(skill.get("name") or display) in disabled:
                _LOG.warning("bound skill disabled on this platform: %s", name)
                continue
            part = _build_skill_message(
                skill,
                skill_dir,
                f'[IMPORTANT: The "{display}" skill is auto-loaded. '
                "Follow its instructions for this session.]",
            )
            if part:
                parts.append(part)
        return "\n\n".join([*parts, event.text]) if parts else event.text

    def _extra(self) -> dict[str, Any]:
        """The platform section's ``extra`` as Hermes handed it to the adapter."""
        return self._platform_extra

    async def steer(self, thread_id: uuid.UUID, text: str, message_id: uuid.UUID) -> None:
        """Pass a follow-up into the running turn as busy input (17.5)."""
        if thread_id not in self._sources:
            return
        run = self.handler.active_run(thread_id) if self.handler is not None else None
        _remember(self._turn_messages, str(message_id), run)
        await self.handle_message(
            self._event(thread_id, text, message_id=str(message_id), control=False)
        )

    def drop_steer(self, thread_id: uuid.UUID) -> None:
        """Empty the steer buffer of the thread's idle agent: its next turn would read it (17.5)."""
        source = self._thread_source(thread_id)
        if self.gateway_runner is None or source is None:
            return
        try:
            _hi.drop_steer(self.gateway_runner, source)
        except Exception as exc:  # the follow-up gets its turn in any case
            _LOG.warning("thread %s: steer not taken back: %s", thread_id, type(exc).__name__)

    async def interrupt(self, thread_id: uuid.UUID) -> None:
        """``/stop`` through ``handle_message`` (17.10 ``interrupt_outcome``)."""
        if thread_id not in self._sources:
            return
        await self._control_command(thread_id, "/stop", wait=False)

    async def _control_command(
        self,
        thread_id: uuid.UUID,
        text: str,
        *,
        user: tuple[str, str] | None = None,
        wait: bool = True,
    ) -> TurnOutcome:
        self._control[thread_id] = self._control.get(thread_id, 0) + 1
        try:
            # Every Hermes command goes out from the adapter's control sender, the slash-command
            # admin the installer lists (09 17.4); the server checked the action before.
            event = self._event(thread_id, text, user=user or (CONTROL_SENDER, "adapter"))
            if not wait:
                await self.handle_message(event)
                return TurnOutcome.COMPLETED
            outcome = await self._dispatch(event)
            await self._command_settled(event)
            while self._confirms:
                await asyncio.gather(*list(self._confirms), return_exceptions=True)
            return outcome
        finally:
            self._control[thread_id] -= 1
            if self._control[thread_id] <= 0:
                del self._control[thread_id]

    async def _command_settled(self, event: MessageEvent) -> None:
        """Wait until Hermes has finished processing a command, not only reported it.

        Hermes v0.22 calls `on_processing_complete` of a command before its processing task
        ends; a turn sent in that gap on the same session key runs but never completes
        (measured after ``/resume``, 09 17.4). The wait lasts at most
        ``hermes_adapter.turn_check_interval`` and then goes on with a warning.
        """
        task = _hi.session_tasks(self).get(_hi.base_method(self, "_event_session_key")(event))
        if task is not None and not task.done() and task is not asyncio.current_task():
            interval = self.settings.turn_check_interval if self.settings else 30.0
            done, _ = await asyncio.wait({task}, timeout=interval)
            if not done:
                _LOG.warning("command still processed after hermes_adapter.turn_check_interval")

    async def resolve_callback(
        self, card: OpenCard, custom_id: str, values: Mapping[str, Any]
    ) -> str | None:
        """Resolve a card's Hermes callback with Hermes's own resolvers (17.3)."""
        label = cards.chosen_label(card, custom_id, values)
        if label is None:
            return None
        request = card.request
        if request.kind is CardKind.CLARIFY:
            return label if resolve_gateway_clarify(request.hermes_id, label) else None
        if request.kind is CardKind.APPROVAL:
            # Without the ID Hermes would answer the oldest pending approval of the session.
            count = resolve_gateway_approval(
                request.session_key, label, request_id=request.request_id
            )
            return label if count else None
        await slash_confirm.resolve(request.session_key, request.hermes_id, label)
        return label

    async def answer_card(self, card: OpenCard, text: str) -> str | None:
        """A typed answer to an open card: the clarify gets the text, other prompts are refused."""
        request = card.request
        if request.kind is CardKind.CLARIFY:
            return text if resolve_gateway_clarify(request.hermes_id, text) else None
        if request.kind is CardKind.APPROVAL:
            count = resolve_gateway_approval(
                request.session_key, "deny", request_id=request.request_id
            )
            return "deny" if count else None
        await slash_confirm.resolve(request.session_key, request.hermes_id, "cancel")
        return "cancel"

    def card_waits(self, card: OpenCard) -> bool:
        """Whether Hermes still waits for the card's answer (its prompts end by themselves)."""
        request = card.request
        if request.kind is CardKind.APPROVAL and request.request_id:
            if has_pending_request is not None:
                return has_pending_request(request.session_key, request.request_id)
        elif request.kind is CardKind.CLARIFY and get_pending is not None:
            return get_pending(request.hermes_id) is not None
        return True

    async def switch_session(
        self, turn: TurnRequest, mode: str, external_session_ref: str | None
    ) -> SessionSwitch:
        """``/new`` (with its confirmation) and, for ``bind``, ``/resume <id> --all`` (17.4)."""
        self._remember_source(turn)
        thread_id = turn.thread_id
        if self._sessions.get(thread_id) is not None:
            await self._control_command(thread_id, "/new")
        if mode != "bind" or not external_session_ref:
            return SessionSwitch.NEW
        holder = self._ran_here.get(external_session_ref)
        if holder is not None and holder != thread_id:
            # Hermes v0.22.5 keeps the session on the other thread's route, and a8b0bc moves it,
            # but the other thread's next /new ends it there: fail open with the new session on
            # every version (9.5, D-HERMES-MAIN-4).
            _LOG.info("bind refused: the session is live in another thread until a restart")
            return SessionSwitch.NEW
        if not _session_known(external_session_ref):
            # Hermes keeps the new session for an unknown ID: say so before the turn, so the
            # turn loads the channel's bound skills like any new session (9.5).
            _LOG.info("bind refused: the session is not in Hermes's store")
            return SessionSwitch.NEW
        await self._control_command(thread_id, f"/resume {external_session_ref} --all")
        return SessionSwitch.BOUND

    async def run_command(self, command: CommandRequest) -> list[str]:
        """A control command in the thread's session; returns Hermes' reply texts (09 10.4).

        It goes out from the control sender like ``/new`` (17.4). Hermes answers a command for
        an idle session through its normal processing (the adapter waits for its end) and one
        for a busy session inline, before ``handle_message`` returns; either way the reply comes
        through ``send`` with the command's message as ``reply_to`` and is collected here.
        """
        thread_id = command.thread_id
        if thread_id not in self._sources:
            source = (str(command.channel_id), str(command.user_id), command.user_name)
            _remember(self._sources, thread_id, source)
        message_id = f"ctl-{uuid.uuid4().hex}"
        replies: list[str] = []
        self._replies[message_id] = replies
        own: tuple[list[str], set[asyncio.Task[Any]]] = (replies, set())
        if command.confirm:
            self._confirming[thread_id] = own
        try:
            event = self._event(
                thread_id, command.text, user=(CONTROL_SENDER, "adapter"), message_id=message_id
            )
            await self._dispatch(event)
            if _hi.gateway_accepted(event):
                await self._command_settled(event)
            while own[1]:
                # Only this command's confirmations; ``wait`` cancels none of them when the
                # caller is cancelled.
                await asyncio.wait(set(own[1]))
        finally:
            if command.confirm and self._confirming.get(thread_id) is own:
                del self._confirming[thread_id]
            self._replies.pop(message_id, None)
            for key in [k for k in self._reply_ids if k.startswith(f"{message_id}-")]:
                del self._reply_ids[key]
        return list(replies)

    def skill_commands(self) -> Mapping[str, str]:
        """Hermes' skill commands for this platform, without the skills it disables here."""
        get_skill_commands = _hi.resolve("agent.skill_commands:get_skill_commands")
        get_disabled_skill_names = _hi.resolve("agent.skill_utils:get_disabled_skill_names")

        disabled = get_disabled_skill_names(platform=self.platform_key)
        found: dict[str, str] = {}
        for key, info in get_skill_commands().items():
            if str(info.get("name", "")) in disabled:
                continue
            found[str(key).lstrip("/")] = str(info.get("description") or "")
        return found

    def skill_text(self, name: str, text: str) -> str | None:
        """Hermes' own turn text for a skill command, as its gateway builds it for ``/<skill>``."""
        # A function of Hermes, importable only inside Hermes.
        build_skill_invocation_message = _hi.resolve(
            "agent.skill_commands:build_skill_invocation_message"
        )

        if name not in self.skill_commands():
            return None
        message: str | None = build_skill_invocation_message(f"/{name}", text)
        return message

    def current_session(self, thread_id: uuid.UUID) -> str | None:
        """The session ID Hermes last reported for the thread (hooks)."""
        return self._sessions.get(thread_id)

    def session_parent(self, thread_id: uuid.UUID) -> str | None:
        """The parent session of the thread's current session (a compression chain)."""
        return self._parents.get(thread_id)

    def visible_text(self, text: str) -> str | None:
        """`Runtime.visible_text` with Hermes' own functions."""
        return _hi.visible_text(text)

    def silence_notice(self, text: str) -> bool:
        """`Runtime.silence_notice` with Hermes' own text."""
        return _hi.is_silence_notice(text)

    def session_title(self, thread_id: uuid.UUID) -> str | None:
        """The title of the thread's session from Hermes's session store, if it has one."""
        session_id = self._sessions.get(thread_id)
        if session_id is None:
            return None
        try:
            title = _stored_session(session_id, title_only=True)[1]
        except Exception as exc:  # no title is a valid answer
            _LOG.info("session title not readable: %s", type(exc).__name__)
            return None
        return title

    def resolved_credential(self) -> ResolvedCredential:
        """The credential kind of the next turn (17.8), never its value."""
        with hermes_config.profile_scope(self._home):
            return hermes_config.resolved_credential()

    def loaded_toolsets(self) -> frozenset[str]:
        """The toolsets Hermes enables for this platform."""
        with hermes_config.profile_scope(self._home):
            return hermes_config.enabled_toolsets(self.platform_key)

    def voice_input(self) -> bool:
        """Whether Hermes's speech to text is on and finds a provider (09 2.2, 13)."""
        with hermes_config.profile_scope(self._home):
            config = _load_stt_config()
            return is_stt_enabled(config) and _get_provider(config) != "none"

    def busy_input_mode(self) -> str:
        """Hermes's ``display.busy_input_mode``, read at connect outside a turn (D-HERMES-V1-7)."""
        with hermes_config.profile_scope(self._home):
            return hermes_config.busy_input_mode()

    async def transcribe(self, data: bytes, name: str, mime_type: str) -> Transcription:
        """Transcribe audio as Hermes does on its other platforms (09 13, 17.6).

        The audio goes into Hermes's audio cache of the profile and through the gateway's own
        ``_enrich_message_with_transcription``: the configured provider with the local fallback,
        and without a transcript the note Hermes writes on every platform.
        """
        runner = getattr(self, "gateway_runner", None)
        if runner is None:
            return Transcription(None)
        ext = audio_cache_ext(name, mime_type)
        # Hermes reads the provider's key with get_secret (D-HERMES-V1-7).
        with hermes_config.profile_scope(self._home):
            path = await cache_audio_from_bytes_async(data, ext)
            text, transcripts = await _hi.transcribe(runner, [path])
        if transcripts:
            return Transcription(str(transcripts[0]))
        return Transcription(None, str(text or ""))

    def media_limit(self) -> int:
        """Hermes's limit for incoming media (``gateway.max_inbound_media_bytes``, ``0``: none)."""
        with hermes_config.profile_scope(self._home):
            return max(0, int(get_inbound_media_max_bytes()))

    async def cache_media(self, data: bytes, name: str, mime_type: str) -> InboundMedia | None:
        """Cache an attachment as Hermes's platforms do (``cache_media_bytes_async``, 17.6).

        Images go into the image cache (``None`` when the bytes are no image), video and other
        files into theirs; the MIME type is the one Hermes records for the file.
        """
        with hermes_config.profile_scope(self._home):
            cached = await cache_media_bytes_async(data, filename=name, mime_type=mime_type)
        if cached is None:
            return None
        return InboundMedia(str(cached.path), str(cached.media_type))

    def _thread_source(self, thread_id: uuid.UUID) -> Any:
        """Hermes' session source of a thread a turn of this process ran in (17.4), or ``None``."""
        source = self._sources.get(thread_id)
        if source is None:
            return None
        channel, user_id, user_name = source
        return self.build_source(
            chat_id=channel,
            chat_type="thread",
            thread_id=str(thread_id),
            user_id=user_id,
            user_name=user_name,
        )

    def _session_key(self, thread_id: uuid.UUID) -> str | None:
        """Hermes' session key of a thread a turn of this process ran in (17.4), else ``None``."""
        source = self._thread_source(thread_id)
        if source is None:
            return None
        event = MessageEvent(text="", message_type=MessageType.TEXT, source=source)
        return str(_hi.base_method(self, "_event_session_key")(event))

    async def session_free(self, thread_id: uuid.UUID) -> None:
        """Wait until no processing of Hermes runs on the thread's session (17.6).

        Busy means the platform's processing task of the session or the gateway's running-turn
        slot (`turn_running`), which a turn of the session authority's queue holds without such
        a task; a processing Hermes starts right after another for input it holds is waited
        for as well. Cancelling the caller ends the wait.
        """
        logged = False
        while (busy := self._busy_with(thread_id)) is not False:
            if not logged:
                logged = True
                _LOG.info("thread %s: turn waits for the busy Hermes session", thread_id)
            if busy is True:
                interval = self.settings.background_poll_interval if self.settings else 1.0
                await asyncio.sleep(interval)
            else:
                await asyncio.wait({busy})

    def _busy_with(self, thread_id: uuid.UUID) -> asyncio.Future[Any] | bool:
        """The session's running processing task, True for a taken running-turn slot, else False."""
        key = self._session_key(thread_id)
        task = _hi.session_tasks(self).get(key) if key is not None else None
        if task is not None and not task.done() and task is not asyncio.current_task():
            return task  # type: ignore[no-any-return]
        return bool(self.turn_running(thread_id))

    def turn_running(self, thread_id: uuid.UUID) -> bool | None:
        """Whether a turn of the thread's session runs: the gateway's running-turn slot (17.12).

        The gateway claims the slot before a turn's agent runs and releases it in the turn's
        ``finally``, on every way the turn ends; a turn the session authority's queue starts
        (a result Hermes delivers by itself) holds it as well as one from ``handle_message``.
        The platform's own busy guard (``_active_sessions``) is not used: the authority's turns
        pass it by, and it outlives a turn's ``on_processing_complete``.
        """
        runner = self.gateway_runner
        source = self._thread_source(thread_id)
        if runner is None or source is None:
            return None
        try:
            return _hi.session_running(runner, source)
        except Exception as exc:  # a Hermes without these internals: the hooks alone decide
            _LOG.warning("thread %s: busy state not readable: %s", thread_id, type(exc).__name__)
            return None

    async def background_work(
        self, thread_id: uuid.UUID, since: float
    ) -> tuple[BackgroundTask, ...]:
        """The thread session's delegation units and background processes since ``since``."""
        key = self._session_key(thread_id)
        if key is None:
            return ()
        return await asyncio.to_thread(_read_background, key, since)

    async def cancel_background(self, thread_id: uuid.UUID) -> None:
        """Interrupt the session's delegations and kill its running processes (17.12 point 6)."""
        key = self._session_key(thread_id)
        if key is None:
            return
        await asyncio.to_thread(_cancel_background, key)

    # ---- Hermes callbacks (17.3) --------------------------------------------------------------

    def _thread(self, chat_id: Any, metadata: Mapping[str, Any] | None = None) -> uuid.UUID | None:
        """The thread of a callback: its metadata, else the turn's session variable.

        Without either the callback belongs to no thread (fail closed): a file, card, draft,
        status or edit then fails or is dropped and never lands in another thread's run
        (AUD-PKG-Q20/2). ``chat_id`` names the channel only, never a thread.
        """
        raw = (metadata or {}).get("thread_id") or get_session_env(_THREAD_VAR, "")
        return _uuid_of(raw)

    def _post(self, fn: Any, *args: Any) -> None:
        """Run a handler callback on the adapter's loop (Hermes calls some from its threads)."""
        loop = self._loop
        if loop is None:
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            fn(*args)
        else:
            loop.call_soon_threadsafe(fn, *args)

    @staticmethod
    async def _heard() -> None:
        """Let the hooks Hermes called before a send reach the handler first.

        `_post` queues them on the loop. On a loop that came late, Hermes' stream consumer may
        stand in front of them with the same reply: the send would be judged without it.
        """
        await asyncio.sleep(0)

    async def send(
        self,
        chat_id: str,
        content: str,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        """The answer of a turn, the reply to a control command, or a report without a run.

        * ``reply_to`` names a running control command: the text is collected as its reply.
        * The thread is in one of the adapter's own commands (``/new``, ``/stop``): swallowed.
        * ``reply_to`` names a message this process handed to Hermes: a late command reply
          fails, and a turn's answer becomes a message of the run it belongs to, or fails when
          that run is no longer active. Hermes sends the final answer after it cleared its
          session variable, so a cancelled or aborted turn's answer never becomes a report.
        * The send belongs to a turn of its thread (`_turn_send`): one message of the run, or a
          failure when no run of the thread is active any more (a late answer is never posted).
        * A send of a turn that is progress (marked ``_interim_send``, or text in front of a tool
          call while Hermes' loop goes on) becomes the run's draft and fails, never a message
          (`HermesHandler.on_interim`, D-ADAPTER-INTERIM-1).
        * Anything else is a report of the agent (09 14): a cron job, a send into another
          channel or thread, or the answer of a turn Hermes ran while no run was open. The
          result of background work a run holds is no report but a turn of that run (17.12).
        """
        if reply_to is not None and reply_to in self._replies:
            replies = self._replies[reply_to]
            replies.append(content)
            key = f"{reply_to}-{len(replies)}"
            self._reply_ids[key] = (replies, len(replies) - 1)
            return SendResult(success=True, message_id=key)
        meta_thread = _uuid_of((metadata or {}).get("thread_id"))
        env_thread = _uuid_of(get_session_env(_THREAD_VAR, ""))
        thread = meta_thread or env_thread
        if thread is not None and thread in self._control:
            return SendResult(success=True, message_id=f"ctl-{uuid.uuid4().hex}")
        if self.handler is None:
            return SendResult(success=False, error="the adapter is not connected")
        if await self.handler.recovered_duplicate(thread, content):
            # A copy from Hermes' delivery ledger of an answer the adapter took over: delivered
            # by the outbox or ended with its run, never a second message (09 17.3).
            _LOG.info("thread %s: recovered reply not posted again", thread)
            return SendResult(success=True, message_id=None)
        if reply_to is not None and reply_to in self._control_messages:
            return SendResult(success=False, error="the command has ended")
        job_id = (metadata or {}).get("job_id")
        if job_id and reply_to is None:
            # A cron job of Hermes' scheduler: never a turn's answer, always collected (17.9).
            return await self._report(chat_id, metadata, content, str(job_id))
        await self._heard()
        interim = bool((metadata or {}).get("_interim_send"))
        # Hermes' edit transport sends a preview it edits up to the final text (D-TCA-8).
        preview = bool((metadata or {}).get("expect_edits"))
        quoted = _message_of(reply_to)
        if reply_to is not None and reply_to in self._turn_messages:
            run = self._turn_messages[reply_to]
            if thread is None or run is None or self.handler.active_run(thread) != run:
                return SendResult(success=False, error="no active run in this thread")
            if self.handler.on_interim(thread, content, marked=interim):
                return SendResult(success=False, error=_INTERIM)
            message_id = await self.handler.on_answer(thread, content, quoted, preview=preview)
            if message_id is None:
                return SendResult(success=False, error="no active run in this thread")
            return SendResult(success=True, message_id=message_id)
        if thread is not None and self._turn_send(str(chat_id), thread, env_thread):
            if self.handler.on_interim(thread, content, marked=interim):
                return SendResult(success=False, error=_INTERIM)
            message_id = await self.handler.on_answer(thread, content, quoted, preview=preview)
            if message_id is None:
                return SendResult(success=False, error=_NO_RUN)
            return SendResult(success=True, message_id=message_id)
        return await self._report(chat_id, metadata, content)

    async def _report(
        self,
        chat_id: str,
        metadata: Mapping[str, Any] | None,
        content: str,
        job_id: str | None = None,
    ) -> SendResult:
        """A send outside a turn as a report of the agent (09 14, 17.9)."""
        handler = self.handler
        if handler is None:
            return SendResult(success=False, error="the adapter is not connected")
        raw_thread = (metadata or {}).get("thread_id")
        try:
            posted = await handler.on_report(
                str(chat_id), str(raw_thread) if raw_thread else None, content, job_id
            )
        except ReportError as exc:
            return SendResult(success=False, error=str(exc))
        except Exception as exc:  # the server was not reachable after the client's retries
            _LOG.warning("report not sent: %s", type(exc).__name__)
            return SendResult(success=False, error="the server was not reachable")
        return SendResult(success=True, message_id=str(posted) if posted else None)

    async def send_or_update_status(
        self,
        chat_id: str,
        status_key: str,
        content: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        """A status line of Hermes' status callback: progress, never a message.

        Hermes routes every status of a turn here instead of ``send`` when the adapter has this
        method: a memory plugin's recall line ("recalled 43 memories"), a lifecycle
        notice, a fallback or compression notice. Posted with ``send`` it became a message of the
        run, mirrored into a team channel and handed to every member as context; now it is the
        run's draft like other progress (D-ADAPTER-INTERIM-1), and outside a run it is dropped
        (FIX-TEAM-CHANNEL-NOISE D-TCN-5).
        """
        thread = _uuid_of((metadata or {}).get("thread_id")) or _uuid_of(
            get_session_env(_THREAD_VAR, "")
        )
        if thread is not None and thread not in self._control and self.handler is not None:
            self.handler.on_interim(thread, content, marked=True)
        return SendResult(success=True, message_id=None)

    def _turn_send(self, chat_id: str, thread: uuid.UUID, env_thread: uuid.UUID | None) -> bool:
        """Whether a send into ``thread`` belongs to a turn of that thread (09 14 versus 17.3).

        Only a thread a turn of this process ran in, in the same channel, qualifies. Inside a
        turn (Hermes' session variable names a thread) only that turn's own thread does; outside
        any turn only a thread whose run is active right now.
        """
        source = self._sources.get(thread)
        if source is None or source[0] != chat_id:
            return False
        if env_thread is not None:
            return env_thread == thread
        return self.handler is not None and self.handler.active_run(thread) is not None

    async def edit_message(
        self, chat_id: str, message_id: str, content: str, *, finalize: bool = False
    ) -> SendResult:
        """An edit of an own answer: buffered until ``finalize`` or the end of the run."""
        collected = self._reply_ids.get(message_id)
        if collected is not None:
            replies, index = collected
            replies[index] = content
            return SendResult(success=True, message_id=message_id)
        thread = self._thread(chat_id)
        if thread is not None and thread in self._control:
            return SendResult(success=True, message_id=message_id)
        await self._heard()
        ok = (
            thread is not None
            and self.handler is not None
            and await self.handler.on_edit(thread, message_id, content, finalize)
        )
        if ok:
            return SendResult(success=True, message_id=message_id)
        return SendResult(success=False, error="not an answer of an active run")

    def supports_draft_streaming(
        self,
        chat_type: str | None = None,
        metadata: dict[str, Any] | None = None,
        chat_id: str | None = None,
    ) -> bool:
        """Drafts fill ``/last_text_excerpt``."""
        return True

    async def send_draft(
        self, chat_id: str, draft_id: int, content: str, metadata: dict[str, Any] | None = None
    ) -> SendResult:
        """A cumulative draft of the answer."""
        thread = self._thread(chat_id, metadata)
        if thread is not None and self.handler is not None:
            self.handler.on_draft(thread, content)
        return SendResult(success=True)

    def set_status_text(self, chat_id: str, text: str | None) -> None:
        """A status sentence; Hermes may call it from the agent's thread."""
        thread = self._thread(chat_id)
        if thread is not None and self.handler is not None:
            self._post(self.handler.on_status, thread, text)

    def format_tool_event(
        self, event: Any, *, mode: str = "all", preview_max_len: int = 40
    ) -> str | None:
        """A tool event becomes a run step; ``None`` keeps Hermes from sending a bubble."""
        thread = self._thread(getattr(event, "chat_id", ""))
        preview = str(getattr(event, "preview", "") or getattr(event, "tool_name", "") or "tool")
        call_id = getattr(event, "tool_call_id", None) or getattr(event, "call_id", None)
        done = bool(getattr(event, "completed", False) or getattr(event, "done", False))
        if thread is not None and self.handler is not None:
            self._post(
                self.handler.on_tool_event,
                thread,
                preview[:preview_max_len] if preview_max_len else preview,
                str(call_id) if call_id else None,
                done,
            )
        return None

    async def send_typing(self, chat_id: str, metadata: dict[str, Any] | None = None) -> None:
        """Typing is not shown (09 4.7)."""

    async def stop_typing(self, chat_id: str) -> None:
        """Typing is not shown (09 4.7)."""

    async def on_processing_start(self, event: MessageEvent) -> None:
        """Nothing: the run started with ``startRun`` already."""

    async def on_processing_complete(self, event: MessageEvent, outcome: Any) -> None:
        """The end of a turn or command: resolves the waiting `start_turn`."""
        future = self._turns.get(str(event.message_id))
        if future is not None and not future.done():
            future.set_result(_OUTCOMES.get(outcome, TurnOutcome.FAILED))

    async def get_chat_info(self, chat_id: str) -> dict[str, Any]:
        """A thread of the channel."""
        return {"name": str(chat_id), "type": "thread", "chat_id": str(chat_id)}

    async def send_image(
        self,
        chat_id: str,
        image_url: str,
        caption: str | None = None,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        """An image by web address: sent as the address (the adapter downloads nothing)."""
        text = f"{caption}\n{image_url}" if caption else image_url
        return await self.send(chat_id, text, reply_to=reply_to, metadata=metadata)

    async def _send_file(
        self,
        chat_id: str,
        path: str,
        kind: MediaKind,
        caption: str | None,
        file_name: str | None,
        metadata: Mapping[str, Any] | None,
    ) -> SendResult:
        """A local file of the answer: Hermes's delivery policy, then upload and send (17.3)."""
        thread = self._thread(chat_id, metadata)
        if thread is None or self.handler is None:
            return SendResult(success=False, error=_NO_RUN)
        # Hermes checks a MEDIA path before it calls here; other callers do not, so the policy
        # (a regular file outside the credential and system paths) applies again.
        safe = self.validate_media_delivery_path(str(path))
        if safe is None:
            return SendResult(success=False, error="refused by the media delivery policy")
        sent = await self.handler.on_file(thread, safe, kind, caption, file_name)
        if sent.message_id is None:
            return SendResult(success=False, error=f"file not sent: {sent.error}")
        return SendResult(success=True, message_id=sent.message_id)

    async def send_image_file(
        self,
        chat_id: str,
        image_path: str,
        caption: str | None = None,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> SendResult:
        """A local image as an attachment of the answer."""
        return await self._send_file(chat_id, image_path, MediaKind.IMAGE, caption, None, metadata)

    async def send_document(
        self,
        chat_id: str,
        file_path: str,
        caption: str | None = None,
        file_name: str | None = None,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> SendResult:
        """A file as an attachment of the answer."""
        return await self._send_file(
            chat_id, file_path, MediaKind.DOCUMENT, caption, file_name, metadata
        )

    async def send_voice(
        self,
        chat_id: str,
        audio_path: str,
        caption: str | None = None,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> SendResult:
        """Audio as an attachment of the answer (a text message, 09 17.3)."""
        return await self._send_file(chat_id, audio_path, MediaKind.VOICE, caption, None, metadata)

    async def send_video(
        self,
        chat_id: str,
        video_path: str,
        caption: str | None = None,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> SendResult:
        """A video as an attachment of the answer."""
        return await self._send_file(chat_id, video_path, MediaKind.VIDEO, caption, None, metadata)

    async def _card(
        self, chat_id: str, metadata: Mapping[str, Any] | None, request: CardRequest
    ) -> SendResult:
        thread = self._thread(chat_id, metadata)
        if thread is None or self.handler is None:
            return SendResult(success=False, error=_NO_RUN)
        shown = await self.handler.on_card(thread, request)
        if not shown:
            return SendResult(success=False, error="card not shown")
        return SendResult(success=True, message_id=f"card-{request.hermes_id}")

    async def send_clarify(
        self,
        chat_id: str,
        question: str,
        choices: list[Any] | None,
        clarify_id: str,
        session_key: str,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        """A clarify question as a card (``cl:<id>:<idx>``) that says how long Hermes waits."""
        request = CardRequest(
            CardKind.CLARIFY,
            str(clarify_id),
            str(question),
            tuple(str(c) for c in choices or ()),
            str(session_key),
            expires_after=_clarify_timeout(),
        )
        return await self._card(chat_id, metadata, request)

    def _exec_approval_cmd_budget(self, description: str, smart_denied: bool) -> int:
        """Characters of the command an approval card shows: as many as the message holds.

        Hermes cuts the preview to this budget (3000 by default). A cut preview makes Hermes
        main send the whole command first as progress, which the adapter shows as the run's
        draft, so Hermes offers Deny only (D-HAM-3). The card is one message within
        ``hermes_adapter.max_message_bytes``; a character takes at most four bytes in UTF-8.
        """
        limit = self.settings.max_message_bytes if self.settings else DEFAULT_MAX_MESSAGE_BYTES
        room = limit - len(description.encode("utf-8")) - _EA_CARD_RESERVE
        # Never below Hermes' own budget: a small message limit keeps Hermes' preview as before.
        budget = _hi.base_method(super(), "_exec_approval_cmd_budget")
        hermes: int = budget(description, smart_denied)
        return max(hermes, room // 4)

    async def _send_exec_approval_prompt(self, prompt: ExecApprovalPrompt) -> SendResult:
        """An approval as the card of 09 11.5 (``appr:<id>:<choice>``)."""
        request = CardRequest(
            CardKind.APPROVAL,
            uuid.uuid4().hex,
            str(prompt.text),
            tuple(str(c) for c in prompt.choices),
            str(prompt.session_key),
            request_id=prompt.request_id,
            # ``schedule``, ``schedule_edit`` and ``schedule_batch``; a Hermes before v1.1.0 has
            # no kind and asks for commands only.
            in_turn=str(getattr(prompt, "kind", "command")).startswith("schedule"),
        )
        return await self._card(prompt.chat_id, prompt.metadata, request)

    async def send_slash_confirm(
        self,
        chat_id: str,
        title: str,
        message: str,
        session_key: str,
        confirm_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        """A slash confirmation as a card; the adapter's own ``/new`` is confirmed at once.

        So is an owner's ``/new`` or ``/reset`` typed as a message (17.3 "Session commands").
        """
        thread = self._thread(chat_id, metadata)
        if thread is not None and (thread in self._control or thread in self._confirming):
            # The server already checked the reset (17.3 "Hermes commands"), or proved the
            # owner of a typed session command: answer "once". Hermes returns the confirmed
            # command's reply from the resolver, never through `send`.
            own = self._confirming.get(thread)
            task = asyncio.ensure_future(
                self._confirm_once(str(session_key), str(confirm_id), own[0] if own else None)
            )
            self._confirms.add(task)
            task.add_done_callback(self._confirms.discard)
            if own is not None:
                own[1].add(task)
                task.add_done_callback(own[1].discard)
            return SendResult(success=True, message_id=f"ctl-{confirm_id}")
        request = CardRequest(
            CardKind.SLASH_CONFIRM,
            str(confirm_id),
            str(message),
            (),
            str(session_key),
            str(title),
        )
        return await self._card(chat_id, metadata, request)

    @staticmethod
    async def _confirm_once(session_key: str, confirm_id: str, replies: list[str] | None) -> None:
        """Answer a confirmation "once"; its reply joins the running typed command's replies."""
        result = await slash_confirm.resolve(session_key, confirm_id, "once")
        if replies is not None and isinstance(result, str) and result.strip():
            replies.append(result)

    # ---- hooks -------------------------------------------------------------------------------

    def on_hook(self, name: str, kwargs: Mapping[str, Any]) -> dict[str, str] | None:
        """A plugin hook of this platform (registered by `bothy_hermes_adapter.entry`).

        Returns:
            For ``pre_llm_call`` of a thread with a run: the ``context`` Hermes appends to the
            turn's user text (D-FHUSC-1); for ``pre_tool_call`` of a thread without an open run,
            or while a person waits for an answer: the block that refuses the call (R-AG-44,
            D-HAF-6); else ``None``.
        """
        if name == "pre_tool_call":
            return self._tool_gate(kwargs)
        thread = self._thread("", None)
        if thread is None:
            return None
        if name == "on_session_end":
            # A subagent's loop never reaches this platform (its hooks carry the platform
            # ``subagent``), so every end of this platform's thread is the thread's own turn, also
            # after a compression moved it to a new session ID.
            if self.handler is not None:
                failed = bool(kwargs.get("failed") or kwargs.get("interrupted"))
                self._post(functools.partial(self.handler.on_turn_ended, thread, failed=failed))
            return None
        if name == "pre_llm_call" and self.handler is not None:
            self._post(self.handler.on_turn_started, thread)
        # Hermes put a person's follow-up into the conversation: as a row of the running turn
        # after a tool batch, or as the message of a turn of its own (09 17.3).
        read = {"on_steer_drained": "text", "pre_llm_call": "user_message"}.get(name)
        if read and self.handler is not None:
            taken = str(kwargs.get(read) or "")
            self._post(self.handler.on_text_read, thread, taken)
            if FOLLOWUP_NOTE in taken:
                self._post(self.handler.on_followup_read, thread, name == "pre_llm_call")
        if name == "pre_llm_call":
            session_id = kwargs.get("session_id")
            if session_id:
                self._sessions[thread] = str(session_id)
                _remember(self._ran_here, str(session_id), thread)
                parent = kwargs.get("parent_session_id")
                if parent:
                    self._parents[thread] = str(parent)
                self._post(self._persist_session, thread)
        elif name == "on_session_reset":
            new_id = kwargs.get("new_session_id") or kwargs.get("session_id")
            if new_id:
                self._sessions[thread] = str(new_id)
                self._parents.pop(thread, None)
                self._post(self._persist_session, thread)
        elif name == "post_llm_call" and self.handler is not None:
            final = kwargs.get("assistant_response")
            if isinstance(final, str):
                muted = _hi.reply_muted(str(kwargs.get("session_id") or ""))
                final = "" if muted else _hi.without_silence_marker(final)
                self._post(self.handler.on_final_text, thread, final)
        elif name == "post_api_request" and self.handler is not None:
            count = kwargs.get("assistant_tool_call_count")
            calls = count if isinstance(count, int) and not isinstance(count, bool) else None
            content = getattr(kwargs.get("assistant_message"), "content", None)
            text = _shown(content) if isinstance(content, str) else None
            if not calls and kwargs.get("finish_reason") in ("length", "incomplete"):
                text = None  # a piece: Hermes lets the model go on and sends the whole text
            self._post(self.handler.on_model_reply, thread, calls, text)
            usage = _usage(kwargs)
            if usage is not None:
                self._post(self.handler.on_usage, thread, usage)
        if name == "pre_llm_call":
            return self._user_side_context(thread)
        return None

    def _tool_gate(self, kwargs: Mapping[str, Any]) -> dict[str, str] | None:
        """``pre_tool_call``: refuse a tool call without an open run, or while a person waits.

        Hermes calls the hook from its agent threads, for every tool call of every session of the
        profile; only a session of this platform is judged. A session of this platform whose
        thread cannot be told is refused too (fail closed, 09 17.12 point 7). While a person waits
        for an answer (17.5, D-HAF-6) only the thread's own session is refused, never a
        tool of `_UNGATED`.
        """
        if str(get_session_env(_PLATFORM_VAR, "")) != self.platform_key:
            return None
        thread = _uuid_of(get_session_env(_THREAD_VAR, ""))
        handler = self.handler
        if handler is not None and thread is not None and handler.tool_allowed(thread):
            if (
                kwargs.get("tool_name") not in _UNGATED
                and self._ask_loop(handler.answer_due, thread)
                and self._calling_thread(kwargs) == thread
                and self._refused(handler, thread)
            ):
                _LOG.info("thread %s: tool call refused code=answer_due", thread)
                return {"action": "block", "message": TOOL_UNANSWERED}
            return None
        _LOG.info("thread %s: tool call refused code=no_active_run", thread)
        return {"action": "block", "message": TOOL_REFUSED}

    def computer_tool(self, name: str, args: Mapping[str, Any], kwargs: Mapping[str, Any]) -> Any:
        """Run a computer tool for the calling session (27 10.6); Hermes' agent thread calls it.

        The call belongs to a run only when it comes from this platform's session of a thread
        (the session variables of the turn, as `_tool_gate` reads them), its ``session_id`` is
        the thread's own Hermes session (so a subagent, a cron job or another platform's session
        never acts) and the thread has an open run; the server then decides SR13 for that run.

        Args:
            name: The tool of ``bothy-computer-mcp`` (without the Hermes prefix).
            args: The tool's arguments.
            kwargs: Hermes' context arguments of the call (``session_id`` among them).

        Returns:
            Hermes' tool result, or the text of ``not_owner_run``.
        """
        handler = self.handler
        tools = handler.computer if handler is not None else None
        if handler is None or tools is None:
            return computer.NOT_OWNER_RUN
        thread = self._calling_thread(kwargs)
        if thread is None:
            return computer.NOT_OWNER_RUN
        bound = handler.computer_binding(thread)
        if bound is None:
            _LOG.info("thread %s: computer tool refused code=no_active_run", thread)
            return computer.NOT_OWNER_RUN
        run_id, binding = bound
        return tools.call(run_id, binding, name, args)

    def cloud_tool(self, name: str, args: Mapping[str, Any], kwargs: Mapping[str, Any]) -> str:
        """Run a tool for cloud agents for the calling session (28 19.6), as `computer_tool`.

        Args:
            name: The tool without the Hermes prefix.
            args: The tool's arguments.
            kwargs: Hermes' context arguments of the call (``session_id`` among them).

        Returns:
            The text for the model.
        """
        handler = self.handler
        tools = handler.cloud if handler is not None else None
        if handler is None or tools is None:
            return cloud.NOT_OWNER_RUN
        thread = self._calling_thread(kwargs)
        caller = handler.cloud_caller(thread)
        if caller is None:
            _LOG.info("thread %s: cloud tool refused", thread)
            return cloud.NOT_OWNER_RUN
        return tools.call(caller, name, args)

    def _ask_loop(self, fn: Callable[[uuid.UUID], bool], thread: uuid.UUID) -> bool:
        """Ask the handler on the adapter's loop, from Hermes' agent thread.

        The loop takes the question after every hook that came before (`_post`), so the answer
        knows them all. A loop that does not answer in time counts as "no": the tool gate refuses
        nothing, and the turn gets the rules of a run no person waits for.
        """
        answer: concurrent.futures.Future[bool] = concurrent.futures.Future()

        def ask() -> None:
            if answer.set_running_or_notify_cancel():
                try:
                    answer.set_result(fn(thread))
                except Exception as exc:  # raised again in the agent thread
                    answer.set_exception(exc)

        try:
            self._post(ask)
            return answer.result(_LOOP_SECONDS)
        except Exception as exc:  # the loop is closed or busy
            answer.cancel()
            _LOG.warning("thread %s: handler not asked: %s", thread, type(exc).__name__)
            return False

    def _refused(self, handler: HermesHandler, thread: uuid.UUID) -> bool:
        """`HermesHandler.refuse_tool` from Hermes' agent thread, as `_ask_loop`."""
        loop = self._loop
        if loop is None:
            return False
        asked = asyncio.run_coroutine_threadsafe(handler.refuse_tool(thread), loop)
        try:
            return asked.result(_REFUSAL_SECONDS)
        except Exception as exc:
            asked.cancel()
            _LOG.warning("thread %s: gate not asked: %s", thread, type(exc).__name__)
            return False

    def message_tool(self, args: Mapping[str, Any], kwargs: Mapping[str, Any]) -> str:
        """Run ``bothy_message`` for the calling session (17.5), as `computer_tool`.

        Args:
            args: The tool's arguments.
            kwargs: Hermes' context arguments of the call (``session_id`` among them).

        Returns:
            The text for the model.
        """
        handler, loop = self.handler, self._loop
        thread = self._calling_thread(kwargs)
        if handler is None or loop is None or thread is None:
            return MESSAGE_NO_RUN
        text = args.get("text")
        sending = asyncio.run_coroutine_threadsafe(
            handler.on_message(thread, text if isinstance(text, str) else ""), loop
        )
        try:
            return sending.result(_MESSAGE_SECONDS)
        except Exception as exc:
            if not sending.done():
                return MESSAGE_PENDING
            _LOG.warning("thread %s: message not sent: %s", thread, type(exc).__name__)
            return MESSAGE_FAILED

    def _calling_thread(self, kwargs: Mapping[str, Any]) -> uuid.UUID | None:
        """The thread whose own Hermes session makes a tool call; ``None`` for any other caller.

        A subagent, a cron job and a session of another platform are such others.
        """
        if str(get_session_env(_PLATFORM_VAR, "")) != self.platform_key:
            return None
        thread = _uuid_of(get_session_env(_THREAD_VAR, ""))
        session_id = str(kwargs.get("session_id") or "")
        recorded = self._sessions.get(thread) if thread is not None else None
        # A compression in the middle of the turn moves the thread's session on (no hook tells
        # it); a subagent's session is never on that chain.
        moved = recorded is not None and session_id not in ("", recorded)
        if moved and thread is not None and _compression_tip(str(recorded)) == session_id:
            self._sessions[thread] = session_id
            recorded = session_id
            self._post(self._persist_session, thread)
        if thread is None or not session_id or recorded != session_id:
            _LOG.info("thread %s: tool call refused code=not_own_session", thread)
            return None
        return thread

    def _persist_session(self, thread: uuid.UUID) -> None:
        """Keep the thread's session across restarts (09 9.1): a new process must know it."""
        store, session_id = self._store, self._sessions.get(thread)
        if store is None or session_id is None:
            return
        task = asyncio.ensure_future(
            self._put_session(store, thread, session_id, self._parents.get(thread))
        )
        self._confirms.add(task)
        task.add_done_callback(self._confirms.discard)

    async def _put_session(
        self, store: CallbackStore, thread: uuid.UUID, session_id: str, parent: str | None
    ) -> None:
        """Write the thread's session; the threads past the retention leave the maps too."""
        for gone in await store.put_session(thread, session_id, parent):
            self._sessions.pop(gone, None)
            self._parents.pop(gone, None)


_KNOWN_MESSAGES = 4096


def hermes_internals_missing(runner_type: Any, adapter: Any) -> list[str]:
    """The Hermes internals the adapter uses that this Hermes lacks (09 17.1).

    Args:
        runner_type: The class of the gateway runner (``None`` without a runner).
        adapter: The platform adapter (for the processing tasks Hermes keeps per session).

    Returns:
        The missing names, empty when every one exists.
    """
    missing = _hi.connect_missing(runner_type, adapter)
    if hermes_config.owner_scope_missing():  # never a silent files-only scope (D-HERMES-V1-8)
        missing.append("tui_gateway.launch_profile_policy.owner_secret_scope")
    return missing


def _rules_only(side: ComposedUserSide) -> ComposedUserSide:
    """The user side without its context: the format rules and channel instructions only."""
    return ComposedUserSide(side.instructions, "")


def _remember(known: dict[Any, Any], key: Any, value: Any) -> None:
    """Keep ``key`` in an insertion-ordered map of at most `_KNOWN_MESSAGES` entries."""
    known.pop(key, None)
    known[key] = value
    while len(known) > _KNOWN_MESSAGES:
        del known[next(iter(known))]


def _event_id(turn: TurnRequest) -> str:
    """The message ID Hermes gets for a turn: the message's, for a retry with the run's in front.

    Hermes admits an ID once per session. A retried run has the message of the run before (09
    5.7) and is a turn of its own, so the message's ID alone would make Hermes drop it as a
    redelivery. Every other turn keeps the plain ID: a follow-up Hermes still holds from the run
    before must not run again in the follow-on run (FIX-hermes-retry-turn).
    """
    return f"{turn.run_id}:{turn.message_id}" if turn.retry else str(turn.message_id)


def _message_of(reply_to: str | None) -> str | None:
    """The message a ``send`` replies to: the message part of an `_event_id`, else unchanged."""
    return None if reply_to is None else reply_to.rpartition(":")[2]


def _uuid_of(raw: Any) -> uuid.UUID | None:
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


def _usage(kwargs: Mapping[str, Any]) -> Usage | None:
    summary = kwargs.get("usage")
    if not isinstance(summary, Mapping):
        return None

    def number(*names: str) -> int:
        for name in names:
            value = summary.get(name)
            if isinstance(value, int | float) and not isinstance(value, bool):
                return int(value)
        return 0

    # Hermes names the granted duration per written token as pairs, ``(("5m", n), ("1h", n))``;
    # an unstated one counts as 5 minutes (10 12.3).
    written = number("cache_write_tokens", "cache_creation_input_tokens")
    by_ttl = summary.get("cache_write_by_ttl")
    hour = min(written, sum(n for ttl, n in by_ttl or () if ttl == "1h"))
    provider = str(kwargs.get("provider") or "unknown")
    model = str(kwargs.get("response_model") or kwargs.get("model") or "unknown")
    return Usage(
        provider=provider,
        model=model,
        tokens_in=number("input_tokens", "prompt_tokens"),
        tokens_out=number("output_tokens", "completion_tokens"),
        tokens_cache_read=number("cache_read_tokens", "cache_read_input_tokens"),
        tokens_cache_write=written - hour,
        tokens_cache_write_1h=hour,
    )


def _read_background(session_key: str, since: float) -> tuple[BackgroundTask, ...]:
    """Hermes' registries: the session's delegation units and processes started since ``since``.

    A unit is open while it is live or while its result turn is not admitted yet (the durable
    ``delivery_state`` ``pending``); a process while it runs (09 17.12 point 1).
    """
    found: list[BackgroundTask] = []
    for record in list_async_delegations():
        if str(record.get("session_key") or "") != session_key:
            continue
        if float(record.get("dispatched_at") or 0.0) < since:
            continue
        delegation_id = str(record.get("delegation_id") or "")
        status = str(record.get("status") or "")
        if status in _LIVE_DELEGATION:
            state, is_open = "running", True
        else:
            state = _ENDED_DELEGATION.get(status, "failed")
            durable = get_durable_delegation(delegation_id)
            is_open = durable is not None and durable.get("delivery_state") == "pending"
        found.append(
            BackgroundTask(
                f"delegation:{delegation_id}",
                BackgroundKind.SUBAGENT,
                str(record.get("goal") or ""),
                state,
                is_open,
            )
        )
    for entry in process_registry.list_sessions(session_key=session_key):
        process_id = str(entry.get("session_id") or "")
        process = process_registry.get(process_id)
        if process is None or float(process.started_at) < since:
            continue
        running = entry.get("status") == "running"
        state = "running" if running else "completed" if entry.get("exit_code") == 0 else "failed"
        found.append(
            BackgroundTask(
                f"process:{process_id}",
                BackgroundKind.JOB,
                str(entry.get("command") or ""),
                state,
                running,
            )
        )
    return tuple(found)


def _cancel_background(session_key: str) -> None:
    """Interrupt the session's live delegation units and kill its running processes.

    A killed process's output is consumed, so Hermes starts no turn for it; an interrupted unit
    reports itself in a turn that has no run (09 17.12 points 6 and 7).
    """
    interrupted = interrupt_for_session(session_key=session_key, reason="run_stopped")
    killed = 0
    for entry in process_registry.list_sessions(session_key=session_key):
        if entry.get("status") == "running":
            process_registry.kill_process(str(entry.get("session_id") or ""))
            killed += 1
    if interrupted or killed:
        _LOG.info("background work stopped: delegations=%s processes=%s", interrupted, killed)


def _state_dir(platform_key: str) -> Path:
    """``<profile home>/<platform key>`` with mode ``0700`` (the SDK's ``state_dir``)."""
    path = Path(get_hermes_home()) / platform_key
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def computer_enabled(platform_key: str) -> bool:
    """Whether the platform of the key runs with ``hermes_adapter.computer_use`` (27 10.6).

    Args:
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        True while the platform is connected with its computer tools.
    """
    platform = _PLATFORMS.get(platform_key)
    handler = platform.handler if platform is not None else None
    return handler is not None and handler.computer is not None


def dispatch_computer(
    platform_key: str, name: str, args: Mapping[str, Any], kwargs: Mapping[str, Any]
) -> Any:
    """Pass a computer tool call to the platform of the key (`bothy_hermes_adapter.entry`).

    Args:
        platform_key: `hermes_adapter.platform_key`.
        name: The tool of ``bothy-computer-mcp``.
        args: The tool's arguments.
        kwargs: Hermes' context arguments of the call.

    Returns:
        The tool result; ``not_owner_run`` while the platform is not connected.
    """
    platform = _PLATFORMS.get(platform_key)
    if platform is None:
        return computer.NOT_OWNER_RUN
    return platform.computer_tool(name, args, kwargs)


def cloud_enabled(platform_key: str) -> bool:
    """Whether the platform of the key runs with ``hermes_adapter.cloud_state_dir`` (28 19.6).

    Args:
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        True while the platform is connected with its tools for cloud agents.
    """
    platform = _PLATFORMS.get(platform_key)
    handler = platform.handler if platform is not None else None
    return handler is not None and handler.cloud is not None


def dispatch_cloud(
    platform_key: str, name: str, args: Mapping[str, Any], kwargs: Mapping[str, Any]
) -> str:
    """Pass a call of a cloud tool to the platform of the key (`bothy_hermes_adapter.entry`).

    Args:
        platform_key: `hermes_adapter.platform_key`.
        name: The tool without the Hermes prefix.
        args: The tool's arguments.
        kwargs: Hermes' context arguments of the call.

    Returns:
        The text for the model; a refusal while the platform is not connected.
    """
    platform = _PLATFORMS.get(platform_key)
    return cloud.NOT_OWNER_RUN if platform is None else platform.cloud_tool(name, args, kwargs)


def message_enabled(platform_key: str) -> bool:
    """Whether the platform of the key is connected, so ``bothy_message`` can send (09 17.5).

    Args:
        platform_key: `hermes_adapter.platform_key`.

    Returns:
        True in every profile while its platform is connected.
    """
    platform = _PLATFORMS.get(platform_key)
    return platform is not None and platform.handler is not None


def dispatch_message(
    platform_key: str, name: str, args: Mapping[str, Any], kwargs: Mapping[str, Any]
) -> str:
    """Pass a call of ``bothy_message`` to the platform of the key (`bothy_hermes_adapter.entry`).

    Args:
        platform_key: `hermes_adapter.platform_key`.
        name: The tool's name (there is one).
        args: The tool's arguments.
        kwargs: Hermes' context arguments of the call.

    Returns:
        The text for the model; a refusal while the platform is not connected.
    """
    del name
    platform = _PLATFORMS.get(platform_key)
    return MESSAGE_NO_RUN if platform is None else platform.message_tool(args, kwargs)


def dispatch_hook(platform_key: str, name: str, kwargs: Mapping[str, Any]) -> Any:
    """Pass a plugin hook to the platform of the key, if it runs (`bothy_hermes_adapter.entry`).

    Args:
        platform_key: `hermes_adapter.platform_key`.
        name: The hook's name.
        kwargs: The hook's arguments.

    Returns:
        The platform's answer to Hermes (``pre_llm_call``: the turn's user side), or ``None``.
    """
    platform = _PLATFORMS.get(platform_key)
    return platform.on_hook(name, kwargs) if platform is not None else None
