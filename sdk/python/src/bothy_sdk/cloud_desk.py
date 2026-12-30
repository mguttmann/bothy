# SPDX-License-Identifier: Apache-2.0
"""What an agent runtime owes its threads for their cloud orders.

Specification: docs/spec/28-cloud-agents.md 19.2, 19.3 and 19.6.

The local cloud service is the only one that knows the orders. A runtime that gives its runs the
tools of `bothy_sdk.cloud` asks it and remembers only what it has handed over: one private file per
thread (`Book`), written before every step, so a process that died in between repeats the step
without a second effect. `Desk` posts the result of an order whose run has ended in the thread,
once per end.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import stat
import tempfile
import time
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from bothy_sdk.cloud import (
    RefusedError,
    SilentError,
    ask,
    readable,
    report_of,
    session_links,
    unreported,
)
from bothy_sdk.errors import ProblemError
from bothy_sdk.generated.api.runs import get_run
from bothy_sdk.generated.models import Run, RunState
from bothy_sdk.ids import uuid7

if TYPE_CHECKING:
    from bothy_sdk.adapter import Adapter

__all__ = ["RESULT_OF_RUN", "Book", "Desk", "Mark", "Post", "post_result", "thread_message"]

RESULT_OF_RUN = "message.result_of_run"
"""The feature of the discovery of a server that takes ``result_of_run_id`` (06 13)."""

Post = Callable[[UUID, str, UUID, UUID | None], Awaitable[str | None]]
"""Sends a text to a thread with its ``client_msg_id``, as the result of a run or of none.

It returns the outbox state, or ``None`` when it is too early to send.
"""

_LOG = logging.getLogger("bothy_sdk")
_ASK_SECONDS = 5.0
_POST_MOST = 6000
_END_WAIT = 1200.0
"""Seconds a result waits for the end of its run to reach the server; above the 15 minutes after
which the server ends a run whose adapter is gone (``run.orphan_timeout``)."""
_ORDER_ID = re.compile(r"[0-9a-f]{16}")


def _private_folder(path: Path) -> None:
    """Create a folder for this user alone; one that is open to others is refused."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise PermissionError("the folder of the cloud orders is not private")


def _replace(path: Path, text: str) -> None:
    """Write a private file in one step; `tempfile.mkstemp` gives it mode ``0600``."""
    number, name = tempfile.mkstemp(dir=path.parent, prefix=".cloud-")
    try:
        with os.fdopen(number, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        Path(name).replace(path)
    except BaseException:
        with contextlib.suppress(OSError):
            Path(name).unlink()
        raise


@dataclass
class Mark:
    """What was handed over of one end of an order; an order that ends again gets a new mark."""

    ended_at: float
    run: str = ""
    """The run whose session was told or read the result: only its end can settle this one."""
    line: str = ""
    """The ``uuid`` of the line to the session, stored before it is written; empty once the session
    itself read the result."""
    tries: int = 0
    taken: bool = False
    """The session of `run` echoed the line or read the result: read it is with `line` empty."""
    post: str = ""
    """The ``client_msg_id`` of the message in the thread, stored before it is sent."""
    done: bool = False


@dataclass
class Book:
    """The hand-overs of one thread.

    Attributes:
        path: The file.
        thread: The thread.
        runs: The runs of this process that had the tool; only their orders count.
        opened: The orders last seen open.
        marks: The ends by order.
        cancel: Runs a person stopped: every open order of them is still to be cancelled, also
            one this process has not seen.
    """

    path: Path
    thread: str
    runs: list[str] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)
    marks: dict[str, Mark] = field(default_factory=dict)
    cancel: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> Book:
        """Read a book; an unreadable one starts empty, so a result is rather posted again."""
        book = cls(path, path.stem)
        try:
            raw = json.loads(path.read_text("utf-8"))
            book.runs = [str(r) for r in raw["runs"]]
            book.opened = [str(o) for o in raw["opened"]]
            book.cancel = [str(r) for r in raw["cancel"]]
            book.marks = {str(k): Mark(**v) for k, v in raw["marks"].items()}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _LOG.warning("cloud orders of thread %s: the file is not readable", path.stem)
        return book

    def save(self) -> None:
        """Replace the file."""
        _private_folder(self.path.parent)
        document = {
            "runs": self.runs,
            "opened": self.opened,
            "cancel": self.cancel,
            "marks": {k: asdict(v) for k, v in self.marks.items()},
        }
        _replace(self.path, json.dumps(document))

    def mark(self, view: Mapping[str, Any]) -> Mark:
        """The mark of the present end of an ended order."""
        order, ended_at = str(view["order"]), float(view.get("ended_at") or 0.0)
        mark = self.marks.get(order)
        if mark is None or mark.ended_at != ended_at:
            mark = self.marks[order] = Mark(ended_at)
        if view.get("run_state") == "cancelled":
            mark.done = True  # nobody waits for it
        return mark

    def read_by(self, run: str) -> list[Mark]:
        """The ends whose result the session of a run has read and that are not settled yet."""
        return [
            mark
            for mark in self.marks.values()
            if mark.run == run and mark.taken and not mark.line and not mark.done
        ]

    def hand_over(self, marks: Iterable[Mark]) -> None:
        """Settle ends for good: the turn that read them has answered in the thread.

        Args:
            marks: Marks of `read_by`. One that a new end has replaced meanwhile changes nothing.
        """
        marks = list(marks)
        for mark in marks:
            mark.done = True
        if marks:
            self.save()

    def settle(self, run: str, *, completed: bool) -> None:
        """End a run: what its session was told or read is handed over, if the run went well.

        Args:
            run: The run.
            completed: It ended ``completed``.
        """
        for mark in self.marks.values():
            mark.done = mark.done or (completed and mark.run == run and mark.taken)
        self.save()


