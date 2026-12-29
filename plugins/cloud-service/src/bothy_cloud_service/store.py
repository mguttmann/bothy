# SPDX-License-Identifier: Apache-2.0
"""The local copy of a transcript, kept as its entries are read (28-cloud-agents.md 5.5).

After a compaction the service returns only the rows it kept. The copy therefore never forgets a
row it once had: one JSON line per entry, only ever appended.
"""

from __future__ import annotations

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
    with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out:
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
            StoreError: another line is broken.
        """
        self._path = path
        self.entries: list[Entry] = []
        self._known: set[str] = set()
        data = path.read_bytes() if path.exists() else b""
        whole = data[: data.rfind(b"\n") + 1]
        for number, line in enumerate(whole.splitlines(), start=1):
            try:
                entry = json.loads(line)
            except ValueError as error:
                raise StoreError(f"{path.name}: line {number} is broken") from error
            self.entries.append(entry)
            self._known.add(_key(entry))
        if len(whole) < len(data):
            os.truncate(path, len(whole))

    def add(self, entries: Iterable[Entry]) -> int:
        """Append the entries that are not known yet and return their number."""
        new = []
        for entry in entries:
            key = _key(entry)
            if key not in self._known:
                self._known.add(key)
                new.append(entry)
        if new:
            text = "".join(json.dumps(entry, ensure_ascii=True) + "\n" for entry in new)
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
            with os.fdopen(os.open(self._path, flags, 0o600), "wb") as out:
                out.write(text.encode())
                out.flush()
                os.fsync(out.fileno())
            self.entries += new
        return len(new)


def _key(entry: Entry) -> str:
    """The ID of the entry, or a digest of an entry without one."""
    name = entry.get("uuid")
    if isinstance(name, str) and name:
        return name
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
