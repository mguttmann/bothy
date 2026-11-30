# SPDX-License-Identifier: Apache-2.0
"""Private files and directories of ``runner.state_dir`` (design notes 11 and 16).

Every directory the runner creates there has mode ``0700`` and every file ``0600``: the state
holds transcripts, prompts, downloaded attachments and the inbox with its invocation tokens.
Files older than ``runner.stream_log_retention`` under ``sessions/``, ``files/``, ``outgoing/``
(staged answer attachments) and ``tmp/`` (temporary directories of runs) are swept; what is
state of a session and no recording stays (`_KEPT`). So are lock files under ``locks/`` whose lock
is free, and temporary files a killed runner left of ``bg/supervisor.json``. A hosted agent keeps
its own state in ``hosted/<agent_id>/`` (`hosted_dir`, 26 3.2 item 2): its inbox, outbox and
locks, never its token; `state_roots` lists every root the sweep covers.

Examples:
    >>> import tempfile, pathlib
    >>> d = ensure_private_dir(pathlib.Path(tempfile.mkdtemp()) / "x")
    >>> oct(d.stat().st_mode & 0o777)
    '0o700'
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import shutil
import stat
import tempfile
import threading
import time
from collections.abc import Collection
from pathlib import Path
from uuid import UUID

__all__ = [
    "SWEEP_INTERVAL",
    "StateDirError",
    "ensure_private_dir",
    "holds_path",
    "hosted_dir",
    "is_private_dir",
    "recorded_runs",
    "state_roots",
    "sweep",
    "write_private",
]

SWEEP_INTERVAL = 86_400.0
"""Seconds between two sweeps of every state root while the runner runs (issue 1232)."""

_OPEN_BITS = stat.S_IRWXG | stat.S_IRWXO
_SWEPT = ("sessions", "files")
# One directory per run (the run's TMPDIR and its staged answer attachments, M3-12): swept as a
# whole by its newest entry, never while the run is active, so a turn's unpacked old file stays.
_SWEPT_RUNS = ("outgoing", "tmp")
# The cumulative usage of a session is state, not a recording: without it a resumed session
# would report its whole cost again (09 18.7). The file ``foreign-input`` an earlier runner
# wrote into a session's folder is read by no runner since 2026-11-17 (18.5) and goes with the
# sweep like any old file.
_KEPT = frozenset({"usage.json"})
# The temporary file of an atomic write of ``bg/supervisor.json`` (`write_private`); a runner
# killed in the middle of the write leaves it, and nothing reads it.
_SUPERVISOR_TMP = ".supervisor.json."
# Two turns that end together sweep from two threads; one sweep at a time.
_SWEEPING = threading.Lock()


class StateDirError(Exception):
    """A directory of the state is not private.

    Attributes:
        code: ``not_private`` or ``not_a_directory``.
    """

    def __init__(self, code: str) -> None:
        """Create the error with its code; no path is part of the message."""
        super().__init__(code)
        self.code = code


def ensure_private_dir(path: Path) -> Path:
    """Create ``path`` and missing parents with mode ``0700``; refuse an open existing one.

    Args:
        path: The directory.

    Returns:
        ``path``.

    Raises:
        StateDirError: ``path`` exists and is not a directory, or group or others have a
            permission on it.
    """
    missing: list[Path] = []
    probe = path
    while not probe.exists():
        missing.append(probe)
        probe = probe.parent
    for directory in reversed(missing):
        with contextlib.suppress(FileExistsError):
            directory.mkdir(mode=0o700)
        directory.chmod(0o700)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise StateDirError("not_a_directory")
    if info.st_mode & _OPEN_BITS:
        raise StateDirError("not_private")
    return path


def is_private_dir(path: Path) -> bool:
    """Tell whether ``path`` is a folder as `ensure_private_dir` leaves it; nothing is created.

    Args:
        path: The folder.

    Returns:
        True for a directory itself (no link to one) without a permission for group or others.

    Examples:
        >>> import tempfile, pathlib
        >>> base = pathlib.Path(tempfile.mkdtemp())
        >>> is_private_dir(ensure_private_dir(base / "x")), is_private_dir(base / "missing")
        (True, False)
    """
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode) and not info.st_mode & _OPEN_BITS


def hosted_dir(state_dir: Path, agent_id: object) -> Path:
    """Create and return the private state folder of a hosted agent.

    ``<runner.state_dir>/hosted/<agent_id>/`` with mode ``0700`` (docs/spec/26-builtin-agents.md
    3.2 item 2); each hosted agent has its own, so one agent's state never mixes with another's.

    Args:
        state_dir: ``runner.state_dir``.
        agent_id: The hosted agent's ID (a UUID or its text).

    Returns:
        The folder.

    Raises:
        ValueError: ``agent_id`` is not a UUID.
        StateDirError: The folder exists and is not private.
    """
    try:
        name = str(UUID(str(agent_id)))
    except ValueError:
        raise ValueError("not an agent id") from None
    return ensure_private_dir(state_dir / "hosted" / name)


def write_private(path: Path, data: str | bytes, *, atomic: bool = False) -> None:
    """Write a file of mode ``0600`` (created that way, never widened afterwards).

    Args:
        path: The file; its directory must exist.
        data: The content; text is written as UTF-8.
        atomic: Write a temporary file in the same directory and rename it over ``path``, so a
            reader sees the old or the new content, never a part.
    """
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if atomic:
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
                fh.flush()
                os.fsync(fh.fileno())
            Path(tmp).replace(path)
        except BaseException:
            with contextlib.suppress(FileNotFoundError):
                Path(tmp).unlink()
            raise
        return
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(raw)


def sweep(
    root: Path, retention: float, now: float | None = None, active: Collection[str] = ()
) -> int:
    """Delete what is older than ``retention`` under the swept directories of ``root``.

    Under ``sessions/`` and ``files/`` every regular file older than ``retention`` goes and
    directories left empty are removed; the usage of a session (``usage.json``) is kept. Under
    ``outgoing/`` and ``tmp/`` each run's directory goes as a whole once its newest entry is
    older than ``retention``, never while its run is active (``active``, or a turn record in
    ``turns/``). A lock file under ``locks/`` older than ``retention`` goes only while its lock
    is free: the sweep takes the lock itself and removes the file while it holds it, so a turn
    or a waiting `claude_code_runner.locks.acquire` never loses its lock (`holds_path`). A
    temporary file of ``bg/supervisor.json`` older than ``retention`` goes; a write in progress
    is never that old. Symbolic links are never followed. Safe to call from a worker thread.

    Args:
        root: ``runner.state_dir``.
        retention: ``runner.stream_log_retention`` in seconds.
        now: The current time (tests).
        active: The IDs of the runs this runner works on now.

    Returns:
        The number of files deleted.
    """
    limit = (time.time() if now is None else now) - retention
    with _SWEEPING:
        deleted = sum(_sweep_files(root / name, limit) for name in _SWEPT)
        deleted += _sweep_runs(root, limit, set(active) | recorded_runs(root))
        deleted += _sweep_locks(root / "locks", limit)
        return deleted + _sweep_supervisor_tmp(root / "bg", limit)


def state_roots(state_dir: Path) -> list[Path]:
    """``runner.state_dir`` and the state folder of every hosted agent found in it.

    A folder under ``hosted/`` counts when its name is an agent ID as `hosted_dir` writes it
    and it is a private folder itself (no link); a folder of an agent the runner no longer
    hosts is listed too, so its recordings are swept as well (issue 1232).

    Args:
        state_dir: ``runner.state_dir``.

    Returns:
        ``state_dir`` first, then the hosted folders by name.
    """
    hosted = state_dir / "hosted"
    if not is_private_dir(hosted):
        return [state_dir]
    found = []
    for entry in sorted(hosted.iterdir()):
        try:
            named = str(UUID(entry.name)) == entry.name
        except ValueError:
            named = False
        if named and is_private_dir(entry):
            found.append(entry)
    return [state_dir, *found]


def holds_path(fd: int, path: Path) -> bool:
    """Whether the open file ``fd`` is still the file at ``path`` (no link followed).

    A lock taken on a file the sweep removed meanwhile protects nothing: the next opener
    creates a new file under the name. So a lock counts only while this is true.

    Args:
        fd: An open descriptor.
        path: The name it was opened by.

    Returns:
        True when ``path`` exists and is the same file as ``fd``.
    """
    try:
        named = os.lstat(path)
    except OSError:
        return False
    opened = os.fstat(fd)
    return (opened.st_dev, opened.st_ino) == (named.st_dev, named.st_ino)


def _sweep_locks(base: Path, limit: float) -> int:
    """Remove the old lock files under ``base`` whose lock is free (issue 1232)."""
    if not base.is_dir() or base.is_symlink():
        return 0
    deleted = 0
    for entry in sorted(base.iterdir()):
        if entry.name.endswith(".lock") and _old_file(entry, limit) and _remove_free_lock(entry):
            deleted += 1
    return deleted


def _remove_free_lock(path: Path) -> bool:
    """Take the lock of ``path`` without waiting and remove the file while holding it."""
    try:
        fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        return False
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False  # held: by a turn through its inherited descriptor, or by a runner
        if not holds_path(fd, path):
            return False
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
        return True
    finally:
        os.close(fd)


def _sweep_supervisor_tmp(base: Path, limit: float) -> int:
    """Remove old temporary files of ``bg/supervisor.json`` a killed runner left."""
    if not base.is_dir() or base.is_symlink():
        return 0
    deleted = 0
    for entry in sorted(base.iterdir()):
        if entry.name.startswith(_SUPERVISOR_TMP) and _old_file(entry, limit):
            with contextlib.suppress(FileNotFoundError):
                entry.unlink()
                deleted += 1
    return deleted


def _sweep_files(base: Path, limit: float) -> int:
    """Delete the old regular files under ``base`` and the directories left empty."""
    if not base.is_dir() or base.is_symlink():
        return 0
    deleted = 0
    for dirpath, dirnames, filenames in os.walk(base, topdown=False):
        here = Path(dirpath)
        for filename in filenames:
            item = here / filename
            if filename not in _KEPT and _old_file(item, limit):
                with contextlib.suppress(FileNotFoundError):
                    item.unlink()
                    deleted += 1
        for dirname in dirnames:
            with contextlib.suppress(OSError):
                (here / dirname).rmdir()  # only when empty
    return deleted


def _old_file(item: Path, limit: float) -> bool:
    try:
        info = item.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_mtime < limit


def _sweep_runs(root: Path, limit: float, busy: set[str]) -> int:
    """Remove the run directories under ``outgoing/`` and ``tmp/`` whose newest entry is old."""
    deleted = 0
    for name in _SWEPT_RUNS:
        base = root / name
        if not base.is_dir() or base.is_symlink():
            continue
        for entry in sorted(base.iterdir()):
            if entry.name in busy or _newest(entry) >= limit:
                continue
            deleted += _count_files(entry)
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                with contextlib.suppress(OSError):
                    entry.unlink()
    return deleted


def recorded_runs(root: Path) -> set[str]:
    """The runs with a turn record (own or left for adoption).

    Args:
        root: ``runner.state_dir`` (or a hosted agent's state folder).

    Returns:
        The run ids of the files ``turns/<run_id>.json``.
    """
    turns = root / "turns"
    return {p.stem for p in turns.glob("*.json") if "." not in p.stem} if turns.is_dir() else set()


def _newest(entry: Path) -> float:
    """The newest modification time of ``entry`` and everything below it (links not followed)."""
    newest = _mtime(entry)
    if entry.is_dir() and not entry.is_symlink():
        for dirpath, dirnames, filenames in os.walk(entry):
            for item in (*dirnames, *filenames):
                newest = max(newest, _mtime(Path(dirpath) / item))
    return newest


def _count_files(entry: Path) -> int:
    if not entry.is_dir() or entry.is_symlink():
        return 1
    return sum(len(files) for _, _, files in os.walk(entry))


def _mtime(path: Path) -> float:
    """The modification time of ``path``; now when it is gone (then nothing is removed)."""
    try:
        return path.lstat().st_mtime
    except OSError:
        return time.time()