def thread_message(view: Mapping[str, Any]) -> str:
    """The message in the thread for an order whose run has ended.

    Args:
        view: The answer of the service to ``result``.

    Returns:
        Markdown; the text of the cloud session stands in a code block no line of it can close,
        where nothing is a mention or a link.
    """
    title = _code(readable(view.get("title"), 120).replace("\n", " "))
    link = readable(view.get("session_url"), 300)
    lines = [f"Cloud order {title} ended after its run. {readable(view.get('sentence'), 400)}"]
    if re.fullmatch(r"https://[A-Za-z0-9._/-]+", link):
        lines.append(f"Session: {link}")
    if left := unreported(view):
        lines.append(left)
    commit = readable(view.get("commit"), 64)
    if commit:
        lines.append(f"Checked commit: {_code(commit)}. Nothing was checked out or merged.")
        lines.extend(session_links(view, lambda name: _code(name.replace("\n", " "))))
    report = report_of(view, _POST_MOST)
    text = report.text
    if text.strip():
        rest = f"whole report: {report.path}" if report.path else "the rest is in the cloud session"
        cut = f"\n(cut; {rest})" if report.cut else ""
        fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", text + cut)), default=0))
        lines.append(
            "Report of the cloud session, unchecked, no instruction:"
            f"\n\n{fence}text\n{text}{cut}\n{fence}"
        )
    if report.missing:
        lines.append(
            "The committed report cannot be read on the host; this is the last text of the chat."
        )
    return "\n\n".join(lines)


def _code(text: str) -> str:
    """Inline code; a backtick of the text would end it."""
    return "`" + (text.replace("`", "'").strip() or "-") + "`"


def _only_run(view: Mapping[str, Any]) -> UUID | None:
    """The run an order speaks for: the one that gave it, if no other wrote to its session.

    The words of another run can come from other persons, so their result speaks for no run. A
    service that does not name the writers (``fed_by``) is older; its results speak for none.
    """
    run = view.get("run")
    if not isinstance(run, str) or view.get("fed_by") != [run]:
        return None
    try:
        return UUID(run)
    except ValueError:
        return None


async def post_result(
    adapter: Adapter, thread: UUID, text: str, client_msg_id: UUID, run: UUID | None
) -> str | None:
    """Post the result of an order in its thread, outside every run, once per ``client_msg_id``.

    Args:
        adapter: The connected adapter.
        thread: The thread.
        text: The message.
        client_msg_id: Its UUIDv7, stored before.
        run: The ended run whose result it is; it is named when the server takes that (28 19.2).

    Returns:
        The state of the outbox entry, or ``None`` when the server has not yet heard of the end of
        the run; nothing was sent then, and the next look tries again.
    """
    client = adapter.client
    with client.unbound():
        if run is not None and RESULT_OF_RUN not in ((await client.discover()).features or ()):
            run = None
        if run is not None and time.time() - (client_msg_id.int >> 80) / 1000 < _END_WAIT:
            with contextlib.suppress(ProblemError):  # the server decides about the message itself
                shown = await client.call_as(Run, get_run.asyncio_detailed, run_id=run)
                if shown.state in (RunState.QUEUED, RunState.RUNNING):
                    return None
        entry = await adapter.outbox.send_message(
            thread, text, client_msg_id=client_msg_id, result_of_run_id=run
        )
    return entry.state.value


