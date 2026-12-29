# SPDX-License-Identifier: Apache-2.0
"""The local copy of a transcript, kept as its entries are read (28-cloud-agents.md 5.5).

After a compaction the service returns only the rows it kept. The copy therefore never forgets a
row it once had: one JSON line per entry, only ever appended.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

__all__ = ["StoreError", "TranscriptStore", "private_folder", "write_private"]

Entry = dict[str, Any]


class StoreError(Exception):
    """A file of the service does not hold what the service wrote."""


def private_folder(folder: Path) -> Path:
    """Create `folder` for this user only and return it."""
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def write_private(path: Path, data: object) -> None:
    """Replace `path` by `data` as JSON, whole or not at all, and only for this user."""
    new = path.with_name(path.name + ".new")
    new.unlink(missing_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(new, flags, 0o600), "wb") as out:
        out.write(json.dumps(data, ensure_ascii=False).encode())
        out.flush()
        os.fsync(out.fileno())
    new.replace(path)
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


class TranscriptStore:
    """The entries of one session in the order in which they were first read."""

    def __init__(self, path: Path) -> None:
        """Load the copy; a last line that a crash cut off is dropped and read again.

        Raises:
            StoreError: another line is broken, or the file is a link.
        """
        if path.is_symlink():
            raise StoreError(f"{path.name} is a link")
        self._path = path
        self._entries: list[Entry] | None = None
        self._known: set[str] = set()
        self._load()

    @property
    def entries(self) -> list[Entry]:
        """All entries; read from the disk again after `forget`."""
        return self._load() if self._entries is None else self._entries

    def forget(self) -> None:
        """Free the memory until the entries are asked for again; they are all on disk."""
        self._entries, self._known = None, set()

    def _load(self) -> list[Entry]:
        path, entries, known = self._path, list[Entry](), set[str]()
        data = path.read_bytes() if path.exists() else b""
        whole = data[: data.rfind(b"\n") + 1]
        for number, line in enumerate(whole.splitlines(), start=1):
            try:
                entry = json.loads(line)
            except ValueError as error:
                raise StoreError(f"{path.name}: line {number} is broken") from error
            entries.append(entry)
            known.add(_key(entry))
        self._size = len(whole)
        self._entries, self._known = entries, known
        return entries

    def add(self, entries: Iterable[Entry]) -> int:
        """Append the entries that are not known yet and return their number.

        They count as known only once they are on disk: after a failed write the next read
        brings them again.

        Raises:
            OSError: they could not be written; file and memory are as before.
        """
        there = self.entries
        new: dict[str, Entry] = {}
        for entry in entries:
            key = _key(entry)
            if key not in self._known:
                new.setdefault(key, entry)
        if new:
            self._append("".join(json.dumps(entry) + "\n" for entry in new.values()).encode())
            self._known.update(new)
            there += new.values()
        return len(new)

    def _append(self, data: bytes) -> None:
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW
        out = os.open(self._path, flags, 0o600)
        try:
            # Also drops what a crash or an earlier failure left behind the last whole line.
            os.ftruncate(out, self._size)
            os.lseek(out, self._size, os.SEEK_SET)
            left = memoryview(data)
            while left:
                left = left[os.write(out, left) :]
            os.fsync(out)
        except BaseException:
            with contextlib.suppress(OSError):  # else the next call cuts it off
                os.ftruncate(out, self._size)
            raise
        finally:
            os.close(out)
        self._size += len(data)


def _key(entry: Entry) -> str:
    """The ID of the entry, or a digest of an entry without one."""
    name = entry.get("uuid")
    if isinstance(name, str) and name:
        return name
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
