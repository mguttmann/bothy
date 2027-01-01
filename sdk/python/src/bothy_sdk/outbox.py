# SPDX-License-Identifier: Apache-2.0
"""Outbox for replies and other writes that must never go out twice or get lost.

A reply gets its ``client_msg_id`` (UUIDv7) stored before the first send, and every retry sends
the same ID, so the server answers a repeat with the original (docs/spec/04-sync-protocol.md
13.2, 06 7). Other writes (`Outbox.call`) get an ``Idempotency-Key`` stored the same way. Entries
leave in order per thread (FIFO), threads in parallel. Transient failures use the retry policy of
the client; after the last attempt the entry stays pending and goes out again with the same ID:
from `Outbox.flush` (the adapter calls it at its start and after every ``ready``), from the next
send in its thread, and from the outbox's own deliverer (`Outbox.start`, the adapter starts it
in `bothy_sdk.adapter.Adapter.run`), which flushes `DELIVER_RETRY_FIRST` seconds after a
delivery left an entry pending, doubling the wait up to `DELIVER_RETRY_CAP` and starting over at
`DELIVER_RETRY_FIRST` once an entry was sent; it needs no ``ready``, so a polling adapter sends a
pending reply without a restart. ``400``, ``404``, ``409``, ``410``, ``413`` and ``422`` mark it
failed with its problem code; so does an age above ``max_age`` (code ``outbox_expired``), which
also ends an entry that ``401`` or ``403`` keeps pending. A failed entry stays visible in
`Outbox.failed` and `on_failed` is called; nothing is dropped silently (04 13.2 point 5).
`Outbox.discard` removes an entry in any state on purpose.

`Outbox.send_message` returns one of three states and never raises once the entry is stored:
``sent`` (with the created message), ``failed`` (with the problem of the refusal) or
``pending`` (stored, goes out later by itself with the same ``client_msg_id``).

The store is exchangeable: `SqliteOutboxStore` (``outbox.sqlite3`` in the adapter's state
directory, mode ``0600``) or `MemoryOutboxStore`.

Examples:
    >>> import asyncio
    >>> store = MemoryOutboxStore()
    >>> asyncio.run(store.pending()) == []
    True
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import json
import logging
import os
import sqlite3
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

import httpx

from bothy_sdk._store import Db
from bothy_sdk.auth import Secret
from bothy_sdk.client import Client
from bothy_sdk.clock import Clock
from bothy_sdk.errors import InvocationTokenInvalid, ProblemError, RequestInProgress
from bothy_sdk.generated import models
from bothy_sdk.generated.api.messages import create_message
from bothy_sdk.generated.models import ComponentCreate, Message, MessageCreate, MessageCreateKind
from bothy_sdk.ids import uuid7

__all__ = [
    "DELIVER_RETRY_CAP",
    "DELIVER_RETRY_FIRST",
    "EXPIRED",
    "MAX_AGE",
    "PERMANENT_STATUSES",
    "MemoryOutboxStore",
    "Outbox",
    "OutboxEntry",
    "OutboxState",
    "OutboxStore",
    "SqliteOutboxStore",
]

_LOG = logging.getLogger("bothy_sdk")

PERMANENT_STATUSES = frozenset({400, 404, 409, 410, 413, 422})
"""Statuses that mark an entry failed instead of retrying it later."""

MAX_AGE = 86400.0
"""Default largest age in seconds of a pending entry (24 h); an older one fails with `EXPIRED`."""

EXPIRED = "outbox_expired"
"""The problem code of an entry that stayed pending longer than ``max_age``."""

DELIVER_RETRY_FIRST = 5.0
"""Seconds the deliverer waits after a delivery left an entry pending."""

DELIVER_RETRY_CAP = 300.0
"""The deliverer's largest wait in seconds; each round that sends nothing doubles the wait."""

_FORBIDDEN = 403
_MESSAGE = "message"
_CALL = "call"
_RESULT_OF = "result_of_run_id"


