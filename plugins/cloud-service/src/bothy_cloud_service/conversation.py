# SPDX-License-Identifier: Apache-2.0
"""One cloud session with its messages, its transcript copy and its turn state.

The rules are those of docs/spec/28-cloud-agents.md, sections 6 and 7. A conversation has exactly
one writer: the caller makes sure that no second process opens the same folder.
"""

from __future__ import annotations

import dataclasses
import errno
import json
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from bothy_cloud_service import transcript
from bothy_cloud_service.background import open_tasks
from bothy_cloud_service.clientslots import SLOTS
from bothy_cloud_service.launch import (
    SESSION_ID,
    LaunchOrder,
    LaunchResult,
    launch,
    launch_arguments,
)
from bothy_cloud_service.marker import marked
from bothy_cloud_service.outbox import OPEN, Message, MessageState, Outbox
from bothy_cloud_service.platform_tools import PlatformTool, platform_tools
from bothy_cloud_service.reader import ReadError, read_transcript
from bothy_cloud_service.rows import time_of
from bothy_cloud_service.sender import NeverStartedError, send
from bothy_cloud_service.settings import CLOCK_SKEW, ClientSettings
from bothy_cloud_service.store import (
    StoreError,
    TranscriptStore,
    private_folder,
    write_private,
)

__all__ = [
    "Conversation",
    "Delivered",
    "Delivery",
    "LaunchPendingError",
    "ReadResult",
    "Turn",
    "TurnReading",
    "WaitsFor",
]

_LEFT_AFTER = 120.0
"""Seconds of silence after a stop until a command that still runs seems to be left behind."""

_TASK = re.compile(r"(?!toolu_)[\w-]{1,64}")


class LaunchPendingError(Exception):
    """The conversation has a session, or an earlier launch may have created one."""


class Delivery(StrEnum):
    """What `Conversation.deliver` did with the oldest open message."""

    NOTHING = "nothing"
    """No message is open."""
    TAKEN = "taken"
    """The service took it."""
    UNCONFIRMED = "unconfirmed"
    """It was handed over without a good answer; a later call looks for it."""
    WAIT = "wait"
    """It may still be under way or wait in the queue of the busy session; nothing was sent."""
    UNREADABLE = "unreadable"
    """Whether it arrived cannot be read now; nothing was sent."""
    UNCLEAR = "unclear"
    """Nothing proves whether it arrived; the owner decides (`resolve`)."""
    NOT_STARTED = "not_started"
    """No client could be started, so nothing was handed over; the message is stored as before."""
    NO_SESSION = "no_session"
    """There is no session to send to."""


@dataclass(frozen=True)
class Delivered:
    """The outcome of one `Conversation.deliver`.

    Attributes:
        kind: what happened.
        message: the message it is about, None for `NOTHING`.
        retry_after: seconds before another call can change anything.
        detail: the reason, for the log.
    """

    kind: Delivery
    message: Message | None = None
    retry_after: float = 0.0
    detail: str = ""


@dataclass(frozen=True)
class ReadResult:
    """The outcome of one `Conversation.refresh`.

    Attributes:
        complete: whether the transcript was read to its end.
        new: number of new entries, also of a read that failed later.
        detail: the reason of a failure.
    """

    complete: bool
    new: int
    detail: str = ""


class Turn(StrEnum):
    """Where the session stands with the last message."""

    NOT_SEEN = "not_seen"
    """The last message is not in the transcript yet."""
    WORKING = "working"
    """The session works on it, or another message is still on its way."""
    SETTLING = "settling"
    """The turn looks ended; a second read after a pause must confirm it."""
    ENDED = "ended"
    """The turn is over."""


@dataclass(frozen=True)
class WaitsFor:
    """The oldest background work without a report.

    Attributes:
        kind: `agent`, `workflow`, `command`, `watch`, `tool` or `wakeup`.
        since: Unix time of its start by the clock of the service, None when unknown.
        age: seconds since then, None when unknown.
        given_up: whether a message came after its silence, so the session went on without it.
    """

    kind: str
    since: float | None
    age: float | None
    given_up: bool = False


@dataclass(frozen=True)
class TurnReading:
    """Where a turn stands.

    Attributes:
        state: the turn state.
        text: the last text the session wrote in this turn.
        waits_for: the oldest open background work, None without any. Work that was silent for
            longer than its limit comes last; with `ENDED` it is always such work, and its
            outcome is not known.
        limited: whether the session stopped at a usage limit; it goes on only with a message.
        limited_since: Unix time of that stop by the clock of the provider, None when unknown.
        wait: while it is settling, seconds until a further read can prove the end.
        left: IDs of the commands and watches that alone keep the turn of a session open that
            stopped and has been silent for a while.
    """

    state: Turn
    text: str = ""
    waits_for: WaitsFor | None = None
    limited: bool = False
    limited_since: float | None = None
    wait: float = 0.0
    left: tuple[str, ...] = ()