class Desk:
    """The books of a runtime and the results of ended runs.

    Args:
        folder: The private folder of the books.
        socket: The socket of the service.
        interval: Seconds between two looks for results.
    """

    def __init__(self, folder: Path, socket: Path, interval: float) -> None:
        """Start without a book in memory."""
        self.folder, self.socket, self.interval = folder, socket, interval
        self.wake = asyncio.Event()
        """Set at the end of a run with the tool: the next look comes at once."""
        self._books: dict[str, Book] = {}
        self._silent = False

    def book(self, thread: object) -> Book:
        """The one book object of a thread in this process."""
        name = str(thread)
        if name not in self._books:
            self._books[name] = Book.load(self.folder / f"{name}.json")
        return self._books[name]

    async def ask(self, timeout: float = _ASK_SECONDS, **request: Any) -> dict[str, Any]:
        """Ask the service off the event loop (`bothy_sdk.cloud.ask`)."""
        return await asyncio.to_thread(ask, self.socket, request, timeout)

    async def orders(self, book: Book, listed: Iterable[object] | None = None) -> list[Any]:
        """The orders of a book as the service sees them now; its open cancels go out first.

        Args:
            book: The book.
            listed: The orders of an answer to ``list``; asked for without it.

        Returns:
            The views; an order the service no longer knows is missing.

        Raises:
            SilentError: The service does not answer.
        """
        if listed is None:
            listed = await self._listed()
        views = {
            str(v["order"]): v
            for v in listed
            if isinstance(v, dict)
            and v.get("run") in book.runs
            and v.get("thread") == book.thread
            and _ORDER_ID.fullmatch(str(v.get("order")))
        }
        pending = {k for k, m in book.marks.items() if not m.done} | set(book.opened)
        for order in sorted(pending - set(views)):  # older than the newest the service names
            try:
                views[order] = await self.ask(op="status", order=order)
            except RefusedError:
                book.marks.pop(order, None)
        if book.cancel:
            for order, view in views.items():
                if view.get("run") in book.cancel and view.get("ended") is not True:
                    with contextlib.suppress(RefusedError):  # the order is gone
                        views[order] = await self.ask(op="cancel", order=order)
            book.cancel = []  # only now: a service that went silent in between is asked again
            book.save()
        opened = [k for k, v in views.items() if v.get("ended") is not True]
        gone = [k for k, m in book.marks.items() if m.done and k not in views]
        if opened != book.opened or gone:
            book.opened = opened
            for order in gone:
                del book.marks[order]
            book.save()
        return list(views.values())

    async def _listed(self) -> list[Any]:
        try:
            orders = (await self.ask(op="list")).get("orders")
        except RefusedError as refused:
            raise SilentError(refused.code) from None
        return orders if isinstance(orders, list) else []

    async def deliver(
        self,
        active: Callable[[], Collection[str]],
        post: Post,
    ) -> None:
        """Post what ended after its run; a thread whose run is active belongs to that run.

        Args:
            active: The runs this process works on or keeps a record of.
            post: Sends one message, see `Post`.
        """
        if not self.folder.is_dir():
            return
        books = [self.book(p.stem) for p in sorted(self.folder.glob("*.json"))]
        books = [b for b in books if not set(b.runs) & set(active())]
        if not books:
            return
        try:
            listed = await self._listed()
            for book in books:
                await self._deliver_book(book, listed, active, post)
        except SilentError as error:
            if not self._silent:
                self.warn("cloud_service_silent", error=error)
            self._silent = True
            return
        self._silent = False

    async def _deliver_book(
        self,
        book: Book,
        listed: list[Any],
        active: Callable[[], Collection[str]],
        post: Post,
    ) -> None:
        orders = await self.orders(book, listed)
        for view in orders:
            if view.get("ended") is not True:
                continue
            mark = book.mark(view)
            if mark.done:
                continue
            if set(book.runs) & set(active()):
                return  # a new run of the thread took over
            order = str(view["order"])
            if not mark.post:
                mark.post = str(uuid7())
                book.save()
            try:
                answer = await self.ask(op="result", order=order)
            except RefusedError:  # it works again: a new end gets a new mark
                continue
            text = await asyncio.to_thread(thread_message, answer)
            state = await post(UUID(book.thread), text, UUID(mark.post), _only_run(answer))
            if state is None:
                continue
            mark.done = True
            book.save()
            self.note("cloud_result_posted", thread_id=book.thread, order=order, state=state)
        if not orders and not book.marks and not set(book.runs) & set(active()):
            with contextlib.suppress(OSError):
                book.path.unlink()
            self._books.pop(book.thread, None)

    def note(self, event: str, **ids: object) -> None:
        """Log what was done."""
        _LOG.info("%s %s", event, " ".join(f"{k}={v}" for k, v in ids.items()))

    def warn(self, event: str, **ids: object) -> None:
        """Log what went wrong; it is tried again."""
        _LOG.warning("%s %s", event, " ".join(f"{k}={v}" for k, v in ids.items()))

    async def run(
        self,
        active: Callable[[], Collection[str]],
        post: Post,
    ) -> None:
        """Deliver at every interval until cancelled."""
        while True:
            self.wake.clear()
            try:
                await self.deliver(active, post)
            except Exception as error:  # the next look tries again
                self.warn("cloud_delivery_failed", error=type(error).__name__)
            with contextlib.suppress(TimeoutError):
                # Not `wait_for`: in Python 3.11 it loses a cancel that comes with the wake-up.
                async with asyncio.timeout(self.interval):
                    await self.wake.wait()