class OutboxState(StrEnum):
    """State of an outbox entry."""

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


@dataclass(frozen=True)
class OutboxEntry:
    """One stored write.

    Attributes:
        entry_id: The order of the entry (ascending per store).
        thread_id: The thread whose order it keeps (FIFO).
        kind: ``message`` (a reply) or ``call`` (another write).
        key: The ``client_msg_id`` of a reply or the ``Idempotency-Key`` of a call.
        payload: The stored request (``MessageCreate`` as a dict, or the operation and its
            arguments).
        state: Pending, sent or failed.
        problem_code: The problem code of a failed entry.
        run_id: The run whose binding the write goes out under (07 SR9): the run passed by the
            caller or, when none was passed, the run the client was bound to when the entry was
            stored; ``None`` for a write made outside any run.
        created: The message a reply created, on the entry `send_message` returns after a
            successful send (its ``id``, ``version`` and ``components`` serve a later
            ``updateMessage`` or ``updateComponent``); not stored, ``None`` otherwise.
        problem: The problem the server answered now, on the entry a send returns: the refusal
            of a failed entry (its ``reason`` and ``errors`` let a caller decide on a fallback),
            or what keeps a pending one, also when an earlier entry of the thread got it; not
            stored, ``None`` otherwise (for a pending entry: no answer came).
        created_at: When the entry was stored, in seconds since the epoch (wall time of the
            outbox's clock); its age decides `EXPIRED`. ``None`` never expires.
    """

    entry_id: int
    thread_id: UUID
    kind: str
    key: str
    payload: Mapping[str, Any]
    state: OutboxState = OutboxState.PENDING
    problem_code: str | None = None
    run_id: UUID | None = None
    created: Message | None = None
    problem: ProblemError | None = None
    created_at: float | None = None

    @property
    def message_id(self) -> UUID | None:
        """The ID of the created message, if this entry carries one."""
        return self.created.id if self.created is not None else None

    @property
    def message_version(self) -> int | None:
        """The version of the created message, if this entry carries one."""
        return self.created.version if self.created is not None else None


class OutboxStore(Protocol):
    """Durable storage of outbox entries."""

    async def add(self, entry: OutboxEntry) -> OutboxEntry:
        """Store a new entry durably and return it with its ``entry_id``."""
        ...

    async def pending(self) -> list[OutboxEntry]:
        """Return every pending entry in ``entry_id`` order."""
        ...

    async def mark(self, entry_id: int, state: OutboxState, problem_code: str | None) -> None:
        """Change the state of an entry."""
        ...

    async def failed(self) -> list[OutboxEntry]:
        """Return every failed entry in ``entry_id`` order."""
        ...

    async def by_key(self, key: str) -> OutboxEntry | None:
        """Return the entry with ``key`` in any state, or ``None``."""
        ...

    async def discard(self, entry_id: int) -> bool:
        """Remove the entry in any state; return whether it existed."""
        ...

    async def close(self) -> None:
        """Release the storage."""
        ...


