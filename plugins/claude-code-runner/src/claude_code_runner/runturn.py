# SPDX-License-Identifier: Apache-2.0
"""One started run: its turn processes, follow-ups, stop and error paths (09 18.2 to 18.9).

`RunTurn.run` starts the turn of a run and follows it to the end. Every process end goes through
`claude_code_runner.failures.classify_turn_end` and `claude_code_runner.recovery.next_action`; a
full context is compacted once and the prompt runs again, a missing session is replaced by a new
one (fail open), an existing session at the first turn is resumed, and every other end finishes
the run once, after the process exited (design notes 5 to 11). Every process passes the pre-check
and the counter-check of M2-34 (I3 per process). Follow-ups are written to stdin while it is
open (`RunTurn.offer_followup`); stdin stays open while the process has background work
(`claude_code_runner.background`), so a follow-up then becomes a turn of its own and the answer
of a background task's notification is posted. A stop goes through `RunTurn.request_stop`, and a
run that the server ended stops its turn without a finish. An error nothing expects stops the
live process before the run ends ``failed`` with ``adapter_error`` (`RunTurn._on_error`, 18.9).
`RunTurn.adopted` follows a turn that outlived an earlier runner (design note 12).

With ``runner.launch_mode`` ``background`` every turn runs as a Claude Code background session
(``claude --bg``, 09 18.2 "Background mode"): `RunTurn._run_background` launches it, the
session's transcript is read through `claude_code_runner.bgtranscript` as the stream of 18.4,
inputs go to the session's inbox socket, and the release at the end of a run is ``claude stop``
(`claude_code_runner.bgsession`). A run that cannot use the mode ends ``failed`` with its cause
and never uses print mode (18.9, FIX-RUNNER-CLI-PIN-326), and `RunTurn.adopt_background`
continues a background turn that outlived an earlier runner.

A turn that ends with an account error (`claude_code_runner.account`) in a process that holds
or held background work does not end the run: the process is kept, ``/status_line`` says why
the run waits, and the runner writes a retry line after each pause of ``runner.account_retry_*``
until a turn is answered or ``runner.account_retry_max_wait`` has passed (`RunTurn._idle`,
09 18.9).

A run of a hosted agent (docs/spec/26-builtin-agents.md 5) carries the parts of its command line
in `RunState` (``hosted``, ``max_budget_usd``); a run stopped by the cost cap ends
``runtime_error`` with the cause ``cost_cap_reached`` (26 5.8). Channel skill folders of a
``host`` turn and the live box note of skipped ones come the same way (26 5.9).

The turn record ``turns/<run_id>.json`` is written atomically before the action that depends on
it: the reference before its process starts, a reply's ``client_msg_id`` before the reply goes
out. Own and adopted turns read their stream through one loop (`RunTurn._read`), and the
recovery invariants (offset, answers, inputs, kind) hold in `claude_code_runner.ledger`
(brief design note 12 f, D-M2-35-28).

Examples:
    >>> RunState.__name__
    'RunState'
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import logging
import os
import signal
import time
from collections import deque
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol
from uuid import UUID, uuid4

import httpx
from bothy_sdk.adapter import Invocation, RunRefused, unexpected_error_summary
from bothy_sdk.context import render_context
from bothy_sdk.errors import (
    ConflictError,
    NotFoundError,
    ProblemError,
    RateLimitedError,
    ServerError,
    UnauthenticatedError,
    ValidationFailed,
    VersionConflict,
)
from bothy_sdk.generated.api.agent_runtime import (
    check_run_launch,
    report_agent_session,
    submit_transcript,
)
from bothy_sdk.generated.api.files import get_file
from bothy_sdk.generated.api.messages import get_message
from bothy_sdk.generated.models import (
    AgentSession,
    AgentSessionReport,
    AgentSessionReportBindFailed,
    AgentTeamFacts,
    BillingEvidence,
    CostReport,
    JsonPatchOperation,
    JsonPatchOperationOp,
    Message,
    RunContext,
    RunContextAttachment,
    RunMetrics,
    RunWakeCheckResult,
    TranscriptSubmit,
)
from bothy_sdk.generated.types import Unset
from bothy_sdk.invocation import InvocationClaims
from bothy_sdk.long_answers import split_for_limit
from bothy_sdk.outbox import OutboxState
from bothy_sdk.runs import RunHandle, is_run_ended

from claude_code_runner.account import AccountEnd, AccountRetry, retry_input, waiting_line
from claude_code_runner.adoption import process_matches, read_identity
from claude_code_runner.attachments import (
    describe_followup_files,
    fetch_attachments,
    fetch_followup_files,
    followup_files_final,
    run_attachments,
)
from claude_code_runner.bgmode import BackgroundMode
from claude_code_runner.bgpaths import bg_files, remove_bg_files
from claude_code_runner.bgsession import (
    BgSession,
    LaunchOutput,
    Reading,
    SessionEntry,
    background_argv,
    launch,
    load_supervisor,
    own_agent_messages,
    prompt_text,
    sender_class,
    session_name,
    settings_document,
    store_supervisor,
    supervisor_verdict,
)
from claude_code_runner.bgtranscript import (
    PricedUsage,
    TranscriptMapper,
    TranscriptReader,
    prompt_taken,
    replayed_records,
    side_inputs,
    tool_called,
)
from claude_code_runner.causes import (
    ADAPTER_STOPPED,
    RUN_ENDED_IDLE,
    adapter_stopped_cause,
    cause,
    turn_end_cause,
)
from claude_code_runner.cloudorders import CloudDesk, CloudWatch, guard_settings
from claude_code_runner.cloudplace import in_cloud, input_may_pass
from claude_code_runner.commandline import HostedArgs, SessionChoice, build_argv, reported_model
from claude_code_runner.computer import (
    ComputerPaths,
    ComputerRequest,
    RequestFolder,
    mark_left,
    mcp_document,
    new_nonce,
    read_turn_nonce,
    remove_session_files,
    runner_ca_file,
    server_call,
    take_left,
    write_turn_file,
)
from claude_code_runner.computer import remove_run_files as remove_computer_files
from claude_code_runner.failures import (
    SESSION_MISSING_TEXT,
    ErrorKind,
    TurnEnd,
    TurnEvidence,
    api_error_text,
    classify_turn_end,
    cost_cap_reached,
)
from claude_code_runner.followups import (
    FollowupCheck,
    FollowupVerdict,
    PendingFollowups,
    build_followup_line,
    followup_verdict,
)
from claude_code_runner.launch import (
    AttemptRecord,
    KeeperGroup,
    KeeperStart,
    LaunchFiles,
    Settled,
    prepare_launch,
    process_identity,
    read_json,
    remove_launch_files,
    settle_launching,
    start_keeper,
    wait_for,
)
from claude_code_runner.ledger import TurnLedger, is_success
from claude_code_runner.livebox import LiveBox
from claude_code_runner.livecost import LiveCost, load_prices
from claude_code_runner.locks import LockTimeout, SlotPool, acquire, release
from claude_code_runner.ownercode import (
    OwnerCodes,
    OwnerLines,
    RunOwner,
    is_owner_followup,
    is_owner_trigger,
    run_owner,
)
from claude_code_runner.processstate import Decision, ProcessState, replayed_lines
from claude_code_runner.prompt import context_items, system_prompt, user_line
from claude_code_runner.recovery import (
    RETRY_HINT,
    Cancelled,
    Compact,
    Fail,
    Finish,
    NewSession,
    RecoveryState,
    ResumeSameReference,
    Retry,
    attempt_kind,
    box_note,
    next_action,
)
from claude_code_runner.reply_attachments import split_attach_lines
from claude_code_runner.reply_upload import (
    LIMIT_READ_FLOOR_BYTES,
    ReplyContext,
    RunEnded,
    read_content_limit,
    remove_run_files,
    send_answer_with_attachments,
)
from claude_code_runner.statedir import StateDirError, ensure_private_dir, write_private
from claude_code_runner.stop import StoppableGroup
from claude_code_runner.streamreader import StreamReader
from claude_code_runner.team import (
    NO_OWNER_CHECK,
    is_member_input,
    member_lead_in,
    team_note,
    team_part,
    team_reply,
)
from claude_code_runner.title import propose_title, split_title
from claude_code_runner.transcribe import (
    LOCAL_FILE,
    Untranscribed,
    notice,
    transcribe_attachments,
)
from claude_code_runner.turn import (
    Turn,
    TurnPaths,
    remove_turn_record,
    terminate,
    turn_paths,
    write_turn_record,
)
from claude_code_runner.usage import (
    ModelUsage,
    UsageStore,
    add_reports,
    claude_config_dir,
    context_windows,
    cost_reports,
    counters_reset,
    difference,
    find_transcript,
    parse_model_usage,
    subtract_baseline,
    transcript_totals,
)
from claude_code_runner.workspacetrust import global_config_file, grant_trust

if TYPE_CHECKING:
    from claude_code_runner.config import RunnerConfig
    from claude_code_runner.transcribe import Transcriber

__all__ = [
    "COMPACT_IN_PRINT_MODE",
    "LOGIN_PROOF_WAIT",
    "LOGIN_RETRY_WAIT",
    "RunState",
    "RunTurn",
    "TurnRuntime",
]

_LOG = logging.getLogger("claude_code_runner")
_EXPECTED_KEY_SOURCE = {"organization": "ANTHROPIC_API_KEY", "personal": "none"}
# The currency of the runtime's costUSD; a cost baseline in another currency is not subtracted.
_RUNTIME_CURRENCY = "USD"

COMPACT_IN_PRINT_MODE = True
"""``/compact`` is taken as an input line in print mode by the pinned CLI (design note 8 a):
the command ``compact`` of Claude Code 2.1.259 has ``supportsNonInteractive: true`` (file of the
installed pinned CLI; again in 2.1.288, read 2026-10-29, in 2.1.321, read 2026-11-10, and in
2.1.325, read 2026-11-16) and the Agent SDK page on slash commands sends ``/compact`` as a prompt
(https://code.claude.com/docs/en/agent-sdk/slash-commands, retrieved 2026-10-24)."""

LOGIN_RETRY_WAIT = 10.0
"""Seconds a run waits after a request without the login before it checks the login again and
tries the turn once more (09 18.3, FIX-RUNNER-LOGIN-BLIP-RETRY). In the observed transcripts
a request of another session about 2 seconds later used the login again."""

LOGIN_PROOF_WAIT = 600.0
"""Seconds a session may stay silent after a withheld output before the run ends, counted
only while no tool call of that output runs (09 18.3, FIX-RUNNER-LOGIN-BLIP-WORKING-RUN). The CLI
writes nothing while the model writes a long answer or a stop hook runs, so it is generous."""

_HELD = "held"
"""The verdict of `RunTurn._counter_check` for a message kept back until the login is proven."""


def _bound_baseline(session: AgentSession | None) -> dict[str, Any] | None:
    """The cost baseline of the bound session row with the reference it belongs to (09 18.7)."""
    baseline = getattr(session, "cost_baseline_micros", None)
    ref = getattr(session, "external_session_ref", None)
    if not isinstance(baseline, int) or isinstance(baseline, bool) or baseline <= 0:
        return None
    if not isinstance(ref, str) or not ref:
        return None
    currency = getattr(session, "currency", None)
    return {
        "ref": ref,
        "micros": baseline,
        "currency": currency if isinstance(currency, str) else "",
    }


def _stored_baseline(raw: object) -> dict[str, Any] | None:
    """The cost baseline of a turn record, as `_bound_baseline` wrote it."""
    if not isinstance(raw, Mapping):
        return None
    micros, ref, currency = raw.get("micros"), raw.get("ref"), raw.get("currency")
    if not isinstance(micros, int) or isinstance(micros, bool) or micros <= 0:
        return None
    if not isinstance(ref, str) or not isinstance(currency, str):
        return None
    return {"ref": ref, "micros": micros, "currency": currency}


_LIST_WAIT = 2.0
"""Seconds the start of a run waits at most for the list of desktops (D-CU-speed-3-2)."""


def _log(event: str, **ids: object) -> None:
    _LOG.info(json.dumps({"event": event, **{k: str(v) for k, v in ids.items()}}))


def _warn(event: str, **ids: object) -> None:
    _LOG.warning(json.dumps({"event": event, **{k: str(v) for k, v in ids.items()}}))


class TurnRuntime(Protocol):
    """What a turn takes from the runner: the runner's handler, or a hosted agent's view of it.

    Attributes:
        config: The configuration; for a hosted agent its state folder and loaded class.
        claude_bin: The CLI found in the cleaned ``PATH``.
        transcriber: The transcriber of 09 18.14.
        turn_handover: ``runner.turn_handover``: turns run under a keeper (18.19).
        handing_over: The runner hands its turns over now (18.19.3).
    """

    turn_handover: bool
    handing_over: bool

    @property
    def config(self) -> RunnerConfig:
        """The configuration of the turn."""
        ...

    @property
    def claude_bin(self) -> str | None:
        """The CLI found in the cleaned ``PATH``."""
        ...

    @property
    def transcriber(self) -> Transcriber:
        """The transcriber of 09 18.14."""
        ...

    async def precheck(self, state: RunState, desired: str, ids: Mapping[str, Any]) -> None:
        """The pre-check of 18.3 before a process (raises `RunRefused`)."""
        ...

    async def runtime_too_old(self, required: str | None) -> None:
        """The API refused the model to the CLI as too old (18.9)."""
        ...


@dataclass
class RunState:
    """What prepare took for one run; `close` gives it back (one object per run).

    Attributes:
        run_id: The run.
        thread_id: Its thread.
        channel_id: Its channel.
        locks: The thread lock and the session lock (descriptors).
        slot: The pool of ``runner.max_parallel_runs`` while the run holds one of its slots.
        cwd: The resolved project folder.
        bound: ``cwd`` is the folder of the forum's binding, not ``runner.default_workspace``.
        session: The Claude Code session of the first process.
        session_mode: ``new``, ``resume`` or ``bind`` of the payload (09 9.1).
        agent_session: The payload's agent session row, if any.
        left_cloud: The run starts a session here although the thread has one in the cloud, which
            it must not continue (28 16.3).
        model: The model.
        tools: The tools of ``scoped``.
        env: The run environment (rebuilt by every pre-check).
        mode: The proven billing mode.
        evidence: The pre-check's evidence.
        context: The run context.
        file_texts: Transcripts of attachments.
        stored_files: How many attachments were stored.
        channel_prompt: ``behavior.prompt``.
        held: Follow-ups that arrived before the turn started, in event order (note 4 c).
        turn: The turn once ``execute`` started it.
        stop_reason: The reason of a stop request that came before the turn object existed.
        hosted: The parts of a hosted turn's command line (26 5.3); ``None`` for the runner's
            own agent.
        plugin_dirs: Channel skill folders of a ``host`` turn (26 5.9).
        max_budget_usd: ``--max-budget-usd`` of a hosted definition (26 5.8), if any.
        cost_cap: The same cap as a number, to recognise a run it stopped.
        notice: The live box status line once per run (skipped channel skills, 26 5.9).
        team_run: The run's trigger kind is ``team`` (09 3.9.9).
        team: The payload's team facts of a ``team`` run, if the server sent them.
        claims: The verified claims of the run's own invocation token; ``None`` for a run this
            runner did not prepare.
    """

    run_id: UUID
    thread_id: UUID
    channel_id: UUID
    locks: list[int] = field(default_factory=list)
    slot: SlotPool | None = None
    cwd: Path | None = None
    bound: bool = False
    session: SessionChoice | None = None
    session_mode: str = "new"
    agent_session: AgentSession | None = None
    left_cloud: bool = False
    model: str = ""
    tools: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    mode: str = "unknown"
    evidence: BillingEvidence | None = None
    context: RunContext | None = None
    file_texts: dict[UUID, str] = field(default_factory=dict)
    stored_files: int = 0
    channel_prompt: str = ""
    held: list[Invocation] = field(default_factory=list)
    turn: RunTurn | None = None
    stop_reason: str | None = None
    hosted: HostedArgs | None = None
    plugin_dirs: tuple[Path, ...] = ()
    max_budget_usd: str | None = None
    cost_cap: float | None = None
    notice: str | None = None
    team_run: bool = False
    team: AgentTeamFacts | None = None
    claims: InvocationClaims | None = None

    def close(self) -> None:
        """Release the slot and the locks (locks in reverse order)."""
        for fd in reversed(self.locks):
            release(fd)
        self.locks.clear()
        if self.slot is not None:
            self.slot.release()
            self.slot = None


@dataclass(frozen=True)
class _Attempt:
    """One process of a run: a turn or the compaction.

    ``label`` is the attempt's kind as its ``launching`` record names it (09 18.19.5).
    """

    kind: str = "turn"
    resume: bool = False
    hint: bool = False
    new_reference: bool = False
    bind_failed: bool = False
    label: str = "first"


def _attempt_of(record: AttemptRecord) -> _Attempt:
    """The process an attempt record describes (to launch it again or to classify its end)."""
    return _Attempt(
        kind="compaction" if record.kind == "compaction" else "turn",
        resume=record.resume,
        hint=record.hint,
        new_reference=record.new_reference,
        bind_failed=record.bind_failed,
        label=record.kind,
    )


_KEPT_PHASES = ("transcribing", "launching", "process", "compaction_retry")
"""The phases of a record the next runner continues (09 18.19.6)."""


@dataclass
class _Outcome:
    """What one process left behind."""

    evidence: TurnEvidence
    worked: bool
    handled: bool = False
    compacted: bool = False
    """The process wrote ``system/compact_boundary`` (a compaction that reduced the context)."""
    lost_tasks: int = 0
    """Background tasks still running when the process ended after a failed turn."""
    account: AccountEnd | None = None
    """The account error the failed turn ended with, if it was one (the summary names it)."""
    cause: str | None = None
    """The cause a background session's turn failed for, as its summary names it (18.9)."""
    uncounted: bool = False
    """The process was a background session: lost work is named without a count (18.4)."""
    login_retry: bool = False
    """The counter-check stopped the session for a request without the login, and the run
    tries the turn once more (18.3, FIX-RUNNER-LOGIN-BLIP-RETRY)."""


@dataclass
class _Prepared:
    """The files of a follow-up, ready for its line."""

    files: list[str]
    """The texts for the ``Attachments:`` list."""
    transcripts: list[tuple[str, str]]
    """The name and transcript of each transcribed file."""
    missing: list[Untranscribed]
    """The audio files without a transcript; the thread gets a note once the line is written."""


@dataclass
class _FollowupOrder:
    """The order of the follow-ups of a run (FIX-followup-transcribe)."""

    tail: asyncio.Event | None = None
    """Set once the follow-up offered last is written or left; the next one waits for it."""
    preparing: set[UUID] = field(default_factory=set)
    """Follow-ups whose files are fetched and transcribed now (a redelivery is left)."""
    offered: int = 0
    """Follow-ups offered and not yet written or left; stdin stays open for them (issue 574)."""
    prepared: dict[UUID, _Prepared] = field(default_factory=dict)
    """Prepared files of follow-ups held between the processes of a recovery, so the next
    process takes them without a second transcription (issue 574)."""
    tasks: set[asyncio.Task[None]] = field(default_factory=set)
    """The offers of held follow-ups, which run beside the read of the turn (issue 574)."""


class RunTurn:
    """The turn processes of one started run (see the module docstring).

    Args:
        handler: The runner handler (configuration, pre-check, CLI path).
        state: The run's prepared state.
        run: The run handle of the SDK.
    """

    monotonic: Callable[[], float] = staticmethod(time.monotonic)
    """The clock of the stdin window and of the offset saves (a test sets a fake one)."""

    crash_point: Callable[[str, str], None] | None = None
    """A test-only hook called after each step of the launch handshake (09 18.19.5) with the
    step and the attempt's kind; never set in a normal start (AR-T04)."""

    login_retry_wait: float = LOGIN_RETRY_WAIT
    """Seconds between the stop of a session after a request without the login and the check
    of the login before the one retry (18.3); a test sets a shorter one."""

    login_proof_wait: float = LOGIN_PROOF_WAIT
    """The bound of the silence after a withheld output (18.3); a test sets a shorter one."""

    def __init__(self, handler: TurnRuntime, state: RunState, run: RunHandle) -> None:  # noqa: PLR0915 - one attribute per part of a run
        """Create the turn of a started run; nothing starts before `run`."""
        self.h = handler
        self.cfg = handler.config
        self.state = state
        self.handle = run
        self.session: SessionChoice = state.session  # type: ignore[assignment]
        self.ids = {
            "run_id": run.run_id,
            "thread_id": state.thread_id,
            "channel_id": state.channel_id,
        }
        session = state.agent_session
        started = session is not None and session.started is True
        self.title_request = not started
        self.report_due = not started or state.left_cloud
        self.session_version = str(session.version) if session is not None else "1"
        self.cost_baseline = _bound_baseline(None if state.left_cloud else session)
        self.recovery = RecoveryState(compact_supported=COMPACT_IN_PRINT_MODE)
        self.followups = PendingFollowups()
        # The order of the follow-ups while one waits for files or is transcribed.
        self.followup_order = _FollowupOrder()
        self.transcribing = 0
        """Transcriptions running now; the status line shows while one runs (issue 574)."""
        self.ps = ProcessState(has_stdin=True, account_retry=self._account_schedule())
        """The stream-derived state of the current process (09 18.19.7): its background work
        (18.5, FIX-runner-responsive-turns), the failure mark (FIX-runner-auth-failed-held), the
        wait for the account (FIX-RUNNER-LIMIT-KEEPS-RUN) and the rest the stdin and stop rule
        reads."""
        self._held_logged = False
        self._account_shown: tuple[float, int] | None = None
        """The wait for the account that ``/status_line`` shows now (its last time and count)."""
        self.process: Turn | KeeperGroup | BgSession | None = None
        self.phase = "starting"  # starting, open, closed, waiting (`_await_orders`), ended
        self.attempt = _Attempt()
        self.ledger = TurnLedger.begin("turn", 0)
        """The recovery bookkeeping of the current process (design note 12 f)."""
        self.stop_reason: str | None = state.stop_reason
        self.stopped_tasks = 0
        """The background tasks the process held when a stop came; a stop ends them (issue 553)."""
        self.server_ended = False
        self.end_unsent = False
        """The server has not stored the decided end yet (`_finish_again`): the turn record
        stays until it does, for the next start (issue 1230)."""
        self.reply_problem: str | None = None
        self.title = ""
        self.prompt_line = ""
        self.own_uuid = ""
        self.write_lock = asyncio.Lock()
        self.live: LiveBox | None = None
        # The input lines of the run by their ``uuid`` (kept in memory to write them again).
        self.lines: dict[str, bytes] = {}
        self.retry_inputs: list[tuple[str, bytes]] | None = None
        self._worked = False
        """The current process emitted an ``assistant`` message that was no API error."""
        self._replayed_worked = False
        """The replay of an adopted process found such a message before the handover point."""
        self.stopping: asyncio.Task[None] | None = None
        """The stop of the current process once one began (reset with `ProcessState`)."""
        self.adopted_group: StoppableGroup | None = None
        self.adopted_record: dict[str, Any] | None = None
        self._identity: dict[str, str] = {}
        self.upload: asyncio.Task[Any] | None = None
        """The upload of an answer's attachment set while it runs (a stop cancels it)."""
        self.rebased = False
        """The run's first process started; only it takes the session totals (09 18.7)."""
        self._prices = load_prices()
        self.live_cost = LiveCost(self._prices)
        """The run's ``/cost`` while it works (FIX-cost-display)."""
        self._cost_sent = 0
        # ---- runner.turn_handover (09 18.19.3 to 18.19.7) ----
        self.handover = handler.turn_handover
        """Every process starts under a keeper through the launch handshake; the record carries
        the run's phase. Off for the runner without the key and for hosted agents."""
        self.accepted = True
        """This runner accepted the run; an adopter calls ``run.launch.check`` before a launch."""
        self.launch_checked = False
        self.record_phase = "transcribing"
        self.launch: AttemptRecord | None = None
        """The current attempt as its record carries it."""
        self.keeper_start: KeeperStart | None = None
        self.attempt_no = 0
        self.outage = 0
        """The run's highest outage number reached before the current attempt (18.19.10)."""
        self.input_write: dict[str, Any] | None = None
        """The input line being written (``uuid``, ``bytes`` once a handover cut it)."""
        self.autonomous: set[str] = set()
        """Input lines written as autonomous inputs (a wake input, 5.8.6)."""
        self.handed_over = False
        self.left_for_next = False
        """A stop of the runner came during the launch check: the record stays (R-AG-48)."""
        self.retry_hint = False
        """The hint of a recorded retry after compaction (phase ``compaction_retry``)."""
        self.task: asyncio.Task[Any] | None = None
        self._fed: asyncio.Task[None] | None = None
        # ---- runner.launch_mode background (09 18.2 "Background mode") ----
        self.bg: BackgroundMode | None = getattr(handler, "background", None)
        """The background mode of the runner; ``None`` without the key and for hosted agents."""
        self.bg_fallback: str | None = None
        """The code this run uses print mode for although its channel asks for background mode."""
        self.bg_record: dict[str, Any] | None = None
        """The background part of the turn record while the current process is a session."""
        self.bg_adopted = False
        """The run continues a background turn that outlived an earlier runner (18.9)."""
        self.bg_priced = PricedUsage()
        """What the run's background turns reported, for a process that wrote no totals (18.7)."""
        self.bg_launching = False
        """A launch command of this run was started and its session is not followed yet."""
        self.bg_own: set[str] = set()
        """The ``uuid`` of every input line the runner gave the current session process: the
        line it was launched with and each line written to its inbox socket, noted before
        the write. Only an input under one of them is the runner's (18.5). The set is part of
        the turn record and never loses a member while the process lives."""
        self.bg_login = False
        """The newest request record of the current session process listed the login beta
        (the counter-check of 18.3). Part of the turn record: a runner that adopts the turn
        counts the check as not passed unless the record says so."""
        self.bg_proven = False
        """Any request record of the current session process listed the login beta."""
        self._bg_requests = 0
        """How many request records of the session this runner read (for the log only)."""
        self._bg_offset = 0
        """The launch offset of the transcript of the current session process."""
        self.login_retried = False
        """The run tried a turn again after a request without the login: never a second time
        (18.3, FIX-RUNNER-LOGIN-BLIP-RETRY)."""
        self.login_waiting = False
        """The run waits without a process, for the retry after a request without the login or
        for a cloud order (`_await_orders`): its session took the prompt, so a cancellation
        finishes the run like one during a launch."""
        self._bg_withholding = False
        """The counter-check withholds the session's output while it waits for its account
        (`_counter_check`); for the log lines at the start and the end of that phase only."""
        self._bg_unlisted: list[int] = []
        """Where the request records without the login beta since the last one that listed it
        start; -1 for one an earlier runner read. The turn record counts those the stored
        offset has passed: a next runner reads the others itself (`_unlisted_stored`)."""
        self._bg_unproven_from: int | None = None
        """Where the first of them starts that this runner read: the stored offset stays before
        it until the login is proven, so a next runner judges what follows again
        (`_unproven_start`)."""
        self._bg_held: list[tuple[dict[str, Any], int, int]] = []
        """The withheld messages of the process with their offsets, in their order."""
        self._bg_held_at = 0.0
        """When the last of them was read."""
        self._bg_released: deque[tuple[dict[str, Any], int, int]] = deque()
        """Withheld messages whose login was proven since: `_read` takes them next."""
        self._bg_rest: list[tuple[str, bytes]] = []
        self._bg_cause: str | None = None
        self.owner_codes: OwnerCodes | None = None
        """The owner codes of a background run with an owner (18.5), in memory only: an adopter
        has none and marks no follow-up."""
        self.owner: RunOwner | None = None
        """The one person whose follow-ups get them (`run_owner`), decided when the turn opens."""
        self.owner_lines = OwnerLines()
        """The owner codes written so far and the marked lines, to judge what a session took;
        the turn record keeps the codes, never a text."""
        # ---- runner.computer_use (docs/spec/27-computer-use.md 10) ----
        self.computer: RequestFolder | None = None
        """The run's request folder while it is served; ``None`` without the tool."""
        self._computer_task: asyncio.Task[None] | None = None
        # The desktops listed at the start of the run for the prompt (D-CU-speed-3-2).
        self._computer_desktops: list[dict[str, Any]] | None = None
        # ---- runner.cloud_state_dir (docs/spec/28-cloud-agents.md 19) ----
        self.cloud: CloudWatch | None = None
        """The orders of the thread while the run has the tool; ``None`` without it."""
        self._last_bg: BgSession | None = None
        """The run's latest background session, which the end of a computer run removes."""

    # ---- the run ---------------------------------------------------------------------------

    def _paths(self) -> TurnPaths:
        return turn_paths(self.cfg.state_dir, self.session.ref, str(self.handle.run_id))

    async def run(self) -> None:
        """Start the first process, follow every process and end the run once."""
        self.state.turn = self
        self.task = asyncio.current_task()
        paths = self._paths()
        ensure_private_dir(paths.stream.parent)
        if self.handover:
            self.record_phase = "transcribing"  # after run.start (18.19.6)
            self._persist()
        await self._open_turn()
        try:
            self._computer_start(adopt=False)
            await self._computer_list()
            await self._cloud_start(adopt=False)
            await self._cloud_note()
            first = _Attempt(resume=self.session.resume, new_reference=self.state.left_cloud)
            await self._drive(first, precheck=False)
        except asyncio.CancelledError:
            await self._on_cancelled()
            raise
        except Exception as exc:
            await self._on_error(exc)
            raise
        finally:
            await self._cloud_finish()
            await self._computer_finish()
            self._end()

    async def _open_turn(self) -> None:
        """Transcripts, the prompt line and the live box before the first process."""
        paths = self._paths()
        context = self.state.context
        if context is None:  # pragma: no cover - prepare always loads it
            raise RuntimeError("no context")
        await self._transcribe(context)
        rendered = render_context(context, file_texts=self.state.file_texts)
        items = context_items(rendered)
        if self.state.team_run:
            # Before the trigger part: who wrote it and what the team is (09 3.9.9).
            items.insert(1, team_part(context.trigger_message, self.state.team))
        if self._background():
            self.owner = run_owner(context.trigger_message, self.state.claims)
        if self.owner is not None:
            # The owner check ends the first message of every run, so it also reaches a
            # session a later run continues, whose system prompt stays the first one (18.5).
            self.owner_codes = OwnerCodes()
            items.append(self.owner_codes.check_text(member_started=self.owner.member_started))
        elif self.state.team_run and is_member_input(context.trigger_message):
            # Without an owner check the member's text would end the message (18.5).
            items.append(NO_OWNER_CHECK)
        self.prompt_line, self.own_uuid = user_line(items)
        write_private(paths.input, self.prompt_line + "\n")
        usage = UsageStore(self.cfg.state_dir / "sessions" / self.session.ref)
        self.live = LiveBox(
            self.handle.patch,
            own_uuid=self.own_uuid,
            title_requested=self.title_request,
            context_windows=usage.load().context_windows,
            now=lambda: datetime.now(UTC),
            progress_interval=self.cfg.progress_patch_interval,
        )
        left = await self._computer_left_note()
        notice = ". ".join(n for n in (self.state.notice, left) if n)
        if notice:
            await self._status_line(notice)

    async def _drive(  # noqa: PLR0911, PLR0912, PLR0915 - one branch per action
        self,
        attempt: _Attempt,
        *,
        precheck: bool,
        outcome: _Outcome | None = None,
        repeat: AttemptRecord | None = None,
    ) -> None:
        """Run processes until the run ends: classify each end, then recover or finish.

        Args:
            attempt: The process to start (or whose end ``outcome`` is).
            precheck: Run the pre-check of M2-34 before the first process too (I3 per process);
                ``prepare`` ran it for the first process of a run this runner accepted.
            outcome: The end of an adopted process to classify first (the adoption rule of
                09 18.19.6); nothing is launched for it.
            repeat: The recorded attempt to launch again with the next try (18.19.5).
        """
        worked_before = self.launch.worked_before if self.launch is not None else False
        while True:
            if outcome is None:
                if self.stop_reason is not None:
                    await self._finish_cancelled()
                    return
                if precheck and not await self._precheck_again():
                    return
                if self._stop_requested():  # a stop during the pre-check starts nothing
                    await self._finish_cancelled()
                    return
                if not (self.accepted or self.launch_checked) and not await self._launch_check():
                    await self._stopped_unchecked()
                    return  # R-AG-48: an adopter launches only on allow
                self.launch_checked = False
                precheck = True
                self.attempt = attempt
                outcome = await self._run_process(
                    attempt, repeat=repeat, worked_before=worked_before
                )
                repeat = None
                if outcome is not None and outcome.login_retry:
                    retry = await self._login_retry()
                    if retry is None:
                        return
                    attempt, outcome, precheck = retry, None, False  # `_login_retry` checked
                    continue
                if outcome is None or outcome.handled:
                    return
            self._crash("attempt_ended")
            if self.server_ended:
                await self._ended_by_server()
                return
            end = classify_turn_end(outcome.evidence)
            if (
                attempt.kind == "compaction"
                and end.outcome == "completed"
                and not outcome.compacted
            ):
                # The pinned CLI ends a failed compaction with a success result too.
                end = TurnEnd("runtime_error", exit_label=end.exit_label)
            if end.outcome == ErrorKind.VERSION_UNSUPPORTED.value:
                await self.h.runtime_too_old(end.required_version)
            worked = worked_before if attempt.kind == "compaction" else outcome.worked
            action = next_action(
                end,
                self.recovery,
                self.state.session_mode,
                worked=worked,
                process=attempt.kind,
                stop_reason=self.stop_reason,
            )
            if isinstance(action, Finish):
                resume = await self._await_orders()
                if resume:
                    attempt, outcome = _Attempt(resume=True, label="resume_same_reference"), None
                    continue
                if resume is not None:
                    await self._complete()
                return
            if isinstance(action, Cancelled):
                await self._finish_cancelled()
                return
            if isinstance(action, Fail):
                if attempt.kind == "compaction":
                    await self._box_note("context_compacted", "failed", None)
                await self._fail_turn(action, attempt.kind, outcome, end)
                return
            next_attempt = await self._recover(action, outcome)
            if next_attempt is None:
                return
            if isinstance(action, Compact):
                worked_before = outcome.worked
            attempt = next_attempt
            outcome = None

    async def _fail_turn(self, action: Fail, kind: str, outcome: _Outcome, end: TurnEnd) -> None:
        """End the run ``failed`` after a process end, with the summary that names its cause."""
        summary = None
        if kind == "turn":
            summary = turn_end_cause(
                action.reason, outcome.lost_tasks, outcome.account, uncounted=outcome.uncounted
            )
        if action.reason == "runtime_error" and cost_cap_reached(
            outcome.evidence.result, self.state.cost_cap
        ):
            summary = cause("cost_cap_reached")
        if action.reason == "runtime_error" and outcome.cause is not None:
            summary = cause(outcome.cause)
        await self._fail(action.reason, action.errors, end.exit_label, summary=summary)

    async def _on_cancelled(self) -> None:
        """The SDK cancels the run: a stop as in 18.6, or nothing at a handover (18.19.3)."""
        if self.handed_over or self._handing_over():
            return  # the turn runs on and its record stays for the next runner
        # The runner stops (its SDK cancels the run): the turn never outlives it (18.6, D-AR-1).
        # `_run_process` keeps the handle while a process of the group lives.
        await self._stop_on_cancel()

    def _handing_over(self) -> bool:
        return self.h.handing_over

    def _adapter_closed(self) -> bool:
        """Whether the adapter that carries this run closed its client: the runner ends."""
        return self.handle.client.http.is_closed

    async def _on_error(self, exc: Exception, *, followed: bool = False) -> bool:
        """An unexpected error ends the run: stop its live turn as in 18.6, then fail it once.

        Nothing follows the turn once the run left this runner, and its stop hook no longer
        finds it, so the process never outlives the error: an own process is ended like at a
        cancellation, an adopted group only when its identity still matches. The run then ends
        ``failed`` with ``adapter_error`` and the summary of the SDK that names only the kind
        of the error (09 18.9); the SDK's run loop does the same for an own run and finds it
        finished, while a run this runner continues outside that loop (`take_over`, `adopted`)
        has no other finish. The caller raises the error again and removes the record and the
        run files once no process is left. At a handover the turn and its record stay for the
        next runner, as at a cancellation.

        So does a turn this runner only follows (``followed``) once the runner itself ends:
        its adapter closes the client under the follow, whose next request then fails, which is
        no error of the turn. The follow ends like at its cancellation by `RunnerHandler.close`:
        nothing is stopped or finished, and the record stays for the next start (18.9).

        Args:
            exc: The error (logged by its kind only: its message may hold a path).
            followed: The run is the follow of an adopted turn (`adopted`, reading rights only).

        Returns:
            True once the turn is stopped and the run ended; False at a handover and for a
            followed turn at the end of the runner.
        """
        if self.handed_over or self._handing_over():
            return False
        if followed and self._adapter_closed():
            return False
        _warn("run_failed_unexpectedly", error=type(exc).__name__, **self.ids)
        process = self.process
        if process is not None:
            await self._terminate(process, self.ids)
            self.process = None
        elif self.adopted_group is not None and _group_runs(self.adopted_group):
            await self._stop(self.adopted_group)
        # A run the server ended is not finished (D-M2-35-6); one whose token it refuses is active.
        if not self.server_ended or self.handle.token_refused:
            with contextlib.suppress(ProblemError, httpx.TransportError):
                await self.handle.finish(
                    "failed", reason="adapter_error", summary=unexpected_error_summary(exc)
                )
        return True

    def _end(self) -> None:
        """The run left this runner: remove its record and files once no process is left."""
        self.phase = "ended"
        if self._fed is not None:
            self._fed.cancel()
        if self.handed_over or self._handing_over():
            return  # the record and the files of a handed-over run stay (18.19.3)
        if self.left_for_next:
            return  # the next start ends the run
        if self.end_unsent:
            return  # the next start repeats the decided end of the record (issue 1230)
        if self.process is None:
            # Only once no process of the turn is left: a record of a live turn stays for the
            # next start, which adopts or stops it (18.9).
            remove_turn_record(self._paths().record)
            remove_run_files(self.cfg.state_dir, self.handle.run_id)
            if self.handover:
                remove_launch_files(self.cfg.state_dir, str(self.handle.run_id))
            if self.bg is not None:
                remove_bg_files(self._bg_state, self.handle.run_id)

    # ---- computer use (docs/spec/27-computer-use.md 10) --------------------------------------

    def _computer_wanted(self) -> bool:
        """``runner.computer_use`` and a turn under ``host``: never below it (27 10.1)."""
        return (
            self.cfg.computer_use
            and self.cfg.computer_mcp_bin is not None
            and self.cfg.tool_class == "host"
        )

    def _computer_paths(self) -> ComputerPaths:
        return ComputerPaths(self.cfg.state_dir, self.handle.run_id)

    def _computer_mcp(self) -> Path | None:
        """The per-turn MCP file of ``--mcp-config`` while the run serves its requests."""
        return self._computer_paths().turn_file if self.computer is not None else None

    def _computer_start(self, *, adopt: bool) -> None:
        """Write the per-turn file with a fresh nonce and serve the request folder (27 10.2).

        A runner that adopts the run keeps the nonce of the file the first runner wrote, so a
        ``bothy-computer-mcp`` that still runs goes on with its requests.

        Args:
            adopt: The run outlived an earlier runner.
        """
        if self.computer is not None or not self._computer_wanted():
            return
        paths = self._computer_paths()
        nonce = read_turn_nonce(paths) if adopt else None
        if nonce is None:
            nonce = new_nonce()
            document = mcp_document(
                self.cfg.computer_mcp_bin,  # type: ignore[arg-type]  # checked in _computer_wanted
                paths,
                nonce,
                self.cfg.computer_request_timeout,
                self.cfg.server_url,
                ca_file=runner_ca_file(os.environ),
                timing_log=self._paths().stream.with_name(
                    f"{self.handle.run_id}.computer-timing.jsonl"
                ),
            )
            write_turn_file(paths, document)
        else:
            ensure_private_dir(paths.request_dir)
        call = server_call(self.handle.client, self.handle.bound)
        self.computer = RequestFolder(
            paths, nonce, call, poll=self.cfg.poll_interval, ids=self.ids, mark=self._computer_mark
        )
        self._computer_task = asyncio.ensure_future(self.computer.serve())

    async def _computer_list(self) -> None:
        """List the owner's desktops once for the prompt (D-CU-speed-3-2).

        With the list in the section ``## Computer use`` the model opens a session in its first
        round. Only a run a person triggered asks (a run of another agent or a system message has
        no owner to ask for); a refusal, a failure or no answer within ``_LIST_WAIT`` leaves the
        list out, and the model calls ``list_desktops`` as before.
        """
        if self.computer is None or self.state.context is None:
            return
        if not is_owner_trigger(self.state.context.trigger_message):
            return
        call = server_call(self.handle.client, self.handle.bound)
        wait = min(_LIST_WAIT, self.cfg.computer_request_timeout)
        try:
            answer = await asyncio.wait_for(call(ComputerRequest("start", "list")), wait)
        except asyncio.CancelledError:
            raise
        except Exception:
            _log("computer_desktops_not_listed", **self.ids)
            return
        result = answer.get("result") if answer.get("ok") is True else None
        items = result.get("items") if isinstance(result, dict) else None
        if isinstance(items, list):
            self._computer_desktops = [i for i in items if isinstance(i, dict)]
        else:
            _log("computer_desktops_not_listed", **self.ids)

    def _computer_mark(self) -> dict[str, str]:
        """What the mark of an open names: the session whose files hold the screenshots."""
        config_dir = self._config_dir()
        return {
            "config_dir": str(config_dir) if config_dir is not None else "",
            "session": self.session.ref,
            "thread_id": str(self.state.thread_id),
        }

    async def _computer_finish(self, *, kept: bool = False) -> None:
        """The end of the run's computer use (27 10.5 item 2, CU-T22).

        The request folder is no longer served. After a run that opened a session, once its
        process is gone (print mode) or its background session is stopped and removed
        (``claude stop``, ``claude rm``), the transcript and the tool result files of the
        session are deleted; a failure logs ``computer_transcript_left`` and leaves a mark the
        thread's next run names. A run that stays for a next runner (a live turn, a handover)
        keeps everything.

        Args:
            kept: The run stays for a next runner (an adopted turn that is not done).
        """
        folder, task = self.computer, self._computer_task
        if folder is None:
            return
        self.computer = self._computer_task = None
        if task is not None:
            task.cancel()
            await asyncio.wait({task})  # never swallows a cancellation of the run itself
        if kept or self.handed_over or self._handing_over():
            return
        process = self.process or self.adopted_group
        if process is not None and not isinstance(process, BgSession) and process.alive():
            return  # a live turn's files stay with its record for the next start (18.9)
        paths = self._computer_paths()
        if folder.opened:
            if self._last_bg is not None:
                await self._terminate(self._last_bg, self.ids)
            config_dir = self._config_dir()
            ref = self.session.ref
            if config_dir is None or not await asyncio.to_thread(
                remove_session_files, config_dir, ref
            ):
                _warn("computer_transcript_left", **self.ids)
                if config_dir is not None:
                    mark_left(self.cfg.state_dir, self.state.thread_id, config_dir, ref)
            else:
                _log("computer_transcript_removed", **self.ids)
        remove_computer_files(paths)

    async def _computer_left_note(self) -> str | None:
        """Name a transcript an earlier computer run of the thread left (27 10.5 item 2).

        The deletion is tried again first; the note names the leftover either way, because the
        screenshots lay on the runner host longer than the run.

        Returns:
            The status line, or ``None`` without a leftover.
        """
        left = take_left(self.cfg.state_dir, self.state.thread_id)
        if left is None:
            return None
        config_dir, ref = left
        if await asyncio.to_thread(remove_session_files, config_dir, ref):
            _log("computer_transcript_removed", **self.ids)
            return cause("computer_transcript_left")
        _warn("computer_transcript_left", **self.ids)
        mark_left(self.cfg.state_dir, self.state.thread_id, config_dir, ref)
        return cause("computer_transcript_left")

    # ---- cloud agents (docs/spec/28-cloud-agents.md 19) --------------------------------------

    async def _cloud_start(self, *, adopt: bool) -> None:
        """Give a run of the owner the tool ``bothy_cloud`` while the service answers (28 19.1).

        Only the runner's own agent under ``host``, in the billing mode whose trigger is the holder
        of the subscription, on a person's own message or in a team run, whose trigger is the
        authority of its input (09 3.9.2): never a hosted turn or another run without a person's
        message. An adopted run has the tool when its first runner gave it.
        """
        desk: CloudDesk | None = getattr(self.h, "cloud", None)
        if desk is None or self.cloud is not None or self.state.hosted is not None:
            return
        context = self.state.context
        if not adopt and (
            self.cfg.tool_class != "host"
            or self.state.mode != "personal"
            or context is None
            or not (self.state.team_run or is_owner_trigger(context.trigger_message))
        ):
            return
        watch = CloudWatch(
            desk,
            self.handle.run_id,
            self.state.thread_id,
            write=self._cloud_line,
            idle=self._cloud_idle,
            show=self._cloud_step,
            clock=self.monotonic,
        )
        try:
            if await watch.start(adopt=adopt):
                self.cloud = watch
        except (OSError, StateDirError) as err:  # the run goes on without the tool
            _warn("cloud_unavailable", error=type(err).__name__, **self.ids)

    async def _cloud_note(self) -> None:
        """Put the note about ended orders that no run was told into the first input (28 19.2).

        It stands before the trigger part, so the words of the person and the owner check stay
        the end of the message.
        """
        note = await self.cloud.note() if self.cloud is not None else ""
        if not note:
            return
        items = [item["text"] for item in json.loads(self.prompt_line)["message"]["content"]]
        items.insert(1, note)
        self.prompt_line, _ = user_line(items, self.own_uuid)
        write_private(self._paths().input, self.prompt_line + "\n")

    async def _cloud_line(self, text: str, line_uuid: str) -> bool:
        """Write the line of an ended order, only into a turn process (never a compaction)."""
        if self.ledger.kind != "turn":
            return False
        return await self.offer_input(text, line_uuid=line_uuid)

    def _cloud_idle(self) -> bool:
        if self.phase == "waiting":
            return True  # what the process left open ended with it
        if not self.ledger.init_seen:
            return False  # the process starts: a line it was launched with is not lost
        return not self.background.turn_open and not self.background.input_waiting

    def _cloud_step(self, order: str, title: str, status: str, detail: dict[str, Any]) -> None:
        if self.live is None:
            return
        self.live.cloud_order(order, title, status, detail)
        if self.live.steps_changed:
            self._persist()  # the step id before its patch goes out (note 12 b)

    def _cloud_holds(self) -> bool:
        """Whether an order keeps the run open; the process then counts as one with such work."""
        if self.cloud is None:
            return False
        if self.cloud.seen:
            self.background.seen = True
        return self.cloud.holds(self.ps.last_result_at)

    def _orders_open(self) -> bool:
        return self.cloud is not None and self.cloud.open

    async def _await_orders(self) -> bool | None:
        """The process ended well: wait while the run still owes its session the end of an order.

        A session can go away between two turns: Claude Code retires an idle background session,
        and a process can be killed. The run then goes on without a process (28 19.2,
        FIX-RUNNER-CLOUD-RESUME). In the phase ``waiting`` the line of an ended order and a
        follow-up are stored as inputs of the next process instead of being written, and the first
        of them ends the wait. The wait has the bounds of the hold (`CloudWatch.holds`). An end
        that a tool told the session before it went away needs no line and holds nothing
        (`CloudWatch.stale_lines`).

        Returns:
            True when the session must be resumed with `retry_inputs`; False when nothing is owed
            (any more); ``None`` when a stop or the server ended the run, which is finished here.
        """
        if self.cloud is None or not self.cloud.holds(self.ps.last_result_at):
            return False
        _log("cloud_wait_without_session", **self.ids)
        if self.live is not None:
            self.live.end_open_tasks()  # they ended with the process
        self.adopted_record = self.adopted_group = None  # what comes next is an own process
        self.login_waiting = True
        self.phase = "waiting"
        self._persist()
        saved_at = self.monotonic()
        while not (self._stop_requested() or self.server_ended or self.handle.patch.ended):
            async with self.write_lock:
                # Under the lock: an input is recorded for the next process, or held for it.
                stale = set(self.cloud.stale_lines()) & set(self.ledger.unanswered())
                for line_uuid in stale:
                    self.ledger.unwritten(line_uuid)
                if stale:
                    self._persist()
                inputs = [(u, self.lines[u]) for u in self.ledger.unanswered() if u in self.lines]
                # A held follow-up is older than each that is offered now, and goes first.
                held = bool(self.state.held)
                ready = bool(inputs) and self.phase == "waiting" and not held
                if ready:
                    self.retry_inputs = inputs
                    self.phase = "starting"
                elif not self.followup_order.offered:
                    self._offer_held()  # also one whose write to the gone session just failed
            if ready:
                _log("cloud_wait_ended", inputs=len(inputs), **self.ids)
                return True
            if not self.followup_order.offered and not self.cloud.holds(self.ps.last_result_at):
                self.phase = "starting"
                return False
            if self.live is not None:
                self.live.keepalive()
            if self.monotonic() - saved_at >= self.handle.patch.settings.run_update_min_interval:
                saved_at = self.monotonic()
                await self._checkpoint(self.ledger.offset)
            await asyncio.sleep(self.cfg.poll_interval)
        self.phase = "starting"
        await self._still_wanted()
        return None

    async def _cloud_finish(self, *, kept: bool = False) -> None:
        """The run ends or stays for a next runner (28 19.2)."""
        watch, self.cloud = self.cloud, None
        if watch is None:
            return
        process = self.process or self.adopted_group
        alive = process is not None and not isinstance(process, BgSession) and process.alive()
        finishing = self.ledger.finishing
        try:
            await watch.finish(
                completed=finishing is not None and finishing["state"] == "completed",
                stop_reason=self.stop_reason,
                kept=kept or alive or self.handed_over or self._handing_over(),
            )
        except (OSError, StateDirError) as err:
            _warn("cloud_finish_failed", error=type(err).__name__, **self.ids)

    def _crash(self, point: str) -> None:
        """The test-only crash hook after a step of the handshake (`crash_point`)."""
        hook = type(self).crash_point
        if hook is not None and self.handover:
            hook(point, self.launch.kind if self.launch is not None else "")

    async def _stop_on_cancel(self) -> None:
        """Stop the live process of a cancelled run as in 18.6, then finish it ``cancelled``.

        The reason is the stop that was requested, else ``adapter_stopped`` with its cause for
        the thread. A run the server ended already is not finished (D-M2-35-6). A second
        cancellation during the stop leaves the handle set, so the record stays.
        """
        process = self.process
        if process is None:
            await self._cancelled_launch()
            return
        if self.stop_reason is None:
            self.stop_reason = ADAPTER_STOPPED
            self._persist()
        self._count_stopped_tasks()
        await self._terminate(process, self.ids)
        self.process = None
        await self._finish_stopped()

    async def _finish_stopped(self) -> None:
        """Finish a run whose task was cancelled, unless it ended already (D-M2-35-6)."""
        if self.handle.finished:
            return
        if self.handle.token_refused:
            await self._ended_by_server()  # active there
        elif not (self.server_ended or self.handle.patch.ended):
            await self._finish_cancelled()

    async def _cancelled_launch(self) -> None:
        """A cancellation during a background launch or a wait without a process: ``cancelled``.

        The wait is one for a login retry (18.3) or for a cloud order (`_await_orders`), whose
        session took the prompt.
        The session of the launch was stopped and removed (`_run_background`), but it may
        have taken the prompt already, so the run is not left for a start from the inbox,
        which would run the prompt again. Like a process the cancellation stopped, the run
        finishes ``cancelled`` with ``adapter_stopped`` (18.6).
        """
        if not (self.bg_launching or self.login_waiting):
            return
        self.bg_launching = self.login_waiting = False
        if self.stop_reason is None:
            self.stop_reason = ADAPTER_STOPPED
        await self._finish_stopped()

    def _stop_requested(self) -> bool:
        """Whether a stop came (it can arrive at every ``await`` of the run)."""
        return self.stop_reason is not None

    async def _transcribe(self, context: RunContext) -> None:
        """Transcripts of the trigger's audio attachments before the first input (09 18.14)."""
        if not any(text.startswith(LOCAL_FILE) for text in self.state.file_texts.values()):
            return  # no stored attachment, nothing to transcribe
        result = await self._transcribe_items(
            context.trigger_message.attachments, self.state.file_texts, self._stop_requested
        )
        if result is not None:
            await self._note_untranscribed(result[1])

    def _followups_moot(self) -> bool:
        """Whether no follow-up can be written any more (issue 574).

        A stop came, the server ended the run, or the run ended.
        """
        return (
            self._stop_requested()
            or self.server_ended
            or self.handle.patch.ended
            or self.phase == "ended"
        )

    async def _transcribe_items(
        self,
        attachments: Sequence[RunContextAttachment],
        file_texts: dict[UUID, str],
        cancel: Callable[[], bool],
    ) -> tuple[list[RunContextAttachment], list[Untranscribed]] | None:
        """Transcribe the audio attachments of the trigger or of a follow-up (09 18.14).

        A transcript is set on its attachment and delivered to the server (09 13). The status
        line shows while any transcription of the run runs. The transcriber ends at once when
        ``cancel`` says so.

        Args:
            attachments: The attachments.
            file_texts: Their file texts (changed in place).
            cancel: Polled every ``runner.poll_interval`` while the transcriber runs.

        Returns:
            The attachments that got a transcript and those that did not; ``None`` when it was
            cancelled.
        """
        started: list[bool] = []

        async def on_start() -> None:
            started.append(True)
            self.transcribing += 1
            if self.transcribing == 1:
                await self._status_line("Transcribing a voice message")

        task = asyncio.ensure_future(
            transcribe_attachments(attachments, file_texts, self.h.transcriber, on_start)
        )
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=self.cfg.poll_interval)
                if cancel() and not task.done():
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
                    return None
        finally:
            if started:
                self.transcribing -= 1
        done, missing = task.result()
        if started and self.transcribing == 0:
            await self._status_line(None)
        for item in done:
            await self._submit_transcript(item.file_id, str(item.transcript))
        return done, missing

    async def _note_untranscribed(self, missing: Sequence[Untranscribed]) -> None:
        """The note in the thread about audio Claude Code gets only as a file (09 18.14)."""
        if not missing or self._stop_requested():
            return
        problem = await self._deliver(notice(missing), uuid4())
        if problem is not None:
            _log("transcript_notice_refused", code=problem, **self.ids)

    async def _submit_transcript(self, file_id: UUID, text: str) -> None:
        """``submitTranscript`` with the transcript ``ETag`` of ``getFile``; a refusal is logged.

        The server keeps it only for a voice message in mode ``agent`` (09 13); any other answer
        leaves the turn as it is.
        """
        client = self.handle.client
        try:
            current = await client.call_detailed(get_file.asyncio_detailed, file_id=file_id)
            await client.call(
                submit_transcript.asyncio_detailed,
                file_id=file_id,
                body=TranscriptSubmit(text=text),
                if_match=current.headers.get("ETag", ""),
            )
        except ProblemError as err:
            _log("transcript_not_submitted", code=err.code, file_id=file_id, **self.ids)
        except httpx.TransportError:
            _log("transcript_not_submitted", code="transport_error", file_id=file_id, **self.ids)

    async def _recover(self, action: Any, outcome: _Outcome) -> _Attempt | None:
        """The next process of a recovery (design notes 8 and 9)."""
        _log("recovery_started", action=type(action).__name__, **self.ids)
        if self.ledger.kind == "turn":
            # The inputs of the failed turn that no result answered go to the next turn (12 f 3).
            self.retry_inputs = [(u, self.lines[u]) for u in self.ledger.unanswered()]
        label = attempt_kind(action)
        if isinstance(action, Compact):
            self.recovery = self.recovery.with_(compacted=True)
            return _Attempt(kind="compaction", resume=True, label=label)
        if isinstance(action, Retry) and not self.retry_inputs:
            # Every input was answered before the context filled up: nothing to run again.
            await self._box_note("context_compacted", "completed", None)
            await self._complete()
            return None
        if isinstance(action, Retry):
            await self._box_note("context_compacted", "completed", None)
            if self.handover:
                # The recorded retry starts through the handshake; the decision of `_recover`
                # is not taken again by a next runner (18.19.6).
                self.record_phase = "compaction_retry"
                self.retry_hint = action.hint
                self._persist()
                self._crash("compaction_retry")
            return _Attempt(resume=True, hint=action.hint, label=label)
        if isinstance(action, ResumeSameReference):
            self.recovery = self.recovery.with_(session_resumed=True)
            return _Attempt(resume=True, label=label)
        if isinstance(action, NewSession):
            self.recovery = self.recovery.with_(session_replaced=True)
            if not await self._new_reference():
                await self._fail(
                    "adapter_error", (), outcome.evidence.exit_label, summary=cause("session_busy")
                )
                return None
            await self._box_note("session_missing", "completed", {"mode": self.state.session_mode})
            return _Attempt(
                resume=False, new_reference=True, bind_failed=action.bind_failed, label=label
            )
        raise AssertionError(action)  # pragma: no cover - every action is handled

    async def _new_reference(self) -> bool:
        """A new session UUID; the session lock moves to it, the thread lock stays (9 a)."""
        ref = str(uuid4())
        locks = self.cfg.state_dir / "locks"
        try:
            fd = await acquire(
                locks / f"session-{ref}.lock", self.cfg.session_lock_wait, self.cfg.poll_interval
            )
        except LockTimeout:
            _log("session_busy", **self.ids)
            return False
        if len(self.state.locks) > 1:
            release(self.state.locks.pop())
        self.state.locks.append(fd)
        UsageStore(self.cfg.state_dir / "sessions" / ref).start_without_baseline()
        self.session = SessionChoice(ref=ref, resume=False, new=True)
        self._persist()
        return True

    async def _precheck_again(self) -> bool:
        """The pre-check of M2-34 before every further process (I3 per process)."""
        try:
            await self.h.precheck(self.state, self.state.mode, self.ids)
        except RunRefused as refused:
            await self._fail(
                refused.reason or "runtime_error", (), "not_started", summary=refused.summary
            )
            return False
        return True

    # ---- one process -----------------------------------------------------------------------

    def _prompt_file(self, attempt: _Attempt) -> Path:
        paths = self._paths()
        if not self.accepted and paths.system_prompt.is_file():
            # An adopter keeps the run's own prompt as the accepting runner wrote it.
            text = paths.system_prompt.read_text()
        else:
            text = system_prompt(
                title_request=self.title_request,
                channel_prompt=self.state.channel_prompt,
                computer_use=self.computer is not None,
                owner_trust=self.cfg.owner_trust,
                computer_desktops=self._computer_desktops,
                cloud_agents=self.cloud is not None,
            )
        if attempt.hint:
            path = paths.system_prompt.with_name(f"{self.handle.run_id}.retry-prompt.md")
            write_private(path, text.rstrip() + "\n\n## Retry\n\n" + RETRY_HINT + "\n")
            return path
        write_private(paths.system_prompt, text)
        return paths.system_prompt

    def _background_prompt_file(self, attempt: _Attempt) -> Path:
        """The system prompt file of a background session, among the files of the run.

        It carries the paragraph on relayed messages (18.5), and it does not lie in the
        session's folder, which moves when the runner learns the id the CLI made (18.1).
        """
        path = bg_files(self._bg_state, self.handle.run_id).system_prompt
        if not self.accepted and not attempt.hint and path.is_file():
            return path  # an adopter keeps the run's own prompt, as in `_prompt_file`
        text = system_prompt(
            title_request=self.title_request,
            channel_prompt=self.state.channel_prompt,
            background=True,
            computer_use=self.computer is not None,
            owner_trust=self.cfg.owner_trust,
            computer_desktops=self._computer_desktops,
            cloud_agents=self.cloud is not None,
        )
        if attempt.hint:
            text = text.rstrip() + "\n\n## Retry\n\n" + RETRY_HINT + "\n"
        ensure_private_dir(path.parent)
        write_private(path, text)
        return path

    def _add_dir(self) -> Path | None:
        """The thread's incoming folder as ``--add-dir``: ``scoped`` and ``host`` with files."""
        if self.cfg.tool_class in ("scoped", "host") and self.state.stored_files:
            return self.cfg.state_dir / "files" / str(self.state.thread_id)
        return None

    def _argv(self, attempt: _Attempt, prompt_file: Path) -> list[str]:
        add_dir = self._add_dir()
        session = SessionChoice(ref=self.session.ref, resume=attempt.resume, new=self.session.new)
        return build_argv(
            claude_bin=self.h.claude_bin or self.cfg.claude_bin,
            model=self.state.model,
            session=session,
            tool_class=self.cfg.tool_class,
            tools=self.state.tools,
            add_dir=add_dir,
            system_prompt_file=prompt_file,
            hosted=self.state.hosted,
            plugin_dirs=self.state.plugin_dirs,
            max_budget_usd=self.state.max_budget_usd,
            computer_mcp=self._computer_mcp(),
            cloud_mcp=self.cloud.files.mcp if self.cloud is not None else None,
            cloud_settings=self.cloud.settings_file() if self.cloud is not None else None,
        )

    async def _rebase_once(self, attempt: _Attempt) -> None:
        if not self.rebased:
            # Only the run's first process: a later one resumes the run's own session, whose
            # stored values already hold what the run saw (D-RUNNER-RESUME-COST-2).
            self.rebased = True
            if attempt.resume:
                await asyncio.to_thread(self._rebase_usage)

    async def _run_process(
        self,
        attempt: _Attempt,
        *,
        repeat: AttemptRecord | None = None,
        worked_before: bool = False,
    ) -> _Outcome | None:
        if self._background():
            code = self._not_in_background(attempt, repeat)
            if code is not None:
                await self._fall_back(code)
                return None
            outcome, _ = await self._run_background(attempt)
            return outcome
        self.bg_record = None  # this process is a print turn
        if self.handover:
            return await self._launch_process(attempt, repeat=repeat, worked_before=worked_before)
        paths = self._paths()
        ensure_private_dir(paths.stream.parent)
        prompt_file = self._prompt_file(attempt)
        argv = self._argv(attempt, prompt_file)
        stream_start = _size(paths.stream)
        stderr_start = _size(paths.stderr)
        cwd = self.state.cwd or self.cfg.projects_root
        await self._rebase_once(attempt)
        try:
            process = Turn.start(
                argv, cwd=cwd, env=self.state.env, paths=paths, pass_fds=self.state.locks
            )
        except OSError:
            _warn("turn_start_failed", **self.ids)
            await self._fail("runtime_error", (), "start_failed")
            return None
        self.process = process
        self._reset_process_state()
        # The kind is fixed here (12 f 4); the answers of earlier processes stay known (12 f 2).
        self.ledger = TurnLedger.begin(attempt.kind, stream_start, self.ledger)
        identity = await asyncio.to_thread(read_identity, process.pid, self.cfg.cli_probe_timeout)
        self._identity = (
            {"lstart": identity.lstart, "command": identity.command} if identity else {}
        )
        self._persist()
        _log("turn_started", kind=attempt.kind, **self.ids)
        if attempt.kind == "compaction":
            await process.write_line(user_line(["/compact"])[0])
            process.close_stdin()
            self.phase = "starting"  # follow-ups wait for the retry (note 4 c)
        else:
            await self._write_inputs(process)
        return await self._follow(process, attempt, stream_start, stderr_start)

    async def _follow(  # noqa: PLR0913 - the parts of one process to follow
        self,
        process: Turn | KeeperGroup | BgSession,
        attempt: _Attempt,
        read_from: int,
        stderr_start: int,
        *,
        adopted: bool = False,
        reader: StreamReader | TranscriptReader | None = None,
    ) -> _Outcome | None:
        """Read one process to its end and say how it ended (own or adopted alike).

        A background session is read through ``reader``, the reader of its transcript; its
        entry in the session list is removed once its process is gone (18.6).
        """
        paths = self._paths()
        session = process if isinstance(process, BgSession) else None
        if session is not None:
            self._last_bg = session
        try:
            if reader is None:
                reader = StreamReader(
                    paths.stream,
                    self.cfg.poll_interval,
                    process.alive,
                    offset=read_from,
                    until_exit=True,
                )
            outcome = await self._read(reader, process, attempt, adopted=adopted)
            if outcome is not None:
                return outcome
            await self._terminate(process, self.ids)
            if self.stopping is not None:
                await self.stopping
            self.phase = "closed"
            await self._checkpoint(reader.offset)
            if self.stop_reason is None and not self.server_ended:
                # The process ended during a wait for the account: its error ended the turn.
                self.ps.process_ended()
            ledger = self.ledger
            evidence = TurnEvidence(
                stop_requested=self.stop_reason is not None,
                init_seen=ledger.init_seen,
                result=ledger.end_result(),
                assistant_text=ledger.api_error,
                stderr="" if session is not None else _read_from(paths.stderr, stderr_start),
                exit_label=process.exit_label(),
                account_failed=self.ps.account_error is not None,
            )
            # The run's highest outage number reached so far goes into the next attempt.
            self.outage = max(self.outage, self.ps.outage)
            return _Outcome(
                evidence,
                self._worked,
                compacted=ledger.compacted,
                lost_tasks=self._lost_work(),
                account=self._account_end(),
                cause=self._bg_cause if session is not None else None,
                uncounted=session is not None,
            )
        finally:
            if self._fed is not None:
                self._fed.cancel()
                self._fed = None
            if not _group_runs(process):
                # The handle stays while a process of the group lives: a cancellation of the
                # run stops the group with it (D-AR-1).
                self.process = None
            if self.phase != "ended":
                self.phase = "starting"

    # ---- the launch handshake (09 18.19.5) ---------------------------------------------------

    def _initial_inputs(self, attempt: _Attempt) -> list[tuple[str, bytes]]:
        """The attempt's initial inputs, written by its keeper once (18.19.5 step 1)."""
        if attempt.kind == "compaction":
            line, line_uuid = user_line(["/compact"])
            return [(line_uuid, line.encode("utf-8") + b"\n")]
        inputs = self.retry_inputs
        if inputs is None:
            inputs = [(self.own_uuid, self.prompt_line.encode("utf-8") + b"\n")]
        return list(inputs)

    async def _launch_process(  # noqa: PLR0915 - the steps of the handshake in order
        self,
        attempt: _Attempt,
        *,
        repeat: AttemptRecord | None,
        worked_before: bool,
    ) -> _Outcome | None:
        """Start one attempt through the launch handshake and follow it (18.19.4, 18.19.5).

        Each step is persisted before the next starts: the record in ``launching`` before any
        file, the keeper's identity with ``go_sent`` before the go byte, the CLI's identity in
        phase ``process`` once ``<launch>.cli`` names it. The keeper writes the initial inputs;
        follow-ups wait for ``<launch>.fed``.
        """
        paths = self._paths()
        ensure_private_dir(paths.stream.parent)
        if not self.state.locks and not await self._take_locks():
            return None  # an adopter takes the locks before it launches
        prompt_file = self._prompt_file(attempt)
        argv = self._argv(attempt, prompt_file)
        stream_start, stderr_start = _size(paths.stream), _size(paths.stderr)
        await self._rebase_once(attempt)
        earlier: LaunchFiles | None = None
        if repeat is not None:
            number, try_, label, earlier = repeat.number, repeat.try_ + 1, repeat.kind, repeat.files
            inputs = [(u, self.lines.get(u, b"")) for u in repeat.inputs]
        else:
            number, try_, label = self.attempt_no + 1, 1, attempt.label
            inputs = self._initial_inputs(attempt)
        # The kind is fixed here (12 f 4); the answers of earlier processes stay known (12 f 2).
        self.ledger = TurnLedger.begin(attempt.kind, stream_start, self.ledger)
        for line_uuid, line in inputs:
            self.lines[line_uuid] = line
            if attempt.kind == "turn":
                self.ledger.written(line_uuid)
        self._store_lines(inputs)
        self.attempt_no = number
        files = LaunchFiles.of(self.cfg.state_dir, str(self.handle.run_id), number, try_)
        launch = AttemptRecord(
            number=number,
            kind=label,
            try_=try_,
            files=files,
            resume=attempt.resume,
            hint=attempt.hint,
            new_reference=attempt.new_reference,
            bind_failed=attempt.bind_failed,
            session_ref=self.session.ref,
            inputs=[u for u, _ in inputs],
            outage=self.outage,
            worked_before=worked_before,
            stderr_start=stderr_start,
        )
        self.launch = launch
        self.process = None
        self._identity = {}
        self.record_phase = "launching"
        self._persist()  # step 1: the record before any file of the launch
        self._crash("launching")
        timeout, poll = self.cfg.cli_probe_timeout, self.cfg.poll_interval
        spec = {
            "argv": argv,
            "env": self.state.env,
            "cwd": str(self.state.cwd or self.cfg.projects_root),
            "stdout": str(paths.stream),
            "stderr": str(paths.stderr),
            "lock_fds": list(self.state.locks),
        }
        try:
            prepare_launch(files, b"".join(line for _, line in inputs), spec, earlier=earlier)
            self._crash("prepared")
            start = start_keeper(
                files, compaction=attempt.kind == "compaction", lock_fds=self.state.locks
            )
        except OSError:
            files.spec.unlink(missing_ok=True)
            _warn("turn_start_failed", **self.ids)
            await self._fail("runtime_error", (), "start_failed")
            return None
        self.keeper_start = start
        self._crash("keeper_started")

        def keeper_runs() -> bool:
            return start.process.poll() is None

        keeper = await wait_for(files.keeper, keeper_runs, timeout, poll)
        if keeper is None or self.handed_over:
            start.close()  # no go byte: the keeper starts no CLI and exits by itself
            if not self.handed_over:
                await self._start_failed(start)
            return None
        ident = await asyncio.to_thread(process_identity, int(keeper["pid"]), timeout)
        launch.keeper = {**keeper, **ident}
        launch.go_sent = True
        self._persist()  # step 3: the keeper's identity and go_sent before the go byte
        self._crash("go_recorded")
        start.go()
        self._crash("go_sent")
        cli = await wait_for(files.cli, keeper_runs, timeout, poll)
        if cli is None:
            await self._start_failed(start)
            return None
        identity = await asyncio.to_thread(process_identity, int(cli["pid"]), timeout)
        launch.cli = {**cli, **identity}
        group = KeeperGroup(
            files,
            keeper=launch.keeper,
            cli=launch.cli,
            session_ref=self.session.ref,
            timeout=timeout,
            process=start.process,
        )
        self.process = group
        self._identity = identity
        self.record_phase = "process"
        self._reset_process_state(outage=launch.outage)
        self._persist()  # step 5: the CLI's identity in phase process
        self._crash("cli_recorded")
        _log("turn_started", kind=attempt.kind, **self.ids)
        self.phase = "starting"  # follow-ups wait for <launch>.fed (step 6)
        if attempt.kind != "compaction":
            self._fed = asyncio.ensure_future(self._await_fed(group))
        return await self._follow(group, attempt, stream_start, stderr_start)

    async def _start_failed(self, start: KeeperStart) -> None:
        """The keeper ended, or named no CLI in time: no CLI runs for this launch."""
        if start.process.poll() is None:  # NOSONAR - poll() does not block; wait() runs in a thread
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(start.process.pid, signal.SIGKILL)  # our own keeper's group
        await asyncio.to_thread(start.process.wait)
        _warn("turn_start_failed", **self.ids)
        await self._fail("runtime_error", (), "start_failed")

    async def _await_fed(self, group: KeeperGroup) -> None:
        """Step 6 of 18.19.5: follow-ups and stdin wait for ``<launch>.fed``.

        A keeper that ends without it may have cut an input in the middle of a line: nothing
        more is written into that pipe, stdin is closed and ``inputs_written`` stays false.
        """
        while not group.files.fed.exists():
            if not group.keeper_alive() and not group.files.fed.exists():
                await self._close_stdin(group)
                return
            await asyncio.sleep(self.cfg.poll_interval)
        async with self.write_lock:
            if self.launch is not None:
                self.launch.inputs_written = True
            self._persist()
            if self.phase == "starting" and self.stop_reason is None:
                self.phase = "open"
        self._offer_held()

    async def _take_locks(self) -> bool:
        """The thread and session locks of an adopter before it launches (09 18.2)."""
        locks = self.cfg.state_dir / "locks"
        taken: list[int] = []
        try:
            for name in (f"thread-{self.state.thread_id}", f"session-{self.session.ref}"):
                taken.append(
                    await acquire(
                        locks / f"{name}.lock", self.cfg.session_lock_wait, self.cfg.poll_interval
                    )
                )
        except LockTimeout:
            for fd in taken:
                release(fd)
            _log("session_busy", **self.ids)
            await self._fail("adapter_error", (), "not_started", summary=cause("session_busy"))
            return False
        self.state.locks.extend(taken)
        return True

    def _store_lines(self, inputs: Sequence[tuple[str, bytes]]) -> None:
        """Keep input lines in the run's private lines file (a next runner writes them again).

        With the handover every line, else those taken in the phase ``waiting``: no session has
        them yet, so nothing else holds their text (28 19.2).
        """
        if not (self.handover or self.phase == "waiting") or not inputs:
            return
        path = self.cfg.state_dir / "turns" / f"{self.handle.run_id}.lines"
        ensure_private_dir(path.parent)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        try:
            os.write(fd, b"".join(line for _, line in inputs))
        finally:
            os.close(fd)

    def _load_lines(self) -> dict[str, bytes]:
        path = self.cfg.state_dir / "turns" / f"{self.handle.run_id}.lines"
        out: dict[str, bytes] = {}
        try:
            data = path.read_bytes()
        except OSError:
            return out
        for raw in data.split(b"\n"):
            with contextlib.suppress(ValueError, TypeError, AttributeError):
                line_uuid = json.loads(raw).get("uuid")
                if isinstance(line_uuid, str):
                    out[line_uuid] = raw + b"\n"
        return out

    @property
    def background(self) -> Any:
        """The background work of the current process (`ProcessState.background`)."""
        return self.ps.background

    def _account_schedule(self) -> AccountRetry | None:
        """The pauses and the bound of the retries after an account error (09 18.9).

        Returns:
            The schedule of ``runner.account_retry_*``; ``None`` when
            ``runner.account_retry_max_wait`` is zero, which switches the retry off.
        """
        cfg = self.cfg
        if cfg.account_retry_max_wait <= 0:
            return None
        return AccountRetry(
            first=cfg.account_retry_first,
            second=cfg.account_retry_second,
            interval=cfg.account_retry_interval,
            max_wait=cfg.account_retry_max_wait,
        )

    def _account_end(self) -> AccountEnd | None:
        """The account error behind the failure mark of the process that ended, if any."""
        error = self.ps.account_error
        if error is None:
            return None
        return AccountEnd(error, self.ps.account_retries, held=self.background.seen)

    def _reset_process_state(self, outage: int = 0) -> None:
        """The per-process state of a new turn process (`ProcessState`, 09 18.19.7)."""
        self.ps = ProcessState(
            has_stdin=True, outage=outage, account_retry=self._account_schedule()
        )
        self._held_logged = False
        self._account_shown = None
        # The stop of an earlier process of the run is not the stop of this one: a stop request,
        # a run the server ended and the stop after an error apply to the process that runs
        # (18.6), so each process starts without one.
        self.stopping = None

    def _lost_work(self) -> int:
        """The background tasks a process ended with after a failed turn; their steps end."""
        if self.ps.failed_at is None:
            return 0
        if self.live is not None and self.ledger.kind == "turn":
            self.live.end_open_tasks()  # its background work ended with the process
        return self.ps.lost_tasks

    async def _write_inputs(self, process: Turn) -> None:
        """The inputs of a turn process, then the held follow-ups (notes 4 c and d, 8 b).

        The first process gets the prompt line. A process of a recovery gets the inputs of the
        failed process that no ``result`` answered, in their order and with their original
        ``uuid``: the prompt line while it was not answered, then the follow-ups after it
        (design note 12 f 3).
        """
        inputs = self.retry_inputs
        if inputs is None:
            inputs = [(self.own_uuid, self.prompt_line.encode("utf-8") + b"\n")]
        async with self.write_lock:
            # Every input is in the record before the CLI can have one (design note 12 f 3).
            for line_uuid, line in inputs:
                self.lines[line_uuid] = line
                self.ledger.written(line_uuid)
            self._persist()
            for _, line in inputs:
                await process.write_bytes(line)
            self.phase = "open"
        self._offer_held()

    def _offer_held(self) -> None:
        """Offer the held follow-ups beside the read of the turn, in their order (issue 574).

        Their places in the order are taken here, before any other follow-up can come, and the
        files are fetched and transcribed while the turn's output is read.
        """
        held, self.state.held = self.state.held, []
        order = self.followup_order
        for inv in held:
            slot = self._claim(inv)
            if slot is None:
                continue
            task = asyncio.ensure_future(self._offer(inv, *slot))
            order.tasks.add(task)
            task.add_done_callback(self._offer_done)

    def _offer_done(self, task: asyncio.Task[None]) -> None:
        self.followup_order.tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            _warn("followup_offer_failed", error=type(task.exception()).__name__, **self.ids)

    async def _read(  # noqa: PLR0911, PLR0912, PLR0915 - one branch per message kind of 18.4
        self,
        reader: StreamReader | TranscriptReader,
        group: StoppableGroup,
        attempt: _Attempt | None,
        *,
        adopted: bool = False,
    ) -> _Outcome | None:
        """Read one process's stream to its end: the one loop of an own and an adopted turn.

        ``attempt`` is ``None`` for an adopted turn: it reports no session, writes nothing to
        stdin and runs no counter-check (its runner did). Every line goes through the ledger
        first (design note 12 f), then its effects follow; the stored offset moves only in
        `_checkpoint`.

        Returns:
            An outcome when the read ended the run itself (the counter-check), else ``None``.
        """
        own = attempt is not None
        session = group if isinstance(group, BgSession) else None
        self._worked = adopted and self._replayed_worked
        saved_at = self.monotonic()
        interval = self.handle.patch.settings.run_update_min_interval
        async for message, line_start, line_end in self._items(reader):
            if message is None:
                await self._idle(group)
                if session is not None and self._login_overdue():
                    return await self._login_unproven(session, "request_without_login", attempt)
                if self.monotonic() - saved_at >= interval:
                    saved_at = self.monotonic()
                    await self._checkpoint(reader.offset)
                continue
            verdict = (
                self._counter_check(message, line_start, line_end) if session is not None else False
            )
            if verdict == _HELD and session is not None:
                if message.get("type") == "result":
                    ended = await self._unproven_turn_end(session, attempt)
                    if ended is not None:
                        return ended
                continue
            withheld = verdict is True
            if not withheld:
                # A withheld output never reaches the ledger: it is no answer of an input and
                # no result the end of the process is judged by (FIX-RUNNER-BG-VISIBILITY).
                self.ledger.line(message, line_start, line_end)
            if isinstance(verdict, str) and session is not None:
                return await self._login_unproven(session, verdict, attempt)
            self.ps.apply(message, self.monotonic(), proven=not withheld)
            kind, subtype = message.get("type"), message.get("subtype")
            if session is not None:
                handled = await self._read_background(message, session, attempt)
                if handled is not None:
                    return handled
                if withheld:
                    # Nothing of a withheld output is posted, shown or taken for an answer;
                    # the wait for the account goes on (FIX-RUNNER-BG-VISIBILITY).
                    if self.ps.has_stdin and kind == "result":
                        await self._idle(group)
                    continue
            elif kind == "system" and subtype == "init" and attempt is not None:
                if message.get("apiKeySource") != _EXPECTED_KEY_SOURCE.get(self.state.mode):
                    _warn("counter_check_failed", **self.ids)
                    if self.process is not None:
                        await terminate(
                            self.process,
                            self.cfg.stop_grace,
                            self.cfg.kill_grace,
                            self.cfg.poll_interval,
                        )
                    await self._finish("failed", reason="billing_mode_mismatch")
                    return _Outcome(TurnEvidence(), self._worked, handled=True)
                await self._report_session(message, attempt)
            if self.cloud is not None and kind in ("assistant", "user"):
                self.cloud.saw(message)
            if kind == "assistant":
                # An API error the CLI writes as an assistant message is no work (note 8 b).
                no_error = api_error_text(message) is None
                self._worked = self._worked or (self.ledger.init_seen and no_error)
                if self.live_cost.assistant(message):
                    self._report_cost()
            elif kind == "user" and message.get("isReplay") is True:
                await self._echo(message.get("uuid"), adopted=adopted or not own)
            elif kind == "result":
                if session is None:
                    self._settle_cost()  # a session's totals come when its process ends (18.7)
                if self.ledger.kind == "turn" and is_success(message):
                    await self._answer(message, line_start)
            if self.ledger.kind == "turn" and self.live is not None:
                self.live.apply(message)  # a compaction is never mapped (note 8 b)
                if self.live.steps_changed:
                    self._persist()  # the step ids before their patches go out (note 12 b)
            if self.ps.has_stdin and kind == "result":
                # A failed turn absorbs nothing more: stdin closes now, and the follow-ups
                # without echo go to the next process of a recovery (notes 4 d and 5); after a
                # result without error the stdin rule of note 5 runs.
                await self._idle(group)
        stopped = self.stop_reason is not None or self.server_ended or self._bg_cause is not None
        if session is not None and self._bg_held and not stopped:
            # The session ended before it showed the login again: no answer is dropped silently.
            return await self._login_unproven(session, "request_without_login", attempt)
        return None

    async def _items(
        self, reader: StreamReader | TranscriptReader
    ) -> AsyncIterator[tuple[dict[str, Any] | None, int, int]]:
        """The messages of ``reader`` with the offsets of their lines.

        Messages the counter-check withheld follow the one that proved their login (18.3).
        """
        async for message in reader.items():
            yield message, reader.line_offset, reader.offset
            while self._bg_released:
                yield self._bg_released.popleft()

    async def _idle(self, process: StoppableGroup) -> None:
        """Checks while a turn runs: a run the server ended, and the stdin rule of note 5.

        The stdin and stop rule reads only `ProcessState` (09 18.19.7), the pending follow-ups,
        the run's stop state and the configuration.
        """
        if self.handle.patch.ended and not self.server_ended and self.stop_reason is None:
            self.server_ended = True
            _log("run_ended_by_server", **self.ids)
        if (self.server_ended or self.stop_reason is not None) and self.stopping is None:
            # Also a stop that came while this process was being started (note 6 d), and one
            # that comes while the run waits for its account.
            self._stop_group(process)
            return
        if self._bg_held and self.ps.failed_at is None:
            return  # `ps` has not seen the withheld messages; `_login_overdue` bounds this
        ordered = self._cloud_holds()
        decision = self.ps.decide(
            self.monotonic(),
            stdin_open=self.phase == "open",
            pending=len(self.followups.pending()),
            followup_grace=self.cfg.followup_grace,
            stop_grace=self.cfg.stop_grace,
            preparing=self.followup_order.offered,
            ordered=ordered,
        )
        if decision is Decision.STOP and self.stopping is None:
            # The CLI keeps a process with background work after its stdin ended; a failed turn
            # must not hold the run open for that work (FIX-runner-auth-failed-held).
            lost = self.ps.lost_at_stop()
            _log("turn_stopped_after_error", background_tasks=lost, **self.ids)
            self._stop_group(process)
        elif decision is Decision.RETRY:
            await self._account_retry()
        elif decision is Decision.GIVE_UP:
            self._account_give_up()
        elif decision is Decision.HOLD:
            # Background work outlives the turn: once its input ended the CLI takes no line and
            # stops the work some time after, so stdin stays open, and every follow-up becomes a
            # turn of its own (09 18.5).
            if (self.background.running or ordered) and self.live is not None:
                self.live.keepalive()
            if self.ps.last_result_at is not None and not self._held_logged:
                self._held_logged = True
                _log("stdin_held_for_background", **self.ids)
        elif decision is Decision.CLOSE:
            # Also the close at an error result; a queued input (Decision.WAIT) keeps stdin
            # open for the turn still to come (FIX-runner-hold-background).
            await self._close_stdin(process)
        await self._show_account_wait()

    # ---- the wait for the account (09 18.9, FIX-RUNNER-LIMIT-KEEPS-RUN) -----------------------

    async def _account_retry(self) -> None:
        """Write the retry line of a wait for the account: the CLI runs a turn again.

        The failed turn's own input (a message, or a task's notification) is still part of the
        conversation, so the turn of this line answers it. The retry is counted before the
        write: a line that cannot be written is tried again after the next pause, not at
        every poll.
        """
        wait = self.ps.account
        if wait is None:
            return
        attempt = self.ps.account_retried(self.monotonic())
        written = await self.offer_input(retry_input(wait.error))
        _log("account_retry", attempt=attempt, error=wait.error.kind, written=written, **self.ids)

    def _account_give_up(self) -> None:
        """``runner.account_retry_max_wait`` has passed: the account error ends the turn.

        From here on it is an error ``result`` like any other: stdin closes at the next check,
        the stop of 18.5 follows ``runner.stop_grace`` later, and the run ends by 18.9 with
        the error and the retries in its summary.
        """
        wait = self.ps.account
        if wait is None:
            return
        _warn(
            "account_wait_gave_up",
            error=wait.error.kind,
            retries=wait.retries,
            background_tasks=len(self.background.running),
            **self.ids,
        )
        self.ps.give_up(self.monotonic())

    async def _show_account_wait(self) -> None:
        """Keep ``/status_line`` equal to the wait for the account, so a person sees it.

        The line names the class of the error, the reset time when the CLI gave one, and the
        pause before the next try; it is sent again after every further error and every retry,
        because a turn in between may have replaced it, and removed once a turn is answered
        or the wait is given up.
        """
        wait = self.ps.account
        shown = None if wait is None else (wait.last_at, wait.retries)
        if shown == self._account_shown:
            return
        before, self._account_shown = self._account_shown, shown
        if wait is None:
            if self.ps.failed_at is None and before is not None:
                _log("account_wait_ended", retries=before[1], **self.ids)
            await self._status_line(None)
            return
        if before is None:
            _log(
                "account_wait_started",
                error=wait.error.kind,
                background_tasks=len(self.background.running),
                **self.ids,
            )
        schedule = self._account_schedule()
        pause = schedule.pause(wait.retries) if schedule is not None else 0.0
        await self._status_line(waiting_line(wait.error, pause))

    async def _close_stdin(self, process: StoppableGroup) -> None:
        async with self.write_lock:
            if self.phase == "open":
                self.phase = "closed"
            self._record_stdin_closed()
            process.close_stdin()
            if isinstance(process, BgSession):
                # The release of a background session: nothing ends it but a stop (18.6).
                self._stop_group(process)

    def _record_stdin_closed(self) -> None:
        """Every place that closes stdin records ``stdin_closed`` first (09 18.19.7)."""
        if self.handover and self.launch is not None and not self.launch.stdin_closed:
            self.launch.stdin_closed = True
            self._persist()

    def _stop_group(self, group: StoppableGroup) -> None:
        if self.stopping is not None:
            return
        self.phase = "closed"
        self._record_stdin_closed()  # the stop closes stdin too
        self.stopping = asyncio.ensure_future(self._stop(group))

    async def _stop(self, group: StoppableGroup) -> None:
        from claude_code_runner.stop import stop_group  # noqa: PLC0415 - keeps the import list flat

        if isinstance(group, BgSession):
            await group.stop(
                self.cfg.stop_grace, self.cfg.kill_grace, self.cfg.poll_interval, self.ids
            )
            return
        await stop_group(
            group, self.cfg.stop_grace, self.cfg.kill_grace, self.cfg.poll_interval, self.ids
        )

    async def _terminate(
        self, process: Turn | KeeperGroup | BgSession, ids: Mapping[str, object] | None = None
    ) -> None:
        """End a turn process and everything of it (18.6).

        A print turn gets `claude_code_runner.turn.terminate`. A background session is stopped
        with ``claude stop`` and the same escalation, then its entry is removed from the
        session list (``claude rm``); its transcript stays.
        """
        if isinstance(process, BgSession):
            await process.stop(
                self.cfg.stop_grace, self.cfg.kill_grace, self.cfg.poll_interval, ids
            )
            await process.remove()
            return
        await terminate(
            process, self.cfg.stop_grace, self.cfg.kill_grace, self.cfg.poll_interval, ids
        )

    # ---- stop ------------------------------------------------------------------------------

    async def request_stop(self, reason: str) -> None:
        """A stop of the run (note 6): SIGINT and escalation now, the finish after the exit.

        A second request changes nothing; after a request no restart, compaction or follow-up
        write starts.

        Args:
            reason: The request's reason, unchanged.
        """
        if self.stop_reason is not None:
            return
        self.stop_reason = reason
        self._persist()
        if self.upload is not None:
            self.upload.cancel()  # the request in flight of an answer's set (M3-12 note 10 d)
        group = self.process or self.adopted_group
        if group is not None:
            self._count_stopped_tasks()
            self._stop_group(group)

    def _count_stopped_tasks(self) -> None:
        """Keep how many background tasks the process holds as the stop comes (issue 553).

        Read before the signal: the CLI reports its task list empty as the stop ends the tasks.
        """
        self.stopped_tasks = max(self.stopped_tasks, len(self.background.running))

    async def _ended_by_server(self) -> None:
        if self.handle.token_refused:
            # The server refuses the run's token for good, but the run is active there (09 4.5). A
            # cancel accepted meanwhile, also during the stop of the process, stays one.
            if self.handle.finished:
                return
            if self.stop_reason in (None, ADAPTER_STOPPED):
                await self._fail("invalid_invocation_token", (), "stopped")
            else:
                await self._finish_cancelled()
            return
        # The server ended the run (409 conflict of an ended run, or 401): no finish (6 e). The
        # SDK finishes a run whose handler returns unless it is marked finished.
        self.handle.finished = True
        _log("run_finished", state="ended_by_server", **self.ids)

    # ---- follow-ups ------------------------------------------------------------------------

    async def offer_followup(self, inv: Invocation) -> None:
        """Write a follow-up now, hold it, or leave it (design notes 2 to 4), in their order.

        Each follow-up is written only after the one offered before it is written or left, so
        a follow-up that waits for its files or is transcribed keeps its place. Its token is
        judged at the time of the offer (09 18.5), and a follow-up whose check fails is neither
        stored nor transcribed.

        Args:
            inv: The ``agent.followup`` invocation (its claims were verified at acceptance).
        """
        slot = self._claim(inv)
        if slot is not None:
            await self._offer(inv, *slot)

    def _claim(
        self, inv: Invocation
    ) -> tuple[UUID, float, asyncio.Event | None, asyncio.Event] | None:
        """The place of a follow-up in the order, taken without a wait.

        Returns:
            The message, the time of the offer, the event of the follow-up before it and its
            own event; ``None`` for an invocation without a message.
        """
        message_id = getattr(inv.payload, "message_id", None)
        if not isinstance(message_id, UUID):
            return None
        offered_at = self.handle.client.clock.now().timestamp()
        order = self.followup_order
        before, mine = order.tail, asyncio.Event()
        order.tail = mine
        order.offered += 1
        return message_id, offered_at, before, mine

    async def _offer(
        self,
        inv: Invocation,
        message_id: UUID,
        offered_at: float,
        before: asyncio.Event | None,
        mine: asyncio.Event,
    ) -> None:
        """Prepare and write one follow-up at its place (see `offer_followup`)."""
        ids = {**self.ids, "message_id": message_id}
        order = self.followup_order
        try:
            if before is not None and self.phase != "open":
                await before.wait()  # offered before the turn opened: prepared in its order
                before = None
            read: tuple[Message | None] | None = None
            prepared = order.prepared.pop(message_id, None)  # held in a recovery: prepared
            opened = self.phase in ("open", "waiting")
            if prepared is None and opened and message_id not in self.followups:
                if message_id in order.preparing:
                    # A redelivery of a follow-up that is being prepared: it is left, and keeps
                    # its place until the follow-up before it is written or left.
                    if before is not None:
                        await before.wait()
                    return
                read, prepared = await self._prepare_followup(inv, ids, offered_at)
            if before is not None:
                await before.wait()
            await self._write_followup(inv, ids, offered_at, read, prepared)
        finally:
            order.offered -= 1
            mine.set()

    async def _write_followup(  # noqa: PLR0911, PLR0912, PLR0915 - one exit per check
        self,
        inv: Invocation,
        ids: Mapping[str, Any],
        offered_at: float,
        read: tuple[Message | None] | None,
        prepared: _Prepared | None,
    ) -> None:
        """Hold, leave or write one follow-up under the write lock (design notes 2 to 4)."""
        message_id: UUID = ids["message_id"]
        async with self.write_lock:
            closed = self.phase == "closed" and not self._orders_open()
            if self._followups_moot() or closed:
                _log("followup_not_deliverable", **ids)
                return
            if self.phase in ("starting", "closed"):
                self._hold_followup(inv, message_id, prepared, ids)
                return
            if message_id in self.followups:
                return
            message = read[0] if read is not None else await self._read_message(message_id, ids)
            if message is None:
                return
            process = self.process  # none in the phase waiting: the line starts the next one
            verdict, code = self._followup_verdict(inv, message_id, message, offered_at)
            if verdict is FollowupVerdict.SKIP:
                _warn(code, **ids)
                return
            waiting = self.phase == "waiting"
            if verdict is not FollowupVerdict.WRITE or (process is None and not waiting):
                return
            if waiting and self.state.held:  # older ones: `_await_orders` offers all in order
                self._hold_followup(inv, message_id, prepared, ids)
                return
            line_uuid = str(uuid4())
            if prepared is None:  # the turn opened while it waited: prepared here
                prepared = await self._followup_files(message)
            if prepared is None:  # the run ended during the transcription
                _log("followup_not_deliverable", **ids)
                return
            if self._carries_written_code(message, prepared):
                # A text that names a code the runner wrote is never passed on (18.5).
                _warn("followup_carries_owner_code", **ids)
                return
            if in_cloud(self.session.ref) and not await input_may_pass(
                self.handle.client, self.handle.run_id, message_id=message_id
            ):
                _log("followup_not_for_cloud", **ids)  # it becomes a run of its author (28 16.4)
                return
            session = process if process is not None else self._last_bg
            line = self._followup_line(session, message, line_uuid, prepared)
            # The record knows the line before the CLI can: a runner that adopts the turn maps
            # its echo to the follow-up and patches it absorbed (design note 12 f 3).
            self.followups.add(message_id, line_uuid, line)
            self.lines[line_uuid] = line
            self._written(process, line_uuid)
            self._store_lines([(line_uuid, line)])
            if self.handover:
                # Recorded before it is written, marked written after its last byte (18.19.3).
                self.input_write = {"uuid": line_uuid, "bytes": None}
            self._persist()
            written = process is None or await process.write_bytes(line)
            if self.handed_over:
                return  # the handover recorded the line with its byte count
            if self.handover:
                self.input_write = None
                if written:
                    self._persist()
            if not written:
                del self.followups.by_message[message_id]
                del self.lines[line_uuid]
                self.ledger.unwritten(line_uuid)
                if self.owner_codes is not None:
                    self.owner_codes.unwritten(line_uuid)
                self._persist()
                if self._orders_open():  # the session just went away, and the run goes on
                    self._hold_followup(inv, message_id, prepared, ids)
                    return
                _log("followup_not_deliverable", **ids)
                return
        _log("followup_written", **ids)
        await self._followup_state(message_id, "delivered")
        if self.followups.delivered(message_id):
            await self._followup_state(message_id, "absorbed")
        # Only a follow-up that reached the turn gets the note; a deferred one is transcribed
        # again in its own run (issue 574).
        await self._note_untranscribed(prepared.missing)

    def _hold_followup(
        self,
        inv: Invocation,
        message_id: UUID,
        prepared: _Prepared | None,
        ids: Mapping[str, Any],
    ) -> None:
        """Keep a follow-up for the next process of the run (note 4 c)."""
        if message_id not in self.followups and all(
            getattr(h.payload, "message_id", None) != message_id for h in self.state.held
        ):
            self.state.held.append(inv)
            if prepared is not None:
                self.followup_order.prepared[message_id] = prepared
        _log("followup_held", **ids)

    def _followup_line(
        self, process: object, message: Message, line_uuid: str, prepared: _Prepared
    ) -> bytes:
        """The line of one follow-up, with an owner code when it is the run owner's (18.5).

        A team member's input (an agent's message, 09 3.9.9) gets the member's lead-in and never
        a code; a person's follow-up into a team run says whether it mentions the member.
        """
        facts = self.state.team
        code: str | None = None
        new_codes: tuple[str, ...] = ()
        if is_member_input(message):
            lead: str | None = member_lead_in(message, facts)
            note = ""
        else:
            code, new_codes = self._owner_mark(process, message, line_uuid) or (None, ())
            lead = None
            started = self.owner is not None and self.owner.member_started
            note = team_note(message, facts, member_started=started) if self.state.team_run else ""
        line = build_followup_line(
            message.author.to_dict(),
            message.content_md,
            line_uuid,
            prepared.files,
            prepared.transcripts,
            owner_code=code,
            new_codes=new_codes,
            lead_in=lead,
            note=note,
        )
        if code is not None:
            # Noted before the line can be read anywhere (18.5 "Owner codes").
            self.owner_lines.add(line_uuid, code, prompt_text(line) or "")
            _log("followup_owner_marked", **self.ids, message_id=message.id)
        return line

    def _carries_written_code(self, message: Message, prepared: _Prepared) -> bool:
        """Whether a follow-up's text names an owner code the runner wrote (18.5, 09 3.9.9).

        Once written, a code is readable by every program of the host user, also by another
        member's agent, whose final reply reaches this run as an input. A line the runner writes
        is no input of another sender, so the transcript watch never judges it; this check keeps
        such a text from reaching the session inside the runner's own line.
        """
        texts = [message.content_md, *prepared.files, *(t for _, t in prepared.transcripts)]
        return any(self.owner_lines.carries_code(text) for text in texts)

    def _owner_mark(
        self, process: object, message: Message, line_uuid: str
    ) -> tuple[str, tuple[str, ...]] | None:
        """The mark of a follow-up, when it is the run owner's into a background session.

        The mark is an owner code and the new codes the lead-in adds (`OwnerCodes.mark`).

        Whose follow-up it is comes from the server's data (the author of the message read with
        ``getMessage``, compared with the run's owner), never from a text or its token (18.5).
        """
        if not isinstance(process, BgSession) or self.owner_codes is None:
            return None
        if not is_owner_followup(message, self.owner):
            return None
        mark = self.owner_codes.mark(line_uuid)
        if mark is None:
            _log("followup_owner_codes_used_up", **self.ids)
        return mark

    def _followup_verdict(
        self, inv: Invocation, message_id: UUID, message: Message, offered_at: float
    ) -> tuple[FollowupVerdict, str]:
        """The checks of a follow-up (design note 2 b and c), its token judged at the offer."""
        check = FollowupCheck(
            claims=inv.claims,
            now=offered_at,
            leeway=self.cfg.sdk.invocation_token_leeway,
            turn_started=self.phase == "waiting"
            or (self.process is not None and self.phase == "open"),
            run_id=self.handle.run_id,
            thread_id=self.state.thread_id,
            billing_mode=self.state.mode,
            tool_class=self.cfg.tool_class,
            message_id=message_id,
            author_id=message.author.id,
            message_thread_id=message.thread_id,
            written=set(self.followups.by_message),
            author_is_agent=is_member_input(message),
        )
        return followup_verdict(check)

    async def _prepare_followup(
        self, inv: Invocation, ids: Mapping[str, Any], offered_at: float
    ) -> tuple[tuple[Message | None], _Prepared | None]:
        """Read a follow-up once its files are final, then store and transcribe its files.

        Outside the lock, so other follow-ups and the stop go on while a file is checked or
        transcribed. The files are touched only when the checks of the follow-up pass; the
        write checks again and logs a failed check.

        Returns:
            The message of the last read and the prepared files (``None`` when the follow-up
            has none, cannot be written, fails its checks, or a stop or the end of the run
            came).
        """
        message_id: UUID = ids["message_id"]
        preparing = self.followup_order.preparing
        preparing.add(message_id)
        try:
            message = await self._await_followup_files(message_id, ids)
            if message is None or not message.attachments or self._stop_requested():
                return (message,), None
            verdict, _ = self._followup_verdict(inv, message_id, message, offered_at)
            if verdict is not FollowupVerdict.WRITE:
                return (message,), None
            return (message,), await self._followup_files(message)
        finally:
            preparing.discard(message_id)

    async def _followup_files(self, message: Message) -> _Prepared | None:
        """The attachment texts of a follow-up and the transcripts of its audio files.

        The files are stored like those of the trigger, and an audio file is transcribed like
        an audio attachment of the trigger (09 18.5, 18.14; FIX-followup-transcribe).

        Args:
            message: The follow-up message.

        Returns:
            The prepared files; ``None`` when a stop or the end of the run (server or runner)
            cancelled the transcription (issue 574).
        """
        if not message.attachments:
            return _Prepared([], [], [])
        items, texts = await fetch_followup_files(
            self.handle.client,
            message.attachments,
            self.cfg.state_dir / "files" / str(self.state.thread_id),
        )
        result = await self._transcribe_items(items, texts, self._followups_moot)
        if result is None:
            return None
        done, missing = result
        transcripts = [(item.original_name, str(item.transcript)) for item in done]
        return _Prepared(describe_followup_files(items, texts), transcripts, missing)

    async def _read_message(self, message_id: UUID, ids: Mapping[str, Any]) -> Message | None:
        try:
            message = await self.handle.client.call_as(
                Message, get_message.asyncio_detailed, message_id=message_id
            )
        except NotFoundError:
            message = None
        except UnauthenticatedError:
            self.server_ended = True
            return None
        except (ProblemError, httpx.TransportError) as err:
            _log("followup_read_failed", code=getattr(err, "code", "transport_error"), **ids)
            return None
        if (
            message is None
            or not isinstance(message.deleted_at, Unset | type(None))
            or (not message.content_md.strip() and not message.attachments)
        ):
            _log("followup_no_text", **ids)
            return None
        return message

    async def _await_followup_files(
        self, message_id: UUID, ids: Mapping[str, Any]
    ) -> Message | None:
        """Wait until the attachments of a follow-up are final (FIX-scan-state-stale).

        The server delivers a follow-up when the message is stored, also while its files are
        still checked (12 10 rule 1). The runner reads the message again every
        ``runner.poll_interval`` until every file is final, a stop or the end of the turn comes,
        or ``runner.followup_file_wait`` has passed; the follow-up is then offered as usual and
        names a file that is still not ready as such.

        Returns:
            The message of the last read (``None`` when it cannot be written), so the follow-up
            is not read once more.
        """
        deadline = self.monotonic() + self.cfg.followup_file_wait
        while True:
            message = await self._read_message(message_id, ids)
            if message is None or followup_files_final(message.attachments):
                return message
            if self._stop_requested() or self.phase not in ("open", "waiting"):
                return message
            if self.monotonic() >= deadline:
                _log("followup_files_not_ready", **ids)
                return message
            _log("followup_waits_for_files", **ids)
            await asyncio.sleep(self.cfg.poll_interval)

    async def _echo(self, line_uuid: object, *, adopted: bool = False) -> None:
        """The echo of an input line: its follow-up is ``absorbed`` (note 4 b).

        An adopted turn does not know whether the patches of the previous runner went out, so
        it patches ``absorbed`` on every echo it reads (the server takes it from ``queued`` and
        from ``delivered``, and a repeat changes nothing); a follow-up the turn took must never
        stay ``delivered``, or the server would defer it into a run of its own and it would be
        answered twice.
        """
        if self.owner_codes is not None:
            self.owner_codes.taken(line_uuid)
        if self.cloud is not None:
            self.cloud.taken(line_uuid)
        if adopted:
            item = next((f for f in self.followups if f.uuid == line_uuid), None)
            if item is not None:
                item.echoed = True
                await self._followup_state(item.message_id, "absorbed")
            self._persist()
            return
        echoed = self.followups.echo(line_uuid)
        if echoed is not None:
            await self._followup_state(echoed.message_id, "absorbed")
        self._persist()

    async def _followup_state(self, message_id: UUID, state: str) -> None:
        patch = self.handle.patch
        try:
            if state == "delivered":
                patch.followup_delivered(message_id)
            else:
                patch.followup_absorbed(message_id)
            await patch.flush()
        except ValueError:
            return  # already further: forward only
        except ValidationFailed:
            _log("followup_patch_refused", message_id=message_id, **self.ids)
        except ProblemError as err:
            if is_run_ended(err):
                self.server_ended = True
            _log("followup_patch_failed", code=err.code, message_id=message_id, **self.ids)
        except httpx.TransportError:
            _log("followup_patch_failed", code="transport_error", **self.ids)

    # ---- answers, notes, session report ----------------------------------------------------

    async def _answer(self, result: Mapping[str, Any], line: int) -> None:
        """One answer per ``result`` without error (note 5), at most once (12 f 2).

        The reply's ``client_msg_id`` is stored in the turn record before the reply goes out;
        a line read again (after a crash) sends the same ``client_msg_id``, which the server
        answers with the original, or nothing once the reply was stored as sent.
        """
        if self._stop_requested():
            return  # no answer after a stop (note 6 b)
        planned = self.ledger.planned(line)
        if planned is not None and planned.sent:
            return
        if planned is None:
            planned = self.ledger.plan_answer(line, may_title=self.title_request)
            self._persist()
        text = result.get("result") if isinstance(result.get("result"), str) else ""
        title, reply = split_title(str(text), planned.first)
        if title and not self.title:
            self.title = title
        # The run's first answer is the one of its lowest planned line: lines are read in order
        # and stay planned, so this holds also in a started session (whose answers carry no
        # title) and for a line read again.
        run_first = line == min(self.ledger.answers)
        if run_first and self.state.team_run and self.state.context is not None:
            # A silent reply to a request that mentions this member is never lost
            # (FIX-TEAM-HANDOFF-NOT-NOTHING).
            working = self.cloud is not None and self.cloud.open
            reply = team_reply(
                reply, self.state.context.trigger_message, self.state.team, working=working
            )
        body, paths = split_attach_lines(reply)
        sent, problem = False, None
        # M4-47: an answer is never split; above message_max_content_bytes its rest becomes
        # the last attachment answer.txt of the same message (D-M4-47-6).
        try:
            body, overflow, limit = await self._cut_to_limit(body if paths else reply)
        except RunEnded:
            self.server_ended = True
            _log("run_ended_by_server", **self.ids)
            return
        if paths or overflow is not None:
            # Answer attachments (M3-12 note 9): an answer with ATTACH lines is sent also with
            # an empty text, with its files or with the notice.
            sent, problem = await self._answer_with_attachments(
                body, paths, planned.client_msg_id, line, overflow=overflow, limit=limit
            )
            if not sent:
                return  # a stop, or the run ended on the server: nothing was sent
        elif reply.strip():
            sent, problem = True, await self._deliver(reply, planned.client_msg_id)
        if sent and problem is None and self.cloud is not None:
            self.cloud.answered()  # before the ledger: a line read again repeats both
        if problem is not None and self.reply_problem is None:
            _log("reply_refused", code=problem, **self.ids)
            self.reply_problem = problem
        self.ledger.answer_sent(line)
        self._persist()

    async def _cut_to_limit(self, text: str) -> tuple[str, str | None, int | None]:
        """The head, the rest and the limit of an answer above ``message_max_content_bytes``.

        A text up to `LIMIT_READ_FLOOR_BYTES` is not checked; a longer one reads the limit
        (``getInstance``, M4-47). Without a limit the text goes out as it is.
        """
        if len(text.encode("utf-8")) <= LIMIT_READ_FLOOR_BYTES:
            return text, None, None
        limit = await read_content_limit(self.handle.client, self.ids)
        if limit is None:
            return text, None, None
        head, rest = split_for_limit(text, limit)
        return head, rest, limit

    async def _answer_with_attachments(  # noqa: PLR0913 - the answer, its rest and limit
        self,
        text: str,
        paths: list[str],
        client_msg_id: UUID,
        line: int,
        *,
        overflow: str | None = None,
        limit: int | None = None,
    ) -> tuple[bool, str | None]:
        """Send an answer with ``ATTACH:`` lines (M3-12).

        Returns:
            Whether the answer was handled (False after a stop or when the server ended the
            run: nothing was sent), and ``None`` or the problem code of a refused answer.
        """
        answer = sorted(self.ledger.answers).index(line) + 1
        ctx = ReplyContext(
            client=self.handle.client,
            config=self.cfg,
            run_id=self.handle.run_id,
            thread_id=self.state.thread_id,
            channel_id=self.state.channel_id,
            session_ref=self.session.ref,
            cwd=self.state.cwd,
            deliver=self._deliver_detailed,
            set_status=self._status_line,
            stopped=self._stop_requested,
            track=self._track_upload,
            ids=self.ids,
        )
        try:
            sent = await send_answer_with_attachments(
                ctx, text, paths, answer, client_msg_id, overflow=overflow, limit=limit
            )
        except RunEnded:
            self.server_ended = True
            _log("run_ended_by_server", **self.ids)
            return False, None
        return not sent.stopped, sent.problem

    def _track_upload(self, task: asyncio.Task[Any] | None) -> None:
        self.upload = task
        if task is not None and self.stop_reason is not None:
            task.cancel()

    async def _status_line(self, text: str | None) -> None:
        """``replace`` or ``remove`` of ``/status_line`` (09 5.3), sent at once."""
        patch = self.handle.patch
        if text is None:
            patch.clear_status_line()
        else:
            patch.set_status_line(text)
        try:
            await patch.flush()
        except ProblemError as err:
            if is_run_ended(err):
                self.server_ended = True
            _log("status_line_failed", code=err.code, **self.ids)
        except httpx.TransportError:
            _log("status_line_failed", code="transport_error", **self.ids)

    async def _deliver_detailed(
        self, reply: str, client_msg_id: UUID, attachment_file_ids: Sequence[UUID]
    ) -> tuple[str | None, ProblemError | None]:
        """Like `_deliver`, with ``attachment_file_ids`` and the refusal of the server.

        The same ``client_msg_id`` is sent again while the entry is pending (the outbox answers
        a stored entry as it is), so a refusal that comes on a later attempt is seen too.
        """
        kwargs: dict[str, Any] = {"client_msg_id": client_msg_id}
        if attachment_file_ids:
            kwargs["attachment_file_ids"] = list(attachment_file_ids)
        settings = self.cfg.sdk
        for attempt in range(settings.retry_max_attempts + 1):
            if attempt:
                await self.handle.client.clock.sleep(
                    min(
                        settings.retry_backoff_cap, settings.retry_backoff_base * 2 ** (attempt - 1)
                    )
                )
            entry = await self.handle.send(reply, **kwargs)
            if entry.state is OutboxState.SENT:
                return None, None
            if entry.state is OutboxState.FAILED:
                return entry.problem_code or "unknown", entry.problem
        return "reply_not_delivered", None

    async def _deliver(self, reply: str, client_msg_id: UUID) -> str | None:
        """Send the reply; ``None`` once it is stored on the server, else the problem code.

        A reply still pending after the SDK's own retries (a transient outage) is sent again
        with the same ``client_msg_id`` up to ``sdk.retry_max_attempts`` times, so a run never
        ends ``completed`` with its answer lost.
        """
        entry = await self.handle.send(reply, client_msg_id=client_msg_id)
        outbox = self.handle.outbox
        settings = self.cfg.sdk
        for attempt in range(settings.retry_max_attempts):
            if entry.state is OutboxState.SENT:
                return None
            if entry.state is OutboxState.FAILED:
                return entry.problem_code or "unknown"
            await self.handle.client.clock.sleep(
                min(settings.retry_backoff_cap, settings.retry_backoff_base * 2**attempt)
            )
            await outbox.flush()
            pending = {e.entry_id for e in await outbox.store.pending()}
            if entry.entry_id not in pending:
                failed = {e.entry_id: e for e in await outbox.failed()}
                gone = failed.get(entry.entry_id)
                return None if gone is None else (gone.problem_code or "unknown")
        return "reply_not_delivered"

    async def _box_note(self, code: str, status: str, detail: Mapping[str, Any] | None) -> None:
        """One ``add /steps/<id>`` of a box note, after the pending patches (note 11)."""
        value = box_note(code, status, detail, datetime.now(UTC))
        op = JsonPatchOperation(op=JsonPatchOperationOp.ADD, path=f"/steps/{value['id']}")
        op.value = value
        patch = self.handle.patch
        try:
            with contextlib.suppress(ProblemError):
                await patch.flush()
            await patch.send_ops([op])
        except ProblemError as err:
            if is_run_ended(err):
                self.server_ended = True
            _log("box_note_failed", code=err.code, note=code, **self.ids)
        except httpx.TransportError:
            _log("box_note_failed", code="transport_error", note=code, **self.ids)

    async def _report_session(  # noqa: PLR0911 - one exit per answer
        self, init: Mapping[str, Any], attempt: _Attempt
    ) -> None:
        """``agent_session.report`` with ``started = true`` (18.4), or the new reference (9 a)."""
        if init.get("session_id") != self.session.ref:
            return
        if not attempt.new_reference and not self.report_due:
            return
        self.report_due = False
        body = AgentSessionReport(external_session_ref=self.session.ref, started=True)
        model = reported_model(self.state.model)
        if model is not None:
            body.model = model
        if attempt.bind_failed:
            body.bind_failed = AgentSessionReportBindFailed.SESSION_MISSING
        version = self.session_version
        for _ in range(2):
            try:
                row = await self.handle.client.call_as(
                    AgentSession,
                    report_agent_session.asyncio_detailed,
                    thread_id=self.state.thread_id,
                    body=body,
                    if_match=f'"{version}"',
                )
                self.session_version = str(row.version)
                return
            except VersionConflict as err:
                current = err.current or {}
                if not attempt.new_reference and current.get("external_session_ref") != (
                    self.session.ref
                ):
                    _log("session_report_failed", code=err.code, **self.ids)
                    return
                version = str(current.get("version"))
            except UnauthenticatedError:
                self.server_ended = True
                return
            except ProblemError as err:
                _log("session_report_failed", code=err.code, **self.ids)
                return
            except httpx.TransportError:
                _log("session_report_failed", code="transport_error", **self.ids)
                return
        _log("session_report_failed", code="version_conflict", **self.ids)

    # ---- the end ---------------------------------------------------------------------------

    async def _complete(self) -> None:
        if self.reply_problem is not None:
            await self._finish("failed", reason="adapter_error", summary=cause("reply_refused"))
            return
        if self.title_request and self.title:
            outcome = await propose_title(self.handle.client, self.state.thread_id, self.title)
            _log("title_proposed", outcome=outcome, **self.ids)
        # The process ended, so nothing waits on the thread any more: the collapsed run line
        # says so at once, also after a promise to go on later (issue 553).
        await self._finish("completed", summary=cause(RUN_ENDED_IDLE))

    async def _fail(
        self,
        reason: str,
        errors: tuple[str, ...],
        exit_label: str,
        *,
        summary: str | None = None,
    ) -> None:
        """``failed`` with ``reason``; for ``runtime_error`` the box note with the texts first.

        ``summary`` names the cause for the thread (RUNNER-NO-GIT).
        """
        if reason == "runtime_error":
            detail = {"errors": list(errors), "exit": exit_label}
            await self._box_note("runtime_error", "failed", detail)
        await self._finish("failed", reason=reason, summary=summary)

    async def _finish_cancelled(self) -> None:
        """``cancelled`` with the request's reason; no answer (note 6 b).

        An orderly stop of the runner (``adapter_stopped``, D-AR-1) names its cause for the
        thread in the summary, with the background tasks the stop ended (issue 553).
        """
        reason = self.stop_reason or "user_cancelled"
        summary = None
        if reason == ADAPTER_STOPPED:
            summary = adapter_stopped_cause(
                self.stopped_tasks, uncounted=self.bg_record is not None
            )
        await self._finish("cancelled", reason=reason, summary=summary)

    def _report_cost(self) -> None:
        """Patch ``/cost`` with the run's amount so far when it changed (FIX-cost-display)."""
        amount = self.live_cost.amount
        if amount != self._cost_sent:
            self._cost_sent = amount
            self.handle.patch.set_cost(amount, _RUNTIME_CURRENCY)

    def _settle_cost(self) -> None:
        """At a ``result``: the exact amount the run would book now, then report it."""
        result = self.ledger.cost_result
        if result is None:
            return
        store = UsageStore(self.cfg.state_dir / "sessions" / self.session.ref)
        reports, _, _ = self._run_reports(store, result, warn=False)
        self.live_cost.settle(sum(_n(r.amount_micros) for r in reports))
        self._report_cost()

    def _run_reports(
        self, store: UsageStore, result: dict[str, Any], *, warn: bool = True
    ) -> tuple[list[CostReport], dict[str, ModelUsage], int | None]:
        """The run's reports from ``result`` against the stored session values (09 18.7).

        ``warn`` logs an ignored baseline; the live preview leaves that to the finish.

        Returns:
            The reports, the session values of ``result`` and the remaining baseline.
        """
        stored = store.load()
        current = parse_model_usage(result)
        reports = cost_reports(difference(stored.values, current))
        remaining = stored.baseline_remaining
        if remaining is None and not stored.values:
            remaining = self._start_baseline(warn=warn)
        if remaining is not None:
            if counters_reset(stored.values, current):
                # The runtime counts again: the old amounts are no longer in its sums.
                remaining = 0
            reports, remaining = subtract_baseline(reports, remaining)
        priced = self.bg_priced.model_usage(self._prices)
        if priced:  # a background process of the run ended without its totals (18.7)
            reports = add_reports(reports, cost_reports(priced))
            if warn:
                _warn("costs_priced_without_totals", models=len(priced), **self.ids)
        return reports, current, remaining

    def _usage(self) -> tuple[list[CostReport], RunMetrics | None]:
        """Cost reports and metrics from the run's last ``result`` (none without one, 12 f 2)."""
        result = self.ledger.cost_result
        store = UsageStore(self.cfg.state_dir / "sessions" / self.session.ref)
        if result is None:
            priced = self._priced_reports(store)
            return (priced, self._metrics(priced)) if priced else ([], None)
        reports = store.pending_for(str(self.handle.run_id))
        if reports is None:
            reports, current, remaining = self._run_reports(store, result)
            store.record(
                str(self.handle.run_id), current, reports, context_windows(result), remaining
            )
        return reports, self._metrics(reports)

    def _priced_reports(self, store: UsageStore) -> list[CostReport]:
        """The reports of a run whose background process wrote no session totals (18.7).

        A session process that was killed hard writes no ``cost-state`` record. The run then
        books what its ``assistant`` messages reported, priced with the start prices, and says
        so in the log. The stored session values stay as they are: the CLI restores the
        session's totals from the last ``cost-state`` record it finds, which lacks this
        process too.
        """
        values = self.bg_priced.model_usage(self._prices)
        if not values:
            return []
        reports = store.pending_for(str(self.handle.run_id))
        if reports is None:
            reports = cost_reports(values)
            stored = store.load()
            remaining = stored.baseline_remaining
            if remaining is None and not stored.values:
                remaining = self._start_baseline()
            if remaining is not None:
                reports, remaining = subtract_baseline(reports, remaining)
            store.record(str(self.handle.run_id), {}, reports, {}, remaining)
            _warn("costs_priced_without_totals", models=len(reports), **self.ids)
        return reports

    def _metrics(self, reports: Sequence[CostReport]) -> RunMetrics:
        """The token sums of the run's reports and the counters of the live box."""
        metrics = RunMetrics(
            tokens_in=sum(_n(r.tokens_in) for r in reports),
            tokens_out=sum(_n(r.tokens_out) for r in reports),
            tokens_cache_read=sum(_n(r.tokens_cache_read) for r in reports),
            tokens_cache_write=sum(_n(r.tokens_cache_write) for r in reports),
            tokens_cache_write_1h=sum(_n(r.tokens_cache_write_1h) for r in reports),
        )
        live = self.live
        if live is not None:
            metrics.subagents = live.subagents
            metrics.background_jobs = live.background_jobs
            metrics.api_retries = live.api_retries
            if live.context_pct is not None:
                metrics.context_pct = live.context_pct
        return metrics

    def _rebase_usage(self) -> None:
        """Store the totals the resume restores, before the run's first process if it resumes.

        The pinned CLI restores the session's sums from the last ``cost-state`` line of its
        transcript and counts on from there; with them as the stored values the run books only
        its own turns, also for a session the runner never saw (09 18.7, RUNNER-RESUME-COST).
        Without such a line the stored values and the cost baseline stay as they are.
        """
        config_dir = claude_config_dir(self.state.env)
        path = find_transcript(config_dir, self.session.ref) if config_dir else None
        totals = transcript_totals(path) if path is not None else None
        if totals is None:
            return
        UsageStore(self.cfg.state_dir / "sessions" / self.session.ref).rebase(totals)
        _log("session_totals_taken", models=len(totals), **self.ids)

    def _start_baseline(self, *, warn: bool = True) -> int | None:
        """The baseline of a session whose values the runner never stored (09 18.7, RK-75).

        ``cost_baseline_micros`` of the bound session row when it is above 0 and the run still
        works on that row's reference: a session that replaced it (session_missing) starts
        without one. A baseline in another currency than the runtime's US dollars is ignored
        with a warning (no conversion). ``None`` when the session has none.
        """
        baseline = self.cost_baseline
        if baseline is None or baseline["ref"] != self.session.ref:
            return None
        if baseline["currency"] != _RUNTIME_CURRENCY:
            if warn:
                _warn("cost_baseline_currency_ignored", **self.ids)
            return 0
        return int(baseline["micros"])

    async def _finish(
        self, state: str, *, reason: str | None = None, summary: str | None = None
    ) -> None:
        """``finishRun`` once; a lost answer is sent again with the same body (D-M2-34-4).

        The decided end goes into the turn record first, then the costs into the session's
        usage file, then the call (design note 12 f 2): a runner that adopts a record with a
        decided end repeats exactly this, with the same costs (`UsageStore.pending_for`).
        """
        state, reason = self.handle.effective_end(state, reason)
        self.ledger.finishing = {"state": state, "reason": reason, "summary": summary}
        self._persist()
        if self._account_shown is not None:
            # The run ends during a wait for the account (a stop): it waits no longer.
            self._account_shown = None
            await self._status_line(None)
        reports, metrics = self._usage()
        kwargs: dict[str, Any] = {"costs": reports}
        if reason is not None:
            kwargs["reason"] = reason
        if summary is not None:
            kwargs["summary"] = summary
        if metrics is not None:
            kwargs["metrics"] = metrics
        # Until the server stores or refuses the end, also when a stop cancels the first call
        # (issue 1230): `_end` keeps the record for the next start.
        self.end_unsent = True
        try:
            await self.handle.finish(state, **kwargs)
            self.end_unsent = False
        except ConflictError as err:
            self.end_unsent = False
            # invalid_state_transition: the server ended the run already; never retried.
            _log("finish_refused", code=err.code, **self.ids)
        except (ServerError, RateLimitedError, httpx.TransportError):
            state, reason = self._take_decided_end(state, reason, summary)
            await self._finish_again()
        except ProblemError as err:
            self.end_unsent = False
            _log("finish_refused", code=err.code, **self.ids)
        state, reason = self._take_decided_end(state, reason, summary)
        _log("run_finished", state=state, reason=reason or "", **self.ids)

    def _take_decided_end(
        self, state: str, reason: str | None, summary: str | None
    ) -> tuple[str, str | None]:
        """Put the end the handle decided on into the turn record, when it is another one.

        A refusal of the run's token by the last patch comes to light inside `RunHandle.finish`.
        """
        decided = self.handle.decided_end or (state, reason)
        if decided != (state, reason):
            state, reason = decided
            self.ledger.finishing = {"state": state, "reason": reason, "summary": summary}
            self._persist()
        return state, reason

    async def _finish_again(self) -> None:
        """Send the end the handle decided on until the server stores or refuses it (issue 1230).

        After ``sdk.retry_max_attempts - 1`` further calls the end is ``finish_not_stored``:
        the turn record with the decided end stays (`_end`), and the calls go on every
        ``sdk.retry_backoff_cap`` while the runner lives. The run stays in the heartbeat's
        ``active_runs`` meanwhile, so the server does not end it as interrupted. A runner that
        ends first leaves the record to the next start, which repeats the end with the same
        costs (design note 12 f 2).
        """
        settings = self.cfg.sdk
        client = self.handle.client
        retries = max(1, settings.retry_max_attempts - 1)
        attempt = 0
        self.end_unsent = True  # until stored or refused: a cancellation keeps the record too
        while not self._adapter_closed():
            if attempt == retries:
                _warn("finish_not_stored", **self.ids)
            await client.clock.sleep(
                min(settings.retry_backoff_cap, settings.retry_backoff_base * 2 ** min(attempt, 30))
            )
            attempt += 1
            try:
                await self.handle.retry_finish()
            except (ServerError, RateLimitedError, httpx.TransportError):
                continue
            except ProblemError as err:
                _log("finish_refused", code=err.code, **self.ids)
            self.end_unsent = False
            return

    # ---- the turn record -------------------------------------------------------------------

    def _persist(self) -> None:
        """Write the turn record atomically (mode ``0600``, never a token or a text)."""
        if self.phase == "ended":
            return
        process = self.process
        paths = self._paths()
        record: dict[str, Any] = {
            "run_id": str(self.handle.run_id),
            "thread_id": str(self.state.thread_id),
            "channel_id": str(self.state.channel_id),
            "session_ref": self.session.ref,
            "session_mode": self.state.session_mode,
            **self.ledger.to_record(),  # kind, offset, answers, inputs (design note 12 f)
            "started_at": time.time(),
            "stream": str(paths.stream),
            "stderr": str(paths.stderr),
            "system_prompt": str(paths.system_prompt),
            "input": str(paths.input),
            "followups": self.followups.to_record(),
            "recovery": {
                "compacted": self.recovery.compacted,
                "session_replaced": self.recovery.session_replaced,
                "session_resumed": self.recovery.session_resumed,
            },
            "stop": self.stop_reason,
            "title_request": self.title_request,
            "title": self.title,
            "session_version": self.session_version,
            "cost_baseline": self.cost_baseline,
            "steps": self.live.state() if self.live is not None else None,
            "cwd": str(self.state.cwd) if self.state.cwd is not None else None,
            **({"left_cloud": True} if self.state.left_cloud else {}),
        }
        if self.bg_record is not None:
            # A background session is found again by this part, never by a keeper (18.9). It
            # also holds what the next runner must not have to believe: which input lines
            # are the runner's, and whether the counter-check of 18.3 has passed.
            part = {
                **self.bg_record,
                "own": sorted(self.bg_own),
                # While output is withheld: what held before the unproven request.
                "login": self.bg_login or (self.bg_proven and self._unproven_start() is not None),
                "unlisted": self._unlisted_stored(),
                "owner_codes": self.owner_lines.codes,
            }
            if self.bg_priced.earlier:
                part["priced"] = {m: u.to_json() for m, u in self.bg_priced.earlier.items()}
            if self._bg_rest:  # `_session_started` still has to write them
                part["unwritten"] = [line_uuid for line_uuid, _ in self._bg_rest]
            record.update(launch_mode="background", bg=part, run=self._run_part())
        elif self.handover:
            record.update(self._handover_part())
        if process is not None:
            record.update(pid=process.pid, pgid=process.pgid, identity=self._identity)
        elif self.adopted_record is not None and not self.handover:
            for key in ("pid", "pgid", "identity", "started_at"):
                record[key] = self.adopted_record.get(key)
        write_turn_record(paths.record, record)

    def _handover_part(self) -> dict[str, Any]:
        """The members of the record with ``runner.turn_handover`` (18.19.5, 18.19.6).

        The phase, the run's parts a next runner needs to build a command line again (never a
        text, a token or the environment), the current attempt with its launch files and
        flags, the run's highest outage number, the inputs of a retry and a line in flight.
        """
        part: dict[str, Any] = {
            "phase": self.record_phase,
            "run": self._run_part(),
            "outage": self.outage,
            "autonomous": sorted(self.autonomous),
        }
        if self.launch is not None:
            part.update(self.launch.to_record())
        if self.retry_inputs is not None:
            part["retry_inputs"] = [u for u, _ in self.retry_inputs]
        if self.record_phase == "compaction_retry":
            part["retry"] = {"hint": self.retry_hint}
        if self.input_write is not None:
            part["input_write"] = dict(self.input_write)
        return part

    def _run_part(self) -> dict[str, Any]:
        """The run's parts a next runner needs (never a text, a token or the environment)."""
        state = self.state
        return {
            "model": state.model,
            "tools": list(state.tools),
            "mode": state.mode,
            "plugin_dirs": [str(d) for d in state.plugin_dirs],
            "stored_files": state.stored_files,
            "own_uuid": self.own_uuid,
        }

    async def _checkpoint(self, read_to: int) -> None:
        """Store the offset after the patches of the lines before it went out (12 f 1).

        A patch that failed keeps the old offset: the next runner reads those lines again, so
        their steps and ends reach the server. The ledger never lets the offset pass the run's
        end evidence while the run is not finished.
        """
        try:
            await self.handle.patch.flush()
        except (ProblemError, httpx.TransportError):
            self._persist()
            return
        unproven = self._unproven_start()
        self.ledger.checkpoint(read_to if unproven is None else min(read_to, unproven))
        self._persist()

    # ---- handover and adoption with full rights (09 18.19.3 to 18.19.7) ---------------------

    async def offer_input(
        self, text: str, *, autonomous: bool = False, line_uuid: str | None = None
    ) -> bool:
        """Write one further input line into an open stdin, like a follow-up (18.19.7).

        The path of a wake input and of a nudge: the line is recorded with its ``uuid`` before
        it is written and marked written after its last byte (18.19.3). The checks of a wake
        input (5.8.3) are the caller's.

        Args:
            text: The text of the user line.
            autonomous: The line is an autonomous input (counted by `ProcessState`, 5.8.6).
            line_uuid: The ``uuid`` of a line its caller stored before; a new one without it.

        Returns:
            True once every byte reached the pipe, or once the line is recorded for the next
            process (phase ``waiting``); False when stdin is not open.
        """
        async with self.write_lock:
            waiting = self.phase == "waiting"
            process = None if waiting else self.process
            opened = waiting or (process is not None and self.phase == "open")
            if not opened or self.stop_reason is not None:
                return False
            line, line_uuid = user_line([text], line_uuid)
            data = line.encode("utf-8") + b"\n"
            self.lines[line_uuid] = data
            self._written(process, line_uuid)
            if autonomous:
                self.autonomous.add(line_uuid)
                self.ps.flag_input(line_uuid, autonomous=True)
            self._store_lines([(line_uuid, data)])
            if self.handover:
                self.input_write = {"uuid": line_uuid, "bytes": None}
            self._persist()
            written = process is None or await process.write_bytes(data)
            if self.handed_over:
                return False
            self.input_write = None
            if not written:
                self.ledger.unwritten(line_uuid)
            self._persist()
        return written

    def takes_followups(self) -> bool:
        """Whether this adopted run takes follow-ups into its turn (18.19.7).

        A turn whose stdin was closed and a compaction are adopted with reading rights only:
        their follow-ups stay ``queued`` and the server defers them (09 7).
        """
        if self.bg_adopted:
            # No channel of a background session belonged to the old runner (18.9).
            return self.phase != "ended" and (self.phase != "closed" or self._orders_open())
        if not self.handover or self.phase in ("closed", "ended"):
            return False
        launch = self.launch
        return launch is None or not (launch.stdin_closed or launch.kind == "compaction")

    async def hand_over(self) -> bool:
        """Leave the run to the next runner at SIGTERM (18.19.3 item 2).

        An input line in flight is finished within ``runner.kill_grace`` or recorded with the
        count of bytes written (``partial_input``); a launch whose go byte is not recorded gets
        its launch pipe closed without a go byte; the record stays.

        Returns:
            True when the record is left for the next runner (phase ``transcribing`` on).
        """
        self.handed_over = True
        process = self.process
        if isinstance(process, KeeperGroup):
            await self._settle_input_write(process)
        if self.keeper_start is not None and (self.launch is None or not self.launch.go_sent):
            self.keeper_start.close()  # before step 3: the keeper starts no CLI
        if self.phase == "ended" or self.record_phase not in _KEPT_PHASES:
            return False
        self._persist()
        return True

    async def _settle_input_write(self, process: KeeperGroup) -> None:
        """Finish or record the input line in flight at a handover (18.19.3).

        A line whose last byte reached the pipe, within ``runner.kill_grace`` or before the
        handover, is no longer recorded as started; a cut line keeps the count of its bytes
        written (``partial_input``), counted from the start of the line, so the adopter writes
        the rest first. The writer's own task may not resume before the record is saved, so
        the count comes from the pipe writer here.
        """
        writer = process.writer
        if writer.in_flight:
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self.cfg.kill_grace
            while writer.in_flight and loop.time() < deadline:
                await asyncio.sleep(self.cfg.poll_interval)
        pending = self.input_write
        if pending is None:
            return
        cut = writer.in_flight
        if cut:
            await writer.abort()
        count = pending.get("bytes")
        done = count if isinstance(count, int) and not isinstance(count, bool) else 0
        done += writer.written
        line = self.lines.get(str(pending.get("uuid")))
        if line is not None and done >= len(line):
            self.input_write = None
            return
        self.input_write = {"uuid": pending.get("uuid"), "bytes": done}
        _log("partial_input", bytes=done, **self.ids)

    async def take_over(self, record: dict[str, Any], known_steps: Mapping[str, str]) -> None:
        """Continue a run that another runner handed over or left by a crash (18.19.5 to 7).

        By phase: ``transcribing`` starts over after the launch check; ``compaction_retry``
        starts the recorded retry through the handshake; ``launching`` follows the cases of
        18.19.5 (relaunch the same attempt with the next try, adopt a live CLI, or take the end
        of one that ran); ``process`` adopts a live CLI with full rights or takes its end. The
        end of an adopted process is handled like an own one (the adoption rule, R-AG-47), and
        every launch is preceded by ``run.launch.check`` (R-AG-48).

        Args:
            record: The turn record.
            known_steps: The status of each step of the server's run, by step id.
        """
        self.state.turn = self
        self.task = asyncio.current_task()
        self.accepted = False
        self.adopted_record = record
        phase = str(record.get("phase") or "")
        self._restore(record, known_steps, fresh=phase == "transcribing")
        try:
            self._computer_start(adopt=True)
            await self._cloud_start(adopt=True)
            if self.ledger.finishing is not None:
                # The previous runner decided the end and may have stored its costs: repeat it.
                decided = self.ledger.finishing
                await self._finish(
                    str(decided["state"]), reason=decided["reason"], summary=decided.get("summary")
                )
                return
            await self._continue_phase(phase, record)
        except asyncio.CancelledError:
            await self._on_cancelled()
            raise
        except Exception as exc:
            await self._on_error(exc)
            raise
        finally:
            await self._cloud_finish(kept=self.left_for_next)
            await self._computer_finish(kept=self.left_for_next)
            self._end()

    async def _restart_transcribing(self) -> None:
        """No CLI ran for the run: started over after the launch check (18.19.6).

        A stop that came first ends it cancelled; the launch check returns without a finish then.
        """
        if self._stop_requested():
            await self._finish_cancelled()
            return
        if not await self._launch_check():
            await self._stopped_unchecked()
            return
        if not await self._precheck_again():
            return
        self.launch_checked = True  # the check of this start counts for its first launch
        await self._reload_context()
        await self._open_turn()
        await self._cloud_note()
        first = _Attempt(resume=self.session.resume, new_reference=self.state.left_cloud)
        await self._drive(first, precheck=False)

    async def _continue_phase(self, phase: str, record: Mapping[str, Any]) -> None:
        if phase == "transcribing":
            await self._restart_transcribing()
            return
        if phase == "compaction_retry":
            retry = _Attempt(resume=True, hint=self.retry_hint, label="retry")
            await self._drive(retry, precheck=True)
            return
        launch = AttemptRecord.from_record(record)
        if launch is None:
            await self._fail("runtime_error", (), "unknown")
            return
        self.launch = launch
        attempt = _attempt_of(launch)
        self.attempt = attempt
        self.session = SessionChoice(
            ref=launch.session_ref or self.session.ref,
            resume=launch.resume,
            new=launch.new_reference,
        )
        if phase == "launching":
            settled = await settle_launching(
                launch.files,
                go_sent=launch.go_sent,
                keeper=launch.keeper,
                session_ref=self.session.ref,
                kill_grace=self.cfg.kill_grace,
                poll=self.cfg.poll_interval,
                timeout=self.cfg.cli_probe_timeout,
            )
            _log("launch_settled", case=settled.value, **self.ids)
            if settled is Settled.RELAUNCH:
                await self._drive(attempt, precheck=True, repeat=launch)
                return
        outcome = await self._adopt_process(launch, attempt, record)
        if outcome is None or outcome.handled:
            return
        await self._drive(attempt, precheck=True, outcome=outcome)

    def _restore(
        self, record: Mapping[str, Any], known_steps: Mapping[str, str], *, fresh: bool
    ) -> None:
        """The run's state from a record with a named pipe (a takeover)."""
        self.ledger = TurnLedger.from_record(record)
        self.title = str(record.get("title") or "")
        self.title_request = bool(record.get("title_request"))
        self.cost_baseline = _stored_baseline(record.get("cost_baseline"))
        self.followups = PendingFollowups.from_record(record.get("followups"))
        version = record.get("session_version")
        if isinstance(version, str) and version:
            self.session_version = version
        if record.get("stop") and self.stop_reason is None:
            self.stop_reason = str(record["stop"])
        self.recovery = RecoveryState.from_record(
            record.get("recovery"), compact_supported=COMPACT_IN_PRINT_MODE
        )
        launch = AttemptRecord.from_record(record)
        self.attempt_no = launch.number if launch is not None else 0
        outage = record.get("outage")
        self.outage = outage if isinstance(outage, int) and outage >= 0 else 0
        self.lines = self._load_lines()
        retry = record.get("retry_inputs")
        if isinstance(retry, list):
            self.retry_inputs = [(u, self.lines[u]) for u in retry if u in self.lines]
        hint = record.get("retry")
        self.retry_hint = isinstance(hint, Mapping) and hint.get("hint") is True
        autonomous = record.get("autonomous")
        self.autonomous = {u for u in autonomous if isinstance(u, str)} if autonomous else set()
        run = record.get("run")
        if isinstance(run, Mapping) and isinstance(run.get("own_uuid"), str):
            self.own_uuid = str(run["own_uuid"])
        self.report_due = False  # the accepting runner reported the session
        if fresh:
            return  # started over: the live box and the costs begin as for a new run
        self.rebased = True  # the run's first process ran already (D-RUNNER-RESUME-COST-2)
        self.live = LiveBox(
            self.handle.patch,
            own_uuid=self.own_uuid,
            title_requested=False,
            context_windows={},
            now=lambda: datetime.now(UTC),
            progress_interval=self.cfg.progress_patch_interval,
        )
        self.live.restore(record.get("steps"), known_steps)

    async def _reload_context(self) -> None:
        """The context and the attachments of a run started over from ``transcribing``."""
        self.state.context = await self.handle.load_context()
        files_dir = self.cfg.state_dir / "files" / str(self.state.thread_id)
        self.state.file_texts, self.state.stored_files = await fetch_attachments(
            self.handle.client, run_attachments(self.state.context, self.state.team_run), files_dir
        )

    async def _adopt_process(
        self, launch: AttemptRecord, attempt: _Attempt, record: Mapping[str, Any]
    ) -> _Outcome | None:
        """Adopt the recorded CLI with full rights, or take the end of one that ran (18.19.7).

        The lines from ``process_start`` to the record's ``offset`` are replayed through
        `ProcessState.apply` with the adoption time (they post, patch and plan nothing), then
        the stream is read on from ``offset`` as an own turn's. Stdin is taken only for a
        process that is no compaction and whose stdin was not closed.
        """
        files = launch.files
        cli = dict(launch.cli or read_json(files.cli) or {})
        keeper = dict(launch.keeper or read_json(files.keeper) or {})
        keeper.setdefault("pgid", keeper.get("pid"))
        cli.setdefault("pgid", keeper.get("pid"))
        identity = record.get("identity")
        if isinstance(identity, Mapping) and identity.get("lstart") and not cli.get("lstart"):
            cli["lstart"] = identity["lstart"]
        group = KeeperGroup(
            files,
            keeper=keeper,
            cli=cli,
            session_ref=self.session.ref,
            timeout=self.cfg.cli_probe_timeout,
            verified=process_matches(record, self.cfg.cli_probe_timeout),
        )
        self.process = group
        self.adopted_group = group
        self._identity = {k: str(cli[k]) for k in ("lstart", "command") if cli.get(k)}
        self.record_phase = "process"
        self.ps = ProcessState(
            has_stdin=True,
            outage=launch.outage,
            autonomous=self.autonomous,
            account_retry=self._account_schedule(),
        )
        self._held_logged = False
        self._account_shown = None
        lines = await replayed_lines(
            self._paths().stream, self.ledger.process_start, self.ledger.offset
        )
        now = self.monotonic()
        self._replayed_worked = self._replay_ledger(lines)
        replayed = self.ps.replay([m for m, _, _ in lines], now)
        _log("turn_replayed", lines=replayed, **self.ids)
        self.phase = "closed"
        rights = not launch.stdin_closed and launch.kind != "compaction"
        if rights and group.alive():
            rights = await self._finish_partial_input(group, record)
        if rights and group.alive():
            if launch.inputs_written:
                self.phase = "open"
            else:
                self.phase = "starting"  # step 6 of 18.19.5: wait for <launch>.fed
                self._fed = asyncio.ensure_future(self._await_fed(group))
        self._persist()  # every adopter writes process_start again
        return await self._follow(
            group, attempt, self.ledger.offset, launch.stderr_start, adopted=True
        )

    def _replay_ledger(self, lines: Sequence[tuple[dict[str, Any], int, int]]) -> bool:
        """Classify the replayed lines in the ledger (no posting); whether the process worked.

        Worked as in `_read`: an ``assistant`` message after ``init`` that is no API error, so a
        retry after the handover still warns that the earlier attempt may have changed files.
        """
        worked = False
        for message, line_start, line_end in lines:
            self.ledger.line(message, line_start, line_end)
            if message.get("type") == "assistant" and self.ledger.init_seen:
                worked = worked or api_error_text(message) is None
        return worked

    async def _finish_partial_input(self, group: KeeperGroup, record: Mapping[str, Any]) -> bool:
        """The rest of a line a handover cut, before any other input (18.19.3).

        Returns:
            True when stdin stays open; False after a crash in the middle of a write (a line
            marked started without a byte count): then stdin is closed and nothing is written.
        """
        pending = record.get("input_write")
        if not isinstance(pending, Mapping):
            return True
        line_uuid, count = pending.get("uuid"), pending.get("bytes")
        line = self.lines.get(str(line_uuid))
        if isinstance(count, int) and not isinstance(count, bool) and line is not None:
            self.input_write = {"uuid": line_uuid, "bytes": count}
            if await group.write_bytes(line[count:]):
                self.input_write = None
                self._persist()
                return True
            return False
        self.input_write = None
        await self._close_stdin(group)
        return False

    async def _launch_check(self) -> bool:
        """``run.launch.check`` before a launch of a run this runner did not accept (R-AG-48).

        On allow the runner compares its own tool class and billing mode with the answer. A
        refusal launches nothing and finishes the run ``failed`` with the reason (log code
        ``launch_check_refused``); a refusal because the server already ended the run finishes
        nothing. When the server cannot be reached, the check is tried again with backoff and
        the run stays in ``active_runs``.

        Returns:
            True on allow.
        """
        client = self.handle.client
        settings = self.cfg.sdk
        tries = 0
        while True:
            if self._stop_requested() or self.handed_over or self._handing_over():
                return False
            try:
                result = await client.call_as(
                    RunWakeCheckResult, check_run_launch.asyncio_detailed, run_id=self.handle.run_id
                )
            except (ServerError, RateLimitedError, httpx.TransportError):
                _log("launch_check_unreachable", **self.ids)
                await client.clock.sleep(
                    min(settings.retry_backoff_cap, settings.retry_backoff_base * 2**tries)
                )
                tries += 1
                continue
            except ProblemError as err:
                reason = err.reason or err.code
                if self.handle.token_refused:
                    reason = "invalid_invocation_token"
                _warn("launch_check_refused", reason=reason, **self.ids)
                if reason in ("run_not_running", "run_inactive"):
                    self.server_ended = True
                    await self._ended_by_server()
                    return False
                await self._fail(reason, (), "not_started")
                return False
            mismatch = None
            if str(getattr(result.tool_class, "value", result.tool_class)) != self.cfg.tool_class:
                mismatch = "tool_class_mismatch"
            elif str(getattr(result.billing_mode, "value", result.billing_mode)) != self.state.mode:
                mismatch = "billing_mode_mismatch"
            if mismatch is not None:
                _warn("launch_check_refused", reason=mismatch, **self.ids)
                await self._fail(mismatch, (), "not_started")
                return False
            _log("launch_check_allowed", **self.ids)
            return True

    async def _stopped_unchecked(self) -> None:
        """End what a stop left of the launch check, which returns without a finish then.

        A stop of the run finishes it. A stop of the runner keeps the record: the server may be
        out of reach, and the next runner ends the run by the stop the record names.
        """
        if self.ledger.finishing is not None or self.server_ended:
            return  # refused: the check ended the run
        if self.stop_reason in (None, ADAPTER_STOPPED):  # None: a handover
            self.left_for_next = True
        else:
            await self._finish_cancelled()

    # ---- background sessions (09 18.2 "Background mode") ------------------------------------

    def _background(self) -> bool:
        """Whether the run's channel uses background mode (09 18.2, FIX-RUNNER-CLI-PIN-326).

        With ``runner.launch_mode`` ``background`` every attempt of a run in such a channel is
        a background session or ends the run (`_not_in_background`); it never uses print mode,
        also not for a hosted agent (whose turns end the run) or a turn that loads channel
        skills.
        """
        return self.bg is not None and self.bg.wants(self.state.channel_id)

    def _not_in_background(self, attempt: _Attempt, repeat: AttemptRecord | None) -> str | None:
        """The cause code of an attempt that cannot run as a background session, else ``None``.

        * ``organization``: a background session takes no API key (design 2.2 item 8).
        * A compaction: the runner follows a ``/compact`` only in print mode.
        * A hosted turn below ``host``: ``--restricted`` binds no inbox socket (run with the
          pinned CLI), so no follow-up and no retry line could reach the session.
        * A hosted ``host`` turn: without the user settings, which 26 5.3 leaves out
          (``--setting-sources project,local``), the session of the pinned CLI runs in
          permission mode ``default`` instead of ``bypassPermissions`` and holds the runner's
          lines (run with 2.1.326 against the stand-in).
        * A repeated launch of a handover: the keeper is a part of print mode.
        """
        if self.state.mode != "personal":
            return "background_api_key"
        if attempt.kind != "turn":
            return "background_compaction"
        if self.state.hosted is not None:
            return (
                "background_restricted"
                if self.cfg.tool_class != "host"
                else ("background_hosted_bypass")
            )
        if repeat is not None:
            return "background_launch_failed"
        return None

    async def _fall_back(self, code: str) -> tuple[None, bool]:
        """Background mode cannot run this attempt: the run ends ``failed`` with the cause.

        Never print mode (ruling D-FIX-RUNNER-CLI-PIN-326-4): the summary names
        the cause in the thread, the log has ``background_unavailable``, and a cause of the
        host shows in the heartbeat until a background launch starts again.

        Returns:
            ``(None, True)``: the run ended here.
        """
        bg = self.bg
        self.bg_fallback = code
        self.bg_record = None
        self._bg_rest = []
        _warn("background_unavailable", code=code, **self.ids)
        if bg is not None:
            bg.fell_back(code)
        await self._fail("runtime_error", (), "not_started", summary=cause(code))
        return None, True

    @property
    def _bg_state(self) -> Path:
        """The runner's own state folder, where the files of a background launch lie.

        Also for a hosted agent, whose ``state_dir`` is its own folder below it: a shorter
        socket path, and one record of the supervisor per runner.
        """
        return self.bg.config.state_dir if self.bg is not None else self.cfg.state_dir

    def _config_dir(self) -> Path | None:
        """The CLI's configuration folder of the turn, where its transcripts live."""
        found = claude_config_dir(self.state.env)
        if found is None and self.bg is not None:
            return self.bg.config_dir
        return found

    def _transcript(self, session_ref: str) -> Path | None:
        config_dir = self._config_dir()
        return find_transcript(config_dir, session_ref) if config_dir is not None else None

    def _transcript_reader(
        self, session: BgSession, mapper: TranscriptMapper, offset: int
    ) -> TranscriptReader:
        if self.bg is None:  # pragma: no cover - a session exists only with the mode
            raise RuntimeError("no background mode")
        return TranscriptReader(
            lambda: self._transcript(session.session_id),
            self.cfg.poll_interval,
            session.alive,
            mapper,
            sessions=self.bg.sessions,
            short_id=session.short_id,
            pid=session.pid,
            offset=offset,
        )

    async def _run_background(self, attempt: _Attempt) -> tuple[_Outcome | None, bool]:
        """Run one attempt as a background session: the checks, the launch, the turn.

        Returns:
            The outcome of the session's process and True; ``(None, True)`` when the run
            ended here; ``(None, False)`` when the attempt uses print mode (`_fall_back`).
        """
        bg = self.bg
        if bg is None:  # pragma: no cover - `_background` asked first
            return None, False
        inputs = self.retry_inputs
        if inputs is None:
            inputs = [(self.own_uuid, self.prompt_line.encode("utf-8") + b"\n")]
        prompt = prompt_text(inputs[0][1]) if inputs else None
        if prompt is None:
            return await self._fall_back("background_launch_failed")
        transcript = self._transcript(self.session.ref) if attempt.resume else None
        if attempt.resume and transcript is None:
            # A session without a transcript cannot be continued: the path of a missing
            # session of 18.9, which starts a new one with the same inputs.
            _log("background_session_missing", **self.ids)
            self.ledger = TurnLedger.begin("turn", 0, self.ledger)
            for line_uuid, line in inputs:
                self.lines[line_uuid] = line
                self.ledger.written(line_uuid)
            evidence = TurnEvidence(stderr=SESSION_MISSING_TEXT, exit_label="not_started")
            return _Outcome(evidence, False), True
        name = session_name(self.handle.run_id)
        # One run at a time, from the check of the supervisor until the launch command ended
        # and the supervisor it started is recorded (18.2 "Before a launch"): a run that read
        # the supervisor in between would take the runner's own for another program's.
        async with bg.launching:
            checked = await self._background_checks(bg, attempt)
            if not isinstance(checked, bool):
                return checked
            await self._trust_workspace(bg)
            offset = _size(transcript) if transcript is not None else 0
            argv = await self._prepare_launch(attempt, inputs, name, offset)
            self.bg_launching = True
            self.login_waiting = False  # from here on the launch's own rule applies
            try:
                out = await self._launch(bg, argv, prompt)
            except BaseException:
                await self._leave_no_session(bg, name)
                raise
        try:
            started = await self._start_session(bg, attempt, out, offset, supervisor_ran=checked)
        except BaseException:
            await self._leave_no_session(bg, name)
            raise
        self.bg_launching = False
        if not isinstance(started, BgSession):
            return started
        if not attempt.resume:
            attempt = dataclasses.replace(attempt, new_reference=True)
        mapper = TranscriptMapper(
            inputs[0][0], self._wrote, self._side(started), owner=self.owner_lines
        )
        reader = self._transcript_reader(started, mapper, offset)
        return await self._follow(started, attempt, offset, 0, reader=reader), True

    async def _trust_workspace(self, bg: BackgroundMode) -> None:
        """Record workspace trust of a bound project folder before a launch (18.2).

        Only the folder of the forum's binding, and only below ``runner.projects_root``
        (`grant_trust`, ruling D-FIX-RUNNER-NEW-PROJECT-TRUST-1). The log has
        ``workspace_trust_granted`` when the runner wrote the entry and
        ``workspace_trust_failed`` with the code when it could not; then the launch refuses and
        the run ends with ``background_workspace_untrusted``.
        """
        cwd = self.state.cwd
        if cwd is None or not self.state.bound:
            return
        config_file = global_config_file(bg.env)
        if config_file is None:
            _warn("workspace_trust_failed", code="config_missing", **self.ids)
            return
        outcome = await asyncio.to_thread(
            grant_trust,
            config_file,
            cwd,
            self.cfg.projects_root,
            wait=self.cfg.cli_probe_timeout,
            config_dir=bg.config_dir,
        )
        if outcome == "granted":
            _log("workspace_trust_granted", **self.ids)
        elif outcome != "trusted":
            _warn("workspace_trust_failed", code=outcome, **self.ids)

    def _side(self, session: BgSession) -> Callable[[str], list[dict[str, Any]]]:
        """The inputs the session's own agents took, by their files (`side_inputs`).

        The transcript is located at each question: the CLI creates it after the launch.
        """

        def find(line_uuid: str) -> list[dict[str, Any]]:
            return side_inputs(self._transcript(session.session_id))(line_uuid)

        return find

    def _wrote(self, line_uuid: str) -> bool:
        """Whether the runner gave the current session process an input line with this id."""
        return line_uuid in self.bg_own

    def _written(self, process: object, line_uuid: str) -> None:
        """An input line is about to be written to ``process`` (before the record is saved).

        For a background session the ``uuid`` also joins the lines the runner knows as its
        own: the turn record names it before the session can show it (18.5).
        """
        self.ledger.written(line_uuid)
        if isinstance(process, BgSession):
            self.bg_own.add(line_uuid)

    async def _prepare_launch(
        self, attempt: _Attempt, inputs: Sequence[tuple[str, bytes]], name: str, offset: int
    ) -> list[str]:
        """Write what a launch needs and record the turn before it starts.

        Args:
            attempt: The attempt.
            inputs: The inputs of the turn (uuid and line); the first one is the prompt.
            name: The name of the session.
            offset: The launch offset of the transcript.

        Returns:
            The argument list of the launch command.
        """
        files = bg_files(self._bg_state, self.handle.run_id)
        ensure_private_dir(files.settings.parent)
        with contextlib.suppress(OSError):
            files.socket.unlink()  # a socket of an earlier process of this run
        hosted = self.state.hosted
        base = json.loads(hosted.settings.read_text("utf-8")) if hosted is not None else None
        # One decision for the deny list and the hook (FIX-RUNNER-SENDMESSAGE-OWN).
        own = own_agent_messages(
            self.state.env, hosted=hosted is not None, tool_class=self.cfg.tool_class
        )
        guard = guard_settings(self.cfg, self.handle.run_id) if self.cloud is not None else None
        document = settings_document(self.state.env, base, own_messages=own, cloud_guard=guard)
        write_private(files.settings, json.dumps(document, sort_keys=True))
        argv = background_argv(
            claude_bin=self.h.claude_bin or self.cfg.claude_bin,
            model=self.state.model,
            resume=self.session.ref if attempt.resume else None,
            name=name,
            tool_class=self.cfg.tool_class,
            tools=self.state.tools,
            add_dir=self._add_dir(),
            system_prompt_file=self._background_prompt_file(attempt),
            socket_file=files.socket,
            settings_file=files.settings,
            hosted=hosted,
            plugin_dirs=self.state.plugin_dirs,
            own_messages=own,
            computer_mcp=self._computer_mcp(),
            cloud_mcp=self.cloud.files.mcp if self.cloud is not None else None,
        )
        await self._rebase_once(attempt)
        self.process = None
        self._identity = {}
        # The kind is fixed here (12 f 4); the answers of earlier processes stay known (12 f 2).
        self.ledger = TurnLedger.begin("turn", offset, self.ledger)
        for line_uuid, line in inputs:
            self.lines[line_uuid] = line
            self.ledger.written(line_uuid)
        self.bg_priced.next_process(self._prices)
        self._bg_rest = list(inputs[1:])
        self._bg_cause = None
        # A new session process: only these lines are the runner's so far, and no request
        # of the process has shown the stored login yet.
        self.bg_own = {line_uuid for line_uuid, _ in inputs}
        self.bg_login = False
        self._bg_requests = 0
        self._bg_offset = offset
        self._bg_withholding = False
        self.bg_proven = False
        self._bg_unlisted = []
        self._bg_unproven_from = None
        self._bg_held.clear()
        self._bg_released.clear()
        self.bg_record = {
            "name": name,
            "socket": str(files.socket),
            "prompt_uuid": inputs[0][0],
            "resume": attempt.resume,
        }
        self._persist()  # before the launch: a next runner finds the session by its name
        return argv

    async def _background_checks(
        self, bg: BackgroundMode, attempt: _Attempt
    ) -> bool | tuple[_Outcome | None, bool]:
        """The checks before a launch: the version, the supervisor, the session list (18.2).

        Returns:
            Whether a supervisor runs already (the runner's own, in the installed version the
            mode accepts) when the launch may go on; else what `_run_background` returns.
        """
        version = bg.accepted_version()
        if version is None:
            return await self._fall_back("background_version_untested")
        for _ in range(2):
            readable, supervisor = await bg.cli.supervisor()
            if not readable:
                return await self._fall_back("background_launch_failed")
            verdict = await asyncio.to_thread(
                supervisor_verdict,
                supervisor,
                load_supervisor(self._bg_state),
                version,
                bg.lstart,
            )
            # An idle supervisor ends on its own: when the process `daemon status` reported is
            # gone by the time its start time is read, the status is read once more.
            ended = (
                verdict == "background_supervisor_foreign"
                and supervisor is not None
                and supervisor.pid is not None
                and await asyncio.to_thread(bg.lstart, supervisor.pid) is None
            )
            if not ended:
                break
        if verdict is not None:
            return await self._fall_back(verdict)
        reading = await bg.sessions.read(after=bg.sessions.now())
        if reading is None:
            return await self._fall_back("background_launch_failed")
        if attempt.resume:
            cleared = await self._clear_entries(bg, reading)
            if cleared is not None:
                return cleared
        return supervisor is not None

    async def _clear_entries(
        self, bg: BackgroundMode, reading: Reading
    ) -> tuple[_Outcome | None, bool] | None:
        """Before a resume: no process of the session lives and no own entry is left (18.2).

        An own entry is stopped when it has a process and then removed, which is what makes
        the launch continue the session in place with this run's flags. An entry under another
        name belongs to another program and is never touched: with a live process the run
        ends ``session_busy``, without one it uses print mode.

        Returns:
            ``None`` when the launch may go on, else what `_run_background` returns.
        """
        for entry in reading.of_session(self.session.ref):
            if entry.own:
                if entry.has_process:
                    await bg.cli.stop(entry.short_id)
                await bg.cli.remove(entry.short_id)
            elif entry.has_process:
                _log("session_busy", **self.ids)
                await self._fail("adapter_error", (), "not_started", summary=cause("session_busy"))
                return None, True
            else:
                return await self._fall_back("background_session_foreign")
        return None

    async def _leave_no_session(self, bg: BackgroundMode, name: str) -> None:
        """A cancelled or failed launch leaves no session of this run behind."""
        self.process = None
        with contextlib.suppress(Exception):
            await asyncio.shield(self._discard(bg, name, None))

    async def _launch(self, bg: BackgroundMode, argv: Sequence[str], prompt: str) -> LaunchOutput:
        """Run the launch command and record the supervisor it started (18.2 "Before a launch").

        The caller holds `BackgroundMode.launching`: the next run of this runner reads the
        supervisor only after this record.

        The command gets the fixed environment of `BackgroundMode`, never the run's own: it
        starts the supervisor when none runs, the supervisor lives across runs, and every
        later session inherits what it was started with. What belongs to this run reaches
        its session through the ``env`` block of the settings file alone (18.2).
        """
        files = bg_files(self._bg_state, self.handle.run_id)
        out = await launch(
            argv,
            prompt=prompt,
            cwd=self.state.cwd or self.cfg.projects_root,
            env=bg.env,
            stdout=files.stdout,
            stderr=files.stderr,
            timeout=self.cfg.cli_probe_timeout,
        )
        if out.short_id is not None and out.started_service:
            await self._record_supervisor(bg)
        return out

    async def _start_session(  # noqa: PLR0911 - one exit per check of the launch
        self,
        bg: BackgroundMode,
        attempt: _Attempt,
        out: LaunchOutput,
        offset: int,
        *,
        supervisor_ran: bool,
    ) -> BgSession | tuple[_Outcome | None, bool]:
        """Wait until the session a launch started took the prompt (18.2 "Background mode").

        Args:
            bg: The background mode.
            attempt: The attempt.
            out: What the launch command printed (`_launch`).
            offset: The launch offset of the transcript.
            supervisor_ran: The check before the launch found the runner's own supervisor.

        Returns:
            The session once its entry has a process and its transcript shows the prompt;
            else what `_run_background` returns: the fallback while it is certain that no
            session took the prompt, in every other doubt the end of the run.
        """
        files = bg_files(self._bg_state, self.handle.run_id)
        name = session_name(self.handle.run_id)
        timeout = self.cfg.cli_probe_timeout
        if out.short_id is None:
            return await self._launch_refused(bg, out, offset)
        short_id = out.short_id
        if not out.started_service and not supervisor_ran:
            # No supervisor ran at the check and the launch started none: another program
            # started one in between (never another run of this runner, which waits for
            # `BackgroundMode.launching`). It carries that program's environment, not the
            # allow list of 18.2.
            return await self._abort_launch(bg, "background_supervisor_foreign", short_id, offset)
        if attempt.resume and (short_id != self.session.ref[:8] or out.notes):
            # The CLI did not continue the session in place: another program started it in
            # between, so the launch made a copy (or woke it with other options).
            _warn("background_session_copied", **self.ids)
            await bg.cli.stop(short_id)
            if short_id != self.session.ref[:8]:
                await bg.cli.remove(short_id)
            summary = cause("background_session_copied")
            await self._fail("runtime_error", (), "not_started", summary=summary)
            return None, True
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        entry = await self._await_process(bg, short_id, deadline)
        if entry is None or entry.pid is None:
            return await self._abort_launch(
                bg, "background_launch_failed", short_id, offset, waited=True
            )
        if not attempt.resume and not await self._take_session_id(entry.session_id):
            await self._discard(bg, name, short_id)
            return None, True
        ident = await asyncio.to_thread(read_identity, entry.pid, timeout)
        session = BgSession(
            bg.cli,
            short_id=short_id,
            session_id=self.session.ref,
            pid=entry.pid,
            lstart=ident.lstart if ident is not None else "",
            socket_file=files.socket,
            timeout=timeout,
            sender_class=sender_class(self.cfg.tool_class),
        )
        self.process = session
        self._identity = (
            {"lstart": ident.lstart, "command": ident.command} if ident is not None else {}
        )
        self._reset_process_state()
        self.bg_record = {**(self.bg_record or {}), "short_id": short_id}
        self.phase = "starting"  # follow-ups wait until the session took the prompt
        self._persist()
        while not prompt_taken(self._transcript(self.session.ref), offset):
            if self._stop_requested() or self.server_ended:
                break  # the read loop stops the session and ends the run
            if not session.alive() or loop.time() >= deadline:
                self.process = None
                return await self._abort_launch(
                    bg, "background_launch_failed", short_id, offset, waited=True
                )
            await asyncio.sleep(self.cfg.poll_interval)
        bg.launched()
        _log("turn_started", kind=attempt.kind, launch_mode="background", **self.ids)
        return session

    async def _await_process(
        self, bg: BackgroundMode, short_id: str, deadline: float
    ) -> SessionEntry | None:
        """Wait until the session's entry names a process, at most until ``deadline``."""
        loop = asyncio.get_running_loop()
        while True:
            reading = await bg.sessions.read(after=bg.sessions.now())
            entry = reading.entry(short_id) if reading is not None else None
            if entry is not None and entry.pid is not None:
                return entry
            if self._stop_requested() or self.server_ended or loop.time() >= deadline:
                return None
            await asyncio.sleep(self.cfg.poll_interval)

    async def _launch_refused(
        self, bg: BackgroundMode, out: LaunchOutput, offset: int
    ) -> tuple[_Outcome | None, bool]:
        """The launch command started no session it named (18.9)."""
        if out.refusal == "untrusted":
            return await self._fall_back("background_workspace_untrusted")
        if out.refusal == "files_untrusted":
            return await self._fall_back("background_files_untrusted")
        if out.refusal == "bypass":
            return await self._fall_back("background_bypass_not_accepted")
        if out.exit_error:
            return await self._fall_back("background_launch_failed")  # nothing was started
        return await self._abort_launch(bg, "background_launch_failed", None, offset)

    async def _record_supervisor(self, bg: BackgroundMode) -> None:
        """Record the supervisor this run's launch started: later launches may use it (18.2)."""
        _, started = await bg.cli.supervisor()
        pid = started.pid if started is not None else None
        lstart = await asyncio.to_thread(bg.lstart, pid) if pid is not None else None
        if pid is not None and lstart:
            store_supervisor(self._bg_state, pid, lstart)
            _log("background_supervisor_started", **self.ids)

    async def _abort_launch(
        self,
        bg: BackgroundMode,
        code: str,
        short_id: str | None,
        offset: int,
        *,
        waited: bool = False,
    ) -> tuple[_Outcome | None, bool]:
        """A launch in doubt: stop what it started; print mode only when nothing took the prompt.

        The fallback of 18.9 happens only while it is certain that no session took the prompt:
        within ``runner.cli_probe_timeout`` the list shows no session of this run, or its
        entry got no process and its transcript no record of the prompt. A session whose
        process starts late would take the prompt after the fallback, so the entry is watched
        that long before it is judged. In every other doubt the session is stopped and the
        run ends ``runtime_error``, so a prompt never runs twice.

        Args:
            bg: The background mode.
            code: The code of the fallback, or of the cause when the run ends.
            short_id: The short id the launch printed, if it printed one.
            offset: The launch offset of the transcript.
            waited: The caller watched the entry for the whole time limit already.
        """
        name = session_name(self.handle.run_id)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + (0 if waited else self.cfg.cli_probe_timeout)
        while True:
            reading = await bg.sessions.read(after=bg.sessions.now())
            entry = None
            if reading is not None:
                entry = reading.entry(short_id) if short_id is not None else None
                named = reading.named(name)
                entry = entry or (named if named is not None and named.own else None)
            pending = entry is not None and not entry.has_process
            if not pending or self._stop_requested() or loop.time() >= deadline:
                break
            await asyncio.sleep(self.cfg.poll_interval)
        certain = reading is not None and (
            entry is None
            or (
                not entry.has_process
                and not prompt_taken(self._transcript(entry.session_id), offset)
            )
        )
        await self._discard(bg, name, short_id, reading)
        if self._stop_requested():
            await self._finish_cancelled()
            return None, True
        if self.server_ended:
            await self._ended_by_server()
            return None, True
        if certain:
            return await self._fall_back(code)
        _warn("background_launch_in_doubt", code=code, **self.ids)
        await self._fail("runtime_error", (), "not_started", summary=cause(code))
        return None, True

    async def _discard(
        self, bg: BackgroundMode, name: str, short_id: str | None, reading: Reading | None = None
    ) -> None:
        """Stop and remove the session a launch of this run started, as far as it is known."""
        if reading is None:
            reading = await bg.sessions.read(after=bg.sessions.now())
        found: set[str] = {short_id} if short_id is not None else set()
        if reading is not None:
            named = reading.named(name)
            if named is not None and named.own and named.short_id:
                found.add(named.short_id)
        for ident in found:
            await bg.cli.stop(ident)
            await bg.cli.remove(ident)

    async def _take_session_id(self, session_id: str) -> bool:
        """The CLI made the id of a new session: the run goes on under it (18.1).

        The session lock and the session's state folder move to the id, as for the new
        reference of a missing session; `_report_session` reports it once the session took
        the prompt.

        Returns:
            False when the run ended here: the id is no session id, or its lock is held.
        """
        try:
            valid = str(UUID(session_id)) == session_id
        except ValueError:
            valid = False
        if not valid:
            _warn("background_session_id_unreadable", **self.ids)
            await self._fail("runtime_error", (), "not_started")
            return False
        locks = self.cfg.state_dir / "locks"
        try:
            fd = await acquire(
                locks / f"session-{session_id}.lock",
                self.cfg.session_lock_wait,
                self.cfg.poll_interval,
            )
        except LockTimeout:
            _log("session_busy", **self.ids)
            await self._fail("adapter_error", (), "not_started", summary=cause("session_busy"))
            return False
        if len(self.state.locks) > 1:
            release(self.state.locks.pop())
        self.state.locks.append(fd)
        sessions = self.cfg.state_dir / "sessions"
        old, new = sessions / self.session.ref, sessions / session_id
        with contextlib.suppress(OSError):
            if old.is_dir() and not new.exists():
                old.rename(new)
        UsageStore(new).start_without_baseline()
        self.session = SessionChoice(ref=session_id, resume=False, new=True)
        return True

    async def _read_background(
        self, message: Mapping[str, Any], session: BgSession, attempt: _Attempt | None
    ) -> _Outcome | None:
        """The effects of a mapped message that only a background session has (18.4).

        An input the runner did not write (18.5) is logged and nothing else: the session answers it
        like any input and the run goes on (ruling D-FIX-RUNNER-BG-FOREIGN-LOG-1: an input is never
        discarded and never ends a run). The counter-check of 18.3 ran before (`_counter_check`).

        Returns:
            An outcome when the message ended the run (an owner code of another sender), else
            ``None``.
        """
        kind, subtype = message.get("type"), message.get("subtype")
        if kind == "system" and subtype == "bg_foreign":
            _warn("background_foreign_input", origin=str(message.get("origin")), **self.ids)
            if message.get("owner_code") is True:
                return await self._owner_code_stolen(session, str(message.get("origin")))
            return None
        if kind == "system" and subtype == "init" and attempt is not None:
            await self._report_session(message, attempt)
            if message.get("session_id") and self.phase == "starting":
                await self._session_started(session)
        elif kind == "bg_totals":
            self.ledger.totals(message)
            self.bg_priced.covered()
            self._settle_cost()
        elif kind == "assistant":
            self.bg_priced.add(message)
        elif kind == "result" and isinstance(message.get("bg_cause"), str):
            self._bg_cause = str(message["bg_cause"])
            # The runner stops the session next (18.9); the reason belongs in its own log, not
            # only in the run's summary (FIX-RUNNER-BG-NO-PROMPT).
            _warn(
                "background_session_stopped",
                cause=self._bg_cause,
                waiting_for=message.get("bg_waiting_for") or "",
                **self.ids,
            )
        return None

    def _counter_check(  # noqa: PLR0911 - one exit per verdict
        self, message: dict[str, Any], start: int, end: int
    ) -> str | bool:
        """The counter-check of 18.3 for one mapped message, before anything of it takes effect.

        It fails closed: every request record is judged, and nothing a session puts out
        (`_is_output`) is accepted unless the newest request record of its process listed the
        login beta, so neither after a record without it nor before any record. Such an output
        stops the session and ends the run ``billing_mode_mismatch`` or tries the turn once
        more (`_login_unproven`, FIX-RUNNER-LOGIN-BLIP-RETRY), unless the session waits
        for its account (a wait runs) or its last account error was ``not_logged_in``: a brief
        loss of the login, which the pinned CLI may follow with a request record without the
        beta and an answer (live run of 2026-11-25). Then the output is withheld instead: it is
        not posted, not shown and no proof that the account works, the session and its
        background work are kept, and the wait goes on until a turn on a proven login answers
        or ``runner.account_retry_max_wait`` ends it (FIX-RUNNER-BG-VISIBILITY). A withheld
        message never reaches the ledger either, so a wait given up after it ends with the
        account error, not with the withheld answer.

        One request without the login does not stop the session, in a process that showed the
        login before (FIX-RUNNER-LOGIN-BLIP-WORKING-RUN) or as its first request after the
        passed pre-check (FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST): its output and what follows are
        kept back until the next request record lists the beta, and then take effect in their
        order. A second record without it in a row stops the session. `_unproven_turn_end`
        decides when the turn ends first, `_login_overdue` when nothing follows.

        Args:
            message: The mapped message.
            start: The offset where its line starts.
            end: The offset after its line.

        Returns:
            The code of the failed check (``request_without_login`` or ``no_request_record``)
            when the session must stop (`_login_unproven`); `_HELD` when the message is kept
            back until the login is proven; True when it is withheld for good;
            False when it may take effect.
        """
        kind, subtype = message.get("type"), message.get("subtype")
        if kind == "system" and subtype == "bg_request":
            held = bool(self._bg_held)
            self._request_seen(message.get("login") is True, start)
            # The second one in a row after withheld output stops the session.
            return "request_without_login" if held and not self.bg_login else False
        if self._bg_held:
            if _passes_held(message):
                return False
            self._hold(message, start, end)
            return _HELD
        if self.bg_login or not _is_output(message):
            return False
        code = "request_without_login" if self._bg_requests else "no_request_record"
        if self.ps.account is None and not self.ps.login_lost:
            if len(self._bg_unlisted) != 1 or self._bg_unproven_from is None:
                return code
            self._bg_withholding = True
            _warn("counter_check_withheld", code=code, **self.ids)
            self._hold(message, start, end)
            return _HELD
        if not self._bg_withholding:
            self._bg_withholding = True
            wait = self.ps.account
            error = wait.error.kind if wait is not None else "not_logged_in"
            _warn("counter_check_withheld", code=code, error=error, **self.ids)
        return True

    def _request_seen(self, listed: bool, start: int) -> None:
        """Judge one request record: whether it ``listed`` the login beta, and where it starts."""
        self._bg_requests += 1
        if listed:
            self._bg_unlisted.clear()
        else:
            self._bg_unlisted.append(start)
            if len(self._bg_unlisted) == 1:
                self._bg_unproven_from = start
        if listed != self.bg_login:
            self.bg_login = listed
            self._persist()  # an adopter reads whether the check has passed
        if listed:
            self.bg_proven = True
            if self._bg_withholding:
                _log("counter_check_login_back", **self.ids)
            self._login_shown()

    def _hold(self, message: dict[str, Any], start: int, end: int) -> None:
        self._bg_held.append((message, start, end))
        self._bg_held_at = self.monotonic()

    def _login_shown(self) -> None:
        """The login of the session is proven (again): the withheld messages take effect."""
        self._bg_withholding = False
        self._bg_unproven_from = None
        self._bg_released.extend(self._bg_held)
        self._bg_held.clear()

    def _unproven_start(self) -> int | None:
        """Where the stored offset must stay before while the login of the session is unproven.

        ``None`` once it is proven, and during a wait for the account, whose withheld outputs
        never take effect.
        """
        waits = self.ps.account is not None or self.ps.login_lost
        return None if waits else self._bg_unproven_from

    def _unlisted_stored(self) -> int:
        """The requests without the login in a row that end before the stored offset."""
        return sum(start < self.ledger.offset for start in self._bg_unlisted)

    def _login_overdue(self) -> bool:
        """Whether `login_proof_wait` passed after a withheld output without a request record.

        The CLI writes the next record only once every tool call of the output has its result,
        so the time counts only while none is open.
        """
        if not self._bg_held or self._stop_requested() or self.server_ended:
            return False
        calls: set[object] = set()
        for message, _, _ in self._bg_held:
            body = message.get("message")
            content = body.get("content") if isinstance(body, Mapping) else None
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_use":
                    calls.add(block.get("id"))
                elif block.get("type") == "tool_result":
                    calls.discard(block.get("tool_use_id"))
        return not calls and self.monotonic() - self._bg_held_at >= self.login_proof_wait

    async def _unproven_turn_end(
        self, session: BgSession, attempt: _Attempt | None
    ) -> _Outcome | None:
        """The turn ended on a request without the login: no further request can prove it (18.3).

        A process that never showed the login fails the check, whatever it did: the one retry
        follows unless a tool was called (`_login_unproven`). For any other the pre-check of
        the run's start decides. When it passes, the withheld output takes effect, unless a
        stop came meanwhile; the next request without the login still counts as the second in
        a row. When it refuses, the session is stopped and the run ends with the reason of the
        refusal.

        Returns:
            ``None`` when the run goes on, else the outcome that ended it.
        """
        if not self.bg_proven:
            return await self._login_unproven(session, "request_without_login", attempt)
        try:
            await self.h.precheck(self.state, self.state.mode, self.ids)
        except RunRefused as refused:
            _warn("counter_check_failed", code="request_without_login", **self.ids)
            await self._terminate(session, self.ids)
            if await self._still_wanted():
                await self._fail(
                    refused.reason or "runtime_error", (), "unknown", summary=refused.summary
                )
            return _Outcome(TurnEvidence(), self._worked, handled=True)
        if self._stop_requested() or self.handle.patch.ended or self.server_ended:
            return None  # the output stays withheld; `_idle` stops the session
        _log("counter_check_login_checked", **self.ids)
        self.bg_login = True
        self._login_shown()
        return None

    async def _owner_code_stolen(self, session: BgSession, origin: str) -> _Outcome:
        """Another sender gave the session an owner code the runner wrote: stop it (18.5).

        Such an input is a forgery with a code read after the runner wrote it, and it may
        reach the model before the owner's line does. The session is stopped before the
        model can act on it, and the run ends ``failed``; the session stays and the next run
        continues it, like every session that took an input of another sender.
        """
        _warn("background_owner_code_stolen", origin=origin, **self.ids)
        await self._terminate(session, self.ids)
        await self._finish(
            "failed", reason="adapter_error", summary=cause("background_owner_code_stolen")
        )
        return _Outcome(TurnEvidence(), self._worked, handled=True)

    async def _login_unproven(
        self, session: BgSession, code: str, attempt: _Attempt | None
    ) -> _Outcome:
        """The counter-check of 18.3 did not pass: stop the session, ``billing_mode_mismatch``.

        Once per run a request without the login may be a moment in which the stored login
        was rewritten: when nothing of the turn can have acted yet (`_login_retry_refusal`),
        the outcome asks `_drive` for one more try instead of the end (18.3,
        FIX-RUNNER-LOGIN-BLIP-RETRY). Every other case ends the run as before.

        Args:
            session: The session.
            code: Why, for the log: ``request_without_login`` (the session put something out
                after a request record that does not list the login beta) or
                ``no_request_record`` (it did so before this runner read any request record).
            attempt: The attempt of an own turn; ``None`` for an adopted one.
        """
        _warn("counter_check_failed", code=code, **self.ids)
        await self._terminate(session, self.ids)
        if code == "request_without_login":
            refusal = self._login_retry_refusal(session, attempt)
            if refusal is None:
                return _Outcome(TurnEvidence(), self._worked, login_retry=True)
            _warn("login_retry_refused", code=refusal, **self.ids)
        await self._finish(
            "failed", reason="billing_mode_mismatch", summary=cause("login_unproven")
        )
        return _Outcome(TurnEvidence(), self._worked, handled=True)

    def _login_retry_refusal(  # noqa: PLR0911 - one exit per refusal
        self, session: BgSession, attempt: _Attempt | None
    ) -> str | None:
        """Why the turn of a request without the login is not tried again, or ``None`` (18.3).

        The retry runs the turn's inputs once more, so it is allowed only while the stopped
        attempt cannot have acted: no output of it was accepted before, its process is gone,
        and its transcript after the launch offset holds no tool call (`tool_called`, which
        fails closed). Also never for an adopted turn, never a second time in a run, and never
        during a stop.

        Returns:
            ``None`` when the retry is allowed, else the code of the refusal for the log:
            ``adopted``, ``retried_before``, ``stopping``, ``output_accepted``,
            ``session_alive``, ``tool_called`` or ``nothing_to_repeat``.
        """
        if attempt is None or self.bg_adopted:
            return "adopted"
        if self.login_retried:
            return "retried_before"
        if self._stop_requested() or self.server_ended:
            return "stopping"
        if self._worked:
            return "output_accepted"
        if session.alive():
            return "session_alive"
        if tool_called(self._transcript(session.session_id), self._bg_offset):
            return "tool_called"
        if not self.ledger.unanswered():
            return "nothing_to_repeat"
        return None

    async def _login_retry(self) -> _Attempt | None:
        """Wait, check the login again, then resume the session with the same inputs (18.3).

        The wait is `login_retry_wait`; a stop or a run the server ended during it ends the
        run as at any other point. The check is the pre-check of the run's start (M2-34), and
        its refusal ends the run with its reason. The inputs that no ``result`` answered go to
        the new process, as at every other recovery (12 f 3).

        Returns:
            The attempt to start, or ``None`` when the run ended here.
        """
        self.login_retried = True
        self.login_waiting = True
        _log("login_retry_wait", seconds=self.login_retry_wait, **self.ids)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.login_retry_wait
        while loop.time() < deadline and self.stop_reason is None and not self.handle.patch.ended:
            await asyncio.sleep(min(self.cfg.poll_interval, max(0.0, deadline - loop.time())))
        if not await self._still_wanted():
            return None
        if not await self._precheck_again():
            return None
        async with self.write_lock:
            # Under the lock: a follow-up whose write was still running is in or out for good.
            self.retry_inputs = [(u, self.lines[u]) for u in self.ledger.unanswered()]
        if not await self._still_wanted():  # the run may end during the check or the lock
            return None
        _log("login_retry_started", **self.ids)
        return _Attempt(resume=True, label="resume_same_reference")

    async def _still_wanted(self) -> bool:
        """After the wait or a check of the login: a stop or a server end ends the run."""
        if self.stop_reason is not None:
            await self._finish_cancelled()
            return False
        if self.handle.patch.ended or self.server_ended:
            self.server_ended = True
            await self._ended_by_server()
            return False
        return True

    async def _session_started(self, session: BgSession) -> None:
        """The session took the prompt: the further inputs of a recovery, then held follow-ups."""
        async with self.write_lock:
            while self._bg_rest:
                _, line = self._bg_rest.pop(0)
                self._persist()  # before the write: a next runner never writes it again
                await session.write_bytes(line)
            if self.phase == "starting" and self.stop_reason is None:
                self.phase = "open"
        self._offer_held()

    async def adopt_background(  # noqa: PLR0915 - one statement per part of the adoption
        self, record: dict[str, Any], session: BgSession, known_steps: Mapping[str, str]
    ) -> None:
        """Continue a background turn that outlived the previous runner (09 18.9).

        No channel of a background session belonged to the old runner process, so the turn
        is driven like an own one: the transcript is read on from the stored offset after
        the replay of the per-turn state (18.19.7), follow-ups and retry lines go to its
        inbox socket, and a stop stops it. A session without a process is finished from its
        transcript. Its end is classified without a recovery (R-AG-17), with one exception: a
        run that still owes its session the end of a cloud order waits for it and resumes the
        session, each launch behind ``run.launch.check`` (R-AG-48, `_await_orders`).

        Args:
            record: The turn record.
            session: The session of the record; its process may be gone.
            known_steps: The status of each step of the server's run, by step id.
        """
        self.task = asyncio.current_task()
        self.accepted = False
        self.adopted_record = record
        self.adopted_group = session
        self.bg_adopted = True
        part = record.get("bg")
        self.bg_record = dict(part) if isinstance(part, Mapping) else {}
        self._restore_adopted(record, known_steps)
        self._last_bg = session
        done = False
        try:
            self._computer_start(adopt=True)
            await self._cloud_start(adopt=True)
            if self.ledger.finishing is not None:
                # The previous runner decided the end and may have stored its costs: repeat it.
                await self._terminate(session, self.ids)
                decided = self.ledger.finishing
                await self._finish(
                    str(decided["state"]), reason=decided["reason"], summary=decided.get("summary")
                )
                done = True
                return
            mapper = TranscriptMapper(
                str(self.bg_record.get("prompt_uuid") or ""),
                self._wrote,
                self._side(session),
                owner=self.owner_lines,
            )
            lines = replayed_records(
                self._transcript(session.session_id),
                self.ledger.process_start,
                self.ledger.offset,
                mapper,
            )
            self._replay_adopted([m for m, _, _ in lines])
            self.ps = ProcessState(has_stdin=True, account_retry=self._account_schedule())
            self._replayed_worked = self._replay_ledger(lines)
            for message, _, _ in lines:
                if message.get("type") == "assistant":
                    self.bg_priced.add(message)
            replayed = self.ps.replay([m for m, _, _ in lines], self.monotonic())
            _log("turn_replayed", lines=replayed, **self.ids)
            alive = session.alive()
            if alive:
                self.process = session
                self._identity = {"lstart": session.lstart}  # the next adopter checks it too
            self.phase = "closed"
            if alive:
                self.phase = "open" if mapper.started else "starting"
            self._persist()  # every adopter writes the record again
            resumed = self.bg_record.get("resume") is True
            attempt = _Attempt(resume=resumed, new_reference=not resumed)
            reader = self._transcript_reader(session, mapper, self.ledger.offset)
            outcome = await self._follow(
                session, attempt, self.ledger.offset, 0, adopted=True, reader=reader
            )
            if self.server_ended:
                await self._ended_by_server()
            elif outcome is not None and not outcome.handled:
                await self._end_adopted_background(outcome)
            done = not self.left_for_next
        except Exception as exc:
            done = await self._on_error(exc, followed=True)
            raise
        finally:
            # An orderly stop of this runner keeps the record for the next start.
            await self._cloud_finish(kept=not done)
            await self._computer_finish(kept=not done)
            if done:
                self.phase = "ended"
                remove_turn_record(self.cfg.state_dir / "turns" / f"{self.handle.run_id}.json")
                remove_run_files(self.cfg.state_dir, self.handle.run_id)
                remove_bg_files(self._bg_state, self.handle.run_id)

    def _replay_adopted(self, messages: list[dict[str, Any]]) -> None:
        """What an adopter takes from the lines before the stored offset besides the ledger.

        A foreign input is logged again (the previous runner may have ended before it logged
        it, 18.5), and the task messages reach the live box, so an agent launched before the
        offset is a subagent step when its notification comes (FIX-RUNNER-BG-AGENT-STEPS).
        """
        for message in messages:
            if message.get("type") == "system" and message.get("subtype") == "bg_foreign":
                _warn("background_foreign_input", origin=str(message.get("origin")), **self.ids)
        if self.live is not None:
            self.live.replay_tasks(messages)

    def _restore_adopted(self, record: Mapping[str, Any], known_steps: Mapping[str, str]) -> None:
        """The run's state from the record of a background turn.

        Only what the record names is the runner's: a record without the members ``own`` and
        ``login`` (an earlier runner wrote it) proves no line and no passed counter-check.
        """
        part = self.bg_record or {}
        own = part.pop("own", None)
        self.bg_own = {u for u in own if isinstance(u, str)} if isinstance(own, list) else set()
        self.bg_login = self.bg_proven = part.pop("login", None) is True
        # A record that does not say how many requests in a row lacked the login counts as one,
        # unless it says that the login was shown.
        unlisted = part.pop("unlisted", None)
        if type(unlisted) is not int or unlisted < 0:
            unlisted = 0 if self.bg_login else 1
        self._bg_unlisted = [-1] * unlisted
        codes = part.pop("owner_codes", None)
        self.owner_lines = OwnerLines(codes if isinstance(codes, list) else ())
        self.bg_priced.earlier = parse_model_usage({"modelUsage": part.pop("priced", None)})
        self.lines = self._load_lines()
        unwritten = part.pop("unwritten", None) or []
        self._bg_rest = [(u, self.lines[u]) for u in unwritten if u in self.lines]
        self.ledger = TurnLedger.from_record(record)
        self.title = str(record.get("title") or "")
        self.title_request = bool(record.get("title_request"))
        self.cost_baseline = _stored_baseline(record.get("cost_baseline"))
        self.followups = PendingFollowups.from_record(record.get("followups"))
        version = record.get("session_version")
        if isinstance(version, str) and version:
            self.session_version = version
        if record.get("stop") and self.stop_reason is None:
            self.stop_reason = str(record["stop"])
        run = record.get("run")
        if isinstance(run, Mapping) and isinstance(run.get("own_uuid"), str):
            self.own_uuid = str(run["own_uuid"])
        self.report_due = False  # a new session is reported when its prompt is read (18.1)
        self.rebased = True
        self.live = LiveBox(
            self.handle.patch,
            own_uuid=self.own_uuid,
            title_requested=False,
            context_windows={},
            now=lambda: datetime.now(UTC),
            progress_interval=self.cfg.progress_patch_interval,
        )
        self.live.restore(record.get("steps"), known_steps)

    async def _end_adopted_background(self, outcome: _Outcome) -> None:
        """Finish the run of an adopted background turn by the classification of 18.9."""
        end = classify_turn_end(outcome.evidence)
        if end.outcome == ErrorKind.VERSION_UNSUPPORTED.value:
            await self.h.runtime_too_old(end.required_version)
        action = next_action(
            end,
            self.recovery,
            self.state.session_mode,
            worked=outcome.worked,
            stop_reason=self.stop_reason,
        )
        if isinstance(action, Finish):
            resume = await self._await_orders()
            if resume:
                again = _Attempt(resume=True, label="resume_same_reference")
                await self._drive(again, precheck=True)
            elif resume is not None:
                await self._complete()
        elif isinstance(action, Cancelled):
            await self._finish_cancelled()
        elif isinstance(action, Fail):
            await self._fail_turn(action, "turn", outcome, end)
        else:
            # A recovery would start a process, which this end never does (R-AG-17).
            await self._fail("runtime_error", end.errors, end.exit_label)

    # ---- adoption (design note 12) ---------------------------------------------------------

    async def adopted(
        self, record: dict[str, Any], group: StoppableGroup, known_steps: Mapping[str, str]
    ) -> None:
        """Follow a turn that outlived the previous runner to its end and finish it once.

        No process is started and no follow-up is written (its stdin ended with the old runner);
        the end is classified without recovery (09 1 point 5, R-AG-17). The stream is read by
        the same loop as an own turn's (`_read`), with the ledger of the record (design note
        12 f: its offset, answers, inputs and kind).

        Args:
            record: The turn record.
            group: The adopted process group (identity checked before every signal).
            known_steps: The status of each step of the server's run, by step id.
        """
        self.adopted_record = record
        self.adopted_group = group
        self.ledger = TurnLedger.from_record(record)
        self.ps = ProcessState(has_stdin=False)  # reading rights only (18.9)
        self.phase = "closed"
        self.title = str(record.get("title") or "")
        self.title_request = bool(record.get("title_request"))
        self.cost_baseline = _stored_baseline(record.get("cost_baseline"))
        self.followups = PendingFollowups.from_record(record.get("followups"))
        if record.get("stop"):
            self.stop_reason = str(record["stop"])
        self.live = LiveBox(
            self.handle.patch,
            own_uuid="",
            title_requested=False,
            context_windows={},
            now=lambda: datetime.now(UTC),
            progress_interval=self.cfg.progress_patch_interval,
        )
        self.live.restore(record.get("steps"), known_steps)
        done = False
        try:
            self._computer_start(adopt=True)
            await self._cloud_start(adopt=True)
            if self.ledger.finishing is not None:
                # The previous runner decided the end and may have stored its costs: repeat it.
                decided = self.ledger.finishing
                await self._finish(
                    str(decided["state"]),
                    reason=decided["reason"],
                    summary=decided.get("summary"),
                )
                done = True
                return
            reader = StreamReader(
                Path(str(record["stream"])),
                self.cfg.poll_interval,
                group.alive,  # the leader: a leftover job of its group never holds the reader
                offset=self.ledger.offset,
                until_exit=True,
            )
            await self._read(reader, group, None)
            if self.stopping is not None:
                await self.stopping
            elif _group_runs(group):
                # Like an own turn: nothing of the group outlives the run (only a group whose
                # identity was verified is signalled, AdoptedGroup.may_signal).
                await self._stop(group)
            await self._checkpoint(reader.offset)
            if self.server_ended:
                await self._ended_by_server()
                done = True
                return
            end = classify_turn_end(
                TurnEvidence(
                    stop_requested=self.stop_reason is not None,
                    init_seen=self.ledger.init_seen,
                    result=self.ledger.end_result(),
                    assistant_text=self.ledger.api_error,
                    exit_label="unknown",
                )
            )
            if end.outcome == ErrorKind.VERSION_UNSUPPORTED.value:
                await self.h.runtime_too_old(end.required_version)
            await self._end_adopted(end.outcome, end.errors)
            done = True
        except Exception as exc:
            # Stopped and ended: nothing is left to adopt, so the record goes too. Not at the
            # end of the runner: then the turn runs on and its record stays (`_on_error`).
            done = await self._on_error(exc, followed=True)
            raise
        finally:
            # An orderly stop of this runner keeps the record for the next start (D-M2-35-20).
            await self._cloud_finish(kept=not done)
            await self._computer_finish(kept=not done)
            if done:
                self.phase = "ended"
                remove_turn_record(self.cfg.state_dir / "turns" / f"{self.handle.run_id}.json")
                remove_run_files(self.cfg.state_dir, self.handle.run_id)

    async def _end_adopted(self, outcome: str, errors: tuple[str, ...]) -> None:
        if outcome == "stopped":
            await self._finish_cancelled()
        elif outcome == "completed" and self.ledger.kind == "turn":
            await self._complete()
        elif outcome == "not_authenticated":
            await self._fail("runtime_not_authenticated", (), "unknown")
        else:
            # Also an adopted compaction: it is never posted and never completes the run.
            await self._fail("runtime_error", errors, "unknown")


