# SPDX-License-Identifier: Apache-2.0
"""The runtime side of the SDK loop for Hermes (09 4.9, 7, 8, 9, 11, 17; Design notes 5 to 14).

`HermesHandler` is the `bothy_sdk.adapter.AgentHandler` of the Hermes adapter. Acceptance,
inbox, ``ack``, allow list, renewal, the start and resume answers, cancel and restart are the
SDK's (M2-29); this module decides what Hermes does:

* `actual_billing` reports the mode from the kind of credential Hermes resolves, determined off
  the event loop (`refresh_detection`, within ``hermes_adapter.mode_check_timeout``) before
  every intake and in `prepare`, so again right before every ``startRun``; `actual_tool_class`
  reports the class of the enabled toolsets. The heartbeat reads the last determination and
  starts the next one.
* `prepare` reads the run context (and the channel configuration when ``settings_version`` is
  newer) and builds the turn's texts; a model command (``trigger_kind = command``) of a Hermes
  skill becomes Hermes' skill invocation with the command's ``input``. It refuses an
  ``interaction`` trigger and every other command, so such a run ends ``failed``
  ``adapter_error`` without a start.
* `execute` handles the session of the thread (09 9.1, 9.5), runs the Hermes turn and ends the
  run: buffered edits first, then the session report, the title and ``finishRun`` with metrics
  and costs. Before the end the run holds the background work its turns started (09 17.12,
  R-AG-44): a step per delegation unit and process until they are done, the turns Hermes starts
  with their results inside the run, a follow-up as a turn of its own; a stop or an early end
  cancels that work. The work includes the external jobs its tool calls registered
  (`bothy_hermes_adapter.jobs`, 17.12 point 8); `sweep_jobs` posts a live job no open run covers
  once, as a message of the agent without a run. `tool_allowed` answers Hermes'
  ``pre_tool_call``: no tool runs in a thread without an open run.
* While a run is open, the stage files its tool calls registered (`bothy_hermes_adapter.stages`,
  17.12 point 9) are read every ``background_poll_interval``; their lines become steps and the
  status line of the run, and the open ones end ``cancelled`` with the run.
* `on_followup` steers a running turn or answers a waiting card; `on_interaction` resolves a
  card's Hermes callback exactly once and answers the interaction. The files of a follow-up
  are loaded like the trigger's once the server checked them and steered as paths (Hermes
  steers text only); audio and a file not ready leave it to the follow-on run
  (FIX-followup-media-steer).
* `on_command` runs a control command (``command.invoked``) of
  `bothy_hermes_adapter.hermes_commands` in the thread's Hermes session and posts Hermes' reply
  as the agent's message without a run (09 10.4); `on_report` posts a message Hermes sends
  without an invocation (a cron job's report) through `bothy_hermes_adapter.reports` (09 14).
* The event methods (``on_status`` to ``on_turn_ended``) take what Hermes reports during a
  turn: live box, answer, edits, cards, usage and the files it sends with its answer (each one
  uploaded and sent as a message with that file attached, 09 17.3).
* Before the turn, the audio attachments of the triggering message without a transcript are
  transcribed with Hermes's own speech to text and the transcripts delivered to the server (09
  13, 17.6); every other attachment of it is loaded and put into Hermes's media cache, so the
  turn gets it as Hermes's own platforms pass one (images to its vision, files as paths), and
  one that cannot be passed on (scan pending or blocked, over Hermes's limit, refused) as a
  note in the person's text.

Logs (logger ``bothy_hermes_adapter``) carry run, thread and event IDs, reasons and codes only.

Examples:
    >>> HermesHandler.__mro__[1].__name__
    'AgentHandler'
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import time
import traceback
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID, uuid4

import httpx
from bothy_sdk.adapter import ActualBilling, AgentHandler, Invocation, StartOptions
from bothy_sdk.client import Client
from bothy_sdk.cloud_desk import Mark
from bothy_sdk.context import is_owner_trigger
from bothy_sdk.errors import ProblemError
from bothy_sdk.generated.api.admin import get_instance
from bothy_sdk.generated.api.agent_runtime import (
    get_served_channel_config,
    report_agent_session,
    respond_to_interaction,
    submit_transcript,
)
from bothy_sdk.generated.api.files import download_file, get_file
from bothy_sdk.generated.api.interactions import update_component
from bothy_sdk.generated.api.messages import get_message, update_message
from bothy_sdk.generated.api.threads import get_thread, set_thread_title
from bothy_sdk.generated.models import (
    AgentChannelConfig,
    AgentSessionReport,
    AgentSessionReportBindFailed,
    BillingEvidence,
    ChannelBehavior,
    ComponentUpdate,
    ComponentUpdateState,
    CostReport,
    InstanceInfo,
    InteractionRespond,
    InteractionRespondState,
    InteractionResponse,
    Message,
    MessageUpdate,
    RunContext,
    RunMetrics,
    Thread,
    ThreadTitlePut,
    ToolClass,
    TranscriptSubmit,
)
from bothy_sdk.generated.types import File, Unset
from bothy_sdk.ids import uuid7
from bothy_sdk.long_answers import send_long_message
from bothy_sdk.outbox import OutboxEntry, OutboxState
from bothy_sdk.runs import RunHandle
from bothy_sdk.sources import Envelope

from bothy_hermes_adapter import cards
from bothy_hermes_adapter.actual_mode import UNKNOWN, ActualMode, determine
from bothy_hermes_adapter.cloud import Caller, Cloud, Work
from bothy_hermes_adapter.computer import Binding, ComputerTools
from bothy_hermes_adapter.config import AdapterSettings
from bothy_hermes_adapter.context_format import (
    BuiltContext,
    build_context,
    command_user_side,
    cut_utf8,
    cut_with_note,
)
from bothy_hermes_adapter.defaults import (
    CLOUD_TOOLSET,
    COMPUTER_TOOLSET,
    FOLLOWUP_NOTE,
    MESSAGE_NO_RUN,
    MESSAGE_TOOL,
    MESSAGE_TOOLSET,
)
from bothy_hermes_adapter.hermes_commands import (
    BUILT_IN,
    COMMAND_CLASSES,
    COMMAND_FAILED,
    INPUT_OPTION,
    command_text,
    option_values,
)
from bothy_hermes_adapter.jobs import JobError, JobRecord, JobRegistry
from bothy_hermes_adapter.live_box import LiveBox
from bothy_hermes_adapter.media import (
    LATER_REASONS,
    NO_TEXT,
    FileRefused,
    audio_to_transcribe,
    file_line,
    files_for_hermes,
    followup_attachments,
    followup_files_final,
    inline_text,
    is_audio,
    is_text_attachment,
    later_note,
    problem_reason,
    read_local_file,
    scan_refusal,
    too_long_note,
    undelivered_note,
    upload,
    with_transcripts,
)
from bothy_hermes_adapter.mirror import MIRROR_READ_ONLY, MirrorMap
from bothy_hermes_adapter.reports import (
    ReportError,
    cron_job,
    direct_send,
    parse_target,
    post_report,
    recovered_reply,
)
from bothy_hermes_adapter.runtime import (
    BackgroundKind,
    BackgroundTask,
    CardKind,
    CardRequest,
    CommandRequest,
    FileSent,
    InboundMedia,
    MediaKind,
    OpenCard,
    Runtime,
    SessionSwitch,
    TurnOutcome,
    TurnRequest,
    Usage,
)
from bothy_hermes_adapter.session_commands import (
    NOT_ANSWERED,
    confirmed,
    owner_session_command,
)
from bothy_hermes_adapter.stages import StageCursor, StageRegistry, StageSteps
from bothy_hermes_adapter.store import CallbackStore
from bothy_hermes_adapter.team import (
    NOTICE_MARK,
    Speaker,
    TeamFacts,
    followup_speaker,
    input_speaker,
    is_silent_reply,
    team_facts,
    team_lines,
    team_reply,
)
from bothy_hermes_adapter.tool_class import classify

__all__ = [
    "DEFAULT_CURRENCY",
    "EXTERNAL_JOB_STEP",
    "JOB_WITHOUT_RUN",
    "MESSAGE_EMPTY",
    "MESSAGE_FAILED",
    "MESSAGE_PENDING",
    "MESSAGE_REPEATED",
    "MESSAGE_SENT",
    "TOOL_REFUSED",
    "TOOL_UNANSWERED",
    "BusyMode",
    "HermesHandler",
    "PrepareRefused",
    "stack_of",
]

_LOG = logging.getLogger("bothy_hermes_adapter")

DEFAULT_CURRENCY: Final = "USD"
"""Currency of costs when Hermes's usage report states none: the currency of the prices the
pinned version ships (docs/DECISIONS.md D-M2-33-7)."""

_STOP_STATUSES: Final = frozenset({403, 409, 412})
_PREVIEW: Final = "preview-"
_CURSOR: Final = "\u2589"

TOOL_REFUSED: Final = (
    "Refused by the chat platform: no run is open in this chat, so no tool may run now and "
    "nothing was done. Answer in text only; the person can ask again."
)
"""The message of a tool call refused outside a run (09 17.12 point 7, R-AG-44); Hermes gives
it to the model as the tool's error."""
TOOL_UNANSWERED: Final = (
    "Refused by the chat platform, nothing was done: the person who wrote to you has not received "
    "an answer. Your thinking is not sent. Write the answer now as normal text in front of your "
    f"next tool call (or send it with {MESSAGE_TOOL}), then repeat this call."
)
"""The message of a tool call refused because a person waits for an answer (09 17.5, D-HAF-6)."""
_MAX_REFUSED: Final = 3
"""Model replies whose tool calls are refused for one follow-up; then the gate opens."""
_MAX_RETRY_PAUSE: Final = 30.0
"""The longest pause in seconds between two tries of an answer at the end of a run."""
_FORBIDDEN: Final = 403
_POST_SECONDS: Final = 10.0
"""The longest wait of a tool call for the messages that are on their way to the server."""
MESSAGE_SENT: Final = (
    "Sent. Go on with your work. Do not repeat it in your final reply, which may be one short "
    "closing sentence."
)
MESSAGE_REPEATED: Final = "This message was sent already in this run; it was not sent again."
MESSAGE_EMPTY: Final = "Refused: the message has no text, so nothing was sent."
MESSAGE_PENDING: Final = (
    "The server has not confirmed the message yet; the adapter goes on sending it. Do not send it "
    "again; go on with your work."
)
MESSAGE_FAILED: Final = (
    "The message could not be sent. Try again, or put the text into your final reply."
)
MESSAGE_FILES: Final = (
    "A file or an image does not go with this message: put its MEDIA: tag or its image tag "
    "![alt](url) into your final reply."
)
_STEP_TITLE_MAX: Final = 200
"""Longest title of a background step (the length of a thread title, ``thread.title_max_chars``)."""
_STEP_NAMES: Final = {BackgroundKind.SUBAGENT: "delegate_task", BackgroundKind.JOB: "terminal"}
_ENDED_STATES: Final = frozenset({"completed", "failed", "cancelled"})
EXTERNAL_JOB_STEP: Final = "external_job"
"""Step name of a registered external job (09 17.12 point 8); its kind is ``background_job``."""
_JOB_TASK: Final = "job:"
JOB_WITHOUT_RUN: Final = (
    "A background job runs in this thread without a run: **{title}** (process {pid}, started "
    "{since}, job {job_id}). Its run has ended, for example at a restart of the agent, or it was "
    "started outside a run, so it has no stop button here. The operator of the agent can stop it "
    "on the host with `python <profile home>/plugins/<platform key>/run.py job stop "
    "--profile-home <profile home> --job-id {job_id}`."
)
"""The message that shows a live registered job no open run covers (09 17.12 point 8)."""


# The "@" of a mention by the server's rule (09 3.9.4), inside code too.
_MENTION: Final = re.compile(r"(?<![A-Za-z0-9_@-])@(?=[A-Za-z0-9_-])")

# Thinking a provider returns inside the text; Hermes removes it from what it sends.
_THINKING_TAGS: Final = "think|thinking|reasoning|thought|reasoning_scratchpad"
_THINKING: Final = (
    re.compile(rf"<({_THINKING_TAGS})>.*?</\1>", re.I | re.S),
    re.compile(rf"(?:^|\n)[ \t]*<(?:{_THINKING_TAGS})>.*\Z", re.I | re.S),  # never closed
)


class BusyMode:
    """The values of Hermes's ``busy_input_mode`` (09 17.5)."""

    STEER: Final = "steer"
    QUEUE: Final = "queue"
    INTERRUPT: Final = "interrupt"


class PrepareRefused(Exception):  # noqa: N818 - names the outcome, like the SDK's RuntimeFailure
    """``prepare`` refuses the run; the SDK ends it ``failed`` ``adapter_error`` (Design note 5)."""


@dataclass(eq=False)
class _Said:
    """A text for the person, stored in the outbox or on its way there (D-ADAPTER-INTERIM-3).

    Whoever posts it: Hermes as an ``answer`` (a file too, with its caption), ``bothy_message``
    (``tool``), or the adapter for a person's follow-up (D-HAF-2, D-HAF-7). ``question`` is the
    follow-up it answers (`_Turn.asked` when it was said); with ``settles`` that one waits no more
    once the server has the text. ``state`` is the outbox's: ``None`` before the first attempt
    ended, ``pending`` while nobody knows whether the server has it. ``client_msg_id`` stays, so
    another attempt is never another message; ``key`` is the name Hermes edits an answer under,
    ``code`` the problem code of a refused one. ``barred`` tells that the server said no to the
    last attempt (403) and the outbox keeps the text all the same: no run waits for it.
    ``late`` tells that Hermes had named the turn's final text before, ``past`` that it was still
    on its way when a later Hermes turn began, whose answers it does not cover.
    """

    text: str
    question: int
    tool: bool = False
    answer: bool = False
    settles: bool = True
    late: bool = False
    state: OutboxState | None = None
    client_msg_id: UUID = field(default_factory=uuid7)
    key: str | None = None
    code: str | None = None
    sending: asyncio.Task[Any] | None = None
    past: bool = False
    barred: bool = False

    @property
    def aside(self) -> bool:
        """Whether it is only a ``bothy_message``: the model heard what became of it."""
        return self.tool and not self.answer


@dataclass
class _Turn:
    """What the handler keeps about one run's Hermes turn (process memory only)."""

    run_id: UUID
    thread_id: UUID
    channel_id: UUID
    handle: RunHandle
    built: BuiltContext
    media: tuple[InboundMedia, ...]
    session_mode: str | None
    session_ref: str | None
    session_version: int | None
    mode_used: str
    live: LiveBox | None = None
    # The team facts of a ``team`` run (09 3.9.9), ``None`` for any other run; the person
    # Hermes takes the run's turns from (the token's ``sub`` and its name).
    team: TeamFacts | None = None
    speaker: Speaker | None = None
    notice_input: bool = False
    # The owner's session command the run sends instead of a turn (09 17.3), else ``None``.
    session_command: str | None = None
    # Whether Hermes ran a turn of the thread (``pre_llm_call``) while the run was open.
    hermes_ran: bool = False
    user_id: UUID | None = None
    user_name: str = ""
    answers: dict[str, tuple[UUID, int]] = field(default_factory=dict)
    # Whether one of them answers the run's request; the answer to a follow-up does not (D-HAF-3).
    request_answered: bool = False
    # The ends of cloud orders that the last answer in the thread came after, and the turns the
    # adapter started with a note of such ends (28 19.6).
    cloud_read: list[Mark] = field(default_factory=list)
    cloud_turns: set[UUID] = field(default_factory=set)
    # Whether an end that Hermes was not told of waits for such a turn (28 19.6), and whether such
    # a turn runs.
    cloud_due: bool = False
    noting: bool = False
    # Whether a person's follow-up is the message of the Hermes turn, not a steer into it.
    asking: bool = False
    # Whether what a turn of the adapter left unsent is on its way (`_post_rest`).
    resting: bool = False
    # Whether Hermes reported the adapter's last turn failed; the gateway calls it a success and
    # sends the error text as its answer.
    loop_failed: bool = False
    edits: dict[str, str] = field(default_factory=dict)
    # The text each answer has on the server now (an edit to the same text is never sent), and
    # the previews of Hermes' edit transport not posted yet: key -> (last text, reply_to).
    posted: dict[str, str] = field(default_factory=dict)
    previews: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    usage: list[Usage] = field(default_factory=list)
    steered: list[UUID] = field(default_factory=list)
    # The follow-ups passed to Hermes, with their text, that no turn has read yet (the run does not
    # end before, `_hold`); those that the turn of the adapter and the one Hermes started itself
    # have read; and those whose turn ended well, which `_absorb` reports (09 17.12, D-HAF-11).
    passed: dict[UUID, tuple[Message, str]] = field(default_factory=dict)
    read: set[UUID] = field(default_factory=set)
    read_internal: set[UUID] = field(default_factory=set)
    done: set[UUID] = field(default_factory=set)
    card: OpenCard | None = None
    card_versions: dict[UUID, int] = field(default_factory=dict)
    # Open cards under the newest one, oldest first, each with its component versions: two
    # delegated tasks may ask at the same time.
    older: list[tuple[OpenCard, dict[UUID, int]]] = field(default_factory=list)
    abort_reason: str | None = None
    final_reply: bool = False
    # The text of the last model reply without its thinking; a send of it is progress when the
    # reply asked for tools (D-ADAPTER-INTERIM-1). Empty without a text or with an unknown one.
    reply_text: str = ""
    # What of the Hermes turn is progress, in `_words` form: the texts of all replies that asked for
    # tools, sent or not (Hermes may send one only after the next reply or the end of its loop, or
    # drop a very short one), and the sends the adapter took as progress (D-ADAPTER-INTERIM-3).
    progress: set[str] = field(default_factory=set)
    # What Hermes says the Hermes turn ends with (`on_final_text`), ``None`` until it says so.
    final_text: str | None = None
    final_at: float = 0.0
    # The follow-ups of a person that Hermes read, counted: the newest one, the newest one that
    # has an answer on the server, and the one that waited when the last reply was written
    # (0: none). A reply without tool calls that would answer one, until it is known whether
    # Hermes ends the turn with it (FIX-HERMES-ANSWER-FIRST, D-HAF-2).
    asked: int = 0
    answered: int = 0
    owed: int = 0
    unsent: tuple[str, int] | None = None
    # What the person got during the run. Every post of the run holds the lock, so each one knows
    # what became of those before it.
    said: list[_Said] = field(default_factory=list)
    posting: asyncio.Lock = field(default_factory=asyncio.Lock)
    # The gate (D-HAF-6): whether a call of the last reply was refused, how many replies were
    # refused for the follow-up, and whether the gate stays open for it.
    gate_counted: bool = False
    refused: int = 0
    gate_open: bool = False
    # Whether a person waits for the run (its message started it, or it read a person's
    # follow-up): only then ``bothy_message`` sends (D-HAF-7).
    person: bool = True
    upload_limit: int | None = None
    anchored: bool = True
    quotes: bool = False
    dropped: bool = False
    interrupted: bool = False
    settled: asyncio.Event = field(default_factory=asyncio.Event)
    # Set once a stop of the run interrupted its turn and cancelled its work (`_abandon`).
    abandoned: asyncio.Event = field(default_factory=asyncio.Event)
    ended: bool = False
    # Background work of the run (09 17.12, R-AG-44): the run's start in wall time (the registry
    # filter), whether the first turn ended and the run holds work, the Hermes turns of the run
    # that run now (own: started by the adapter; internal: started by Hermes itself), whether a
    # Hermes turn of the thread passed ``pre_llm_call`` without its ``on_session_end`` yet
    # (``hermes_open``), whether a turn Hermes started itself failed, the steps of the work by
    # Hermes' ID, and the monotonic time of the last sign of life.
    started_wall: float = field(default_factory=time.time)
    held: bool = False
    seen_work: bool = False
    own_turns: int = 1
    internal: bool = False
    # A turn of the adapter has not reached ``pre_llm_call`` yet: the next start is that one's.
    # Every other start is a turn of Hermes itself (D-HAF-11).
    starting: bool = True
    # The run waits for the thread's busy Hermes session before its turn (17.6): what that
    # session's turn does meanwhile has no run (no tool, no answer, no card).
    waiting: bool = False
    hermes_open: bool = False
    failed_turn: bool = False
    failed_result: bool = False
    work_steps: dict[str, tuple[UUID, str]] = field(default_factory=dict)
    work_counts: tuple[int, int] = (0, 0)
    last_busy: float = field(default_factory=time.monotonic)
    last_progress: float = field(default_factory=time.monotonic)
    progress_events: int = 0
    wake: asyncio.Event = field(default_factory=asyncio.Event)
    pending: list[Message] = field(default_factory=list)
    # Follow-ups are passed on in the order they arrived, also while the files of one are
    # loaded (D-FMS-4); the prepared content of a follow-up with files that waits for a turn of
    # its own (D-FMS-5).
    followup_order: asyncio.Lock = field(default_factory=asyncio.Lock)
    prepared: dict[UUID, _FollowupContent] = field(default_factory=dict)
    # Stage files of the thread (17.12 point 9): the follower task, a lock so the last read at
    # the end never runs beside a poll, and the open steps of each source in this run.
    stage_task: asyncio.Task[None] | None = None
    stage_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    stage_open: dict[str, dict[str, str]] = field(default_factory=dict)
    stage_cursors: dict[str, StageCursor] = field(default_factory=dict)
    stages_closed: bool = False


