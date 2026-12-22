# SPDX-License-Identifier: Apache-2.0
"""The adapter's own durable state: resolved callbacks and thread sessions (09 4.3, 4.9, 15).

Inbox, ``jti`` store and outbox are the SDK's files in the state directory; this module keeps
only what the Hermes side adds, in one SQLite file through the standard library:

* the callback IDs already resolved, so a redelivered interaction resolves nothing (AG-15),
  for `RESOLVED_RETENTION_SECONDS`;
* in the same table and for the same time, the triggering messages a run gave Hermes as a turn
  (``turn:<message ID>``), so a retried run is known as one (09 5.7, FIX-hermes-retry-turn);
* the Hermes session ID of each thread as Hermes last reported it (and its parent in a
  compression chain), so a new process still knows which threads hold a session (09 9.1),
  for `SESSION_RETENTION_SECONDS` after the thread's last turn;
* a digest of each answer the adapter took over for a run (thread and text, SHA-256), so a
  reply Hermes' delivery ledger sends again after a failure or a restart is recognised and not
  posted a second time (09 17.3, HERMES-E2E-REAL-SERVER).

No content is stored: no question, no answer text (only its digest), no label (BR-13, SEC-LOG-4
applied to the adapter); an open card lives only in the process. Every write is
committed before the Hermes callback or the send it guards (``synchronous = FULL``). The file is
created with mode ``0600`` in a directory the SDK requires to be closed to group and others.

Examples:
    >>> import asyncio, tempfile, pathlib
    >>> async def demo() -> bool:
    ...     store = CallbackStore(pathlib.Path(tempfile.mkdtemp()) / "hermes.sqlite3")
    ...     first = await store.claim("cl:a:0")
    ...     second = await store.claim("cl:a:0")
    ...     await store.close()
    ...     return first and not second
    >>> asyncio.run(demo())
    True
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import sqlite3
import time
from pathlib import Path
from typing import Any
from uuid import UUID

__all__ = [
    "ANSWER_RETENTION_SECONDS",
    "RESOLVED_RETENTION_SECONDS",
    "SESSION_RETENTION_SECONDS",
    "CallbackStore",
    "answer_digest",
]

ANSWER_RETENTION_SECONDS = 8 * 24 * 60 * 60
"""How long an answer digest is kept: longer than Hermes keeps a delivery obligation."""

RESOLVED_RETENTION_SECONDS = 30 * 24 * 60 * 60
"""How long a resolved callback ID is kept: far longer than Hermes waits for the answer of a
card (its clarify, approval and confirmation waits), after which a resolve changes nothing."""

SESSION_RETENTION_SECONDS = 365 * 24 * 60 * 60
"""How long the Hermes session of a thread without a turn is kept: a thread idle for longer is
treated like one without a session (the next run's session mode decides as for a new thread)."""

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS resolved (callback_id TEXT PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS sessions (thread_id TEXT PRIMARY KEY, session_id TEXT NOT NULL,"
    " parent_id TEXT)",
    "CREATE TABLE IF NOT EXISTS answers (digest TEXT PRIMARY KEY, at REAL NOT NULL)",
)
# Tables of a file written before the retention (AUD-PKG-Q20/3): each gets the column
# ``at`` (wall time of the last write); older rows count as written when the file is opened.
_STAMPED = {
    "resolved": (
        "ALTER TABLE resolved ADD COLUMN at REAL",
        "UPDATE resolved SET at = ? WHERE at IS NULL",
    ),
    "sessions": (
        "ALTER TABLE sessions ADD COLUMN at REAL",
        "UPDATE sessions SET at = ? WHERE at IS NULL",
    ),
}


def answer_digest(thread_id: UUID, text: str) -> str:
    """The digest of an answer in a thread (never the text itself).

    Examples:
        >>> len(answer_digest(UUID(int=1), "Done."))
        64
    """
    return hashlib.sha256(f"{thread_id}\n{text}".encode()).hexdigest()


class CallbackStore:
    """Resolved callback IDs, thread sessions and answer digests in one SQLite file.

    Args:
        path: The file, normally ``<state dir>/hermes.sqlite3``.
    """

    def __init__(self, path: Path) -> None:
        """Open (and create) the file."""
        self.path = path
        if not path.exists():
            fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
            os.close(fd)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.execute("PRAGMA synchronous = FULL")
        for statement in _SCHEMA:
            self._conn.execute(statement)
        for table, (add, stamp) in _STAMPED.items():
            columns = {
                row[0]
                for row in self._conn.execute("SELECT name FROM pragma_table_info(?)", (table,))
            }
            if "at" not in columns:
                self._conn.execute(add)
            self._conn.execute(stamp, (time.time(),))
        self._lock = asyncio.Lock()

    async def _run(self, fn: Any) -> Any:
        async with self._lock:
            return await asyncio.to_thread(fn, self._conn)

    async def claim(self, callback_id: str, now: float | None = None) -> bool:
        """Record a callback as resolved; only the first claim wins.

        IDs older than `RESOLVED_RETENTION_SECONDS` are dropped in the same write.

        Args:
            callback_id: The component's ``custom_id``.
            now: The wall time in seconds (tests).

        Returns:
            True for the first claim, False when it was resolved before.
        """
        at = time.time() if now is None else now

        def fn(conn: sqlite3.Connection) -> bool:
            conn.execute("DELETE FROM resolved WHERE at < ?", (at - RESOLVED_RETENTION_SECONDS,))
            cursor = conn.execute(
                "INSERT OR IGNORE INTO resolved (callback_id, at) VALUES (?, ?)", (callback_id, at)
            )
            return cursor.rowcount == 1

        return bool(await self._run(fn))

    async def put_session(
        self, thread_id: UUID, session_id: str, parent_id: str | None, now: float | None = None
    ) -> list[UUID]:
        """Record the Hermes session of a thread; drop sessions past the retention.

        Args:
            thread_id: The thread.
            session_id: Hermes' session ID.
            parent_id: The parent session in a compression chain, if any.
            now: The wall time in seconds (tests).

        Returns:
            The threads whose session was dropped because its last write is older than
            `SESSION_RETENTION_SECONDS`.
        """
        at = time.time() if now is None else now

        def fn(conn: sqlite3.Connection) -> list[UUID]:
            conn.execute(
                "INSERT OR REPLACE INTO sessions (thread_id, session_id, parent_id, at)"
                " VALUES (?, ?, ?, ?)",
                (str(thread_id), session_id, parent_id, at),
            )
            return _drop_sessions(conn, at)

        dropped: list[UUID] = await self._run(fn)
        return dropped

    async def sessions(self, now: float | None = None) -> dict[UUID, tuple[str, str | None]]:
        """Every recorded thread session within `SESSION_RETENTION_SECONDS`; older ones go.

        Args:
            now: The wall time in seconds (tests).

        Returns:
            Thread to (session ID, parent ID).
        """
        at = time.time() if now is None else now

        def fn(conn: sqlite3.Connection) -> list[tuple[str, str, str | None]]:
            _drop_sessions(conn, at)
            rows = conn.execute("SELECT thread_id, session_id, parent_id FROM sessions").fetchall()
            return [(str(a), str(b), None if c is None else str(c)) for a, b, c in rows]

        rows = await self._run(fn)
        return {UUID(t): (sid, parent) for t, sid, parent in rows}

    async def put_answer(self, thread_id: UUID, text: str, now: float | None = None) -> None:
        """Record that the adapter took ``text`` over as an answer in the thread.

        Digests older than `ANSWER_RETENTION_SECONDS` are dropped in the same write.

        Args:
            thread_id: The run's thread.
            text: The answer as Hermes sent it.
            now: The wall time in seconds (tests).
        """
        at = time.time() if now is None else now
        digest = answer_digest(thread_id, text)

        def fn(conn: sqlite3.Connection) -> None:
            conn.execute("INSERT OR REPLACE INTO answers (digest, at) VALUES (?, ?)", (digest, at))
            conn.execute("DELETE FROM answers WHERE at < ?", (at - ANSWER_RETENTION_SECONDS,))

        await self._run(fn)

    async def answered(self, thread_id: UUID, text: str) -> bool:
        """Tell whether ``text`` was taken over as an answer in the thread.

        Args:
            thread_id: The thread.
            text: The text without Hermes' recovery notice.

        Returns:
            True when recorded by `put_answer`.
        """
        digest = answer_digest(thread_id, text)

        def fn(conn: sqlite3.Connection) -> bool:
            row = conn.execute("SELECT 1 FROM answers WHERE digest = ?", (digest,)).fetchone()
            return row is not None

        return bool(await self._run(fn))

    async def close(self) -> None:
        """Close the file."""
        async with self._lock:
            self._conn.close()


def _drop_sessions(conn: sqlite3.Connection, now: float) -> list[UUID]:
    """Delete the sessions whose last write is older than the retention; return their threads."""
    cutoff = now - SESSION_RETENTION_SECONDS
    rows = conn.execute("SELECT thread_id FROM sessions WHERE at < ?", (cutoff,)).fetchall()
    conn.execute("DELETE FROM sessions WHERE at < ?", (cutoff,))
    return [UUID(str(row[0])) for row in rows]