def _is_output(message: Mapping[str, Any]) -> bool:
    """Whether a mapped message of a background session is something the session put out.

    What the counter-check of 18.3 must have passed for: an assistant message, the model the
    live box takes from it, and a turn end without an error. The one exception is the CLI's
    own record of a request it could not authenticate (``error`` ``authentication_failed``):
    a session whose login is gone writes a request record without the login beta, sends
    nothing and writes that error itself (run with the pinned CLI), and the account rules of
    18.9 handle it. Every other API error means that some credential was taken.
    """
    kind, subtype = message.get("type"), message.get("subtype")
    if kind == "assistant":
        refused = message.get("is_api_error_message") is True
        return not (refused and message.get("error") == "authentication_failed")
    if kind == "system":
        return subtype == "init" and "model" in message
    return kind == "result" and is_success(message)


def _passes_held(message: Mapping[str, Any]) -> bool:
    """Whether a message takes effect at once also while the session's output is withheld (18.3).

    What says nothing the model put out: the inputs the session took (a follow-up must be known
    as taken, a stolen owner code must stop the session), the ticks of a running tool call, the
    totals of the process, and a session the runner must stop.
    """
    kind = message.get("type")
    if kind == "system":
        return message.get("subtype") == "bg_foreign"
    if kind == "user":
        return message.get("isReplay") is True
    return kind in {"tool_progress", "bg_totals"} or (kind == "result" and "bg_cause" in message)


def _group_runs(group: StoppableGroup) -> bool:
    from claude_code_runner.stop import group_alive  # noqa: PLC0415 - keeps the import list flat

    return group_alive(group)


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _read_from(path: Path, offset: int) -> str:
    """The part of a file after ``offset`` (only matched against the table, never kept)."""
    try:
        with path.open("rb") as fh:
            fh.seek(offset)
            return fh.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


def _n(value: object) -> int:
    return value if isinstance(value, int) else 0