_PERSON_STOPS: Final = ("user_cancelled", "channel_read_only")
"""The stops of a run that a person asked for."""


def _own_message(claims: Any, trigger: Any) -> bool:
    """Whether the holder of the run's token wrote its triggering message (28 19.6)."""
    author = getattr(getattr(trigger, "author", None), "id", None)
    return is_owner_trigger(trigger) and author is not None and author == claims.sub


def _open(turn: _Turn) -> bool:
    """Whether a run's turn is open for tool calls (R-AG-44): not dropped, waiting or ending."""
    return (
        not turn.dropped
        and not turn.waiting
        and not turn.ended
        and turn.abort_reason is None
        and not turn.handle.finished
    )


class HermesHandler(AgentHandler):
    """The Hermes side of the adapter.

    Args:
        runtime: The Hermes runtime (``platform.py``, or a fake in tests).
        settings: The adapter configuration.
        store: Resolved callbacks, thread sessions and answer digests.
        busy_mode: Hermes's configured ``busy_input_mode`` (read at connect).
        now: The wall time (for step end times).
        jobs: The registry of external jobs (09 17.12 point 8), ``None`` without one.
        mirror: The store of the session mirror (09 17.13): its posts are read-only here.
        stages: The registry of stage files (09 17.12 point 9), ``None`` without one.
        on_ready: Called when the SDK's event source is ready (the platform reports itself
            connected only then, 09 17.3).
    """

    def __init__(  # noqa: PLR0913 - every part of the handler is explicit
        self,
        runtime: Runtime,
        settings: AdapterSettings,
        store: CallbackStore,
        *,
        busy_mode: str,
        now: Any = None,
        jobs: JobRegistry | None = None,
        mirror: MirrorMap | None = None,
        stages: StageRegistry | None = None,
        on_ready: Callable[[], None] | None = None,
    ) -> None:
        """Create the handler; the tool class is read from Hermes at once."""
        self.runtime = runtime
        self._on_ready = on_ready
        self._jobs = jobs
        self._stages = stages
        self._mirror = mirror
        # Runs in a mirror post (09 17.13): answered without Hermes.
        self._mirror_runs: set[UUID] = set()
        self.settings = settings
        self.store = store
        self.busy_mode = busy_mode
        self._now = now or _utcnow
        self._turns: dict[UUID, _Turn] = {}
        self._by_run: dict[UUID, _Turn] = {}
        self._prepared: dict[UUID, BuiltContext] = {}
        self._anchors: dict[UUID, bool] = {}
        self._inbound: dict[UUID, tuple[RunContext, ChannelBehavior | None]] = {}
        # The team facts and the input's speaker of a ``team`` run, from prepare to execute.
        self._teams: dict[UUID, tuple[TeamFacts, Speaker]] = {}
        # Team runs whose input is another member's notice of an unanswered request: a silent
        # answer to it stays silent (FIX-TEAM-HANDOFF-NOT-NOTHING).
        self._notices: set[UUID] = set()
        # An owner's session command typed as the run's message, from prepare to execute
        # (09 17.3 "Session commands"): the command line the run sends instead of a turn.
        self._commands: dict[UUID, str] = {}
        self._channels: dict[UUID, tuple[int, ChannelBehavior]] = {}
        # Runs that stop their work now, by thread: the run's start in wall time. Such a run
        # still covers its jobs until they are stopped (09 17.12 point 8).
        self._stopping: dict[UUID, float] = {}
        # Jobs this process posted without a run; holds the "posted once" rule when the mark
        # on disk cannot be written (09 17.12 point 8).
        self._posted_jobs: set[str] = set()
        self._tool_class = self._read_tool_class()
        self._voice_input = self._read_voice_input()
        # The last determination of the mode (undeterminable until the first one, fail closed)
        # and the running one, shared by every caller (09 17.8).
        self._actual: ActualMode = UNKNOWN
        self._detecting: asyncio.Future[tuple[ActualMode, str, bool]] | None = None
        self._tasks: set[asyncio.Task[Any]] = set()
        self._client: Client | None = None
        # The computer tools of the platform (27 10.6), ``None`` with computer use off; a run
        # that leaves the handler ends its MCP server and request folder (`_forget`).
        self.computer: ComputerTools | None = None
        # The cloud orders of the platform (28 19.6), ``None`` without the setting, and the runs
        # that may use them: started by their holder's own message, or runs of a team channel.
        self.cloud: Cloud | None = None
        self._cloud_runs: set[UUID] = set()

    async def on_ready(self) -> None:
        """The SDK's event source is ready: tell the platform (09 17.3)."""
        if self._on_ready is not None:
            self._on_ready()

    def attach(self, client: Client) -> None:
        """Take the adapter loop's client for the agent's own writes without a run.

        Args:
            client: The loop's client.
        """
        self._client = client

    # ---- mode, class, heartbeat ------------------------------------------------------------

    def _read_tool_class(self) -> str:
        try:
            toolsets = frozenset(self.runtime.loaded_toolsets())
            if self.settings.computer is None:
                # The plugin registers its computer tools always; without computer use they never
                # show and never run, so they raise no class (27 10.6).
                toolsets -= {COMPUTER_TOOLSET}
            if self.settings.cloud_state_dir is None:
                toolsets -= {CLOUD_TOOLSET}
            toolsets -= {MESSAGE_TOOLSET}  # acts only inside the conversation, like ``clarify``
            return classify(toolsets)
        except Exception as exc:  # an unreadable toolset list is the highest class
            _LOG.warning("toolsets not readable: %s", type(exc).__name__)
            return "host"

    def _read_voice_input(self) -> bool:
        try:
            return bool(self.runtime.voice_input())
        except Exception as exc:  # an unreadable speech to text setup transcribes nothing
            _LOG.warning("speech to text not readable: %s", type(exc).__name__)
            return False

    def actual_mode(self) -> ActualMode:
        """The actual billing mode of the last determination (09 17.8).

        Returns:
            The mode with its evidence; `UNKNOWN` before the first determination.
        """
        return self._actual

    def _detect(self) -> tuple[ActualMode, str, bool]:
        """Mode, tool class and speech to text from Hermes, in a worker thread.

        Hermes may read the keychain or renew a login here (10 10.1).
        """
        return (
            determine(self.runtime.resolved_credential),
            self._read_tool_class(),
            self._read_voice_input(),
        )

    async def refresh_detection(self) -> ActualMode:
        """Determine mode, tool class and speech to text again, off the event loop (09 17.8).

        One determination runs at a time; a caller while one runs waits for it. Past
        ``hermes_adapter.mode_check_timeout`` the mode counts as not determinable and the tool
        class as ``host`` (fail closed, logged); a late result still replaces that. A changed
        mode ends every running turn whose mode differs (`_apply_detection`).

        Returns:
            The mode now in force.
        """
        running = self._detecting
        if running is None or running.done():
            running = asyncio.ensure_future(asyncio.to_thread(self._detect))
            running.add_done_callback(self._detected)
            self._detecting = running
        try:
            await asyncio.wait_for(asyncio.shield(running), self.settings.mode_check_timeout)
        except TimeoutError:
            _LOG.warning("mode not determined within hermes_adapter.mode_check_timeout")
            self._apply_detection(UNKNOWN, "host", voice_input=False)
        return self._actual

    def _detected(self, running: asyncio.Future[tuple[ActualMode, str, bool]]) -> None:
        if running.cancelled() or running.exception() is not None:
            self._apply_detection(UNKNOWN, "host", voice_input=False)
            return
        actual, tool_class, voice = running.result()
        self._apply_detection(actual, tool_class, voice_input=voice)

    def _apply_detection(self, actual: ActualMode, tool_class: str, *, voice_input: bool) -> None:
        """Take a determination; a mode change aborts the running turns of another mode."""
        self._actual = actual
        self._tool_class = tool_class
        self._voice_input = voice_input
        for turn in list(self._by_run.values()):
            if not turn.ended and actual.sdk_mode != turn.mode_used and turn.abort_reason is None:
                _LOG.warning("run %s: actual mode changed during the turn", turn.run_id)
                turn.abort_reason = "billing_mode_mismatch"
                turn.wake.set()  # ends a wait for a busy session (`_session_free`)
                if not turn.waiting:
                    # A waiting run has no Hermes turn; the busy one is not the run's.
                    self._spawn(self._interrupt(turn))

    def actual_billing(self, inv: Invocation) -> ActualBilling:
        """The SDK's question at intake, before ``startRun`` and before ``resumeRun``.

        Args:
            inv: The invocation.

        Returns:
            The mode (``unknown`` never matches) and its evidence.
        """
        actual = self.actual_mode()
        return ActualBilling(actual.sdk_mode, BillingEvidence.from_dict(actual.evidence))

    def actual_tool_class(self) -> ToolClass:
        """The class of the toolsets Hermes enables (read at connect and every heartbeat).

        Returns:
            The tool class.
        """
        return ToolClass(self._tool_class)

    def capabilities(self) -> dict[str, Any]:
        """``details.capabilities`` of the heartbeat (09 2.2, 17.5).

        Returns:
            ``components``, ``title`` and ``files_out``, ``followups`` unless
            ``busy_input_mode`` is ``interrupt``, and ``voice_input`` while Hermes's speech to
            text is on and finds a provider.
        """
        caps: dict[str, Any] = {"components": True, "title": True, "files_out": True}
        if self.busy_mode in (BusyMode.STEER, BusyMode.QUEUE):
            caps["followups"] = self.busy_mode
        if self._voice_input:
            caps["voice_input"] = True
        return caps

    def heartbeat_report(self) -> tuple[ActualMode, str, dict[str, Any]]:
        """The last determination for a heartbeat; the next one starts off the event loop.

        Nothing of Hermes runs here (09 17.8): a mode change the started determination finds
        aborts the running turns when it ends (`refresh_detection`).

        Returns:
            The actual mode, the tool class and the capabilities.
        """
        actual, tool_class, capabilities = self._actual, self._tool_class, self.capabilities()
        self._spawn(self.refresh_detection())
        return actual, tool_class, capabilities

    # ---- run start ---------------------------------------------------------------------------

    async def prepare(self, inv: Invocation, run: RunHandle) -> StartOptions:
        """Read the context and build the turn's texts; no Hermes turn yet (09 4.9).

        Args:
            inv: The ``agent.invocation``.
            run: The run (not started).

        Returns:
            Start options with the billing evidence.

        Raises:
            PrepareRefused: An ``interaction`` trigger, a command that is no Hermes skill
                command now, a ``team`` run without its member ``team``, or a trigger kind this
                adapter does not know, which it does not serve.
        """
        payload = inv.payload
        # The SDK compares this determination with the token right after `prepare` (09 17.8).
        await self.refresh_detection()
        if self._mirror is not None and await self._in_mirror_post(run.thread_id):
            self._mirror_runs.add(run.run_id)
            actual = self.actual_mode()
            return StartOptions(billing_evidence=BillingEvidence.from_dict(actual.evidence))
        kind = str(getattr(payload, "trigger_kind", "message"))
        skill_text = None
        team: TeamFacts | None = None
        if kind == "command":
            skill_text = self._skill_text(payload)
            if skill_text is None:
                _LOG.warning("run %s refused: not a skill command", run.run_id)
                raise PrepareRefused(kind)
        elif kind == "team":
            # 09 3.9.9: the input lies in the work thread, so the run reads its context as a
            # message run does; the member ``team`` says who the agent is in the team.
            team = team_facts(payload)
            if team is None:
                _LOG.warning("run %s refused: team run without its team facts", run.run_id)
                raise PrepareRefused(kind)
        elif kind != "message":
            _LOG.warning("run %s refused: trigger kind %s", run.run_id, kind)
            raise PrepareRefused(kind)
        channel = await self._channel(payload, run) if _operator_run(payload) else None
        if skill_text is not None:
            # A command run has no run context: 09 4.6 defines it for a triggering message, and
            # the server answers getRunContext of any other trigger kind with 409. The turn is
            # Hermes' own skill invocation with the format rules and the channel instructions.
            self._prepared[run.run_id] = BuiltContext(command_user_side(channel), skill_text)
            actual = self.actual_mode()
            return StartOptions(billing_evidence=BillingEvidence.from_dict(actual.evidence))
        ctx = await run.load_context()
        # The trigger of a team run is the authority of its input (09 3.9.2), whoever wrote it.
        if team is not None or (
            kind == "message" and _own_message(inv.claims, ctx.trigger_message)
        ):
            self._cloud_runs.add(run.run_id)
        command = owner_session_command(inv.claims, ctx.trigger_message)
        if command is not None:
            # An owner's /discard, /reset, /new or /stop: sent as the command, no turn and no
            # context (09 17.3 "Session commands").
            _LOG.info("run %s: session command of the owner", run.run_id)
            self._commands[run.run_id] = command
            self._prepared[run.run_id] = BuiltContext(command_user_side(channel), command)
            actual = self.actual_mode()
            return StartOptions(billing_evidence=BillingEvidence.from_dict(actual.evidence))
        if team is not None:
            trigger = ctx.trigger_message
            self._teams[run.run_id] = (team, input_speaker(team, trigger.origin, trigger.author))
            if NOTICE_MARK in str(trigger.content_md or ""):
                self._notices.add(run.run_id)
        self._anchors[run.run_id] = await self._trigger_in_thread(payload, run)
        self._prepared[run.run_id] = await build_context(
            ctx,
            channel=channel,
            fetch=self._fetcher(run),
            attachment_limit=self.settings.attachment_text_max_bytes,
        )
        if audio_to_transcribe(ctx) or files_for_hermes(ctx, team=team is not None):
            # Transcribed and loaded after the start, before the turn (09 13): the run is
            # running meanwhile.
            self._inbound[run.run_id] = (ctx, channel)
        actual = self.actual_mode()
        return StartOptions(billing_evidence=BillingEvidence.from_dict(actual.evidence))

    async def _in_mirror_post(self, thread_id: Any) -> bool:
        """Whether a thread is a post of the session mirror (09 17.13).

        A store that cannot be read counts as no mirror post (logged): the thread then works as
        any other.
        """
        if self._mirror is None or not isinstance(thread_id, UUID):
            return False
        try:
            return await asyncio.to_thread(self._mirror.is_mirror, thread_id)
        except Exception as exc:
            _LOG.warning("thread %s: mirror store not readable: %s", thread_id, type(exc).__name__)
            return False

    async def _first_mirror_notice(self, thread_id: UUID) -> bool:
        if self._mirror is None:
            return False
        try:
            return await asyncio.to_thread(self._mirror.first_notice, thread_id)
        except Exception as exc:  # no mark: no notice, the run still ends
            _LOG.warning("thread %s: mirror notice not marked: %s", thread_id, type(exc).__name__)
            return False

    async def _answer_mirror_run(self, run: RunHandle) -> None:
        """A run in a mirror post: the read-only notice once per post, then ``completed``.

        The foreign session takes no input from here, and a Hermes turn would open a second,
        unrelated session in the post (09 17.13).
        """
        _LOG.info("run %s: mirror post, answered without Hermes", run.run_id)
        if await self._first_mirror_notice(run.thread_id):
            await run.send(MIRROR_READ_ONLY)
        await run.finish("completed")

    async def _trigger_in_thread(self, payload: Any, run: RunHandle) -> bool:
        """Whether the triggering message lies in the run's thread (09 17.3, answer anchor).

        A reply names a message of its own thread (03 ``messages``, ``reply_to_message_id``;
        ``400 validation_failed`` ``not_in_thread`` otherwise). With ``auto_thread`` the trigger
        stays in the main thread while the run lives in the thread opened on it (09 3.4 point
        5), so the answer there quotes nothing. When the message cannot be read the answer
        quotes nothing either: an answer without a quote is always accepted.
        """
        try:
            message = await run.client.call_as(
                Message, get_message.asyncio_detailed, message_id=payload.message_id
            )
        except ProblemError as exc:
            _LOG.info("run %s: trigger not read code=%s", run.run_id, exc.code)
            return False
        except httpx.TransportError:
            _LOG.info("run %s: trigger not read code=transport_error", run.run_id)
            return False
        return bool(message.thread_id == run.thread_id)

    def _skill_text(self, payload: Any) -> str | None:
        """The turn text of a model command: Hermes' skill invocation, or ``None`` (09 17.3)."""
        name = _text_or_none(getattr(payload, "command_name", None))
        if name is None or name in BUILT_IN or name in COMMAND_CLASSES:
            return None
        values = option_values(getattr(payload, "options", None))
        try:
            return self.runtime.skill_text(name, values.get(INPUT_OPTION, ""))
        except Exception as exc:  # an unreadable skill is no skill
            _LOG.warning("skill not readable: %s", type(exc).__name__)
            return None

    async def _channel(self, payload: Any, run: RunHandle) -> ChannelBehavior | None:
        channel_id = payload.channel_id
        version = payload.settings_version
        cached = self._channels.get(channel_id)
        if cached is not None and (isinstance(version, Unset) or version <= cached[0]):
            return cached[1]
        config = await run.client.call_as(
            AgentChannelConfig, get_served_channel_config.asyncio_detailed, channel_id=channel_id
        )
        behavior = config.behavior
        self._channels[channel_id] = (int(behavior.settings_version), behavior)
        return behavior

    def _fetcher(self, run: RunHandle) -> Any:
        async def fetch(file_id: UUID, limit: int) -> bytes:
            result = await run.client.call(
                download_file.asyncio_detailed, file_id=file_id, range_=f"bytes=0-{limit - 1}"
            )
            if not isinstance(result, File):
                return b""
            return bytes(result.payload.read())

        return fetch

    async def execute(self, inv: Invocation, run: RunHandle) -> None:
        """Run the Hermes turn and end the run (called only after ``200`` on ``startRun``).

        Args:
            inv: The invocation.
            run: The started run.
        """
        payload = inv.payload
        if run.run_id in self._mirror_runs:
            self._mirror_runs.discard(run.run_id)
            await self._answer_mirror_run(run)
            return
        built = self._prepared.pop(run.run_id, None)
        if built is None:  # prepare ran in a process that no longer exists
            raise PrepareRefused("context")
        session = getattr(payload, "agent_session", None)
        inbound = self._inbound.pop(run.run_id, None)
        media: tuple[InboundMedia, ...] = ()
        if inbound is not None:
            ctx, channel = inbound
            if audio_to_transcribe(ctx):
                built = await self._transcribed(run, ctx, channel) or built
            inbound_media = await self._media(run, ctx)
            media = inbound_media.media
            built = _with_media(built, inbound_media)
        team = self._teams.pop(run.run_id, None)
        if team is not None:
            built = _with_team(built, *team)
        kind = str(getattr(payload, "trigger_kind", "message"))
        turn = _Turn(
            run_id=run.run_id,
            thread_id=run.thread_id,
            channel_id=payload.channel_id,
            handle=run,
            built=built,
            media=media,
            session_mode=_text_or_none(getattr(payload, "session_mode", None)),
            session_ref=_text_or_none(getattr(session, "external_session_ref", None)),
            session_version=_int_or_none(getattr(session, "version", None)),
            mode_used=inv.claims.billing_mode,
            live=LiveBox(run.patch, self._now),
            anchored=kind in ("message", "team"),
            quotes=self._anchors.pop(run.run_id, False),
            team=team[0] if team is not None else None,
            speaker=team[1] if team is not None else None,
            person=team is None or team[1].owner,
            notice_input=self._pop_notice(run.run_id),
            session_command=self._commands.pop(run.run_id, None),
            user_id=inv.claims.sub,
            user_name=str(payload.triggered_by.display_name),
        )
        before = self._turns.get(run.thread_id)
        if before is not None and before.dropped:
            # The server ended the stopped run already; its stop must not reach this turn.
            await before.abandoned.wait()
        self._turns[run.thread_id] = turn
        self._by_run[run.run_id] = turn
        if self._stages is not None:
            turn.stage_task = asyncio.ensure_future(self._follow_stages(turn))
        stop = asyncio.ensure_future(self._follow_stop(turn))
        try:
            await self._run_turn(inv, turn)
            if turn.dropped:
                # The stop reached another task than this one (`_follow_stop`, the handler of a
                # card answer). Returning before the work is stopped, or returning at all, would
                # let the SDK end the run ``completed`` (AUD-HA1/6).
                await turn.abandoned.wait()
                raise asyncio.CancelledError
        except (asyncio.CancelledError, Exception):
            # Every other way out stops the work too: the SDK then fails the run, and no
            # delegation, process or job may go on without it (R-AG-44).
            await self._abandon(turn)
            raise
        finally:
            stop.cancel()
            self._forget(turn)

    async def on_not_started(self, inv: Invocation) -> None:
        """Free what ``prepare`` kept for a run that does not reach ``execute`` here.

        The SDK calls it after a refused, superseded or failed start (and after a ``prepare``
        that raised); a later attempt of the same run calls ``prepare`` again.

        Args:
            inv: The invocation.
        """
        run_id = inv.claims.run_id
        if run_id is None:
            return
        self._prepared.pop(run_id, None)
        self._anchors.pop(run_id, None)
        self._inbound.pop(run_id, None)
        self._teams.pop(run_id, None)
        self._notices.discard(run_id)
        self._commands.pop(run_id, None)
        self._cloud_runs.discard(run_id)
        self._mirror_runs.discard(run_id)

    async def _transcribed(
        self, run: RunHandle, ctx: RunContext, channel: ChannelBehavior | None
    ) -> BuiltContext | None:
        """The turn's texts with Hermes's transcripts of the trigger's audio (09 13, 17.6).

        Each audio attachment without a transcript is loaded whole and transcribed with Hermes's
        own speech to text; a transcript stands in the person's text with the trust of the
        message and is delivered with ``submitTranscript``; without one Hermes's note (the same
        as on its other platforms) goes before the person's text. A file the server refuses
        (``409 file_not_ready``, ``409 file_blocked``) is left as the context lists it. Audio
        above ``hermes_adapter.inbound_file_max_bytes`` is not loaded; Hermes gets a note.

        Returns:
            The new texts, or ``None`` when nothing changed.
        """
        transcripts: dict[UUID, str] = {}
        notes: list[str] = []
        for item in audio_to_transcribe(ctx):
            if int(item.size_bytes) > self.settings.inbound_file_max_bytes:
                # Not loaded: a note instead, as for a file over Hermes' limit (#1310).
                _LOG.info("run %s: audio not loaded code=too_large", run.run_id)
                notes.append(undelivered_note(item, "too_large"))
                continue
            data = await self._download(run, item.file_id)
            if data is None:
                continue
            try:
                result = await self.runtime.transcribe(
                    data, str(item.original_name), str(item.mime_type)
                )
            except Exception as exc:  # the turn goes on without the transcript
                _LOG.warning("run %s: transcription failed: %s", run.run_id, type(exc).__name__)
                continue
            if result.transcript is not None:
                transcripts[item.file_id] = result.transcript
                await self._submit_transcript(run, item.file_id, result.transcript)
            elif result.note:
                notes.append(result.note)
        if not transcripts and not notes:
            return None
        built = await build_context(
            with_transcripts(ctx, transcripts),
            channel=channel,
            fetch=self._fetcher(run),
            attachment_limit=self.settings.attachment_text_max_bytes,
        )
        if not notes:
            return built
        prefix = "\n\n".join(notes)
        text = f"{prefix}\n\n{built.user_text}" if built.user_text.strip() else prefix
        return BuiltContext(user_side=built.user_side, user_text=text)

    async def _media(self, run: RunHandle, ctx: RunContext) -> _InboundMedia:
        """The run's attachments in Hermes's media cache, and a note for each one that is not.

        The trigger's attachments, and in a team run those of the context messages the session
        has not seen (`files_for_hermes`, FIX-TEAM-CHANNEL-ATTACHMENTS).

        An attachment the server does not serve, one over Hermes's limit or over
        ``hermes_adapter.inbound_file_max_bytes``, one the server refuses to hand out and one
        Hermes refuses to cache become a note; nothing is loaded for the first two. A cached
        text attachment within ``hermes_adapter.max_message_bytes`` also stands in the turn's
        text as data of the user; a longer one gets a note that its content is not included
        (docs/decisions.d/FIX-hermes-text-attachment-inline.md). Logs carry codes only
        (SEC-LOG-2).
        """
        media: list[InboundMedia] = []
        notes: list[str] = []
        texts: list[str] = []
        inlined: set[UUID] = set()
        team = run.run_id in self._teams
        for item in await self._load_files(run, files_for_hermes(ctx, team=team)):
            if item.cached is None:
                notes.append(undelivered_note(item.attachment, item.reason or "unavailable"))
                continue
            if item.text is not None:
                texts.append(item.text)
                inlined.add(item.attachment.file_id)
            elif item.too_long is not None:
                notes.append(item.too_long)
            media.append(item.cached)
        return _InboundMedia(tuple(media), notes, texts, frozenset(inlined))

    async def _load_files(self, run: RunHandle, items: list[Any]) -> list[_LoadedFile]:
        """Load attachments into Hermes's media cache, in order, with the reason of each refusal.

        The one path for the files of the trigger and of a follow-up (D-FMS-2): the server's
        scan state, Hermes's limit and ``hermes_adapter.inbound_file_max_bytes`` (nothing is
        loaded over either), the server's answer and Hermes's
        cache decide; a text within ``hermes_adapter.max_message_bytes`` is inlined.
        """
        try:
            limit = int(self.runtime.media_limit())
        except Exception as exc:  # an unreadable limit is none; the server's upload limit holds
            _LOG.warning("media limit not readable: %s", type(exc).__name__)
            limit = 0
        text_limit = self.settings.max_message_bytes
        out: list[_LoadedFile] = []
        for item in items:
            reason = scan_refusal(item)
            if reason is None and limit > 0 and int(item.size_bytes) > limit:
                reason = "too_large"
            if reason is None and int(item.size_bytes) > self.settings.inbound_file_max_bytes:
                reason = "too_large"  # the adapter's own limit, also when Hermes has none
            if reason is None:
                cached, reason, data = await self._cache(run, item)
                if cached is not None:
                    if is_text_attachment(item) and len(data) <= text_limit:
                        cached = replace(cached, text_inlined=True)
                        out.append(_LoadedFile(item, cached, None, inline_text(item, data)))
                    elif is_text_attachment(item):
                        _LOG.info("run %s: attachment text not inlined code=too_long", run.run_id)
                        note = too_long_note(item, len(data), text_limit)
                        out.append(_LoadedFile(item, cached, None, too_long=note))
                    else:
                        out.append(_LoadedFile(item, cached, None))
                    continue
            _LOG.info("run %s: attachment not passed on code=%s", run.run_id, reason)
            out.append(_LoadedFile(item, None, reason or "unavailable"))
        return out

    async def _cache(
        self, run: RunHandle, item: Any
    ) -> tuple[InboundMedia | None, str | None, bytes]:
        """Load one attachment whole and put it into Hermes's media cache (with its bytes)."""
        try:
            result = await run.client.call(download_file.asyncio_detailed, file_id=item.file_id)
        except ProblemError as exc:
            return None, problem_reason(exc.code), b""
        except httpx.TransportError:
            return None, "unavailable", b""
        if not isinstance(result, File):
            return None, "unavailable", b""
        data = bytes(result.payload.read())
        try:
            cached = await self.runtime.cache_media(
                data, str(item.original_name), str(item.mime_type)
            )
        except Exception as exc:  # Hermes refused the bytes (its size cap, a path it rejects)
            _LOG.info("run %s: attachment not cached: %s", run.run_id, type(exc).__name__)
            return None, "unreadable", b""
        return (cached, None, data) if cached is not None else (None, "unreadable", b"")

    async def _download(self, run: RunHandle, file_id: UUID) -> bytes | None:
        try:
            result = await run.client.call(download_file.asyncio_detailed, file_id=file_id)
        except ProblemError as exc:
            _LOG.info("run %s: audio not loaded code=%s", run.run_id, exc.code)
            return None
        except httpx.TransportError:
            _LOG.info("run %s: audio not loaded code=transport_error", run.run_id)
            return None
        if not isinstance(result, File):
            return None
        return bytes(result.payload.read())

    async def _submit_transcript(self, run: RunHandle, file_id: UUID, text: str) -> None:
        """``submitTranscript`` with the transcript ``ETag`` of ``getFile``; a refusal is logged.

        The server keeps it only for a voice message in mode ``agent`` (09 13); any other answer
        leaves the turn as it is.
        """
        client = run.client
        try:
            current = await client.call_detailed(get_file.asyncio_detailed, file_id=file_id)
            await client.call(
                submit_transcript.asyncio_detailed,
                file_id=file_id,
                body=TranscriptSubmit(text=text),
                if_match=current.headers.get("ETag", ""),
            )
        except ProblemError as exc:
            _LOG.info("run %s: transcript not submitted code=%s", run.run_id, exc.code)
        except httpx.TransportError:
            _LOG.info("run %s: transcript not submitted code=transport_error", run.run_id)

    async def _run_turn(self, inv: Invocation, turn: _Turn) -> None:
        payload = inv.payload
        # A run's turn is a turn of its own: on a busy session Hermes would steer the text into
        # the running turn, which has no run, and admit no turn for the run (17.6).
        # A command run has no triggering message; Hermes needs an ID for the turn's event.
        message_id = payload.message_id if turn.anchored else turn.run_id
        turn.waiting = True
        try:
            await self._session_free(turn)
            # Stored before the turn, so a retry is known as one after a restart too (09 5.7),
            # and before the checks below, so a stop or an abort during the write is seen.
            first = await self.store.claim(f"turn:{message_id}")
        finally:
            turn.waiting = False
        if turn.dropped:
            return  # the stop's handler ends the run (`_abandon`)
        if turn.abort_reason is not None:
            await self._abort_unstarted(turn)
            return
        request = TurnRequest(
            run_id=turn.run_id,
            thread_id=turn.thread_id,
            channel_id=payload.channel_id,
            user_id=inv.claims.sub,
            user_name=str(payload.triggered_by.display_name),
            message_id=message_id,
            user_text=turn.built.user_text,
            user_side=turn.built.user_side,
            media=turn.media,
            new_session=self._starts_session(turn),
            retry=not first,
            person=turn.person,
        )
        switched = await self._before_turn(turn, request)
        if switched is SessionSwitch.NEW and not request.new_session:
            # A refused bind falls back to a new session (9.5): it loads the bound skills too.
            request = replace(request, new_session=True)
        if turn.session_command is not None:
            outcome = await self._session_command(turn, request, turn.session_command)
        else:
            if note := await self._cloud_note(turn):
                request = replace(request, user_side=replace(request.user_side, note=note))
            outcome = await self.runtime.start_turn(request)
            if self.cloud is not None:
                self.cloud.turn_over(turn.run_id)
            await self._never_silent(turn, outcome)
        await self._end_turn(turn, outcome)

    async def _session_command(self, turn: _Turn, request: TurnRequest, line: str) -> TurnOutcome:
        """Send an owner's session command and post Hermes' reply as the run's answer (17.3).

        The command goes out from the adapter's control sender like every Hermes command
        (17.4); a confirmation Hermes asks for (``/new``, ``/reset``) is answered "once". When
        Hermes answers nothing, the run's answer is the notice of a failed command.
        """
        try:
            replies = await self.runtime.run_command(
                CommandRequest(
                    thread_id=turn.thread_id,
                    channel_id=turn.channel_id,
                    user_id=request.user_id,
                    user_name=request.user_name,
                    text=line,
                    confirm=confirmed(line),
                )
            )
        except Exception as exc:  # the run's answer says so; never the error's text
            _LOG.warning("run %s: session command failed: %s", turn.run_id, type(exc).__name__)
            replies = []
        texts = [r for r in replies if r.strip()] or [COMMAND_FAILED.format(name=line[1:])]
        for text in texts:
            await self._post_answer(turn, text, None)
        return TurnOutcome.COMPLETED

    async def _never_silent(self, turn: _Turn, outcome: TurnOutcome) -> None:
        """Answer a run whose message Hermes took without a turn and without a reply (17.6).

        Hermes admits a message onto a paused session (before ``v1.0.8`` after a turn lost in a
        restart, D-FIX-HLTN-1) and answers only the first one with its notice; every later run
        would end with nothing to show.
        """
        if outcome is not TurnOutcome.COMPLETED or turn.abort_reason is not None or turn.dropped:
            return
        if turn.hermes_ran or turn.answers or turn.previews:
            return
        _LOG.info("run %s: Hermes ran no turn and sent no answer code=not_answered", turn.run_id)
        await self._post_answer(turn, NOT_ANSWERED, None)

    async def _session_free(self, turn: _Turn) -> None:
        """Wait for the thread's free Hermes session; an abort of the run ends the wait."""
        wait = asyncio.ensure_future(self.runtime.session_free(turn.thread_id))
        try:
            while not wait.done() and turn.abort_reason is None:
                turn.wake.clear()
                woken = asyncio.ensure_future(turn.wake.wait())
                try:
                    await asyncio.wait({wait, woken}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    woken.cancel()
        finally:
            if not wait.done():
                wait.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await wait
        if wait.done() and not wait.cancelled():
            wait.result()

    async def _abort_unstarted(self, turn: _Turn) -> None:
        """End a run aborted before its turn: no Hermes turn ran and no session switch was tried.

        Nothing is reported about the session (a bind that never ran is no failed bind).
        """
        turn.ended = True
        if turn.live is not None:
            turn.live.end(failed=True)
        await self._end_stages(turn)
        metrics, costs = self._usage(turn)
        await turn.handle.finish("failed", reason=turn.abort_reason, metrics=metrics, costs=costs)

    def _starts_session(self, turn: _Turn) -> bool:
        """Whether the turn runs on a new Hermes session of the thread (`_before_turn`).

        ``new`` always does (the adapter resets a current session first); without a current
        session and without a session to bind, Hermes opens a new one as well. A ``resume`` or a
        ``bind`` continues a session.
        """
        if turn.session_mode == "new":
            return True
        return self.runtime.current_session(turn.thread_id) is None and turn.session_ref is None

    async def _before_turn(self, turn: _Turn, request: TurnRequest) -> SessionSwitch | None:
        """Bring the thread's Hermes session in line with ``session_mode`` (09 9.1, 9.5)."""
        mode = turn.session_mode
        current = self.runtime.current_session(turn.thread_id)
        if mode is None or mode == "new":
            if current is None:
                return None
            return await self.runtime.switch_session(request, "new", None)
        if mode == "resume" and (turn.session_ref is None or current == turn.session_ref):
            return None
        if turn.session_ref is None:
            return None
        return await self.runtime.switch_session(request, "bind", turn.session_ref)

    async def _post_rest(self, turn: _Turn, outcome: TurnOutcome) -> None:
        """Every turn of the adapter ends with this: what it said and is not in the thread yet.

        A held run stays open until it is done: the server refuses a message of an ended run.
        """
        if turn.internal:  # what is live and unsent is that of the next turn, which Hermes runs
            await self._said_out(turn)
            return
        good = outcome is TurnOutcome.COMPLETED
        turn.resting = True
        try:
            if turn.live is not None:
                turn.live.end(failed=not good)
            await self._said_out(turn)
            await self._flush_edits(turn, completed=good)
            if good:
                await self._post_final(turn, unsent=True)
        finally:
            turn.resting = False
            turn.wake.set()

    async def _end_turn(self, turn: _Turn, outcome: TurnOutcome) -> None:
        handle = turn.handle
        if turn.dropped or handle.finished:
            return
        self._own_turn_ended(turn, outcome)
        await self._post_rest(turn, outcome)
        await self._report_session(turn)
        if outcome is TurnOutcome.COMPLETED and turn.abort_reason is None:
            self._cloud_answered(turn)
            # The run covers the work its turn left running (09 17.12, R-AG-44).
            await self._hold(turn)
            if turn.failed_turn or turn.failed_result:
                outcome = TurnOutcome.FAILED
            if _gone(turn):
                return  # cancelled or ended by the server while it held the work
        cancel = turn.abort_reason is not None or outcome is not TurnOutcome.COMPLETED
        if cancel:
            self._stopping[turn.thread_id] = turn.started_wall
        try:
            if not await self._said_out(turn, last=True):
                outcome = TurnOutcome.FAILED  # as for an answer the server refuses at once
            elif turn.held:
                self._absorb(turn)
            if _gone(turn) and not handle.finished:
                return  # a stop: its handler ends the run (`_abandon`)
            turn.ended = True
            if turn.live is not None:
                turn.live.end(failed=outcome is not TurnOutcome.COMPLETED)
            await self._flush_edits(turn, completed=not cancel)
            if cancel:
                # A run never ends while work it covers goes on unseen (R-AG-44).
                await self._cancel_work(turn)
        finally:
            self._stopped(turn)
        await self._end_stages(turn)
        metrics, costs = self._usage(turn)
        if turn.abort_reason is not None:
            await handle.finish("failed", reason=turn.abort_reason, metrics=metrics, costs=costs)
            return
        if outcome is TurnOutcome.COMPLETED:
            if turn.session_mode == "new":
                await self._set_title(turn)
            await handle.finish("completed", metrics=metrics, costs=costs)
            return
        await handle.finish("failed", reason="runtime_error", metrics=metrics, costs=costs)

    async def _cloud_note(self, turn: _Turn) -> str:
        """The note of ended cloud orders for the next turn, if the run may use their tools."""
        caller = self.cloud_caller(turn.thread_id) if self.cloud is not None else None
        return "" if self.cloud is None or caller is None else await self.cloud.note(caller)

    def _start_cloud_turn(self, turn: _Turn) -> None:
        """While the run is held: a turn of Hermes with the note of ended orders (28 19.6)."""
        turn.cloud_due = False
        caller = self.cloud_caller(turn.thread_id)
        if self.cloud is None or caller is None or turn.user_id is None:
            return
        note = self.cloud.take(caller)
        if not note:
            return
        request = TurnRequest(
            run_id=turn.run_id,
            thread_id=turn.thread_id,
            channel_id=turn.channel_id,
            user_id=turn.user_id,
            user_name=turn.user_name,
            message_id=uuid4(),
            user_text=note,
            user_side=turn.built.user_side,
            context_taken=True,
            person=turn.person,
        )
        turn.cloud_turns.add(request.message_id)
        turn.own_turns += 1
        turn.starting = True
        self._spawn(self._cloud_turn(turn, request))

    async def _cloud_turn(self, turn: _Turn, request: TurnRequest) -> None:
        turn.final_reply = False
        self._touch(turn)
        outcome = TurnOutcome.FAILED
        turn.noting = True
        try:
            outcome = await self.runtime.start_turn(request)
        finally:
            turn.noting = False
            self._own_turn_ended(turn, outcome)
            self._touch(turn)
            if self.cloud is not None:
                self.cloud.turn_over(turn.run_id)
        if _gone(turn):
            return
        await self._post_rest(turn, outcome)
        if outcome is TurnOutcome.COMPLETED:
            self._cloud_answered(turn)
        else:
            turn.failed_turn = True

    def _results_answered(self, turn: _Turn) -> None:
        """An answer is in the thread: it covers every result the run has read so far (28 19.6).

        The short answer to a follow-up counts too: when the turn's last reply repeats it, Hermes
        may send nothing more. The results are handed over when the turn ends normally, or at once
        when Hermes sends the answer after the end of a turn it started itself.
        """
        if self.cloud is None:
            return
        turn.cloud_read = self.cloud.read_by(turn.run_id, turn.thread_id)
        if turn.held and not (turn.own_turns or turn.internal or turn.failed_result):
            self._cloud_answered(turn)

    def _cloud_answered(self, turn: _Turn) -> None:
        """A turn ended normally: what it read before its answer is handed over (28 19.6).

        The error text of a turn whose model request failed for good is no answer.
        """
        read, turn.cloud_read = turn.cloud_read, []
        if self.cloud is not None and turn.loop_failed:
            self.cloud.unanswered(turn.run_id, turn.thread_id)
        elif self.cloud is not None and read:
            self.cloud.answered(turn.thread_id, read)

    def _absorb(self, turn: _Turn) -> None:
        """Report the answered follow-ups ``absorbed``; a repeat changes nothing (D-HAF-11).

        The one place that does. A follow-up is answered when the turn that read it ended well. It
        is reported only while no turn works and every answer is on the server, also one Hermes
        named and has not begun to send: else the answer could still be lost, and the server
        starts no run for an absorbed one.
        """
        on_their_way = any(
            (said.sending is not None and not said.sending.done())
            or (said.state is OutboxState.PENDING and not said.barred)
            for said in turn.said
        )
        if turn.own_turns or turn.internal or turn.resting or on_their_way:
            return
        if self._missing_final(turn, unsent=True) is not None:
            return
        for message_id in turn.steered:
            if message_id in turn.done:
                with contextlib.suppress(ValueError):
                    turn.handle.patch.followup_absorbed(message_id)

    # ---- background work of the run (09 17.12, R-AG-44) -------------------------------------

    async def _hold(self, turn: _Turn) -> None:
        """Keep the run open while the work its turns started runs, and for the turns it causes.

        Hermes' registries are read every ``background_poll_interval``; each unit is a step. The
        run may end when no unit is open, no Hermes turn of the thread runs, and, after the run
        saw background work, ``background_settle`` passed without a sign of a turn: the gateway
        admits the turn that reports a result a moment after the unit ended. A turn Hermes started
        itself that failed ends the run ``failed`` once the settle time passed after it (its
        error text arrives after the turn).

        A follow-up passed to Hermes that no turn has read counts as such work: Hermes queues one
        that comes before it has put the turn's agent into its session, and runs it as its next turn
        (D-HAF-10). When no turn starts within ``background_settle``, it gets one of the adapter.
        """
        settings = self.settings
        turn.held = True
        turn.last_progress = time.monotonic()
        while not (turn.dropped or turn.abort_reason is not None or turn.failed_turn):
            open_work = await self._poll_work(turn)
            self._watch_session(turn)
            self._absorb(turn)
            idle = turn.own_turns == 0 and not turn.internal and not turn.resting
            unread = idle and bool(turn.passed)
            if unread and not turn.seen_work:
                turn.seen_work, turn.last_busy = True, time.monotonic()
            # A follow-up that Hermes still has comes first.
            ready = idle and not unread and not turn.failed_result
            if turn.seen_work and ready and turn.pending:
                # A follow-up the first turn did not take, or one written while the run holds
                # work: a turn of its own, one after the other (17.12 point 5); never while a
                # turn Hermes started itself runs, and not after one failed (the follow-on run
                # takes it).
                self._start_followup(turn, turn.pending.pop(0))
            elif turn.cloud_due and ready:
                self._start_cloud_turn(turn)
            now = time.monotonic()
            if idle and now - turn.final_at >= settings.background_settle:
                await self._post_final(turn)  # Hermes' own send of it came or never comes
            if turn.failed_result and idle:
                if now - turn.last_busy >= settings.background_settle:
                    return
            elif open_work or turn.own_turns > 0 or turn.internal or turn.resting:
                turn.last_busy = now
            elif not turn.seen_work or now - turn.last_busy >= settings.background_settle:
                if not unread:
                    return
                self._take_back(turn)
                continue
            if open_work and now - turn.last_progress >= settings.background_progress_interval:
                # Progress against the stall notice of 5.5 while work runs.
                turn.last_progress = now
                turn.progress_events += 1
                if not turn.dropped:
                    with self._bound(turn):
                        turn.handle.patch.set_metric("progress_events", turn.progress_events)
            turn.wake.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(turn.wake.wait(), settings.background_poll_interval)

    def _take_back(self, turn: _Turn) -> None:
        """Hermes runs no turn for the follow-ups passed to it: each gets a turn of its own."""
        self.runtime.drop_steer(turn.thread_id)
        lost = [message for message, _ in turn.passed.values() if message.id in turn.steered]
        turn.passed.clear()
        turn.pending[:0] = lost  # one left queued for the follow-on run is not among them
        _LOG.warning("run %s: %s follow-ups not read by Hermes", turn.run_id, len(lost))

    def _watch_session(self, turn: _Turn) -> None:
        """Follow the turns of the thread's Hermes session by its busy state (17.12 point 3).

        Before ``v1.0.5`` Hermes calls ``on_session_end`` only when a turn's agent loop finalizes;
        a turn that ends with an error (a refused model request, exhausted retries, an interrupt, an
        exception) returns without it, while the session's busy state ends on every path. A busy
        session while no turn of the adapter runs is a turn Hermes started itself, also one whose
        ``pre_llm_call`` came before the hold or during a turn of the adapter; when the session
        is free again, that turn ended, failed if its ``on_session_end`` did not come.
        """
        if turn.own_turns > 0 or not (turn.seen_work or turn.internal):
            return
        running = self.runtime.turn_running(turn.thread_id)
        if running is None:
            return  # Hermes cannot tell: the hooks alone decide, as before
        if running:
            turn.internal = True
            return
        if turn.internal:
            self._internal_ended(turn, failed=turn.hermes_open)

    def _own_turn_ended(self, turn: _Turn, outcome: TurnOutcome) -> None:
        """A turn of the adapter returned: its ``pre_llm_call`` no longer counts as open.

        Only while the session is free: a busy session already runs the next turn.
        """
        turn.own_turns -= 1
        turn.starting = False
        turn.seen_work = turn.seen_work or turn.internal  # Hermes' next turn works already
        if outcome is TurnOutcome.COMPLETED:
            turn.done |= turn.read
        turn.read.clear()
        if self.runtime.turn_running(turn.thread_id) is False:
            turn.hermes_open = False
            _close_followup(turn)

    def _internal_ended(self, turn: _Turn, *, failed: bool) -> None:
        """A turn Hermes started itself ended; a failed one makes the run end ``failed``."""
        turn.internal = False
        turn.hermes_open = False
        _close_followup(turn)
        if failed:
            turn.failed_result = True
            _LOG.info("run %s: a turn Hermes started itself failed", turn.run_id)
        else:
            if not turn.failed_result:  # else the last text may be the error of a failed turn
                self._cloud_answered(turn)
            turn.done |= turn.read_internal
        turn.read_internal.clear()  # what a failed one read was not answered: never absorbed
        if turn.live is not None and not turn.ended:
            with self._bound(turn):
                turn.live.end(failed=failed)
        self._touch(turn)

    async def _poll_work(self, turn: _Turn) -> bool:
        """Read the thread's background work and show it; returns whether a unit is open.

        The cloud orders of the thread are such units too (28 19.6).
        """
        try:
            tasks = list(await self.runtime.background_work(turn.thread_id, turn.started_wall))
        except Exception as exc:  # unreadable registries: nothing to hold (logged)
            _LOG.warning(
                "run %s: background work not readable: %s", turn.run_id, type(exc).__name__
            )
            return False
        job_tasks = await self._job_tasks(turn)
        if job_tasks is not None:
            tasks += job_tasks
        cloud = await self._cloud_work(turn)
        tasks += cloud.tasks
        if turn.dropped:
            return False
        turn.cloud_due = cloud.due
        if tasks or cloud.open:
            turn.seen_work = True
        with self._bound(turn):
            for task in tasks:
                self._show_task(turn, task)
            if job_tasks is not None:
                self._end_vanished_jobs(turn, {t.task_id for t in job_tasks})
            self._count_work(turn, tasks)
        return cloud.open or any(task.open for task in tasks)

    async def _cloud_work(self, turn: _Turn) -> Work:
        """The cloud orders of the thread, if the run may use their tools (28 19.6)."""
        caller = self.cloud_caller(turn.thread_id) if self.cloud is not None else None
        if self.cloud is None or caller is None:
            return Work([], open=False, due=False)
        return await self.cloud.work(caller)

    async def _job_tasks(self, turn: _Turn) -> list[BackgroundTask] | None:
        """The run's registered external jobs (17.12 point 8); ``None`` when not readable."""
        if self._jobs is None:
            return []
        try:
            return await asyncio.to_thread(
                self._read_jobs, self._jobs, turn.thread_id, turn.started_wall
            )
        except (JobError, OSError) as exc:
            _LOG.warning("run %s: registered jobs not readable: %s", turn.run_id, exc)
            return None

    @staticmethod
    def _read_jobs(jobs: JobRegistry, thread_id: UUID, since: float) -> list[BackgroundTask]:
        """The thread's jobs registered since the run started; live ones are open.

        A job whose process cannot be checked counts as open: it is never hidden.
        """
        found = []
        for record in jobs.records():
            if record.thread_id != thread_id or record.started_at < since:
                continue
            try:
                alive = jobs.alive(record)
            except JobError:
                alive = True
            found.append(
                BackgroundTask(
                    f"{_JOB_TASK}{record.job_id}",
                    BackgroundKind.JOB,
                    record.title,
                    "running" if alive else "completed",
                    alive,
                    name=EXTERNAL_JOB_STEP,
                )
            )
        return found

    def _end_vanished_jobs(self, turn: _Turn, seen: set[str]) -> None:
        """A job whose record was removed (deregistered at its end) completed its step."""
        for task_id, (step, shown) in turn.work_steps.items():
            if task_id.startswith(_JOB_TASK) and shown == "running" and task_id not in seen:
                turn.handle.patch.update_step(step, status="completed", finished_at=self._now())
                turn.work_steps[task_id] = (step, "completed")
                _LOG.info("run %s: background %s completed", turn.run_id, BackgroundKind.JOB)

    def _show_task(self, turn: _Turn, task: BackgroundTask) -> None:
        """Add or update the step of one unit (``subagent`` or ``background_job``)."""
        status = task.state if task.state in _ENDED_STATES else "running"
        known = turn.work_steps.get(task.task_id)
        patch = turn.handle.patch
        if known is None:
            step = patch.add_step(
                str(task.kind),
                task.name or _STEP_NAMES[task.kind],
                title=_one_line(task.title, _STEP_TITLE_MAX),
                status="running",
            )
            turn.work_steps[task.task_id] = (step, "running")
            _LOG.info("run %s: background %s started", turn.run_id, task.kind)
            known = (step, "running")
        step, shown = known
        if status != shown:
            patch.update_step(step, status=status, finished_at=self._now())
            turn.work_steps[task.task_id] = (step, status)
            _LOG.info("run %s: background %s %s", turn.run_id, task.kind, status)

    def _count_work(self, turn: _Turn, tasks: Any) -> None:
        """``/metrics/subagents`` and ``/metrics/background_jobs``: the open units (09 5.4)."""
        open_tasks = [t for t in tasks if t.open]
        counts = (
            sum(1 for t in open_tasks if t.kind is BackgroundKind.SUBAGENT),
            sum(1 for t in open_tasks if t.kind is BackgroundKind.JOB),
        )
        if counts == turn.work_counts:
            return
        turn.work_counts = counts
        turn.handle.patch.set_metric("subagents", counts[0])
        turn.handle.patch.set_metric("background_jobs", counts[1])

    async def _cancel_work(self, turn: _Turn) -> None:
        """Stop the work of the run: delegations interrupted, processes killed (R-AG-44).

        The run covers its registered jobs until they are stopped, so the job watch never takes
        a job being stopped for one without a run.
        """
        self._stopping[turn.thread_id] = turn.started_wall
        try:
            await self._stop_work(turn)
        finally:
            self._stopped(turn)

    def _stopped(self, turn: _Turn) -> None:
        """The run no longer stops its work; a job still alive now is one without a run."""
        if self._stopping.get(turn.thread_id) == turn.started_wall:
            del self._stopping[turn.thread_id]

    async def _stop_work(self, turn: _Turn) -> None:
        try:
            await self.runtime.cancel_background(turn.thread_id)
        except Exception as exc:  # the run still ends; the log names the failure
            _LOG.warning(
                "run %s: background work not cancelled: %s", turn.run_id, type(exc).__name__
            )
        if self._jobs is not None:
            try:
                await asyncio.to_thread(
                    self._stop_jobs, self._jobs, turn.thread_id, turn.started_wall
                )
            except (JobError, OSError) as exc:  # the run still ends; the log names the failure
                _LOG.warning("run %s: registered jobs not stopped: %s", turn.run_id, exc)
        if turn.dropped or turn.handle.finished:
            return
        with self._bound(turn):
            for task_id, (step, shown) in list(turn.work_steps.items()):
                if shown == "running":
                    turn.handle.patch.update_step(step, status="cancelled", finished_at=self._now())
                    turn.work_steps[task_id] = (step, "cancelled")
            if turn.work_counts != (0, 0):
                turn.work_counts = (0, 0)
                turn.handle.patch.set_metric("subagents", 0)
                turn.handle.patch.set_metric("background_jobs", 0)

    @staticmethod
    def _stop_jobs(jobs: JobRegistry, thread_id: UUID, since: float) -> None:
        """Stop the run's live registered jobs, each after its PID and start time matched."""
        for record in jobs.records():
            if record.thread_id == thread_id and record.started_at >= since:
                jobs.stop(record)

    # ---- stage files of the run (09 17.12 point 9) ------------------------------------------

    async def _follow_stages(self, turn: _Turn) -> None:
        """Read the thread's stage files every ``background_poll_interval`` while the run lives."""
        while not (turn.ended or turn.dropped):
            try:
                await self._poll_stages(turn)
            except Exception as exc:  # the run goes on; the next poll reads again
                _LOG.warning("run %s: stage files not read: %s", turn.run_id, type(exc).__name__)
            await asyncio.sleep(self.settings.background_poll_interval)

    async def _poll_stages(self, turn: _Turn, *, closing: str | None = None) -> None:
        """Show the new lines of the thread's stage files; ``closing`` ends the open steps.

        A source's cursor is kept in the turn and saved after its lines were applied, with the
        steps this run left open, so a later read (also of a later run of the thread) never shows
        a line twice, also when the save failed. The open steps of a source that is no longer
        registered (deregistered, or replaced by a new registration of its file) end
        ``cancelled``.
        """
        stages = self._stages
        if stages is None:
            return
        async with turn.stage_lock:
            if _gone(turn) or (turn.handle.waiting and closing is None):
                return  # a run that ends while it waits still closes its steps (D-FWW-4)
            if turn.stages_closed and closing is None:
                return
            run_id = str(turn.run_id)
            try:
                found = await asyncio.to_thread(
                    stages.collect, turn.thread_id, run_id, dict(turn.stage_cursors)
                )
            except (JobError, OSError) as exc:
                _LOG.warning("run %s: stage files not readable: %s", turn.run_id, exc)
                return
            if _gone(turn):  # stopped or ended while the files were read
                return
            listed = {source.source_id for source, _, _ in found}
            for gone in [sid for sid in turn.stage_open if sid not in listed]:
                with self._bound(turn):
                    StageSteps(turn.handle.patch, self._now, turn.stage_open.pop(gone)).close_all(
                        "cancelled"
                    )
                turn.stage_cursors.pop(gone, None)
            for source, cursor, events in found:
                opened = turn.stage_open.setdefault(source.source_id, {})
                if cursor.run_id == run_id and not opened:
                    opened.update(cursor.open)  # a reader of this run that started again
                steps = StageSteps(turn.handle.patch, self._now, opened)
                ended = False
                with self._bound(turn):
                    for event in events:
                        ended = steps.apply(event) or ended
                    if closing is not None and not ended:
                        steps.close_all(closing)
                cursor.run_id, cursor.open = run_id, dict(opened)
                turn.stage_cursors[source.source_id] = cursor
                try:
                    if ended:
                        await asyncio.to_thread(stages.retire, source.source_id)
                    else:
                        await asyncio.to_thread(stages.save_cursor, source.source_id, cursor)
                except (JobError, OSError) as exc:
                    _LOG.warning("run %s: stage cursor not saved: %s", turn.run_id, exc)

    async def _end_stages(self, turn: _Turn) -> None:
        """The run ends: read the stage files a last time and end their open steps.

        A poll that runs now finishes first (the lock); later polls of the task do nothing.
        """
        turn.stages_closed = True
        try:
            await self._poll_stages(turn, closing="cancelled")
        except Exception as exc:  # the run still ends; the log names the failure
            _LOG.warning("run %s: stage files not closed: %s", turn.run_id, type(exc).__name__)

    # ---- registered jobs without an open run (09 17.12 point 8) ------------------------------

    def start_job_watch(self) -> asyncio.Task[None]:
        """Start `sweep_jobs` every ``background_poll_interval``; the caller cancels the task."""
        return asyncio.ensure_future(self._watch_jobs())

    async def _watch_jobs(self) -> None:
        while True:
            try:
                await self.sweep_jobs()
            except Exception as exc:  # the watch goes on; the log names the failure
                _LOG.warning("registered jobs not swept: %s", type(exc).__name__)
            await asyncio.sleep(self.settings.background_poll_interval)

    async def sweep_jobs(self) -> None:
        """Remove the records of ended jobs; post each live job no open run covers, once.

        A run covers a job of its thread that started after the run started. Any other live job
        (its run ended at a restart, or it was registered outside a run) is not adopted by a
        later run: it is posted once into its thread as a message of the agent without a run,
        and the mark that it was posted outlives a restart.
        """
        jobs = self._jobs
        if jobs is None:
            return
        try:
            live = await asyncio.to_thread(jobs.sweep)
        except (JobError, OSError) as exc:
            _LOG.warning("registered jobs not readable: %s", exc)
            return
        self._posted_jobs &= {record.job_id for record in live}
        for record in live:
            if self._covers(record):
                continue
            if record.job_id in self._posted_jobs:
                continue
            try:
                if await asyncio.to_thread(jobs.reported, record.job_id):
                    continue
                if await self._post_job(record):
                    self._posted_jobs.add(record.job_id)
                    await asyncio.to_thread(jobs.mark_reported, record.job_id)
            except (JobError, OSError) as exc:
                _LOG.warning("job %s: notice not recorded: %s", record.job_id, exc)

    def _covers(self, record: JobRecord) -> bool:
        """Whether an open run of the job's thread started before the job (17.12 point 8)."""
        stopping = self._stopping.get(record.thread_id)
        if stopping is not None and record.started_at >= stopping:
            return True  # its run stops it now
        turn = self._turns.get(record.thread_id)
        return (
            turn is not None
            and self.tool_allowed(record.thread_id)
            and record.started_at >= turn.started_wall
        )

    async def _post_job(self, record: JobRecord) -> bool:
        """Post a live job without a run; returns whether it is done (posted or refused)."""
        if self._client is None:
            return False
        since = datetime.fromtimestamp(record.started_at, UTC).strftime("%Y-%m-%d %H:%M UTC")
        text = JOB_WITHOUT_RUN.format(
            title=_one_line(record.title, _STEP_TITLE_MAX),
            pid=record.pid,
            since=since,
            job_id=record.job_id,
        )
        try:
            await self._post_own(record.thread_id, text)
        except ReportError:
            # Refused by the server (a thread the agent may not write): not asked again.
            _LOG.info("job %s: notice refused", record.job_id)
            return True
        except (httpx.HTTPError, OSError) as exc:  # a transient failure: the next sweep again
            _LOG.info("job %s: notice not posted: %s", record.job_id, type(exc).__name__)
            return False
        _LOG.info("job %s: posted without a run", record.job_id)
        return True

    def _touch(self, turn: _Turn) -> None:
        """A sign of a turn of the run: the settle time starts again, the hold looks at once."""
        turn.last_busy = time.monotonic()
        turn.wake.set()

    def _start_followup(self, turn: _Turn, message: Message) -> None:
        """Start a follow-up's own turn; the run counts it as running at once."""
        turn.own_turns += 1
        turn.starting = True
        self._spawn(self._followup_turn(turn, message))

    async def _followup_turn(self, turn: _Turn, message: Message) -> None:
        """A follow-up while the run holds background work: a turn of its own in the run.

        The person's text is the turn's text, the user side carries the format rules and the
        channel instructions (the run context rode the run's first turn); the follow-up is
        ``delivered`` at the start and ``absorbed`` when the turn completed (09 17.12).
        """
        message_id = message.id
        run = turn.handle
        turn.final_reply = False
        turn.steered.append(message_id)
        turn.read.add(message_id)
        self._touch(turn)
        author = message.author
        content = turn.prepared.pop(message_id, None)
        user_id, user_name = author.id, str(getattr(author, "display_name", "") or "")
        if _speaker(turn, message) is not None and turn.user_id is not None:
            # A member's input speaks for no person of its own: Hermes takes the turn from the
            # run's person, as a steered text, and the label names the member (09 3.9.9).
            user_id, user_name = turn.user_id, turn.user_name
        request = TurnRequest(
            run_id=turn.run_id,
            thread_id=turn.thread_id,
            channel_id=turn.channel_id,
            user_id=user_id,
            user_name=user_name,
            message_id=message_id,
            user_text=_noted(
                turn,
                message,
                _said(turn, message, _content(message) if content is None else content.turn_text),
            ),
            user_side=turn.built.user_side,
            context_taken=True,
            media=() if content is None else content.media,
            person=turn.person or _speaker(turn, message) is None,
        )
        outcome = TurnOutcome.FAILED
        try:
            with contextlib.suppress(ValueError):
                run.patch.followup_delivered(message_id)
            outcome = await self.runtime.start_turn(request)
        finally:
            self._own_turn_ended(turn, outcome)
            self._touch(turn)
        if turn.dropped or turn.handle.finished:
            return
        await self._post_rest(turn, outcome)
        if outcome is TurnOutcome.COMPLETED:
            self._cloud_answered(turn)
        else:
            turn.failed_turn = True

    def _usage(self, turn: _Turn) -> tuple[RunMetrics | None, list[CostReport]]:
        if not turn.usage:
            return None, []
        # Hermes' usage report carries token counts only (`platform._usage`); the server prices
        # them, so a cost report states no amount.
        per_model: dict[tuple[str, str], dict[str, int]] = {}
        for item in turn.usage:
            sums = per_model.setdefault(
                (item.provider, item.model),
                {"in": 0, "out": 0, "read": 0, "write": 0, "write_1h": 0},
            )
            sums["in"] += item.tokens_in
            sums["out"] += item.tokens_out
            sums["read"] += item.tokens_cache_read
            sums["write"] += item.tokens_cache_write
            sums["write_1h"] += item.tokens_cache_write_1h
        costs = [
            CostReport(
                provider=provider,
                model=model,
                currency=DEFAULT_CURRENCY,
                tokens_in=sums["in"],
                tokens_out=sums["out"],
                tokens_cache_read=sums["read"],
                tokens_cache_write=sums["write"],
                tokens_cache_write_1h=sums["write_1h"],
            )
            for (provider, model), sums in per_model.items()
        ]
        metrics = RunMetrics(
            tokens_in=sum(u.tokens_in for u in turn.usage),
            tokens_out=sum(u.tokens_out for u in turn.usage),
            tokens_cache_read=sum(u.tokens_cache_read for u in turn.usage),
            tokens_cache_write=sum(u.tokens_cache_write for u in turn.usage),
            tokens_cache_write_1h=sum(u.tokens_cache_write_1h for u in turn.usage),
        )
        return metrics, costs

    async def _report_session(self, turn: _Turn) -> None:
        """``reportAgentSession`` for operator runs (09 9.1, 9.5; R-AG-04)."""
        if turn.session_mode is None:
            return  # a guest run has no session
        current = self.runtime.current_session(turn.thread_id)
        if current is None:
            return
        body = AgentSessionReport(external_session_ref=current)
        mode = turn.session_mode
        if mode == "new":
            body.started = True
        elif mode == "bind":
            # Hermes took the session over when the turn ran on it or on the living end of its
            # compression chain; otherwise it kept the new session of the switch (fail open).
            taken = turn.session_ref in (current, self.runtime.session_parent(turn.thread_id))
            if not taken:
                body.bind_failed = AgentSessionReportBindFailed.SESSION_MISSING
                body.started = True
        elif current == turn.session_ref:
            return  # resume without a change: nothing to report
        if_match = f'"{turn.session_version}"' if turn.session_version is not None else None
        try:
            if if_match is None:
                await turn.handle.client.call(
                    report_agent_session.asyncio_detailed, thread_id=turn.thread_id, body=body
                )
            else:
                await turn.handle.client.call(
                    report_agent_session.asyncio_detailed,
                    thread_id=turn.thread_id,
                    body=body,
                    if_match=if_match,
                )
        except ProblemError as exc:
            _LOG.info("run %s: session report refused code=%s", turn.run_id, exc.code)
        except httpx.TransportError:
            _LOG.info("run %s: session report not sent code=transport_error", turn.run_id)

    async def _set_title(self, turn: _Turn) -> None:
        """The title after the first completed run of a new session (09 12 points 3 to 5).

        It is an automatic title (``auto``): the server only lets it fill a thread without a
        meaningful title, so a status title the agent set with its thread action, or one a
        person set, stays when the owner answers in a new session.
        """
        title = self.runtime.session_title(turn.thread_id)
        if not title or not title.strip():
            return
        client = turn.handle.client
        try:
            thread = await client.call_as(
                Thread, get_thread.asyncio_detailed, thread_id=turn.thread_id
            )
            if thread.title_source != "auto":
                return
            await client.call(
                set_thread_title.asyncio_detailed,
                thread_id=turn.thread_id,
                body=ThreadTitlePut(title=title.strip(), auto=True),
                if_match=f'"{thread.version}"',
            )
        except ProblemError as exc:
            if exc.status not in _STOP_STATUSES:
                _LOG.info("run %s: title not set code=%s", turn.run_id, exc.code)
            else:
                _LOG.info("run %s: title refused code=%s", turn.run_id, exc.code)
        except httpx.TransportError:
            _LOG.info("run %s: title not set code=transport_error", turn.run_id)

    async def _follow_stop(self, turn: _Turn) -> None:
        """Stop Hermes whenever the run is cancelled, whichever task of the SDK holds it.

        After an answer the SDK's task of the run is the answer's handler. It returns when the run
        waits for another card, and a stop then finds no task to cancel, while Hermes still works
        (D-HERMES-PIN-064c0c9df2d1-6).
        """
        await turn.handle.cancelled.wait()
        await self._abandon(turn)

    async def _abandon(self, turn: _Turn) -> None:
        """A cancelled run: interrupt the turn, cancel its work, drop later callbacks (09 8).

        Several tasks may see the same stop; the first one stops the work, the others wait for it.
        """
        if turn.dropped:
            await turn.abandoned.wait()
            return
        self._stopping[turn.thread_id] = turn.started_wall
        try:
            turn.dropped = True
            _close_followup(turn)
            turn.card, turn.card_versions, turn.older = None, {}, []
            if turn.live is not None:
                turn.live.drop()
            await self._interrupt(turn)
            await self._cancel_work(turn)
        finally:
            self._stopped(turn)
            turn.abandoned.set()

    async def _interrupt(self, turn: _Turn) -> None:
        if turn.interrupted:
            return
        turn.interrupted = True
        if turn.live is not None:
            turn.live.drop()
        try:
            await self.runtime.interrupt(turn.thread_id)
        except Exception as exc:  # the run still ends through the SDK
            _LOG.warning("run %s: interrupt failed: %s", turn.run_id, type(exc).__name__)

    def _forget(self, turn: _Turn) -> None:
        turn.ended = True
        turn.settled.set()
        if self.computer is not None:
            # Ending C1 waits for its process; off the loop. No call starts it again: the turn
            # counts as ended for `computer_binding` from here on.
            self._spawn(asyncio.to_thread(self.computer.end_run, turn.run_id))
        if turn.stage_task is not None:
            turn.stage_task.cancel()
        if self._turns.get(turn.thread_id) is turn:
            del self._turns[turn.thread_id]
        self._by_run.pop(turn.run_id, None)
        self._prepared.pop(turn.run_id, None)
        self._anchors.pop(turn.run_id, None)
        self._inbound.pop(turn.run_id, None)
        self._teams.pop(turn.run_id, None)
        self._notices.discard(turn.run_id)
        self._cloud_runs.discard(turn.run_id)
        lost = [said for said in turn.said if said.state is not OutboxState.SENT]
        missed = [said for said in lost if not said.aside]
        if any(said.state is OutboxState.FAILED or turn.handle.finished for said in missed):
            # Else the adapter stops, and the outbox keeps the answer for its next start.
            code = next((said.code for said in missed if said.code), "not_sent")
            _LOG.warning("run %s: the person did not get an answer code=%s", turn.run_id, code)
        if self.cloud is not None:
            end = turn.handle.decided_end
            self.cloud.end_run(
                turn.run_id,
                turn.thread_id,
                # An answer the server never took settles nothing (28 19.2).
                completed=end is not None and end[0] == "completed" and not lost,
                stopped=turn.handle.cancel_reason in _PERSON_STOPS,
            )

    def _spawn(self, coro: Any) -> asyncio.Task[Any]:
        task: asyncio.Task[Any] = asyncio.ensure_future(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        task.add_done_callback(_log_task_failure)
        return task

    # ---- follow-ups and interactions ---------------------------------------------------------

    async def on_followup(self, inv: Invocation, run: RunHandle) -> None:
        """A follow-up of a running or waiting run (09 7, 11.6, 17.5; Design note 11).

        Args:
            inv: The ``agent.followup``.
            run: The run.
        """
        turn = self._by_run.get(run.run_id)
        message_id = inv.payload.message_id
        if turn is None or turn.dropped or turn.handle.cancelled.is_set():
            code = "stopped" if turn is not None else "no_turn"
            _LOG.info("run %s: follow-up %s not steered code=%s", run.run_id, message_id, code)
            await self._refuse_after_stop(turn)
            return
        if turn.card is not None:
            # The answer to the open card, in both modes: the SDK resumed the run already. The
            # server disabled every open card (11.6), so the text answers a question if one
            # waits, and every other prompt is refused.
            under = [card for card, _ in turn.older]
            card = next(
                (c for c in (turn.card, *reversed(under)) if self._question_waits(c)), turn.card
            )
            others = [c for c in (*under, turn.card) if c is not card]
            try:
                await self._disable_cards(turn)
                message = await self._followup_message(run, message_id)
                if message is not None and await self.store.claim(_claim_key(turn.run_id, card)):
                    await self._answer_card(turn, card, message)
                for other in others:
                    if await self.store.claim(_claim_key(turn.run_id, other)):
                        await self.runtime.answer_card(other, "")
            except asyncio.CancelledError:
                # A stop cancels this task (the SDK resumed the run for it), also during the
                # file wait of D-FMS-8: interrupt Hermes' turn as _until_settled does (09 8).
                _LOG.info("run %s: follow-up %s not steered code=stopped", run.run_id, message_id)
                await self._abandon(turn)
                raise
            await self._until_settled(turn)
            return
        async with turn.followup_order:
            await self._pass_followup(turn, run, message_id)

    async def _pass_followup(self, turn: _Turn, run: RunHandle, message_id: UUID) -> None:
        """Pass one follow-up on: steered into the turn, a turn of its own, or left queued.

        A follow-up with files is steered as text that names each file by its path in Hermes's
        media cache once the server's check of its files ended (D-FMS-1, D-FMS-2); Hermes steers
        text only. A file that may still come (audio, still checked, not loaded) leaves the
        follow-up ``queued`` for the server's follow-on run, after its other content was steered
        with a note (D-FMS-3). Every follow-up that is not steered gets one log line with the
        reason (D-FMS-6).
        """
        message = await self._followup_message(run, message_id)
        if message is None:
            _LOG.info("run %s: follow-up %s not steered code=not_readable", run.run_id, message_id)
            return
        content: _FollowupContent | None = None
        if message.attachments:
            message = await self._files_final(turn, run, message)
            if turn.dropped or turn.handle.finished:
                code = "stopped" if turn.dropped else "run_ended"
                _LOG.info("run %s: follow-up %s not steered code=%s", run.run_id, message_id, code)
                return
            content = await self._followup_content(run, message)
            if content.later is not None and not content.worth:
                _LOG.info(
                    "run %s: follow-up %s not steered code=%s",
                    run.run_id,
                    message_id,
                    content.later,
                )
                return
        if turn.held and not self._takes_text(turn):
            # The run holds background work: the follow-up is a turn of its own (09 17.12).
            if content is not None and content.later is not None:
                _LOG.info(
                    "run %s: follow-up %s not steered code=%s",
                    run.run_id,
                    message_id,
                    content.later,
                )
                return
            _LOG.info("run %s: follow-up %s not steered code=own_turn", run.run_id, message_id)
            if content is not None:
                turn.prepared[message_id] = content
            turn.pending.append(message)
            self._touch(turn)
            return
        text = _said(
            turn, message, content.steer_text if content is not None else _content(message)
        )
        if content is not None and content.later is None:
            turn.prepared[message_id] = content  # for a turn of its own
        if await self._into_turn(turn, text, message):
            if content is not None and content.later is not None:
                # Steered without a file that may still come: the follow-on run brings it all.
                _LOG.info(
                    "run %s: follow-up %s steered, left queued code=%s",
                    run.run_id,
                    message_id,
                    content.later,
                )
                return
            with contextlib.suppress(ValueError):
                run.patch.followup_delivered(message_id)
            turn.steered.append(message_id)
            return
        _LOG.info(
            "run %s: follow-up %s not steered code=%s", run.run_id, message_id, self._why_not(turn)
        )
        if content is not None and content.later is not None:
            return
        # Not taken by this turn: a turn of its own if the run comes to hold background
        # work; otherwise it stays queued for the follow-on run (09 7).
        turn.pending.append(message)

    def _takes_text(self, turn: _Turn) -> bool:
        """Whether a turn of a run that holds work runs now and still takes a person's text.

        Such a turn, for example the one Hermes starts itself for a finished process, can work
        for long; only its model replies tell that it goes on (`_into_turn`). A follow-up that
        waits already goes first.
        """
        return (
            self.busy_mode == BusyMode.STEER
            and turn.hermes_open
            and not turn.final_reply
            and not turn.failed_result
            and not turn.pending
            and self.runtime.turn_running(turn.thread_id) is not False
        )

    def _why_not(self, turn: _Turn) -> str:
        """The log code of a follow-up `_into_turn` did not pass (D-FMS-6)."""
        if self.busy_mode != BusyMode.STEER:
            return f"busy_mode_{self.busy_mode}"
        if turn.dropped:
            return "stopped"
        if turn.ended:
            return "turn_ended"
        if turn.waiting:
            return "session_busy"
        return "turn_answered"

    async def _files_final(self, turn: _Turn, run: RunHandle, message: Message) -> Message:
        """The follow-up read again until the server's check of its files ended (12 10).

        The server delivers a follow-up when the message is stored, also while a file is still
        checked. The message is read every ``hermes_adapter.background_poll_interval`` until
        every file but audio is final, the run is stopped or ended, or
        ``hermes_adapter.followup_file_wait`` passed; a file still not ready then is left to the
        follow-on run (D-FMS-3).
        """
        deadline = time.monotonic() + self.settings.followup_file_wait
        while not followup_files_final(message.attachments):
            if turn.dropped or turn.handle.finished:
                return message
            if time.monotonic() >= deadline:
                _LOG.info("run %s: follow-up %s files not ready", run.run_id, message.id)
                return message
            await asyncio.sleep(self.settings.background_poll_interval)
            message = await self._followup_message(run, message.id) or message
        return message

    async def _followup_content(self, run: RunHandle, message: Message) -> _FollowupContent:
        """What a follow-up with files gives the running turn (D-FMS-2, D-FMS-3).

        Its files take the trigger's path into Hermes's media cache (`_load_files`). The steered
        text has a line per cached file with its path, the notes of files not passed on, the
        inlined texts and the person's text; a turn of its own gets the files as media instead
        of the lines. Audio, a file still checked and one the server did not hand out are
        ``later``: the follow-on run brings them.
        """
        items = followup_attachments(message.attachments)
        loaded = await self._load_files(run, [i for i in items if not is_audio(i)])
        lines: list[str] = []
        notes: list[str] = []
        texts: list[str] = []
        media: list[InboundMedia] = []
        later: str | None = None
        final_notes = False
        for item in loaded:
            if item.cached is None:
                reason = item.reason or "unavailable"
                if reason in LATER_REASONS:
                    later = later or reason
                    notes.append(later_note(item.attachment, reason))
                else:
                    final_notes = True
                    notes.append(undelivered_note(item.attachment, reason))
                continue
            media.append(item.cached)
            if item.text is not None:
                texts.append(item.text)
            elif item.too_long is not None:
                notes.append(item.too_long)
            lines.append(
                file_line(item.attachment, item.cached.path, inlined=item.text is not None)
            )
        for attachment in items:
            if is_audio(attachment):
                later = later or "audio"
                notes.append(later_note(attachment, "audio"))
        person = _content(message) if _content(message).strip() else ""
        said = person or (NO_TEXT if media or final_notes else "")
        steer = [*lines, *notes, *texts, said] if said else [*lines, *notes, *texts]
        own = [*notes, *texts, said] if said else [*notes, *texts]
        return _FollowupContent(
            steer_text="\n\n".join(steer),
            turn_text="\n\n".join(own),
            media=tuple(media),
            later=later,
            worth=bool(person or media or final_notes),
        )

    async def _into_turn(self, turn: _Turn, text: str, message: Message) -> bool:
        """Pass a person's text into the running turn: the one place that may (09 7, 17.5).

        Only at ``steer`` and only while the turn runs and its last model reply called a tool: at
        ``queue``, after a reply without tool calls (the answer) and after the end Hermes would
        start a new turn with the text, which no run covers. Hermes reports the reply before it
        drains its last steer; a message before a tool call (sent the same way as the answer)
        leaves the turn open. A person's text carries the note that asks for an answer first.

        Returns:
            Whether the text was passed.
        """
        if (
            self.busy_mode != BusyMode.STEER
            or turn.ended
            or turn.dropped
            or turn.final_reply
            or turn.waiting
            or turn.session_command is not None
        ):
            # After the answer Hermes may have drained its last steer already; the server's
            # follow-on run takes the follow-up instead (09 7). A run of a session command has
            # no turn of its own to steer into (09 17.3).
            return False
        noted = _noted(turn, message, text)
        turn.passed[message.id] = (message, noted)
        await self.runtime.steer(turn.thread_id, noted, message.id)
        return True

    async def _answer_card(self, turn: _Turn, card: OpenCard, message: Message) -> None:
        """Answer the open card with a typed follow-up and acknowledge what Hermes took (09 7).

        A clarify gets the text; any other prompt is refused, because a text is no approval, and
        at ``steer`` the text reaches the still blocked turn first, so the turn takes it before
        it goes on. A text Hermes took is ``delivered`` now and ``absorbed`` when the turn
        completed, like a steered follow-up: left ``queued``, the server would start a follow-on
        run with the same text at the end of the run. An answer Hermes did not take (at ``queue``
        to a prompt that is refused, or when nothing waited for it) stays ``queued`` for that
        run. An answer with files gives the card the text a steered follow-up has, with the path
        of each file (D-FMS-8); one with a file that may still come (audio, not ready) is not
        acknowledged, and the follow-on run takes the whole message (17.6). One log line names
        every answer Hermes did not take (D-FMS-6).
        """
        run = turn.handle
        content: _FollowupContent | None = None
        if message.attachments:
            message = await self._files_final(turn, run, message)
            content = await self._followup_content(run, message)
        text = _content(message)
        if content is not None and content.worth:
            text = content.steer_text
        text = _said(turn, message, text)
        whole = content is None or content.later is None
        if card.request.kind is CardKind.CLARIFY:
            answered = await self.runtime.answer_card(card, text)
            taken = whole and answered is not None
            if answered is None:
                # Hermes no longer waits: its clarify expired and the turn went on (D-HAM-2).
                await self._notice(turn, cards.CLARIFY_EXPIRED_TYPED)
        else:
            taken = whole and await self._into_turn(turn, text, message)
            await self.runtime.answer_card(card, text)
        if taken:
            with contextlib.suppress(ValueError):
                run.patch.followup_delivered(message.id)
            turn.steered.append(message.id)
            if message.id not in turn.passed:  # the text of a question: the turn that asked has it
                (turn.read_internal if turn.internal else turn.read).add(message.id)
            return
        code = content.later if content is not None and content.later else "card_answer_not_taken"
        _LOG.info("run %s: follow-up %s not steered code=%s", run.run_id, message.id, code)

    async def _followup_message(self, run: RunHandle, message_id: UUID) -> Message | None:
        """A follow-up message read with the run's token, or ``None`` when the server refuses.

        The run context holds the messages before the triggering message only (09 4.6
        ``thread_context``), never a follow-up, which comes after it.
        """
        try:
            message = await run.client.call_as(
                Message, get_message.asyncio_detailed, message_id=message_id
            )
        except ProblemError as exc:
            _LOG.info("run %s: follow-up not read code=%s", run.run_id, exc.code)
            return None
        except httpx.TransportError:
            _LOG.info("run %s: follow-up not read code=transport_error", run.run_id)
            return None
        return message

    async def _refuse_after_stop(self, turn: _Turn | None) -> None:
        """End an answer that met the stop of its run as the stop itself ends.

        The SDK resumed the run for the answer; a handler that returned would let it end the run
        ``completed``.
        """
        if turn is not None:
            await self._abandon(turn)
            raise asyncio.CancelledError

    def _question_waits(self, card: OpenCard) -> bool:
        return card.request.kind is CardKind.CLARIFY and self.runtime.card_waits(card)

    async def _disable_cards(self, turn: _Turn) -> None:
        versions = dict(turn.card_versions)
        for _, more in turn.older:
            versions |= more
        turn.card, turn.card_versions, turn.older = None, {}, []
        for component_id, version in versions.items():
            try:
                await turn.handle.client.call(
                    update_component.asyncio_detailed,
                    component_id=component_id,
                    body=ComponentUpdate(state=ComponentUpdateState.DISABLED),
                    if_match=f'"{version}"',
                )
            except ProblemError as exc:  # the server disabled it with the follow-up already
                _LOG.info("run %s: component not disabled code=%s", turn.run_id, exc.code)
            except httpx.TransportError:
                _LOG.info("run %s: component not disabled code=transport_error", turn.run_id)

    async def on_interaction(self, inv: Invocation, run: RunHandle) -> None:
        """An interaction with a card of the run (09 11.4, 17.3; Design note 12).

        Args:
            inv: The ``interaction.created``.
            run: The run (resumed by the SDK with the interaction's token).
        """
        interaction = inv.payload.interaction
        turn = self._by_run.get(run.run_id)
        if turn is not None and (turn.dropped or turn.handle.cancelled.is_set()):
            # The click was on its way when the run was stopped: it allows nothing any more.
            await self._respond(run, interaction.id, InteractionRespondState.FAILED, None)
            await self._refuse_after_stop(turn)
        custom_id = str(interaction.custom_id) if isinstance(interaction.custom_id, str) else ""
        shown = [turn.card, *(c for c, _ in turn.older)] if turn and turn.card else []
        values = _values(interaction)
        card = next(
            (c for c in shown if cards.chosen_label(c, custom_id, values) is not None), None
        )
        if turn is None or card is None:
            await self._respond(run, interaction.id, InteractionRespondState.FAILED, None)
            if turn is not None and turn.card is not None and not turn.dropped:
                await run.await_input(cards.status_line(turn.card.request))
            return
        if not await self.store.claim(_claim_key(turn.run_id, card)):
            # This card of this run was answered before; nothing resolves twice, and the run
            # keeps waiting for its card instead of ending without an answer.
            await self._respond(run, interaction.id, InteractionRespondState.FAILED, None)
            if not turn.dropped:
                await run.await_input(cards.status_line(card.request))
            return
        if card is turn.card:
            turn.card, turn.card_versions = turn.older.pop() if turn.older else (None, {})
        else:
            turn.older = [entry for entry in turn.older if entry[0] is not card]
        more = turn.card is not None
        resolved = await self.runtime.resolve_callback(card, custom_id, values)
        if resolved is None:
            _LOG.info("run %s: nothing waited for the callback", run.run_id)
            # Hermes' prompt expired and the turn went on without the answer (D-HAM-2, D-FWW-3).
            clarify = card.request.kind is CardKind.CLARIFY
            expired = cards.CLARIFY_EXPIRED if clarify else cards.APPROVAL_EXPIRED
            await self._respond(run, interaction.id, InteractionRespondState.REJECTED, expired)
            await self._notice(turn, expired)
        else:
            await self._respond(run, interaction.id, InteractionRespondState.ACKNOWLEDGED, resolved)
        if more:
            await self._wait_for_open_card(turn, run)
        await self._until_settled(turn)

    async def _wait_for_open_card(self, turn: _Turn, run: RunHandle) -> None:
        """Put the run back to waiting for a card another answer left open.

        A card whose prompt Hermes gave up on meanwhile is dropped, so the run does not show
        that it waits while Hermes works.
        """
        while turn.card is not None and not self.runtime.card_waits(turn.card):
            turn.card, turn.card_versions = turn.older.pop() if turn.older else (None, {})
        if turn.card is not None and not turn.dropped:
            await run.await_input(cards.status_line(turn.card.request))

    async def _notice(self, turn: _Turn, text: str) -> None:
        """A short message of the run that tells the person what happened to their answer."""
        if turn.dropped:
            return
        with self._bound(turn):
            entry = await turn.handle.send(text, kind="text")
        if entry.message_id is None:
            _LOG.info("run %s: notice not posted code=%s", turn.run_id, entry.problem_code)

    async def _respond(
        self,
        run: RunHandle,
        interaction_id: UUID,
        state: InteractionRespondState,
        label: str | None,
    ) -> None:
        body = InteractionRespond(state=state)
        if label:
            body.response = InteractionResponse(text=label[: cards.MAX_RESPONSE_CHARS])
        try:
            await run.client.call(
                respond_to_interaction.asyncio_detailed, interaction_id=interaction_id, body=body
            )
        except ProblemError as exc:
            _LOG.info("run %s: interaction answer refused code=%s", run.run_id, exc.code)
        except httpx.TransportError:
            _LOG.info("run %s: interaction answer not sent code=transport_error", run.run_id)

    async def _until_settled(self, turn: _Turn) -> None:
        """Wait until the run's ``execute`` returned or the run waits for a card again.

        The SDK ends a resumed run ``completed``, without metrics and costs, as soon as the
        handler of the answer returns while the run neither ended nor waits (the end of handler
        work in `bothy_sdk.adapter`). So this returns only after ``execute`` sent the run's own
        end, with usage, costs and title: not when the turn ended (its end follows), and not
        while the run holds background work (09 17.3, 17.12; R-AG-44, AUD-HA1/1).
        """
        turn.settled.clear()
        if self._by_run.get(turn.run_id) is not turn or turn.card is not None:
            return
        try:
            await turn.settled.wait()
        except asyncio.CancelledError:
            await self._abandon(turn)
            raise

    # ---- commands and reports without a run -------------------------------------------------

    async def on_command(self, inv: Invocation, run: RunHandle | None) -> None:
        """A control command (``command.invoked``): run it in Hermes, post the reply (09 10.4).

        Only the control commands of `bothy_hermes_adapter.hermes_commands` run; Hermes gets the
        bare command line from the adapter's control sender, never an option value. Each text
        Hermes answers becomes a message of the agent in the thread, without a run.

        Args:
            inv: The ``command.invoked`` invocation (its token was checked by the SDK).
            run: The adapter's run the command names, if any (not used: no run is changed).
        """
        del run
        payload = inv.payload
        name = str(getattr(payload, "command_name", ""))
        thread_id = getattr(payload, "thread_id", None)
        known = COMMAND_CLASSES.get(name, ("", ""))[0] == "control"
        if not getattr(payload, "control", False) or not known or not isinstance(thread_id, UUID):
            _LOG.info("command %s not run: no control command of this adapter", payload.command_id)
            return
        if await self._in_mirror_post(thread_id):
            _LOG.info("command %s not run: mirror post", payload.command_id)
            if await self._first_mirror_notice(thread_id):
                with contextlib.suppress(Exception):
                    await self._post_own(thread_id, MIRROR_READ_ONLY)
            return
        person = getattr(payload, "invoked_by", None)
        request = CommandRequest(
            thread_id=thread_id,
            channel_id=payload.channel_id,
            user_id=inv.claims.sub,
            user_name=str(getattr(person, "display_name", "") or ""),
            text=command_text(name),
        )
        try:
            texts = await self.runtime.run_command(request)
        except Exception as exc:  # Hermes failed the command: a notice instead of its reply
            _LOG.warning("command %s failed in Hermes: %s", payload.command_id, type(exc).__name__)
            texts = [COMMAND_FAILED.format(name=name)]
        for text in texts:
            if not text.strip():
                continue
            try:
                await self._post_own(thread_id, text)
            except Exception as exc:  # a refusal or an unreachable server: the reply is lost
                _LOG.info(
                    "command %s: reply not posted: %s", payload.command_id, type(exc).__name__
                )

    async def _post_own(self, thread_id: UUID, text: str) -> UUID | None:
        """A message of the agent without a run (09 14): one ``createMessage``.

        Not through the outbox: a refusal such as ``403`` must reach Hermes as a failure at
        once, while the outbox keeps such an entry pending and sends it again at every
        reconnect. The client repeats the same ``client_msg_id`` on a transient failure, so a
        retry never posts twice.
        """
        client = self._client
        if client is None:
            raise ReportError("the adapter is not connected")
        body, was_cut = cut_with_note(text, self.settings.max_message_bytes)
        if was_cut:
            _LOG.warning("thread %s: message cut to the message limit code=message_cut", thread_id)
        try:
            with client.unbound():
                return await direct_send(client, thread_id, body)
        except ProblemError as exc:
            _LOG.info("thread %s: message refused code=%s", thread_id, exc.code)
            raise ReportError(f"refused by the server: {exc.code}") from None

    async def on_report(
        self, chat_id: str, thread_id: str | None, text: str, job_id: str | None = None
    ) -> UUID | None:
        """A message Hermes sends without an invocation: a report of the agent (09 14, 17.9).

        A cron job's delivery goes to the collect channel (`bothy_hermes_adapter.reports`).

        Args:
            chat_id: Hermes' ``chat_id`` (the channel).
            thread_id: Hermes' ``thread_id`` (a fixed thread), if any.
            text: The report.
            job_id: The ``job_id`` of the send's metadata (a cron job of Hermes' scheduler).

        Returns:
            The message or the new forum post.

        Raises:
            ReportError: Nothing was posted; the reason names no content.
        """
        target = parse_target(chat_id, thread_id)
        client = self._client
        if client is None:
            raise ReportError("the adapter is not connected")
        return await post_report(
            client,
            target,
            text,
            max_bytes=self.settings.max_message_bytes,
            send=self._post_own,
            cron=cron_job(text, job_id) if self.settings.cron_collect else None,
            cron_channel=self.settings.cron_channel,
        )

    async def on_event(self, envelope: Envelope) -> None:
        """``agent.config_changed``: forget the cached channel configuration.

        Args:
            envelope: The event.
        """
        if envelope.type == "agent.config_changed":
            self._channels.clear()

    # ---- what Hermes reports during a turn ---------------------------------------------------

    def _active(self, thread_id: UUID) -> _Turn | None:
        turn = self._turns.get(thread_id)
        if turn is None or turn.dropped or turn.ended or turn.live is None or turn.waiting:
            return None
        if turn.abort_reason is not None:
            return None  # the run ends with the abort; nothing of the turn is sent any more
        return turn

    @contextlib.contextmanager
    def _bound(self, turn: _Turn) -> Iterator[None]:
        with turn.handle.bound():
            yield

    def on_status(self, thread_id: UUID, text: str | None) -> None:
        """A status sentence (``set_status_text``); opens or closes a step."""
        turn = self._active(thread_id)
        if turn is not None and turn.live is not None:
            if text is not None and turn.held and turn.own_turns == 0:
                turn.internal = True  # a turn Hermes started itself is at work (17.12)
            self._touch(turn)
            with self._bound(turn):
                turn.live.status(text)

    def on_tool_event(self, thread_id: UUID, preview: str, call_id: str | None, done: bool) -> None:
        """A tool event (``format_tool_event``); opens or closes a step."""
        turn = self._active(thread_id)
        if turn is not None and turn.live is not None:
            with self._bound(turn):
                turn.live.tool_event(preview, call_id, done)

    def on_draft(self, thread_id: UUID, text: str) -> None:
        """A draft (``send_draft``); replaces ``/last_text_excerpt``."""
        turn = self._active(thread_id)
        if turn is not None and turn.live is not None:
            with self._bound(turn):
                turn.live.draft(text)

    def on_interim(self, thread_id: UUID, text: str, *, marked: bool) -> bool:
        """A send of a turn that is progress, not the answer: shown as the draft (09 17.3).

        Hermes posts text in front of a tool call with ``send`` on its own platforms: streamed,
        it finalizes the text before the tool boundary with a plain send; not streamed, it sends
        it as commentary marked ``_interim_send`` (as it marks heartbeats and notices that are
        not the turn's final). A message would put that progress between the answers, so the
        text replaces ``/last_text_excerpt`` instead (D-ADAPTER-INTERIM-1).

        Args:
            thread_id: The thread of the send.
            text: The text.
            marked: Whether Hermes marked the send ``_interim_send``.

        Unmarked, a send is progress only on a positive sign: it is the text of a model reply of
        this Hermes turn that asked for tools, and not the turn's last reply. Hermes sends it from
        a queue of its own, so it may come after the next reply or after the loop ended. Any other
        unmarked send is the answer, also the error or limit text the gateway sends when a model
        request fails: it is no model reply. What answers a person's follow-up is posted
        by the adapter itself (`on_model_reply`), so Hermes' send of it is progress too; a marked
        send of a reply without tool calls tells that Hermes goes on after it.

        Returns:
            True when the send is progress (marked, or text of a model reply that asked for
            tools); it is then no message.
        """
        turn = self._active(thread_id)
        if turn is None:
            return marked
        seen = self._as_sent(text)
        if marked and turn.unsent is not None and _same(seen, turn.unsent[0]):
            self._turn_goes_on(turn)
        if not marked and not self._progress(turn, text):
            return False
        turn.progress.add(_words(seen))
        shown = any(_same(seen, said.text) for said in turn.said)  # a message already
        if turn.live is not None and text.strip() and not shown:
            self._touch(turn)
            with self._bound(turn):
                turn.live.draft(text)
        return True

    async def on_answer(
        self, thread_id: UUID, text: str, reply_to: str | None, *, preview: bool = False
    ) -> str | None:
        """The answer (``send``): one message of the run with a stored ``client_msg_id``.

        A ``preview`` is the first send of Hermes' edit transport (``expect_edits``): a partial
        text with a cursor that Hermes edits up to its final text. It is shown as the draft and
        posted once, with the text of the edit that finalizes it (or its last text at the end of
        the run), so the answer is never edited after it was written: the server hands on only
        an unedited answer (09 3.9.4, FEAT-TEAM-CHANNEL-ADAPTER D-TCA-8).

        Returns:
            The ID Hermes may edit later, or ``None`` when no run of this adapter is active in the
            thread (nothing is sent).
        """
        turn = self._active(thread_id)
        if turn is None or turn.live is None:
            return None
        if preview:
            key = f"{_PREVIEW}{uuid7()}"
            turn.previews[key] = (text, reply_to)
            self._touch(turn)
            with self._bound(turn):
                turn.live.draft(text)
            return key
        silent = (turn.noting or turn.asking) and turn.final_text == ""
        if silent and self.runtime.silence_notice(text) and not await self._unanswered(turn):
            # Hermes takes the note of an ended order for a person's message and replaces the
            # model's silence. Silence answers a note, so the end is told (28 19.6). It also ends
            # the turn of a follow-up that has its answer already.
            _LOG.info("run %s: a turn that owes nobody an answer stayed silent", turn.run_id)
            self._results_answered(turn)
            return str(uuid4())
        return await self._post_answer(turn, text, reply_to)

    async def _unanswered(self, turn: _Turn) -> bool:
        """Whether a person's follow-up waited at the last reply and got no message of the run."""
        await self._said_out(turn)
        return turn.owed > 0 and not any(
            said.settles and said.question == turn.owed and said.state is not OutboxState.FAILED
            for said in turn.said
        )

    async def _post_answer(self, turn: _Turn, text: str, reply_to: str | None) -> str | None:
        """Post one answer of Hermes; returns its key, ``None`` when it was refused.

        An answer the person has already as a message of the run, or gets, is not posted again
        (`_repeats`). One the outbox holds counts as delivered, also while the server does not take
        it: Hermes would send a copy.
        """
        seen = self._as_sent(text)
        said = await self._delivered(turn, seen)
        if said is None:
            # The final text again with more behind it (a footer): only that is new.
            final = (turn.final_text or "").strip()
            head, _, rest = seen.strip().partition(f"{final}\n\n") if final else ("", "", "")
            if rest and not head and await self._delivered(turn, final) is not None:
                await self.store.put_answer(turn.thread_id, text)
                text = rest
            said = self._answer(turn, text, reply_to)
            if said.sending is not None:
                # Hermes may give up waiting and cancel its send: the post goes on.
                await asyncio.wait({said.sending})
            return said.key
        if said.state is OutboxState.SENT:
            self._results_answered(turn)
        # Hermes' ledger may send it again in Hermes' own form of the text.
        await self.store.put_answer(turn.thread_id, text)
        return said.key or str(said.client_msg_id)

    async def _delivered(self, turn: _Turn, text: str) -> _Said | None:
        """The message with which the person has the text; waits for one on its way."""
        while (said := _repeats(turn, text)) is not None:
            if said.sending is not None and not said.sending.done():
                await asyncio.wait({said.sending})
            if said.state is OutboxState.PENDING:
                await self._refresh(turn, said)
            if said.state is not OutboxState.FAILED:
                break  # a refused one the person does not have
        return said

    def _answer(self, turn: _Turn, text: str, reply_to: str | None) -> _Said:
        """Start the post of an answer: from now on it is on its way to the person."""
        seen = self._as_sent(text)
        # Whether it is the reply that answers a follow-up, as long as Hermes has not gone on.
        waits = turn.unsent is not None and _same(seen, turn.unsent[0])
        late = turn.final_text is not None
        said = _Said(seen, turn.owed, answer=True, settles=waits, late=late)
        turn.said.append(said)
        said.sending = self._spawn(self._post_sent(turn, said, text, reply_to))
        return said

    async def _post_sent(self, turn: _Turn, said: _Said, text: str, reply_to: str | None) -> None:
        """The post of `_answer`, behind what was said earlier."""
        async with turn.posting:
            state: OutboxState | None = None
            try:
                if turn.live is not None and not turn.dropped and turn.abort_reason is None:
                    state = await self._send_answer(turn, said, text, reply_to)
            except Exception as exc:  # only what the outbox did not store may be sent again
                _LOG.warning("run %s: answer not sent: %s", turn.run_id, type(exc).__name__)
                known, state = await self._outbox_state(turn, said)
                if not known:
                    state = OutboxState.PENDING
            if state in (OutboxState.SENT, OutboxState.PENDING):
                said.key = said.key or str(said.client_msg_id)
            self._settled(turn, said, state)

    async def _send_answer(
        self, turn: _Turn, said: _Said, text: str, reply_to: str | None
    ) -> OutboxState:
        # Recorded before the send: whatever the outbox does with it, a later copy from Hermes'
        # delivery ledger is the same answer (`recovered_duplicate`).
        await self.store.put_answer(turn.thread_id, text)
        # Streamed, Hermes puts an empty line in front of a text that follows a tool call.
        sent = text = text.strip("\n")
        if not turn.request_answered and not turn.notice_input:
            # The run's first answer: a silent reply to a request that mentions this member is
            # never lost (FIX-TEAM-HANDOFF-NOT-NOTHING).
            working = (
                turn.team is not None
                and self.cloud is not None
                and is_silent_reply(text)
                and await self.cloud.working(turn.run_id)
            )
            text = team_reply(text, turn.team, turn.speaker, working=working)
        if said.settles:
            text = text.strip()  # as the adapter would post it
        entry = await self._send(turn, text, said, _quote(turn, reply_to))
        if entry.message_id is not None:
            said.key = str(entry.message_id)
            turn.answers[said.key] = (entry.message_id, int(entry.message_version or 1))
            # Hermes' own text: a later edit to the same text (the silent reply a notice replaced)
            # is never sent, so it never turns the notice back into silence.
            turn.posted[said.key] = sent
        if entry.state is not OutboxState.FAILED:
            turn.request_answered = turn.request_answered or not said.settles
        return entry.state

    async def _post_final(self, turn: _Turn, *, unsent: bool = False) -> None:
        """Post the text a Hermes turn ended with when the person does not get it otherwise.

        Hermes may end a turn with an earlier text (the last reply is empty or only a silence
        marker, or repeats it). That text stood in front of a tool call, so its send was progress;
        streamed, Hermes counts it as delivered, or drops a very short one, and sends nothing more
        (D-ADAPTER-INTERIM-3).

        Args:
            turn: The run's turn.
            unsent: A turn of the adapter ended well: any final text is due that Hermes sent
                nothing for. No cause is known; the warning tells of it.
        """
        final = self._missing_final(turn, unsent=unsent)
        if final is None:
            return
        known = _words(turn.final_text or "") in turn.progress
        said = self._answer(turn, final, None)
        if said.sending is not None:
            await asyncio.wait({said.sending})
        if not known and said.state is not OutboxState.FAILED:
            _LOG.warning(
                "run %s: final text posted by the adapter code=final_not_sent", turn.run_id
            )

    def _missing_final(self, turn: _Turn, *, unsent: bool = False) -> str | None:
        """Hermes' final text when the person neither has it nor gets it.

        What went out after Hermes named the text decides: it may hold more than the text (a
        footer), a refused one is not tried again, and a text that was no progress is not missing
        when Hermes sent something else for it (a file, a changed text).
        """
        final = _words(turn.final_text or "")
        if not final or turn.abort_reason is not None or turn.dropped:
            return None
        if _repeats(turn, turn.final_text or "") is not None:
            return None
        late = [f" {_words(said.text)} " for said in turn.said if said.late and not said.past]
        if any(f" {final} " in text for text in late):
            return None
        if final not in turn.progress and (late or not unsent):
            return None
        clean = self.runtime.visible_text(turn.final_text or "")
        return (clean or "").strip() or None  # never a text that cannot be cleaned (D-HAF-9)

    async def _send(
        self, turn: _Turn, text: str, said: _Said | None, quote: UUID | None = None
    ) -> OutboxEntry:
        """Send one message of the run through the outbox."""
        with self._bound(turn):
            if turn.live is not None:
                turn.live.answer()
            # One message, never several (M4-47): above max_message_bytes the head stays the
            # text and the rest goes as one attachment (D-M4-47-5).
            entry = await send_long_message(
                turn.handle.client,
                turn.handle.outbox,
                turn.thread_id,
                turn.channel_id,
                text,
                max_content_bytes=self.settings.max_message_bytes,
                run_id=turn.run_id,
                reply_to_message_id=quote,
                client_msg_id=said.client_msg_id if said is not None else None,
            )
        if said is not None:
            said.code = entry.problem_code
        self._touch(turn)
        return entry

    def _say(self, turn: _Turn, said: _Said) -> None:
        """Send a text to the person now, or go on with one whose outcome is not known."""
        if said not in turn.said:
            turn.said.append(said)
        if said.sending is None or said.sending.done():
            said.sending = self._spawn(self._post_said(turn, said))

    async def _post_said(self, turn: _Turn, said: _Said) -> None:
        """One message of the run in front of its final answer (D-HAF-2, D-HAF-3).

        It mentions nobody, so it hands nothing on (09 3.9.4), and quotes nothing. Its
        ``client_msg_id`` is stored in the outbox before the first send: when the outcome is not
        known, the same message goes out again, never a second one.
        """
        async with turn.posting:
            if said.state in (OutboxState.SENT, OutboxState.FAILED):
                return
            state = None  # never sent, so the outbox cannot hold it
            if said.state is not None:
                known, state = await self._outbox_state(turn, said)
                if not known:
                    return  # it stays pending; the next attempt asks again
            if state in (OutboxState.SENT, OutboxState.FAILED):
                self._settled(turn, said, state)
                return
            if self._active(turn.thread_id) is not turn:
                self._settled(turn, said, state)
                return
            text = _MENTION.sub("", said.text)
            said.barred = False
            try:
                if state is None:
                    await self.store.put_answer(turn.thread_id, said.text)
                    entry = await self._send(turn, text, said)
                else:  # stored: the outbox sends its entry again
                    with self._bound(turn):
                        entry = await turn.handle.outbox.send_message(
                            turn.thread_id, text, client_msg_id=said.client_msg_id
                        )
                    said.code = entry.problem_code
                if entry.problem is not None:
                    said.code = entry.problem.code
                    said.barred = entry.problem.status == _FORBIDDEN
                state = entry.state
            except Exception as exc:  # only what the outbox did not store may be said again
                _LOG.warning("run %s: message not sent: %s", turn.run_id, type(exc).__name__)
                known, state = await self._outbox_state(turn, said)
                if not known:
                    state = OutboxState.PENDING
            self._settled(turn, said, state)

    async def _refresh(self, turn: _Turn, said: _Said) -> None:
        """Note what became of an unconfirmed message since; it stays so when nobody knows."""
        known, state = await self._outbox_state(turn, said)
        if known:
            self._settled(turn, said, state)

    async def _outbox_state(self, turn: _Turn, said: _Said) -> tuple[bool, OutboxState | None]:
        """Whether the outbox can be read, and its state of a message (``None``: not stored)."""
        try:
            entry = await turn.handle.outbox.store.by_key(str(said.client_msg_id))
        except Exception as exc:  # not known: never a reason for a second message
            _LOG.warning("run %s: outbox not readable: %s", turn.run_id, type(exc).__name__)
            return False, None
        if entry is None:
            return True, None
        said.code = entry.problem_code
        return True, entry.state

    def _settled(self, turn: _Turn, said: _Said, state: OutboxState | None) -> None:
        """Note what became of a message; one the server has answers its follow-up.

        One the outbox does not hold any more failed.
        """
        said.state = state or OutboxState.FAILED
        if state is OutboxState.SENT:
            # The person has the text now, so an earlier refusal of the same one is no loss.
            turn.said = [
                s
                for s in turn.said
                if s.state is not OutboxState.FAILED or not _same(s.text, said.text)
            ]
            if said.settles:
                turn.answered = max(turn.answered, said.question)
            self._results_answered(turn)

    async def _said_out(self, turn: _Turn, *, last: bool = False) -> bool:
        """Wait for the messages on their way: a run never ends in front of them.

        Args:
            turn: The run's turn.
            last: The run ends now, and the server refuses a message of an ended run: one it did
                not take yet is tried again, more and more rarely, until it takes or refuses it,
                or the run is over.

        Returns:
            Whether the server has every answer that was tried again.
        """
        tried: list[_Said] = []
        clock, tick = turn.handle.client.clock, self.settings.background_poll_interval
        pause, due = tick, clock.monotonic()
        while True:
            pending = []
            if last and clock.monotonic() >= due:
                pending = [s for s in turn.said if s.state is OutboxState.PENDING]
            tried += [s for s in pending if s not in tried]
            for said in pending:
                self._say(turn, said)
            sending = {
                s.sending for s in turn.said if s.sending is not None and not s.sending.done()
            }
            if sending:
                await asyncio.wait(sending)
            left = last and any(s.state is OutboxState.PENDING and not s.barred for s in turn.said)
            over = turn.handle.finished or self._active(turn.thread_id) is not turn
            if over or not left:
                return all(s.state is OutboxState.SENT or s.aside for s in tried)
            if pending:
                due = clock.monotonic() + pause
                pause = min(2 * pause, max(tick, _MAX_RETRY_PAUSE))
            await clock.sleep(tick)  # a stop is seen after one tick, however long the pause

    def _as_sent(self, text: str) -> str:
        """A text of Hermes in the form of the adapter's own ones, to compare it with them.

        Every text the adapter keeps or posts by itself went through the same clean-up
        (`Runtime.visible_text`), and Hermes does not mask the same in every way of sending.
        """
        clean = self.runtime.visible_text(text)
        return text if clean is None else clean

    def _answer_followup(self, turn: _Turn, text: str, question: int) -> None:
        """Post a reply's text as the answer to a follow-up.

        While the outcome of an earlier answer to the same follow-up is not known, that one is
        sent again and the new text stays progress: one question never gets two messages so.
        """
        for said in turn.said:
            open_ = said.state in (None, OutboxState.PENDING)
            if said.settles and said.question == question and open_:
                self._say(turn, said)
                return
        self._say(turn, _Said(text, question))

    def _turn_goes_on(self, turn: _Turn) -> None:
        """Hermes did not end the turn with its last reply, which would have been the answer."""
        waits, turn.unsent = turn.unsent, None
        if waits is not None and waits[1] > turn.answered:
            self._answer_followup(turn, *waits)

    def _pop_notice(self, run_id: UUID) -> bool:
        """Whether the run's input is a member's notice of an unanswered request (once)."""
        if run_id in self._notices:
            self._notices.discard(run_id)
            return True
        return False

    async def recovered_duplicate(self, thread_id: UUID | None, content: str) -> bool:
        """Whether ``content`` is a reply Hermes sends again that this adapter took over already.

        Hermes' delivery ledger sends a final reply again, behind a notice that it may be a
        duplicate, when the first send failed or the gateway restarted during it. An answer the
        adapter took over for a run is the outbox's to deliver, also after a restart, and a
        refused one ended its run with the error; posting the copy as a report without a run
        would show the text twice or detached from its run (09 17.3).

        Args:
            thread_id: The thread Hermes names (its ``metadata`` ``thread_id``), if any.
            content: The text of the send.

        Returns:
            True when the send carries the notice and its reply was an answer in the thread.
        """
        reply = recovered_reply(content)
        if reply is None or thread_id is None:
            return False
        return await self.store.answered(thread_id, reply)

    async def on_edit(self, thread_id: UUID, message_id: str, text: str, finalize: bool) -> bool:
        """An edit of an own answer: buffered; one ``updateMessage`` at ``finalize``.

        Returns:
            Whether the message is an own answer of the active run.
        """
        turn = self._active(thread_id)
        if turn is not None and message_id in turn.previews:
            return await self._edit_preview(turn, message_id, text, finalize)
        if turn is not None:
            had = [s.text for s in turn.said if str(s.client_msg_id) == message_id]
            if had and _same(self._as_sent(text), had[0]):
                return True  # a final answer the person had already (`_repeats`)
        if turn is None or message_id not in turn.answers:
            return False
        turn.edits[message_id] = text
        if finalize:
            with self._bound(turn):
                await self._flush_edits(turn, only=message_id)
        return True

    async def _edit_preview(self, turn: _Turn, key: str, text: str, finalize: bool) -> bool:
        """An edit of a preview: the new draft, or at ``finalize`` the one post of the answer."""
        _, reply_to = turn.previews[key]
        if not finalize:
            turn.previews[key] = (text, reply_to)
            self._touch(turn)
            if turn.live is not None:
                with self._bound(turn):
                    turn.live.draft(text)
            return True
        del turn.previews[key]
        if self._progress(turn, text):
            # The text in front of a tool call, which the edit transport closes with a
            # finalizing edit: progress in the live box, never an answer (D-ADAPTER-INTERIM-1).
            # Reported as not delivered, like `on_interim`. Hermes may count it as delivered
            # all the same and make it the turn's final answer: `_post_final`.
            turn.progress.add(_words(self._as_sent(text)))
            with self._bound(turn):
                turn.live.draft(text)  # type: ignore[union-attr] # _active checked the live box
            return False
        with self._bound(turn):
            posted = await self._post_answer(turn, text, reply_to)
        if posted is None:
            return False
        if posted in turn.answers:  # else the person had the text already
            # Hermes keeps editing under its own key: it names the posted answer from now on.
            turn.answers[key] = turn.answers.pop(posted)
            turn.posted[key] = turn.posted.pop(posted)
        return True

    async def _post_previews(self, turn: _Turn, *, completed: bool) -> None:
        """Previews Hermes never finalized: their last text without the cursor, once each.

        Only for a turn that completed: a stopped, aborted or failed turn posts no partial text,
        which would read as a finished answer (and hand work on in a team channel, 09 3.9.4).
        """
        post = completed and turn.abort_reason is None and not turn.dropped
        for key, (text, reply_to) in list(turn.previews.items()):
            del turn.previews[key]
            final = _without_cursor(text)
            if not post or not final or self._progress(turn, final):
                continue
            with self._bound(turn):
                posted = await self._post_answer(turn, final, reply_to)
            if posted in turn.answers:
                turn.answers[key] = turn.answers.pop(posted)
                turn.posted[key] = turn.posted.pop(posted)

    def _progress(self, turn: _Turn, text: str) -> bool:
        """Whether a text stood in front of a tool call of the Hermes turn (as `on_interim`).

        Hermes sends from a queue of its own, so the whole text of a reply may come after the next
        reply, and after the end of the loop (D-ADAPTER-INTERIM-3). A part of a reply counts only
        while the loop is open and the reply is the last one. A text taken as progress here that
        turns out to be the turn's final one is posted by `_post_final`.
        """
        text = self._as_sent(text)
        body = _words(text)
        if not body or _is_final(turn, text):
            return False
        if body in turn.progress:
            return True
        if not turn.hermes_open:
            return False
        if not turn.final_reply and body in _words(turn.reply_text):
            return True
        return any(_same(text, said.text) for said in turn.said if not said.answer)

    async def _flush_edits(
        self, turn: _Turn, only: str | None = None, *, completed: bool = True
    ) -> None:
        if only is None:
            await self._post_previews(turn, completed=completed)
            await self._post_final(turn)
        for key in [only] if only is not None else list(turn.edits):
            text = turn.edits.pop(key, None) if key is not None else None
            if text is None or key is None:
                continue
            body = self._cut(turn, text.strip("\n"))
            if turn.posted.get(key) == body:
                continue  # the same text: an edit would only mark the answer edited
            message_id, version = turn.answers[key]
            try:
                result = await turn.handle.client.call(
                    update_message.asyncio_detailed,
                    message_id=message_id,
                    body=MessageUpdate(content_md=body),
                    if_match=f'"{version}"',
                )
            except ProblemError as exc:
                _LOG.info("run %s: answer edit refused code=%s", turn.run_id, exc.code)
                continue
            except httpx.TransportError:
                _LOG.info("run %s: answer edit not sent code=transport_error", turn.run_id)
                continue
            new_version = getattr(result, "version", None)
            turn.answers[key] = (message_id, int(new_version) if new_version else version + 1)
            turn.posted[key] = body

    def _cut(self, turn: _Turn, text: str) -> str:
        cut, was_cut = cut_utf8(text.encode("utf-8"), self.settings.max_message_bytes)
        if was_cut:
            _LOG.info("run %s: answer cut to the message limit", turn.run_id)
        return cut

    async def on_file(
        self, thread_id: UUID, path: str, kind: MediaKind, caption: str | None, name: str | None
    ) -> FileSent:
        """A file Hermes sends with its answer: upload it and send it attached (09 17.3).

        The file must be a regular file (a symbolic link is not followed) within the server's
        ``file_max_upload_bytes``; it goes through an upload session of the run's channel and
        then as one message ``kind = text`` of the run with the caption as its text, a voice
        too: the server refuses ``kind = voice`` until its scan has made the file final (12
        8.1, ``409 file_not_ready``), and the scan runs only after ``completeUpload`` (12 3.4).
        Nothing is sent when a step fails; Hermes then tells the person itself.

        Returns:
            The message, or the code of why nothing was sent.
        """
        del kind  # every file goes as kind = text, a voice too (see above)
        turn = self._active(thread_id)
        if turn is None:
            return FileSent(None, "no_active_run")
        with self._bound(turn):
            limit = await self._upload_limit(turn)
            if limit is None:
                return FileSent(None, "limits_unavailable")
            try:
                local = await asyncio.to_thread(read_local_file, path, name, limit)
            except FileRefused as exc:
                _LOG.info("run %s: file not sent code=%s", turn.run_id, exc.code)
                return FileSent(None, exc.code)
            try:
                file_id = await upload(turn.handle.client, turn.channel_id, local)
            except FileRefused as exc:
                _LOG.info("run %s: file not sent code=%s", turn.run_id, exc.code)
                return FileSent(None, exc.code)
            finally:
                local.close()
            if turn.live is not None:
                turn.live.answer()
            entry = await turn.handle.send(
                self._cut(turn, caption or ""),
                kind="text",
                attachment_file_ids=[file_id],
            )
        if entry.message_id is None:
            code = entry.problem_code or "not_sent"
            _LOG.info("run %s: file not sent code=%s", turn.run_id, code)
            return FileSent(None, code)
        late = turn.final_text is not None
        turn.said.append(
            _Said(
                caption or "", turn.owed, answer=True, settles=False, late=late, state=entry.state
            )
        )
        return FileSent(str(entry.message_id))

    async def _upload_limit(self, turn: _Turn) -> int | None:
        """``InstanceLimits.file_max_upload_bytes``, read once per run."""
        if turn.upload_limit is None:
            try:
                info = await turn.handle.client.call_as(InstanceInfo, get_instance.asyncio_detailed)
            except ProblemError as exc:
                _LOG.info("run %s: limits not read code=%s", turn.run_id, exc.code)
                return None
            except httpx.TransportError:
                _LOG.info("run %s: limits not read code=transport_error", turn.run_id)
                return None
            turn.upload_limit = int(info.limits.file_max_upload_bytes)
        return turn.upload_limit

    async def on_card(self, thread_id: UUID, request: CardRequest) -> bool:
        """A Hermes prompt: a card of the run, then ``awaitRunInput`` (09 11; Design note 12).

        Returns:
            Whether the card was shown.
        """
        turn = self._active(thread_id)
        if turn is None:
            return False
        if request.in_turn and not turn.hermes_open:
            # The run may end before the answer, also one that holds background work.
            _LOG.info("run %s: card after the turn refused code=turn_ended", turn.run_id)
            return False
        try:
            components = cards.build_components(request, turn.handle.client.settings)
        except ValueError:
            _LOG.warning("run %s: card refused by the component rules", turn.run_id)
            turn.abort_reason = "adapter_error"
            self._spawn(self._interrupt(turn))
            return False
        with self._bound(turn):
            if turn.live is not None:
                turn.live.answer()
            entry = await turn.handle.send(
                cards.card_text(request), kind="card", components=components
            )
            if entry.created is None:
                _LOG.warning("run %s: card not stored code=%s", turn.run_id, entry.problem_code)
                turn.abort_reason = "adapter_error"
                self._spawn(self._interrupt(turn))
                return False
            ids = {
                str(c.custom_id): c.id
                for c in entry.created.components
                if isinstance(c.custom_id, str)
            }
            versions = {str(c.custom_id): int(c.version) for c in entry.created.components}
            if turn.card is not None:
                turn.older.append((turn.card, turn.card_versions))
            turn.card = OpenCard(turn.run_id, request, entry.created.id, ids)
            turn.card_versions = {ids[k]: versions.get(k, 1) for k in ids}
            await turn.handle.await_input(cards.status_line(request))
        turn.settled.set()
        return True

    def on_usage(self, thread_id: UUID, usage: Usage) -> None:
        """Token counts of one model request of the running turn."""
        turn = self._turns.get(thread_id)
        if turn is not None and not turn.dropped and not turn.waiting:
            turn.usage.append(usage)

    def on_model_reply(
        self, thread_id: UUID, tool_calls: int | None, text: str | None = None
    ) -> None:
        """A model reply of the running turn: without tool calls (or unknown) it is the last one.

        Hermes sends text before a tool call the same way as its answer, so only the reply's tool
        calls tell whether the turn goes on and still takes a person's text (09 17.5). The text
        of a reply that asked for tools is kept: a later send of it is progress (`on_interim`).

        When a person's follow-up waits, the adapter posts the text of the reply itself, whatever
        Hermes does with it (D-HAF-2): at once in front of tool calls, and without tool calls as
        soon as Hermes goes on in the same turn. When Hermes ends the turn it is the turn's answer.
        A text that cannot be cleaned is not posted, and the follow-up stays open (D-HAF-9).
        """
        turn = self._turns.get(thread_id)
        if turn is not None and not turn.dropped and not turn.waiting:
            self._turn_goes_on(turn)
            said = text or ""
            for thinking in _THINKING:
                said = thinking.sub("", said)
            clean = self.runtime.visible_text(said) if said else said
            turn.final_reply = not tool_calls
            # Uncleaned it is only compared with what Hermes sends.
            turn.reply_text = (said if clean is None else clean).strip()
            if tool_calls and turn.reply_text:
                turn.progress.add(_words(turn.reply_text))
            said = (clean or "").strip()
            turn.owed = turn.asked if turn.asked > turn.answered else 0
            turn.gate_counted = False
            if not turn.owed or not said:
                return
            if is_silent_reply(said):
                turn.gate_open = True  # the model has nothing to say: today's rules hold
            elif tool_calls:
                self._answer_followup(turn, said, turn.owed)
            else:
                turn.unsent = (said, turn.owed)

    def on_text_read(self, thread_id: UUID, text: str) -> None:
        """Hermes put a user text into the conversation: which passed follow-ups it holds.

        Args:
            thread_id: The thread of the turn.
            text: The text; one row can hold several follow-ups.
        """
        turn = self._turns.get(thread_id)
        if turn is None or turn.dropped or turn.waiting:
            return
        for message_id in [m for m, (_, passed) in turn.passed.items() if passed.strip() in text]:
            del turn.passed[message_id]
            (turn.read_internal if turn.internal else turn.read).add(message_id)

    def on_followup_read(self, thread_id: UUID, opens: bool = False) -> None:
        """Hermes put a person's follow-up into the conversation (FIX-HERMES-ANSWER-FIRST).

        The next model reply with a text answers it (`on_model_reply`), once. A reply that was being
        written when the follow-up came is reported before Hermes takes the follow-up, so it stays
        progress.

        Args:
            thread_id: The thread of the turn.
            opens: Whether it is the message of the turn, not a steer into it.
        """
        turn = self._turns.get(thread_id)
        if turn is not None and not turn.dropped and not turn.waiting:
            turn.asking = turn.asking or opens
            turn.person = True
            turn.asked += 1
            turn.refused, turn.gate_open = 0, False

    def person_waits(self, thread_id: UUID) -> bool:
        """Whether a person waits for the thread's run, so ``bothy_message`` sends (D-HAF-7)."""
        turn = self._active(thread_id)
        return turn is not None and turn.person

    def answer_due(self, thread_id: UUID) -> bool:
        """Whether the last model reply owes a person an answer (D-HAF-6); changes nothing."""
        turn = self._turns.get(thread_id)
        return turn is not None and _gated(turn)

    async def refuse_tool(self, thread_id: UUID) -> bool:
        """Whether a tool call of the last model reply is refused, because a person waits (17.5).

        The reply itself decides (`on_model_reply`): one that was written before Hermes put the
        follow-up into the conversation is never refused. After `_MAX_REFUSED` refused replies for
        one follow-up the gate opens, so a run never gets stuck. The follow-up has its answer when
        the server has the message: a call waits for a post on its way, and is refused when that
        failed or stays unconfirmed.

        Args:
            thread_id: The thread whose own Hermes session makes the call.

        Returns:
            True when the call must not run; several calls of one reply count once.
        """
        turn = self._turns.get(thread_id)
        if turn is None or not _gated(turn):
            return False
        due = [s for s in turn.said if s.question == turn.owed]
        # One wait for all: the caller waits a little longer than it.
        if sending := {s.sending for s in due if s.sending is not None and not s.sending.done()}:
            await asyncio.wait(sending, timeout=_POST_SECONDS)
        for said in due:
            if said.state is OutboxState.PENDING:  # the outbox may have sent it since
                await self._refresh(turn, said)
        if not _gated(turn):
            return False
        if not turn.gate_counted:
            if turn.refused >= _MAX_REFUSED:
                _LOG.warning(
                    "run %s: a person got no answer after %s refused replies; tools run again",
                    turn.run_id,
                    turn.refused,
                )
                turn.gate_open = True
                return False
            turn.refused += 1
            turn.gate_counted = True
        return True

    async def on_message(self, thread_id: UUID, text: str) -> str:
        """Send a finished answer of the model to the person while the run goes on (D-HAF-7).

        It takes the way of an answer to a follow-up: one message of the run, without mentions
        and without a quote, and it answers a follow-up that waits. A text the person has already
        is not sent again, unless a new follow-up waits: each question gets its answer. In a run
        that a member's request started it is refused until a person writes: it mentions nobody,
        so the member who asked would never get it (09 3.9.4). Files go only with the final reply.

        Args:
            thread_id: The thread whose own Hermes session makes the call.
            text: The message.

        Returns:
            The text for the model.
        """
        turn = self._active(thread_id)
        if turn is None or not turn.person:
            return MESSAGE_NO_RUN
        clean = self.runtime.visible_text(text)
        if clean is None:
            return MESSAGE_FAILED
        result = await self._message(turn, clean.strip())
        files = any(text.count(tag) > clean.count(tag) for tag in ("MEDIA:", "!["))
        return f"{result} {MESSAGE_FILES}" if files else result

    async def _message(self, turn: _Turn, text: str) -> str:
        """`on_message` with the cleaned text; texts count as the same as they are delivered."""
        plain = _MENTION.sub("", text)
        if not text or is_silent_reply(text):
            return MESSAGE_EMPTY
        said = next(
            (
                s
                for s in reversed(turn.said)
                if s.state is not OutboxState.FAILED
                and not s.past
                and _same(_MENTION.sub("", s.text), plain)
            ),
            None,
        )
        if said is None or said.question < turn.asked > turn.answered:
            said = _Said(text, turn.asked, tool=True)
        elif said.tool and said.state is OutboxState.SENT:
            return MESSAGE_REPEATED
        said.tool = True
        self._say(turn, said)
        if said.sending is not None:
            await asyncio.wait({said.sending})
        if said.state is OutboxState.SENT:
            return MESSAGE_SENT
        return MESSAGE_PENDING if said.state is OutboxState.PENDING else MESSAGE_FAILED

    def on_turn_started(self, thread_id: UUID) -> None:
        """Hermes started a turn of the thread (``pre_llm_call``).

        The adapter starts one turn at a time, and its first start is that turn. Every other one
        is a turn Hermes started itself (the result of a delegation or a process, or a text it had
        queued): a turn of the run (17.12), also when the turn of the adapter in front still waits
        for the post of its answer (D-HAF-11). Without an open run the turn has no run; its tool
        calls are refused (R-AG-44).
        """
        turn = self._active(thread_id)
        if turn is None:
            _LOG.info("thread %s: a Hermes turn without a run", thread_id)
            return
        turn.hermes_open = True
        turn.hermes_ran = True
        turn.loop_failed = turn.asking = False
        if self.cloud is not None:
            self.cloud.turn_started(turn.run_id, thread_id)
        _close_followup(turn)
        missing = self._missing_final(turn)
        if missing is not None:
            # The turn before ended with a text nobody got, and Hermes runs the next one already.
            self._answer(turn, missing, None)
        turn.final_text = None
        turn.reply_text, turn.owed = "", 0
        turn.progress.clear()
        # The same words in a later turn are an answer of that turn; what the server does not have
        # yet is only waited for.
        turn.said = [s for s in turn.said if s.state is not OutboxState.SENT]
        for said in turn.said:
            said.past = True
        if turn.starting:
            turn.starting = False
        else:
            turn.internal = True
            turn.seen_work = turn.seen_work or turn.own_turns == 0
            turn.final_reply = False
        self._touch(turn)

    def on_final_text(self, thread_id: UUID, text: str) -> None:
        """Hermes names the text its turn ends with (``post_llm_call``), before the loop's end.

        It is the text the person gets, whatever reply it comes from: the last one, an earlier one
        in front of a tool call, or a summary no reply reported. An interrupted turn and a failed
        model request name none.

        Args:
            thread_id: The thread of the turn.
            text: The text; empty when it is only a silence marker.
        """
        turn = self._turns.get(thread_id)
        if turn is not None and not turn.dropped and not turn.waiting:
            turn.final_text = self._as_sent(text)
            turn.final_at = time.monotonic()

    def on_turn_ended(self, thread_id: UUID, *, failed: bool = False) -> None:
        """A turn of the thread ended its agent loop (``on_session_end``).

        A turn Hermes started itself ends even while a turn of the adapter is counted: the run
        must not wait for it any more (17.12). One Hermes reports ``failed`` (or interrupted)
        makes the run end ``failed``.

        Args:
            thread_id: The thread of the turn.
            failed: Whether Hermes reports the turn failed or interrupted.
        """
        turn = self._turns.get(thread_id)
        if turn is None or turn.dropped or turn.waiting:
            return
        turn.hermes_open = False
        if failed and turn.final_text is None:
            turn.final_text = ""  # an error text follows, never an earlier text of the turn
        _close_followup(turn)
        if not turn.internal and (turn.own_turns > 0 or not turn.held):
            turn.loop_failed = failed
            return  # the end of a turn of the adapter: its outcome tells how it ended
        self._internal_ended(turn, failed=failed)

    def tool_allowed(self, thread_id: UUID | None) -> bool:
        """Whether a tool may run now in the thread: only while a run of it is open (R-AG-44).

        Hermes calls it from its agent threads (``pre_tool_call``), so it only reads.

        Args:
            thread_id: The thread of the tool call, ``None`` when it cannot be told.

        Returns:
            True while a run of the adapter in the thread is open and not ending.
        """
        if thread_id is None:
            return False
        turn = self._turns.get(thread_id)
        return turn is not None and _open(turn)

    def computer_binding(self, thread_id: UUID | None) -> tuple[UUID, Binding] | None:
        """The open run of a thread with its SDK client and binding, for a computer tool call.

        Hermes calls it from its agent thread (through the platform), so it only reads; the
        conditions are those of `tool_allowed` (27 10.6).

        Args:
            thread_id: The thread of the tool call, ``None`` when it cannot be told.

        Returns:
            The run ID and ``(client, bound)`` of the run's handle, or ``None`` without an open
            run.
        """
        if thread_id is None:
            return None
        # One read of the thread's turn: a run that ends meanwhile never hands over the binding
        # of the thread's next run.
        turn = self._turns.get(thread_id)
        if turn is None or not _open(turn):
            return None
        handle = turn.handle
        return turn.run_id, (handle.client, handle.bound)

    def cloud_caller(self, thread_id: UUID | None) -> Caller | None:
        """The open run of a thread, if its cloud tools may be used (28 19.6).

        Hermes calls it from its agent thread (through the platform), so it only reads. Beyond
        `tool_allowed` the run must be on the owner's own subscription, whose holder alone may
        trigger it then. It started with a message of their own, or it is a run of a team channel,
        also one of a member's input: the server checked its authority as the person who
        triggers it. The service asks the server once more.

        Args:
            thread_id: The thread of the tool call, ``None`` when it cannot be told.

        Returns:
            The run, or ``None``.
        """
        turn = self._turns.get(thread_id) if thread_id is not None else None
        if (
            turn is None
            or not _open(turn)
            or turn.mode_used != "personal"
            or turn.run_id not in self._cloud_runs
        ):
            return None
        heard = len(turn.steered)
        return Caller(
            turn.run_id, turn.thread_id, lambda: _open(turn) and len(turn.steered) == heard
        )

    def open_runs(self) -> set[str]:
        """The runs whose turn this process works on.

        Returns:
            Their IDs.
        """
        return {str(run_id) for run_id in list(self._by_run)}

    # ---- for tests and the platform ----------------------------------------------------------

    def active_run(self, thread_id: UUID) -> UUID | None:
        """The run whose turn is active in a thread, if any.

        Args:
            thread_id: The thread.

        Returns:
            The run, or ``None``.
        """
        turn = self._active(thread_id)
        return turn.run_id if turn is not None else None


def _close_followup(turn: _Turn) -> None:
    """A Hermes turn started, ended or was stopped: no follow-up it read waits any more."""
    turn.answered = turn.asked
    turn.unsent = None
    turn.refused, turn.gate_open = 0, False


def _gated(turn: _Turn) -> bool:
    """Whether the last reply asked for tools while a person waits for an answer (D-HAF-6)."""
    waits = not turn.final_reply and turn.owed > turn.answered and not turn.gate_open
    return waits and _open(turn)


def _words(text: str) -> str:
    """A text without the white space that differs between a reply and Hermes' send of it."""
    return " ".join(text.split())


def _same(one: str, other: str) -> bool:
    return _words(one) == _words(other)


def _is_final(turn: _Turn, text: str) -> bool:
    """Whether a text is the one the Hermes turn ends with.

    Hermes names it at the end of its loop. Before that it is the last model reply without tool
    calls; when Hermes ended the loop without naming one, any text stands in for an empty reply.
    """
    if turn.final_text is not None:
        return _same(text, turn.final_text)
    if not turn.final_reply:
        return False
    return _same(text, turn.reply_text) if turn.reply_text else not turn.hermes_open


def _repeats(turn: _Turn, text: str) -> _Said | None:
    """The message with which the person has an answer of Hermes already, if any.

    Only the same text counts, never a similar one, and not when a newer follow-up waits for the
    answer. A final answer whose mentions the message left out hands work on (09 3.9.4), so it is
    another one.
    """
    final = _is_final(turn, text)
    for said in reversed(turn.said):
        if said.past or said.state is OutboxState.FAILED or (final and turn.owed > said.question):
            continue
        whole = said.answer or not final
        if _same(text, _MENTION.sub("", said.text)) or (whole and _same(text, said.text)):
            return said
    return None


def _gone(turn: _Turn) -> bool:
    """Whether the run was cancelled or has ended (read again after an ``await``)."""
    return turn.dropped or turn.handle.finished


def _one_line(text: str, limit: int) -> str:
    """A step title: one line without control or direction characters, at most ``limit``."""
    cleaned = "".join(
        " " if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c for c in text
    )
    words = " ".join(cleaned.split())
    return words if len(words) <= limit else words[: limit - 3].rstrip() + "..."


def _quote(turn: _Turn, reply_to: str | None) -> UUID | None:
    """The message an answer quotes: only one that lies in the run's thread (09 17.3).

    Hermes names the message of the turn's event: the triggering message, which may lie in the
    main thread while the run lives in its auto thread (`_Turn.quotes` is then false), or a
    follow-up passed into the turn, which always lies in the run's thread. A turn without a
    triggering message (a command run, or a note of the adapter) quotes nothing.
    """
    target = _uuid_or_none(reply_to)
    if target is None or not turn.anchored or target in turn.cloud_turns:
        return None
    if target in turn.steered:
        return target
    return target if turn.quotes else None


def _claim_key(run_id: UUID, card: OpenCard) -> str:
    """The once-only key of a card: its run and Hermes' ID (a new process may reuse the ID)."""
    return f"{run_id}:{card.request.kind}:{card.request.hermes_id}"


def _values(interaction: Any) -> Mapping[str, Any]:
    values = getattr(interaction, "values", None)
    if values is None or isinstance(values, Unset):
        return {}
    to_dict = getattr(values, "to_dict", None)
    return dict(to_dict()) if callable(to_dict) else dict(values)


def _operator_run(payload: Any) -> bool:
    return not isinstance(getattr(payload, "session_mode", Unset()), Unset)


def _text_or_none(value: Any) -> str | None:
    if value is None or isinstance(value, Unset):
        return None
    return str(getattr(value, "value", value))


def _int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, Unset):
        return None
    return int(value)


def _uuid_or_none(text: str | None) -> UUID | None:
    if not text:
        return None
    try:
        return UUID(text)
    except ValueError:
        return None


def _utcnow() -> datetime:
    from datetime import UTC  # noqa: PLC0415 - keeps the module header short

    return datetime.now(UTC)


def _without_cursor(text: str) -> str:
    """A preview's text without Hermes' streaming cursor (default ``" \u2589"``) at its end."""
    return text.rstrip().removesuffix(_CURSOR).rstrip()


def _content(message: Message) -> str:
    return message.content_md if isinstance(message.content_md, str) else ""


def _speaker(turn: _Turn, message: Message) -> Speaker | None:
    """The member who wrote a follow-up, ``None`` for a person's message (09 3.9.9)."""
    return followup_speaker(turn.team, message.origin, message.author, message.team_handle)


def _labelled(label: str | None, text: str) -> str:
    if label is None:
        return text
    return f"{label}\n\n{text}" if text.strip() else label


def _said(turn: _Turn, message: Message, text: str) -> str:
    """A follow-up's text for Hermes: a member's request behind its label (09 3.9.9)."""
    speaker = _speaker(turn, message)
    return _labelled(speaker.label if speaker is not None else None, text)


def _noted(turn: _Turn, message: Message, text: str) -> str:
    """A person's follow-up with the adapter's note behind it; a member's request as it is."""
    return text if _speaker(turn, message) is not None else f"{text}\n\n{FOLLOWUP_NOTE}"


def _with_team(built: BuiltContext, facts: TeamFacts, speaker: Speaker) -> BuiltContext:
    """A ``team`` run's texts: the team lines on the user side, a member's input labelled."""
    side = replace(built.user_side, team=tuple(team_lines(facts, speaker)))
    return BuiltContext(user_side=side, user_text=_labelled(speaker.label, built.user_text))


def stack_of(exc: BaseException) -> str:
    """The traceback of ``exc`` without its text: files, lines and functions only (SEC-LOG).

    An exception's text can carry content (a message, a path of a person's file); its stack
    names only code, so an unexpected failure is logged with this instead of ``exc_info``.

    Args:
        exc: The exception.

    Returns:
        The formatted stack frames, oldest first.
    """
    return "".join(traceback.format_tb(exc.__traceback__)).rstrip()


def _log_task_failure(task: asyncio.Task[Any]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        _LOG.error("handler task failed: %s\n%s", type(exc).__name__, stack_of(exc))


@dataclass(frozen=True)
class _LoadedFile:
    """One attachment after `HermesHandler._load_files`; no text appears in ``repr``.

    Attributes:
        attachment: The attachment.
        cached: It in Hermes's media cache, or ``None`` when it was not passed on.
        reason: The reason code when it was not passed on.
        text: Its inlined text (a data block), for a text within the inline limit.
        too_long: The note of a text over the inline limit.
    """

    attachment: Any = field(repr=False)
    cached: InboundMedia | None
    reason: str | None
    text: str | None = field(default=None, repr=False)
    too_long: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class _FollowupContent:
    """What a follow-up with files gives Hermes (D-FMS-2); no text appears in ``repr``.

    Attributes:
        steer_text: The text steered into the running turn: the files as paths.
        turn_text: The text of a turn of its own, whose files ride as media.
        media: The files in Hermes's media cache.
        later: The reason code of the first file left to the follow-on run, else ``None``.
        worth: Whether anything but notes of later files is in it (the person's text, a file,
            a final note).
    """

    steer_text: str = field(repr=False)
    turn_text: str = field(repr=False)
    media: tuple[InboundMedia, ...]
    later: str | None
    worth: bool


@dataclass(frozen=True)
class _InboundMedia:
    """What the trigger's attachments add to a turn; no text appears in ``repr`` (SEC-LOG-2).

    Attributes:
        media: The attachments in Hermes's media cache.
        notes: The notes of attachments not passed on or whose text is too long.
        texts: The inlined texts of text attachments, as data blocks.
        inlined: The files whose text ``texts`` carries.
    """

    media: tuple[InboundMedia, ...]
    notes: list[str] = field(repr=False)
    texts: list[str] = field(repr=False)
    inlined: frozenset[UUID]


def _with_media(built: BuiltContext, inbound: _InboundMedia) -> BuiltContext:
    """The person's text with the notes and the inlined attachment texts before it.

    Notes first, then the texts in the attachments' order (as Hermes's Discord platform puts
    the injected texts before the person's words). A message whose only content is attachments
    gets Hermes's own wording for it (`NO_TEXT`), so it never reaches Hermes as an empty
    message. An inlined text leaves the user side, so the model gets it once (D-FHTAI-3).
    """
    text = built.user_text if built.user_text.strip() else ""
    if not text and inbound.media:
        text = NO_TEXT
    parts = [*inbound.notes, *inbound.texts]
    if not parts and text == built.user_text:
        return built
    side = built.user_side
    if inbound.inlined:
        kept = {k: v for k, v in side.file_texts.items() if k not in inbound.inlined}
        side = replace(side, file_texts=kept)
    joined = "\n\n".join([*parts, text] if text else parts)
    return BuiltContext(user_side=side, user_text=joined)
