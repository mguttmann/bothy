# SPDX-License-Identifier: Apache-2.0
"""The seam between the adapter logic and Hermes (docs/spec/09-agents.md 17.2).

Two directions, both without a Hermes import:

* `Runtime` is what the logic asks of Hermes: start a turn, steer it, interrupt it, resolve a
  card's callback, switch or read the session of a thread, run a control command in a thread,
  name the skill commands and build a skill's turn text, tell which credential and which
  toolsets the next turn uses, transcribe audio, put an attachment into Hermes's media
  cache, and read or cancel the background work of a thread's session (09 17.12).
  ``platform.py`` implements it on the pinned Hermes version; unit tests fake it.
* What Hermes tells the logic during a turn (status sentences, drafts, the answer, edits, cards,
  usage, session IDs, the start and end of every turn of a thread) ``platform.py`` forwards on
  the adapter's event loop to the methods of `bothy_hermes_adapter.handler.HermesHandler`.

Every type here keeps message contents and credential values out of ``repr`` (SEC-LOG-2).

Examples:
    >>> TurnOutcome("cancelled") is TurnOutcome.CANCELLED
    True
    >>> ResolvedCredential("anthropic", "oauth")
    ResolvedCredential(provider='anthropic', key_type='oauth')
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol, runtime_checkable
from uuid import UUID

from bothy_hermes_adapter.context_format import UserSideContext

__all__ = [
    "BackgroundKind",
    "BackgroundTask",
    "CardKind",
    "CardRequest",
    "CommandRequest",
    "FileSent",
    "InboundMedia",
    "MediaKind",
    "OpenCard",
    "ResolvedCredential",
    "Runtime",
    "SessionSwitch",
    "Transcription",
    "TurnOutcome",
    "TurnRequest",
    "Usage",
]


class TurnOutcome(StrEnum):
    """How a Hermes turn ended (``ProcessingOutcome`` of the pinned version)."""

    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SessionSwitch(StrEnum):
    """What `Runtime.switch_session` did (09 9.1, 9.5)."""

    NEW = "new"
    """A new Hermes session now serves the thread."""
    BOUND = "bound"
    """The thread now continues the named Hermes session."""


class CardKind(StrEnum):
    """The Hermes prompts that become cards (09 17.3)."""

    CLARIFY = "clarify"
    APPROVAL = "approval"
    SLASH_CONFIRM = "slash_confirm"


class MediaKind(StrEnum):
    """The kind of file Hermes sends with an answer (09 17.3 ``send_document`` and siblings)."""

    DOCUMENT = "document"
    IMAGE = "image"
    VOICE = "voice"
    VIDEO = "video"


class BackgroundKind(StrEnum):
    """What a unit of background work is, as the step kind that shows it (09 5.4, 17.12)."""

    SUBAGENT = "subagent"
    """An asynchronous delegation unit of ``delegate_task`` (one or more subagents)."""
    JOB = "background_job"
    """A background process of the ``terminal`` tool, or a registered external job."""


@dataclass(frozen=True)
class BackgroundTask:
    """One unit of a thread's background work, as Hermes' registries report it (09 17.12).

    Attributes:
        task_id: Hermes' ID of the unit (stable while it is known).
        kind: Delegation or process.
        title: The delegation's goal or the process's command (shown as the step title).
        state: ``running``, ``completed``, ``failed`` or ``cancelled``.
        open: Whether the unit still holds its run: it runs, or Hermes has not admitted the turn
            that reports its result yet.
        name: The step name; empty for the name of the kind (``delegate_task``, ``terminal``).
    """

    task_id: str
    kind: BackgroundKind
    title: str = field(repr=False)
    state: str
    open: bool
    name: str = ""


@dataclass(frozen=True)
class FileSent:
    """What became of a file Hermes sent (``send_document`` and siblings).

    Attributes:
        message_id: The message that carries the file, ``None`` when nothing was sent.
        error: Why nothing was sent (a code, never a path or a content), ``None`` on success.
    """

    message_id: str | None
    error: str | None = None


@dataclass(frozen=True)
class Transcription:
    """Hermes's transcription of one audio attachment (09 13, 17.6).

    Attributes:
        transcript: The text, ``None`` when Hermes could not transcribe the audio.
        note: The line Hermes puts into the person's text when there is no transcript (the
            same note it writes on its other platforms); empty with a transcript.
    """

    transcript: str | None = field(repr=False)
    note: str = field(default="", repr=False)


@dataclass(frozen=True)
class InboundMedia:
    """An attachment of the triggering message in Hermes's media cache (09 17.6).

    Attributes:
        path: The cached file, as Hermes's own platforms put it into ``media_urls``.
        media_type: Its MIME type (``media_types``); ``image/*`` reaches Hermes's vision.
        text_inlined: Its text stands in the turn's text (``media_text_inlined``), so Hermes's
            note says the content is included instead of asking the agent to read the file.
    """

    path: str = field(repr=False)
    media_type: str
    text_inlined: bool = False


@dataclass(frozen=True)
class TurnRequest:
    """One Hermes turn for a run.

    Attributes:
        run_id: The run.
        thread_id: The thread (Hermes's ``thread_id`` of the source, 17.4).
        channel_id: The channel (Hermes's ``chat_id``).
        user_id: The ``sub`` of the run's token (the triggering person).
        user_name: The person's display name.
        message_id: The triggering message.
        user_text: The person's text plus the transcripts of the voice attachments.
        user_side: The format rules, channel instructions and run context for the user side of
            the turn (09 4.6, 4.11, 17.6).
        media: The attachments of the triggering message in Hermes's media cache.
        new_session: Whether the turn starts a new Hermes session of the thread (the channel's
            bound skills are loaded then, never again in the same session).
        context_taken: Whether an earlier turn of the run took the run context already (a
            follow-up's own turn while the run holds background work, 09 17.12): the user side
            then carries the format rules and channel instructions only.
        retry: Whether an earlier run already gave Hermes this triggering message as a turn (09
            5.7): the turn then needs an ID of its own in Hermes.
        person: Whether a person waits for the run; without one ``bothy_message`` refuses (17.5).
    """

    run_id: UUID
    thread_id: UUID
    channel_id: UUID
    user_id: UUID
    user_name: str = field(repr=False)
    message_id: UUID
    user_text: str = field(repr=False)
    user_side: UserSideContext = field(repr=False)
    media: tuple[InboundMedia, ...] = ()
    new_session: bool = False
    context_taken: bool = False
    retry: bool = False
    person: bool = True


@dataclass(frozen=True)
class CommandRequest:
    """A control command of a person, to run in a thread's Hermes session (09 10.4, 17.3).

    Attributes:
        thread_id: The thread.
        channel_id: The channel.
        user_id: The invoking person.
        user_name: The person's display name.
        text: The Hermes command line (``/<name>``).
        confirm: Answer Hermes' confirmation of the command at once ("once"): an owner's
            ``/new`` or ``/reset`` typed as a message (`bothy_hermes_adapter.session_commands`).
    """

    thread_id: UUID
    channel_id: UUID
    user_id: UUID
    user_name: str = field(repr=False)
    text: str
    confirm: bool = False


@dataclass(frozen=True)
class ResolvedCredential:
    """The kind of credential Hermes resolves for the next turn; never its value (17.8).

    Attributes:
        provider: The provider name, ``None`` when unknown.
        key_type: ``api_key``, ``oauth`` or ``unknown``.
    """

    provider: str | None
    key_type: str


@dataclass(frozen=True)
class Usage:
    """Token counts of one model request of a turn, as Hermes's usage report states them.

    Attributes:
        provider: The provider.
        model: The model.
        tokens_in: Input tokens.
        tokens_out: Output tokens.
        tokens_cache_read: Cache reads.
        tokens_cache_write: Cache writes with 5 minutes or without a stated duration.
        tokens_cache_write_1h: Cache writes with 1 hour, never part of ``tokens_cache_write``.
    """

    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_cache_read: int = 0
    tokens_cache_write: int = 0
    tokens_cache_write_1h: int = 0


@dataclass(frozen=True)
class CardRequest:
    """A Hermes prompt that waits for a person (09 11, 17.3).

    Attributes:
        kind: Clarify, approval or slash confirmation.
        hermes_id: Hermes's ID of the prompt (``clarify_id``, ``confirm_id``) or, for an
            approval, an ID the adapter assigns.
        question: The question or the prompt text.
        choices: The answers of a clarify prompt (empty for an open question).
        session_key: Hermes's session key the resolver needs (approval, slash confirmation).
        title: The title of a slash confirmation.
        expires_after: Seconds Hermes waits for the answer of a clarify prompt, ``None`` when
            it waits without limit or the adapter cannot tell (D-HAM-2).
        request_id: Hermes' ID of the approval request the card shows; its answer goes to that
            request only. ``None`` for another prompt.
        in_turn: Whether the prompt may only be shown while Hermes' turn runs (a scheduled job,
            which Hermes also asks for after the turn, D-HERMES-PIN-064c0c9df2d1-4).
    """

    kind: CardKind
    hermes_id: str
    question: str = field(repr=False)
    choices: Sequence[str] = field(default=(), repr=False)
    session_key: str = ""
    title: str = field(default="", repr=False)
    expires_after: int | None = None
    request_id: str | None = None
    in_turn: bool = False


@dataclass(frozen=True)
class OpenCard:
    """A card that waits for its answer, as the store keeps it.

    Attributes:
        run_id: The run.
        request: The Hermes prompt.
        message_id: The card message.
        component_ids: The card's component IDs by ``custom_id``.
    """

    run_id: UUID
    request: CardRequest
    message_id: UUID | None = None
    component_ids: Mapping[str, UUID] = field(default_factory=dict)


@runtime_checkable
class Runtime(Protocol):
    """What the adapter logic asks of Hermes; implemented by ``platform.py``."""

    async def start_turn(self, turn: TurnRequest) -> TurnOutcome:
        """Start a Hermes turn and wait until Hermes reports its end.

        Args:
            turn: The turn.

        Returns:
            How the turn ended.
        """
        ...

    async def steer(self, thread_id: UUID, text: str, message_id: UUID) -> None:
        """Pass a follow-up text into the running turn of a thread (busy input, 17.5).

        Args:
            thread_id: The thread.
            text: The follow-up text.
            message_id: The follow-up message.
        """
        ...

    def drop_steer(self, thread_id: UUID) -> None:
        """Take a text back that Hermes got by `steer` after its turn and still keeps.

        Args:
            thread_id: The thread.
        """
        ...

    async def interrupt(self, thread_id: UUID) -> None:
        """Interrupt the running turn of a thread (09 8, 17.3 ``/stop``).

        Args:
            thread_id: The thread.
        """
        ...

    async def resolve_callback(
        self, card: OpenCard, custom_id: str, values: Mapping[str, Any]
    ) -> str | None:
        """Resolve the Hermes callback of a card's component exactly once.

        Args:
            card: The open card.
            custom_id: The chosen component.
            values: The submitted values.

        Returns:
            The chosen label, or ``None`` when Hermes had nothing waiting.
        """
        ...

    async def answer_card(self, card: OpenCard, text: str) -> str | None:
        """Answer an open card with a typed follow-up (09 11.6).

        A clarify is resolved with the text; an approval is denied and a slash confirmation
        cancelled, because a text is no approval.

        Args:
            card: The open card.
            text: The follow-up text.

        Returns:
            The answer given, or ``None`` when Hermes had nothing waiting.
        """
        ...

    def card_waits(self, card: OpenCard) -> bool:
        """Whether Hermes still waits for the card's answer; ``True`` when it cannot be told."""
        ...

    async def switch_session(
        self, turn: TurnRequest, mode: str, external_session_ref: str | None
    ) -> SessionSwitch:
        """Give the turn's thread a new session (``new``) or bind it to a named one (``bind``).

        Args:
            turn: The turn about to start (its thread, channel and person).
            mode: ``new`` or ``bind``.
            external_session_ref: The session to bind (``bind`` only).

        Returns:
            What happened.
        """
        ...

    def current_session(self, thread_id: UUID) -> str | None:
        """Return Hermes's session ID of the thread as last reported by Hermes.

        Args:
            thread_id: The thread.

        Returns:
            The session ID, or ``None`` before Hermes reported one.
        """
        ...

    def session_parent(self, thread_id: UUID) -> str | None:
        """Return the parent of the thread's current session (a compression chain), if any.

        Args:
            thread_id: The thread.

        Returns:
            The parent session ID, or ``None``.
        """
        ...

    def visible_text(self, text: str) -> str | None:
        """Clean a text as Hermes cleans every text it sends (D-HAF-9).

        Args:
            text: The text.

        Returns:
            The text without file tags and with secrets masked, ``None`` when that failed.
        """
        ...

    def silence_notice(self, text: str) -> bool:
        """Tell whether a text is the notice Hermes sends in place of a model's silence.

        Args:
            text: The text Hermes sends.
        """
        ...

    def session_title(self, thread_id: UUID) -> str | None:
        """Return the title Hermes gave the thread's session, if any.

        Args:
            thread_id: The thread.

        Returns:
            The title, or ``None``.
        """
        ...

    async def run_command(self, command: CommandRequest) -> list[str]:
        """Run a control command in the thread's Hermes session and collect Hermes' reply.

        Args:
            command: The command.

        Returns:
            The texts Hermes answered with, in order (empty when it answered nothing).
        """
        ...

    def skill_commands(self) -> Mapping[str, str]:
        """Return Hermes' skill commands for this platform: name (without ``/``) to description.

        Returns:
            The skill commands.
        """
        ...

    def skill_text(self, name: str, text: str) -> str | None:
        """Build Hermes' own turn text that invokes a skill with a person's text.

        Args:
            name: The skill command (without ``/``).
            text: What the skill should work on (may be empty).

        Returns:
            The turn text, or ``None`` when Hermes has no such skill now.
        """
        ...

    def resolved_credential(self) -> ResolvedCredential:
        """Return the kind of credential Hermes resolves for the next turn (17.8).

        Returns:
            Provider and key type, never the value.
        """
        ...

    def loaded_toolsets(self) -> frozenset[str]:
        """Return the toolsets Hermes enables for this platform.

        Returns:
            The toolset names.
        """
        ...

    def voice_input(self) -> bool:
        """Return whether Hermes can transcribe audio now (speech to text on, a provider found).

        Returns:
            Whether the adapter may report ``voice_input`` (09 2.2, 13).
        """
        ...

    async def transcribe(self, data: bytes, name: str, mime_type: str) -> Transcription:
        """Transcribe one audio attachment with Hermes's own speech to text (09 13, 17.6).

        Args:
            data: The audio bytes.
            name: The attachment's original name (for the file extension).
            mime_type: The attachment's MIME type.

        Returns:
            The transcript, or Hermes's note when there is none.
        """
        ...

    def media_limit(self) -> int:
        """Return Hermes's limit for an incoming attachment in bytes (``0``: none).

        Returns:
            ``gateway.max_inbound_media_bytes`` of the profile, as its other platforms read it.
        """
        ...

    async def cache_media(self, data: bytes, name: str, mime_type: str) -> InboundMedia | None:
        """Put one attachment into Hermes's media cache, as its other platforms do (09 17.6).

        Args:
            data: The file's bytes.
            name: The attachment's original name.
            mime_type: The attachment's MIME type.

        Returns:
            The cached file, or ``None`` when Hermes refuses the bytes (an image that is none).
        """
        ...

    async def background_work(self, thread_id: UUID, since: float) -> Sequence[BackgroundTask]:
        """Read the background work of the thread's Hermes session from Hermes' registries.

        Args:
            thread_id: The thread.
            since: Wall time in seconds since the epoch: only work that started at or after it
                counts (the start of the run, 09 17.12).

        Returns:
            Every such unit Hermes still knows, open or ended.
        """
        ...

    async def cancel_background(self, thread_id: UUID) -> None:
        """Interrupt the thread session's delegations and kill its running processes.

        Args:
            thread_id: The thread.
        """
        ...

    async def session_free(self, thread_id: UUID) -> None:
        """Wait until no processing of Hermes runs on the thread's session (17.6).

        Args:
            thread_id: The thread.
        """
        ...

    def turn_running(self, thread_id: UUID) -> bool | None:
        """Whether a Hermes turn of the thread's session runs now (Hermes' busy state).

        It ends on every way a turn ends (completed, failed, interrupted, raised), also where
        Hermes calls no ``on_session_end`` (09 17.12 point 3).

        Args:
            thread_id: The thread.

        Returns:
            True while a turn runs, False when none does, ``None`` when Hermes cannot tell.
        """
        ...