class Conversation:
    """One cloud session, restored from its folder."""

    def __init__(  # noqa: PLR0913 - the last four are keyword only
        self,
        settings: ClientSettings,
        folder: Path,
        *,
        wall: Callable[[], float] = time.time,
        steady: Callable[[], float] = time.monotonic,
        account: str = "",
        trusted: Callable[[], bool] = lambda: True,
    ) -> None:
        """Load the conversation in `folder`, or begin it.

        A session belongs to its account for ever. With `account` that is told by this name and the
        login folder may change; without it by the folder.

        Args:
            settings: client, login and limits.
            folder: private folder of this conversation.
            wall: Unix time, for what must hold across a restart.
            steady: monotonic time, for the pause between two reads.
            account: what names the account for good: its ID, or its label when it has none.
            trusted: whether `wall` can be believed now; else no silence is long.

        Raises:
            StoreError: a file of the folder is broken.
            ValueError: the session belongs to another account than `settings` names.
        """
        self.settings = settings
        self.folder = private_folder(folder)
        self._wall, self._steady, self._trusted = wall, steady, trusted
        self.own: frozenset[int] = frozenset()
        """Numbers of the messages that the service wrote itself, set by the caller.

        While one of them was never handed over, it holds no turn: it may wait for days for the
        account, and nobody waits for its answer."""
        self._outbox = Outbox(folder / "messages")
        self._store = TranscriptStore(folder / "transcript.jsonl")
        self._session_file = folder / "session.json"
        self._loaded = steady()
        self._account = account
        self._handed_over: dict[str, float] = {}  # message ID -> steady time, of this process
        self.session = self._stored_session()
        self._looked_ended: tuple[transcript.TurnEnd, float] | None = None
        self._confirmed = False
        self._unread = 0  # failed looks for a message in a row

    @property
    def messages(self) -> list[Message]:
        """All messages, oldest first."""
        return list(self._outbox.messages)

    @property
    def open_messages(self) -> bool:
        """Whether a message is still to be sent or to be found."""
        return any(message.state in OPEN for message in self._outbox.messages)

    @property
    def entries(self) -> list[dict[str, Any]]:
        """All entries ever read, in the order in which they were first read."""
        return self._store.entries

    def forget(self) -> None:
        """Free the memory of the entries until they are asked for again."""
        self._store.forget()

    # ---- session ------------------------------------------------------------------------------

    def use_login(self, folder: Path) -> None:
        """Go on with the new login folder of the same account."""
        self.settings = dataclasses.replace(self.settings, config_dir=folder)

    def adopt(self, session: str) -> None:
        """Bind the conversation to an existing session, once.

        Raises:
            ValueError: not the form of a session ID, or another session is bound.
        """
        if not SESSION_ID.fullmatch(session) or self.session not in (None, session):
            raise ValueError("not a usable session ID for this conversation")
        self._bind(session, None)

    def launch(self, order: LaunchOrder, folder: Path, *, repeat: bool = False) -> LaunchResult:
        """Create the session with `order` as its first message.

        The message is on disk before the client starts. A launch without a session ID may still
        have created one, so another attempt needs `repeat`; it carries the same marker.

        Raises:
            LaunchPendingError: a session exists, or may exist and `repeat` is not set.
            NotADirectoryError: `folder` does not exist.
            ValueError: the order cannot be passed on, or its text is not the first message.
        """
        launch_arguments(order)
        if not folder.is_dir():
            raise NotADirectoryError(errno.ENOTDIR, "the launch folder does not exist", str(folder))
        waiting = self._outbox.messages
        tried = bool(waiting) and waiting[0].state is not MessageState.STORED
        if self.session is not None or (tried and not repeat):
            raise LaunchPendingError("this conversation has a session or may have one")
        if waiting and waiting[0].text != order.text:
            raise ValueError("the text of the order is not the first message of this conversation")
        message = waiting[0] if waiting else self.queue(order.text)
        message = self._hand_over(message)
        text = marked(message.id, message.text)
        result = launch(self.settings, dataclasses.replace(order, text=text), folder)
        if result.session is not None:
            self._bind(result.session, message.id)
            self._outbox.change(message, state=MessageState.TAKEN)
        elif not result.may_exist and not tried:
            self._outbox.change(message, state=MessageState.STORED)
        return result

    def _bind(self, session: str, launched: str | None) -> None:
        """Store the session, its login folder and the message that the launch gave it."""
        login = str(self.settings.config_dir)
        data = {"session": session, "login": login, "launched": launched}
        data["account"] = self._account
        write_private(self._session_file, data)
        self.session = session

    def _stored_session(self) -> str | None:
        if not self._session_file.exists():
            return None
        try:
            data = json.loads(self._session_file.read_bytes())
            session, login, launched = data["session"], data["login"], data["launched"]
            account = data["account"]
        except (ValueError, TypeError, KeyError) as error:
            raise StoreError(f"{self._session_file.name} is broken") from error
        named = bool(account and self._account)
        same = account == self._account if named else login == str(self.settings.config_dir)
        if not same:
            raise ValueError("the session of this conversation belongs to another account")
        for message in self.messages:
            # The session exists, so the message that created it arrived.
            if message.id == launched and message.state is not MessageState.TAKEN:
                self._outbox.change(message, state=MessageState.TAKEN)
        return str(session)

    # ---- messages -----------------------------------------------------------------------------

    def queue(self, text: str, *, dropped: bool = False) -> Message:
        """Store a message; `deliver` sends it, unless it is `dropped` and only keeps its place.

        Raises:
            ValueError: the text is empty, too long, or holds a NUL byte.
        """
        size = len(marked("0" * 32, text).encode())
        if not text.strip() or "\0" in text or size > self.settings.message_max_bytes:
            limit = self.settings.message_max_bytes
            raise ValueError(f"a message needs text without NUL bytes and at most {limit} bytes")
        return self._outbox.add(text, MessageState.DROPPED if dropped else MessageState.STORED)

    def waiting(self, text: str) -> bool:
        """Whether a message with this text was never handed over and is still to be sent."""
        return any(m.state is MessageState.STORED and m.text == text for m in self.messages)

    def take_back(self, text: str) -> None:
        """Drop every message with this text that was never handed over."""
        for message in self.messages:
            if message.state is MessageState.STORED and message.text == text:
                self._outbox.change(message, state=MessageState.DROPPED)

    @property
    def only_own_waiting(self) -> bool:
        """Whether something is open, and all of it are own messages never handed over."""
        return self.open_messages and not self._others_open()

    def take_back_own(self) -> None:
        """Drop every own message that was never handed over."""
        for message in self.messages:
            if message.state is MessageState.STORED and message.number in self.own:
                self._outbox.change(message, state=MessageState.DROPPED)

    def _others_open(self) -> bool:
        return any(
            m.state is MessageState.SENDING
            or (m.state is MessageState.STORED and m.number not in self.own)
            for m in self.messages
        )

    def withdraw(self, *, wait: bool = False) -> float:
        """Close every open message, so that none is sent any more.

        A message that was never handed over is dropped. One of which nobody knows whether it
        arrived is looked for once more; without a trace it stays in doubt.

        Args:
            wait: leave a message alone while its client may still be running.

        Returns:
            Seconds until that client is gone for certain, 0 when everything is closed.
        """
        sending = [m for m in self._outbox.messages[1:] if m.state is MessageState.SENDING]
        left = max((self._limit_left(message) for message in sending), default=0.0)
        if wait and left > 0:
            return left
        if wait and sending:
            self.refresh()
        self._outbox.withdraw()
        for message in self.messages:
            seen = transcript.last_seen(self.entries, message.id) is not None
            if message.state is MessageState.DOUBT and seen:
                self._outbox.change(message, state=MessageState.TAKEN)
        return 0.0

    def deliver(self, note: str = "") -> Delivered:
        """Bring the oldest open message one step further; never sends one twice blindly.

        A message that was handed over before is sent again only when its client can no longer be
        running, a turn of the session ended after that, and the transcript, read to its end
        still later, does not hold the message.

        Args:
            note: goes out behind the text and is not stored; it may differ each time.
        """
        message = next((m for m in self._outbox.messages if m.state in OPEN), None)
        if message is None:
            return Delivered(Delivery.NOTHING)
        if self.session is None:
            return Delivered(Delivery.NO_SESSION, message)
        if message.state is MessageState.SENDING:
            found = self._look_for(message)
            if found is not None:
                return found
        try:
            # The time since the hand-over is that of the client, so the wait comes before it.
            with SLOTS.client(urgent=True):
                message = self._hand_over(message)
                text = marked(message.id, message.text + note)
                problem = send(self.settings, self.session, text)
        except NeverStartedError as error:
            message = self._outbox.change(message, state=MessageState.STORED)
            wait = self.settings.kill_grace
            return Delivered(Delivery.NOT_STARTED, message, wait, str(error))
        if problem is not None:
            wait = self._limit_left(message)
            return Delivered(Delivery.UNCONFIRMED, message, wait, problem)
        return Delivered(Delivery.TAKEN, self._outbox.change(message, state=MessageState.TAKEN))

    def resolve(self, message: str, *, arrived: bool) -> None:
        """Record the owner's word on the message with the ID `message` that is `UNCLEAR`.

        Raises:
            ValueError: the message is not in doubt, or its client may still be running.
        """
        known = next((m for m in self._outbox.messages if m.id == message), None)
        if known is None or known.state is not MessageState.SENDING or self._limit_left(known) > 0:
            raise ValueError("this message is not in doubt")
        state = MessageState.TAKEN if arrived else MessageState.STORED
        self._outbox.change(known, state=state)

    def _hand_over(self, message: Message) -> Message:
        """Store that the message is given to a client now."""
        changed = self._outbox.change(message, state=MessageState.SENDING, sent_at=self._wall())
        self._handed_over[message.id] = self._steady()
        return changed

    def _since(self, message: Message) -> float:
        """Seconds since the last hand-over, never less than this process measured itself."""
        if message.id in self._handed_over:
            return self._steady() - self._handed_over[message.id]
        return max(self._wall() - message.sent_at, self._steady() - self._loaded)

    def _limit_left(self, message: Message) -> float:
        """Seconds until the client of the last hand-over is gone for certain."""
        limit = self.settings.send_timeout + self.settings.kill_grace
        return max(0.0, limit - self._since(message))

    def find_sent(self) -> bool:
        """Look for the oldest open message if it was handed over, without sending anything.

        This costs nothing, so it needs no word of the account. A message that proved to be lost is
        only to be sent again, as `deliver` would do at once by the same proof.

        Returns:
            Whether it arrived.
        """
        message = next((m for m in self._outbox.messages if m.state in OPEN), None)
        if message is None or message.state is not MessageState.SENDING:
            return False
        found = self._look_for(message)
        if found is None:
            self._outbox.change(message, state=MessageState.STORED)
        return found is not None and found.kind is Delivery.TAKEN

    def _look_for(self, message: Message) -> Delivered | None:
        """What is known about a hand-over without an answer; None once it proved to be lost."""
        wait = self._limit_left(message)
        if wait > 0:
            return Delivered(Delivery.WAIT, message, wait)
        read = self.refresh()
        if transcript.last_seen(self.entries, message.id) is not None:
            changed = self._outbox.change(message, state=MessageState.TAKEN)
            return Delivered(Delivery.TAKEN, changed)
        if not read.complete:
            self._unread += 1
            many = self._unread >= self.settings.unreadable_reads
            if many and self._since(message) >= self.settings.arrival_timeout:
                detail = f"the transcript cannot be read: {read.detail}"
                return Delivered(Delivery.UNCLEAR, message, detail=detail)
            return Delivered(Delivery.UNREADABLE, message, detail=read.detail)
        return self._without_trace(message)

    def _without_trace(self, message: Message) -> Delivered | None:
        """What a complete transcript without the message proves; None: it never arrived."""
        if transcript.compacted_since(self.entries, message.sent_at - CLOCK_SKEW) is not None:
            return Delivered(Delivery.UNCLEAR, message, detail="the transcript was compacted")
        # Until then the client may have delivered it, by the clock of the service.
        gone = message.sent_at + self.settings.send_timeout + self.settings.kill_grace + CLOCK_SKEW
        if transcript.queue_emptied(self.entries, gone, self._wall() - CLOCK_SKEW):
            return None
        rest = self.settings.arrival_timeout - self._since(message)
        if rest > 0:
            detail = "it may wait in the queue of the session"
            return Delivered(Delivery.WAIT, message, min(rest, CLOCK_SKEW), detail)
        return Delivered(Delivery.UNCLEAR, message, detail="no turn ended since it was sent")

    # ---- transcript and turn ------------------------------------------------------------------

    def refresh(self) -> ReadResult:
        """Read the transcript for free and keep every new entry."""
        if self.session is None:
            return ReadResult(False, 0, "no session")
        before = len(self.entries)

        def keep(page: list[dict[str, Any]]) -> None:
            self._store.add(page)

        try:
            with SLOTS.client(urgent=False):
                read_transcript(self.settings, self.session, keep)
        except ReadError as error:
            return ReadResult(False, len(self.entries) - before, str(error))
        self._unread = 0
        self._settle()
        return ReadResult(True, len(self.entries) - before)

    def platform_tools(self) -> list[PlatformTool]:
        """The tools of the platform's own server that the session had or called, ever.

        Anything here means that the rule against that server does not hold (28 section 7.4).
        It rests on every entry read so far, also those of a read that failed later.
        """
        return platform_tools(self.entries)

    def turn(self) -> TurnReading:
        """The state of the turn after the last complete read."""
        start = self._turn_start()
        if start is None:
            return TurnReading(Turn.NOT_SEEN)
        text = transcript.last_text(self.entries, start)
        limit = transcript.limit_entry(self.entries, start)
        if limit is not None:
            since = time_of(limit)
            return TurnReading(Turn.WORKING, text, limited=True, limited_since=since)
        ended = self._ended()
        open_work = self._oldest_open(start)
        if ended is None:
            return TurnReading(Turn.WORKING, text, open_work, left=self._left_running(start))
        looked = self._looked_ended[0] if self._looked_ended is not None else None
        if self._confirmed and looked == ended:
            return TurnReading(Turn.ENDED, text, open_work)
        since = self._looked_ended[1] if self._looked_ended and looked == ended else self._steady()
        wait = max(0.0, since + self._pause(ended) - self._steady())
        return TurnReading(Turn.SETTLING, text, open_work, wait=wait)

    def _oldest_open(self, start: int) -> WaitsFor | None:
        """The background work that has been open for the longest time."""
        begin = transcript.turn_begin(self.entries, start)
        tasks = open_tasks(self.entries, begin, self.settings.silence, self._silence())
        if not tasks:
            return None
        since = tasks[0].since
        age = None if since is None else max(0.0, self._wall() - since)
        return WaitsFor(tasks[0].kind, since, age, tasks[0].given_up)

    def _left_running(self, start: int) -> tuple[str, ...]:
        """IDs of the commands and watches that alone hold the turn of a session that stopped."""
        if self.open_messages or self._silence() < _LEFT_AFTER:
            return ()
        begin = transcript.turn_begin(self.entries, start)
        tasks = open_tasks(self.entries, begin, self.settings.silence, self._silence())
        counting = [task for task in tasks if not task.given_up]
        if not {task.kind for task in counting} <= {"command", "watch"}:
            return ()
        ended = transcript.turn_end(self.entries, start, math.inf, self.settings.silence)
        if ended is None or not ended.answered:
            return ()
        ids = {one for task in counting for one in task.ids if _TASK.fullmatch(one)}
        return tuple(sorted(ids))

    def _turn_start(self) -> int | None:
        """Index after which the entries belong to the last message the service took."""
        taken = [m for m in self._outbox.messages if m.state is MessageState.TAKEN]
        if not taken:
            return None
        return self._place_of(taken[-1])

    def _place_of(self, message: Message) -> int | None:
        """Index after which the entries come after a message that the service took."""
        seen = transcript.last_seen(self.entries, message.id)
        if seen is not None or message.state is not MessageState.TAKEN:
            return seen
        # The service confirmed the message, so only a compaction can have dropped it, and
        # everything after that compaction comes after the message.
        return transcript.compacted_since(self.entries, message.sent_at + CLOCK_SKEW)

    def entries_since(self, number: int) -> list[dict[str, Any]]:
        """The entries after the message `number`; all for 0, none when it was not seen."""
        if number == 0:
            return self.entries
        messages = self._outbox.messages
        place = self._place_of(messages[number]) if number < len(messages) else None
        return [] if place is None else self.entries[place:]

    def _ended(self) -> transcript.TurnEnd | None:
        """What seems to end the turn; None while anything is open."""
        start = self._turn_start()
        if start is None or self._others_open():
            return None
        return transcript.turn_end(self.entries, start, self._silence(), self.settings.silence)

    def _silence(self) -> float:
        """Seconds since the last entry that names a time."""
        last = next((at for entry in reversed(self.entries) if (at := time_of(entry))), None)
        return 0.0 if last is None or not self._trusted() else self._wall() - last

    def _settle(self) -> None:
        """Compare the end this read shows with the one of the reads before it."""
        ended, now = self._ended(), self._steady()
        if ended is None:
            self._looked_ended, self._confirmed = None, False
        elif self._looked_ended is None or self._looked_ended[0] != ended:
            self._looked_ended, self._confirmed = (ended, now), False
        else:
            self._confirmed = now - self._looked_ended[1] >= self._pause(ended)

    def _pause(self, ended: transcript.TurnEnd) -> float:
        """Seconds between the two reads that prove this end."""
        return self.settings.turn_settle if ended.answered else self.settings.report_timeout