class MemoryOutboxStore:
    """An outbox store in memory (tests; not durable)."""

    def __init__(self) -> None:
        """Create an empty store."""
        self._entries: dict[int, OutboxEntry] = {}
        self._next = 1

    async def add(self, entry: OutboxEntry) -> OutboxEntry:
        """Store ``entry`` with the next ``entry_id``."""
        stored = replace(entry, entry_id=self._next)
        self._entries[self._next] = stored
        self._next += 1
        return stored

    async def pending(self) -> list[OutboxEntry]:
        """Return the pending entries in order."""
        return [e for e in self._entries.values() if e.state is OutboxState.PENDING]

    async def mark(self, entry_id: int, state: OutboxState, problem_code: str | None) -> None:
        """Change the state of an entry (a discarded one stays discarded)."""
        entry = self._entries.get(entry_id)
        if entry is not None:
            self._entries[entry_id] = replace(entry, state=state, problem_code=problem_code)

    async def failed(self) -> list[OutboxEntry]:
        """Return the failed entries in order."""
        return [e for e in self._entries.values() if e.state is OutboxState.FAILED]

    async def by_key(self, key: str) -> OutboxEntry | None:
        """Return the entry with ``key``, or ``None``."""
        return next((e for e in self._entries.values() if e.key == key), None)

    async def discard(self, entry_id: int) -> bool:
        """Remove the entry; return whether it existed."""
        return self._entries.pop(entry_id, None) is not None

    async def close(self) -> None:
        """Nothing to release."""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    key TEXT NOT NULL UNIQUE,
    payload TEXT NOT NULL,
    state TEXT NOT NULL,
    problem_code TEXT,
    run_id TEXT,
    created_at REAL
)
"""


def _migrate(c: sqlite3.Connection) -> None:
    """Create the table; give a store of an older SDK the column ``created_at``.

    An entry stored before the column existed counts as stored at the migration, so it expires
    ``max_age`` after the upgrade instead of at once.
    """
    c.execute(_SCHEMA)
    columns = {row[1] for row in c.execute("PRAGMA table_info(outbox)").fetchall()}
    if "created_at" not in columns:
        c.execute("ALTER TABLE outbox ADD COLUMN created_at REAL")
        c.execute("UPDATE outbox SET created_at = ? WHERE created_at IS NULL", (time.time(),))


def _row(row: Sequence[Any]) -> OutboxEntry:
    return OutboxEntry(
        entry_id=int(row[0]),
        thread_id=UUID(row[1]),
        kind=str(row[2]),
        key=str(row[3]),
        payload=json.loads(row[4]),
        state=OutboxState(row[5]),
        problem_code=row[6],
        run_id=UUID(row[7]) if row[7] else None,
        created_at=float(row[8]) if row[8] is not None else None,
    )


_COLUMNS = "entry_id, thread_id, kind, key, payload, state, problem_code, run_id, created_at"


class SqliteOutboxStore:
    """The durable outbox store: a SQLite file of mode ``0600`` (``synchronous = FULL``).

    Args:
        path: The database file, usually ``<state_dir>/outbox.sqlite3``.
    """

    def __init__(self, path: str | os.PathLike[str]) -> None:
        """Open or create the store."""
        self._db = Db(path)
        self._ready = False

    async def _init(self) -> None:
        if not self._ready:
            await self._db.run(_migrate)
            self._ready = True

    async def add(self, entry: OutboxEntry) -> OutboxEntry:
        """Store ``entry`` durably and return it with its ``entry_id``."""
        await self._init()

        def insert(c: sqlite3.Connection) -> int:
            cur = c.execute(
                "INSERT INTO outbox"
                " (thread_id, kind, key, payload, state, problem_code, run_id, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(entry.thread_id),
                    entry.kind,
                    entry.key,
                    json.dumps(entry.payload, separators=(",", ":")),
                    entry.state.value,
                    entry.problem_code,
                    str(entry.run_id) if entry.run_id else None,
                    entry.created_at,
                ),
            )
            return int(cur.lastrowid or 0)

        return replace(entry, entry_id=await self._db.run(insert))

    async def _select(self, state: OutboxState) -> list[OutboxEntry]:
        await self._init()
        rows = await self._db.run(
            lambda c: c.execute(
                f"SELECT {_COLUMNS} FROM outbox WHERE state = ? ORDER BY entry_id",  # noqa: S608 - constant columns  # nosec B608
                (state.value,),
            ).fetchall()
        )
        return [_row(r) for r in rows]

    async def pending(self) -> list[OutboxEntry]:
        """Return the pending entries in order."""
        return await self._select(OutboxState.PENDING)

    async def failed(self) -> list[OutboxEntry]:
        """Return the failed entries in order."""
        return await self._select(OutboxState.FAILED)

    async def by_key(self, key: str) -> OutboxEntry | None:
        """Return the entry with ``key``, or ``None``."""
        await self._init()
        row = await self._db.run(
            lambda c: c.execute(
                f"SELECT {_COLUMNS} FROM outbox WHERE key = ?",  # noqa: S608 - constant columns  # nosec B608
                (key,),
            ).fetchone()
        )
        return _row(row) if row is not None else None

    async def mark(self, entry_id: int, state: OutboxState, problem_code: str | None) -> None:
        """Change the state of an entry."""
        await self._init()
        await self._db.run(
            lambda c: c.execute(
                "UPDATE outbox SET state = ?, problem_code = ? WHERE entry_id = ?",
                (state.value, problem_code, entry_id),
            )
        )

    async def discard(self, entry_id: int) -> bool:
        """Remove the entry; return whether it existed."""
        await self._init()
        removed = await self._db.run(
            lambda c: c.execute("DELETE FROM outbox WHERE entry_id = ?", (entry_id,)).rowcount
        )
        return bool(removed)

    async def close(self) -> None:
        """Close the database."""
        await self._db.close()


def _encode_arg(value: Any) -> Any:
    if isinstance(value, UUID):
        return {"$uuid": str(value)}
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return {"$model": type(value).__name__, "data": to_dict()}
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    raise TypeError(f"outbox cannot store an argument of type {type(value).__name__}")


def _decode_arg(value: Any) -> Any:
    if isinstance(value, dict) and "$uuid" in value:
        return UUID(value["$uuid"])
    if isinstance(value, dict) and "$model" in value:
        return getattr(models, value["$model"]).from_dict(value["data"])
    return value


def _permanent(entry: OutboxEntry, error: ProblemError) -> bool:
    """Whether a refusal marks an entry failed instead of leaving it pending."""
    if isinstance(error, RequestInProgress):
        return False
    if error.status in PERMANENT_STATUSES:
        return True
    # A reply with attachments refused with 403 (the owner's switch, a missing capability) is
    # answered by its caller without them (M3-12); it must never go out again later.
    attached = entry.kind == _MESSAGE and bool(entry.payload.get("attachment_file_ids"))
    return attached and error.status == _FORBIDDEN


def _without_run(entry: OutboxEntry) -> OutboxEntry | None:
    """A result of an ended run as a message of no run, ``None`` for every other entry.

    The key stays, so the server answers with the original if it took the message before.
    """
    if entry.kind != _MESSAGE or _RESULT_OF not in entry.payload:
        return None
    payload = {k: v for k, v in entry.payload.items() if k != _RESULT_OF}
    return replace(entry, payload=payload, run_id=None)


class Outbox:
    """Sends replies and writes in order per thread and never twice.

    Args:
        client: The REST client.
        store: The storage (default `MemoryOutboxStore`).
        on_failed: Called with every entry that failed permanently.
        token_for: Returns the newest invocation token of a run. With it, an entry of a run goes
            out bound to that run (07 SR9) whenever it is sent, also from a later `flush`, and
            an entry of a run without a known token fails instead of going out unbound.
        max_age: Largest age in seconds of a pending entry; an older one fails with `EXPIRED`
            instead of being sent (default `MAX_AGE`).
        clock: The time source of the age and of the deliverer's waits (default the client's).
    """

    def __init__(  # noqa: PLR0913 - every input of the outbox is explicit
        self,
        client: Client,
        store: OutboxStore | None = None,
        *,
        on_failed: Callable[[OutboxEntry], Awaitable[None] | None] | None = None,
        token_for: Callable[[UUID], Awaitable[Secret | None]] | None = None,
        max_age: float = MAX_AGE,
        clock: Clock | None = None,
    ) -> None:
        """Create the outbox; see the class docstring."""
        self.client = client
        self.store: OutboxStore = store or MemoryOutboxStore()
        self.on_failed = on_failed
        self.token_for = token_for
        self.max_age = max_age
        self.clock: Clock = clock or client.clock
        self._locks: dict[UUID, asyncio.Lock] = {}
        self._left_pending = asyncio.Event()
        self._sent_since_round = False
        self._deliverer: asyncio.Task[None] | None = None

    def start(self) -> None:
        """Start the deliverer, which flushes pending entries without waiting for ``ready``.

        The first flush runs `DELIVER_RETRY_FIRST` seconds after a delivery left an entry
        pending; every round that sends nothing doubles the wait up to `DELIVER_RETRY_CAP`, and
        a sent entry starts it over. Calling it again while it runs changes nothing.
        """
        if self._deliverer is None or self._deliverer.done():
            self._deliverer = asyncio.ensure_future(self._deliver())

    async def stop(self) -> None:
        """Stop the deliverer and wait until it ended; pending entries stay stored.

        Nothing stays armed: a later `start` waits for the next delivery that leaves an entry
        pending.
        """
        task, self._deliverer = self._deliverer, None
        self._left_pending.clear()
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _deliver(self) -> None:
        wait = DELIVER_RETRY_FIRST
        while True:
            await self._left_pending.wait()
            self._left_pending.clear()
            await self.clock.sleep(wait)
            self._sent_since_round = False
            try:
                await self.flush()
                left = bool(await self.store.pending())
            except Exception:  # the deliverer must outlive a failing store or callback
                _LOG.exception("outbox deliverer round failed")
                left = True
            if self._sent_since_round or not left:
                wait = DELIVER_RETRY_FIRST
            else:
                wait = min(wait * 2, DELIVER_RETRY_CAP)
            if left:
                self._left_pending.set()

    async def discard(self, entry_id: int) -> bool:
        """Remove an entry in any state from the store; it is never sent (again).

        Args:
            entry_id: The entry.

        Returns:
            Whether the entry existed.
        """
        return await self.store.discard(entry_id)

    def _lock(self, thread_id: UUID) -> asyncio.Lock:
        return self._locks.setdefault(thread_id, asyncio.Lock())

    async def send_message(  # noqa: PLR0913 - the members of a reply
        self,
        thread_id: UUID,
        content_md: str,
        *,
        run_id: UUID | None = None,
        reply_to_message_id: UUID | None = None,
        kind: str = "text",
        components: Sequence[ComponentCreate] = (),
        client_msg_id: UUID | None = None,
        attachment_file_ids: Sequence[UUID] = (),
        result_of_run_id: UUID | None = None,
    ) -> OutboxEntry:
        """Store a reply with a new ``client_msg_id`` and send it (``createMessage``).

        A caller that stored a ``client_msg_id`` of its own before (a runner that may die
        between storing and sending, M2-35 D-M2-35-28) passes it: an entry with that key
        already in the store is not added again, it is sent again while pending and returned
        as it is otherwise; the server answers a repeat with the original (04 13.2).

        Args:
            thread_id: The thread.
            content_md: The Markdown text.
            run_id: The run the reply belongs to (inside a run the adapter passes it).
            reply_to_message_id: The message it answers, if any.
            kind: ``text`` or ``card`` (a message with components).
            components: The components of a card.
            client_msg_id: The reply's UUIDv7, when the caller stored one; a new one otherwise.
            attachment_file_ids: Completed uploads of the caller to attach, in display order
                (12 10). A reply with attachments that the server refuses with ``403`` (for
                example ``feature_disabled`` or ``forbidden``) fails at once instead of staying
                pending: sent again later, it would add a second answer next to the caller's
                fallback without the attachments.
            result_of_run_id: The ended run whose result this message brings (09 4.7). It goes
                out with the token of that run; when the token is missing or the server refuses
                the message with it, the same message goes out as one of no run, never twice.

        Returns:
            The entry after the send attempt: ``sent`` (with `OutboxEntry.created`),
            ``failed`` (with `OutboxEntry.problem` when the server refused it now) or
            ``pending`` (stored; it goes out later with the same ``client_msg_id``; with
            `OutboxEntry.problem` when the server answered one now). Once the entry is stored,
            no error is raised.
        """
        if client_msg_id is not None:
            existing = await self.store.by_key(str(client_msg_id))
            if existing is not None:
                if existing.state is OutboxState.PENDING:
                    return await self._first_send(existing)
                return existing
        body = MessageCreate(
            client_msg_id=client_msg_id or uuid7(),
            kind=MessageCreateKind(kind),
            content_md=content_md,
        )
        if run_id is not None:
            body.run_id = run_id
        if reply_to_message_id is not None:
            body.reply_to_message_id = reply_to_message_id
        if components:
            body.components = list(components)
        if attachment_file_ids:
            body.attachment_file_ids = list(attachment_file_ids)
        if result_of_run_id is not None:
            body.result_of_run_id = result_of_run_id
        entry = OutboxEntry(
            entry_id=0,
            thread_id=thread_id,
            kind=_MESSAGE,
            key=str(body.client_msg_id),
            payload=body.to_dict(),
            # Every write made inside a run goes out under that run's binding (09 4.7, 07 SR9),
            # also one into another thread that is not the run's reply.
            run_id=run_id or result_of_run_id or self.client.bound_run,
            created_at=self._now(),
        )
        stored = await self.store.add(entry)
        return await self._first_send(stored)

    async def call(
        self,
        operation: Callable[..., Awaitable[Any]],
        /,
        *,
        thread_id: UUID,
        run_id: UUID | None = None,
        **kwargs: Any,
    ) -> OutboxEntry:
        """Store a write with a new ``Idempotency-Key`` and send it.

        Args:
            operation: A generated ``asyncio_detailed`` function.
            thread_id: The thread whose order the write keeps.
            run_id: The run it belongs to, if any.
            **kwargs: Its arguments (UUIDs, generated models and plain values).

        Returns:
            The entry after the send attempt.
        """
        payload = {
            "operation": f"{operation.__module__}:{operation.__name__}",
            "kwargs": {k: _encode_arg(v) for k, v in kwargs.items()},
        }
        entry = OutboxEntry(
            entry_id=0,
            thread_id=thread_id,
            kind=_CALL,
            key=str(uuid7()),
            payload=payload,
            run_id=run_id or self.client.bound_run,
            created_at=self._now(),
        )
        stored = await self.store.add(entry)
        return await self._first_send(stored)

    def _now(self) -> float:
        return self.clock.now().timestamp()

    async def _first_send(self, stored: OutboxEntry) -> OutboxEntry:
        """Send a stored entry; any error leaves it pending for a later delivery."""
        try:
            return await self._drain(stored.thread_id, until=stored) or stored
        except Exception:  # stored means accepted: the deliverer sends it later
            _LOG.exception("outbox entry %d stays pending after an error", stored.entry_id)
            self._left_pending.set()
            return stored

    async def flush(self) -> None:
        """Send every pending entry again, in order per thread, threads in parallel."""
        threads = {e.thread_id for e in await self.store.pending()}
        await asyncio.gather(*(self._drain(t) for t in threads))

    async def failed(self) -> list[OutboxEntry]:
        """Return every entry that failed permanently.

        Returns:
            The failed entries in order.
        """
        return await self.store.failed()

    async def _drain(self, thread_id: UUID, until: OutboxEntry | None = None) -> OutboxEntry | None:
        """Send the pending entries of one thread in order; stop at the first transient error.

        Returns the state of ``until`` after the attempt (it stays pending when an earlier
        entry of the thread is still pending, and carries the problem of that one).
        """
        result = until
        async with self._lock(thread_id):
            pending = [e for e in await self.store.pending() if e.thread_id == thread_id]
            for entry in pending:
                if until is not None and entry.entry_id > until.entry_id:
                    break
                if await self.store.by_key(entry.key) is None:
                    continue  # discarded since the list was read
                if self._expired(entry):
                    sent = await self._fail(entry, EXPIRED)
                else:
                    sent = await self._send(entry)
                if until is not None and entry.entry_id == until.entry_id:
                    result = sent
                if sent.state is OutboxState.PENDING:
                    self._left_pending.set()
                    if result is not None:
                        result = replace(result, problem=sent.problem)
                    break
        return result

    def _expired(self, entry: OutboxEntry) -> bool:
        return entry.created_at is not None and self._now() - entry.created_at > self.max_age

    async def _binding(self, entry: OutboxEntry) -> contextlib.AbstractContextManager[None] | None:
        """The SR9 binding an entry is sent under; ``None`` when it must not be sent."""
        if entry.run_id is None:
            # Stored outside any run: never under the binding of whatever run is current now.
            return self.client.unbound()
        if self.token_for is None:
            return contextlib.nullcontext()
        token = await self.token_for(entry.run_id)
        if token is None:
            return None
        return self.client.bind_run(entry.run_id, token)

    async def _fail(
        self, entry: OutboxEntry, code: str, problem: ProblemError | None = None
    ) -> OutboxEntry:
        await self.store.mark(entry.entry_id, OutboxState.FAILED, code)
        failed = replace(entry, state=OutboxState.FAILED, problem_code=code, problem=problem)
        _LOG.warning("outbox entry %d failed code=%s", entry.entry_id, code)
        if self.on_failed is not None:
            try:
                result = self.on_failed(failed)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:  # the entry is failed either way; the thread goes on
                _LOG.exception("on_failed of outbox entry %d failed", entry.entry_id)
        return failed

    async def _send(  # noqa: PLR0911 - one exit per answer
        self, entry: OutboxEntry
    ) -> OutboxEntry:
        binding = await self._binding(entry)
        plain = _without_run(entry)
        if binding is None:
            if plain is not None:
                return await self._send_plain(plain)
            return await self._fail(entry, "run_token_unavailable")
        replaced = False
        try:
            with binding:
                try:
                    result = await self._call(entry)
                except InvocationTokenInvalid:
                    replaced = self.client.bound_token_refused is False
                    raise
        except InvocationTokenInvalid as exc:
            if exc.reason == "invalid" and entry.run_id is not None and replaced:
                # Refused with a token that was replaced meanwhile: out again with the current one.
                return await self._send(entry)
            if plain is not None:
                return await self._send_plain(plain)
            # invalid or run_inactive: the token of the run is no longer usable (07 SR9).
            return await self._fail(entry, exc.code, exc)
        except ProblemError as exc:
            # 409 request_in_progress: the original request with this key may still complete,
            # so the entry waits and goes out again with the same key (06 7).
            if plain is not None and (_permanent(entry, exc) or exc.status == _FORBIDDEN):
                return await self._send_plain(plain)
            if _permanent(entry, exc):
                return await self._fail(entry, exc.code, exc)
            _LOG.info("outbox entry %d stays pending code=%s", entry.entry_id, exc.code)
            return replace(entry, problem=exc)
        except httpx.TransportError as exc:
            _LOG.info("outbox entry %d stays pending: %s", entry.entry_id, type(exc).__name__)
            return entry
        await self.store.mark(entry.entry_id, OutboxState.SENT, None)
        self._sent_since_round = True
        created = result if isinstance(result, Message) else None
        return replace(entry, state=OutboxState.SENT, created=created)

    async def _send_plain(self, plain: OutboxEntry) -> OutboxEntry:
        _LOG.info("outbox entry %d goes out without the run of its result", plain.entry_id)
        return await self._send(plain)

    async def _call(self, entry: OutboxEntry) -> Any:
        if entry.kind == _MESSAGE:
            return await self.client.call(
                create_message.asyncio_detailed,
                thread_id=entry.thread_id,
                body=MessageCreate.from_dict(dict(entry.payload)),
            )
        module, _, name = str(entry.payload["operation"]).partition(":")
        operation = getattr(importlib.import_module(module), name)
        kwargs = {k: _decode_arg(v) for k, v in dict(entry.payload["kwargs"]).items()}
        with self.client.idempotency_key(entry.key):
            return await self.client.call(operation, **kwargs)
