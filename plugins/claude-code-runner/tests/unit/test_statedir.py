# SPDX-License-Identifier: Apache-2.0
"""Private files of runner.state_dir and their retention (design notes 11 and 16)."""

from __future__ import annotations

import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from claude_code_runner.statedir import (
    StateDirError,
    ensure_private_dir,
    hosted_dir,
    is_private_dir,
    state_roots,
    sweep,
    write_private,
)


def test_a_private_dir_is_a_folder_itself_that_nobody_else_may_enter(tmp_path: Path) -> None:
    # The check of what `ensure_private_dir` leaves, without creating anything.
    folder = ensure_private_dir(tmp_path / "a")
    assert is_private_dir(folder)
    assert not is_private_dir(tmp_path / "missing")
    assert not (tmp_path / "missing").exists()
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    assert not is_private_dir(link)  # a link to a private folder is not one
    file = tmp_path / "file"
    file.write_text("")
    assert not is_private_dir(file)
    for mode in (0o750, 0o705, 0o701):
        folder.chmod(mode)
        assert not is_private_dir(folder), oct(mode)


def test_private_dir_and_files(tmp_path: Path) -> None:
    d = ensure_private_dir(tmp_path / "a" / "b")
    assert d.stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "a").stat().st_mode & 0o777 == 0o700
    f = d / "x.json"
    write_private(f, "{}")
    assert f.stat().st_mode & 0o777 == 0o600
    write_private(f, b"[1]", atomic=True)
    assert f.read_text() == "[1]"
    assert f.stat().st_mode & 0o777 == 0o600
    assert sorted(p.name for p in d.iterdir()) == ["x.json"]


def test_open_dir_refused(tmp_path: Path) -> None:
    d = tmp_path / "open"
    d.mkdir()
    d.chmod(0o755)
    with pytest.raises(StateDirError):
        ensure_private_dir(d)


def test_sweep(tmp_path: Path) -> None:
    old = tmp_path / "sessions" / "s" / "old.stream.jsonl"
    new = tmp_path / "sessions" / "s" / "new.stream.jsonl"
    old_file = tmp_path / "files" / "t" / "f"
    keep = tmp_path / "turns" / "r.json"
    for p in (old, new, old_file, keep):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
    past = time.time() - 3600
    for p in (old, old_file, keep):
        os.utime(p, (past, past))
    assert sweep(tmp_path, 60.0) == 2
    assert not old.exists()
    assert not old_file.exists()
    assert not old_file.parent.exists()
    assert new.exists()
    assert keep.exists()


def test_sweep_keeps_the_session_usage(tmp_path: Path) -> None:
    usage = tmp_path / "sessions" / "s" / "usage.json"
    usage.parent.mkdir(parents=True)
    usage.write_text("{}")
    past = time.time() - 3600
    os.utime(usage, (past, past))
    assert sweep(tmp_path, 60.0) == 0
    assert usage.exists()


def test_sweep_takes_the_mark_an_earlier_runner_left_like_any_old_file(tmp_path: Path) -> None:
    # D-FIX-RUNNER-BG-FOREIGN-LOG-1: a foreign input never leaves a session. The file
    # ``foreign-input`` of the earlier rule is read by no runner and goes with the retention like
    # a recording.
    folder = tmp_path / "sessions" / "s"
    folder.mkdir(parents=True)
    mark = folder / "foreign-input"
    mark.write_text('{"run_id": "run-1"}\n')
    stream = folder / "run-1.stream.jsonl"
    stream.write_text("x")
    past = time.time() - 365 * 24 * 3600
    for path in (stream, mark):
        os.utime(path, (past, past))
    assert sweep(tmp_path, 60.0) == 2
    assert not mark.exists()
    assert not folder.exists()


def test_sweep_outgoing_and_run_temp(tmp_path: Path) -> None:
    # Staged answer attachments and run temporary directories go by run (M3-12 note 11).
    past = time.time() - 3600

    def make(rel: str, *, old: bool = True) -> Path:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
        if old:
            os.utime(path, (past, past))
        return path

    make("outgoing/run-old/1/1")
    make("tmp/run-old/out/summary.txt")
    (tmp_path / "tmp" / "run-old" / "link").symlink_to(tmp_path / "elsewhere")
    os.utime(tmp_path / "tmp" / "run-old" / "link", (past, past), follow_symlinks=False)
    # An active run (own, or with a turn record) keeps even an old unpacked file.
    unpacked = make("tmp/run-active/src/main.c")
    recorded = make("tmp/run-recorded/old.txt")
    make("turns/run-recorded.json", old=False)
    # A run directory with one new entry stays as a whole.
    mixed = make("tmp/run-mixed/old.txt")
    make("tmp/run-mixed/new.txt", old=False)
    running = tmp_path / "tmp" / "run-now"
    running.mkdir()  # an empty directory of a run that works now stays
    for d in tmp_path.rglob("*"):
        if d.is_dir() and not d.is_symlink() and d.name != "run-now":
            os.utime(d, (past, past))
    assert sweep(tmp_path, 60.0, active={"run-active"}) == 3
    assert not (tmp_path / "outgoing" / "run-old").exists()
    assert not (tmp_path / "tmp" / "run-old").exists()
    assert (tmp_path / "elsewhere").exists() is False  # a link is removed, never followed
    assert unpacked.exists()
    assert recorded.exists()
    assert mixed.exists()
    assert running.is_dir()


def test_hosted_dir_is_private_and_per_agent(tmp_path: Path) -> None:
    # 26 3.2 item 2: <runner.state_dir>/hosted/<agent_id>/ with mode 0700.
    state = ensure_private_dir(tmp_path / "state")
    one = hosted_dir(state, "0192d3a0-0000-7000-8000-0000000000b1")
    two = hosted_dir(state, "0192d3a0-0000-7000-8000-0000000000b2")
    assert one == state / "hosted" / "0192d3a0-0000-7000-8000-0000000000b1"
    assert one != two
    for path in (state / "hosted", one, two):
        assert path.stat().st_mode & 0o777 == 0o700


def test_hosted_dir_refuses_a_name_that_is_not_an_id(tmp_path: Path) -> None:
    state = ensure_private_dir(tmp_path / "state")
    for bad in ("..", "a/b", ""):
        with pytest.raises(ValueError, match="agent id"):
            hosted_dir(state, bad)


def _aged(path: Path, seconds: float = 3600) -> Path:
    past = time.time() - seconds
    os.utime(path, (past, past), follow_symlinks=False)
    return path


def test_sweep_removes_an_old_lock_file_only_while_its_lock_is_free(tmp_path: Path) -> None:
    # Issue 1232: one lock file per thread and session stayed for ever. A free old one goes; one
    # a turn holds through its inherited descriptor stays, and so does a new one.
    locks = ensure_private_dir(tmp_path / "locks")
    free, held, new = (locks / f"{n}.lock" for n in ("thread-free", "session-held", "thread-new"))
    for path in (free, held, new):
        path.write_text("")
    for path in (free, held):
        _aged(path)
    fd = os.open(held, os.O_RDWR)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"], pass_fds=(fd,), close_fds=True
    )
    os.close(fd)  # the turn's inherited copy holds the lock
    try:
        assert sweep(tmp_path, 60.0) == 1
        assert not free.exists()
        assert held.exists()
        assert new.exists()
    finally:
        child.kill()
        child.wait()
    assert sweep(tmp_path, 60.0) == 1  # free now
    assert not held.exists()


def test_sweep_removes_an_old_temporary_file_of_the_supervisor_record(tmp_path: Path) -> None:
    # Backlog runner-cli-331: a runner killed while it wrote bg/supervisor.json left the
    # temporary file of the atomic write. An old one goes; a new one may be a write in progress.
    bg = ensure_private_dir(tmp_path / "bg")
    record = bg / "supervisor.json"
    old_tmp = bg / ".supervisor.json.abc123"
    new_tmp = bg / ".supervisor.json.def456"
    for path in (record, old_tmp, new_tmp):
        path.write_text("{}")
    _aged(record)
    _aged(old_tmp)
    assert sweep(tmp_path, 60.0) == 1
    assert not old_tmp.exists()
    assert new_tmp.exists()
    assert record.exists()  # the record itself is state, never swept


def test_state_roots_list_every_hosted_folder_also_of_an_agent_no_longer_hosted(
    tmp_path: Path,
) -> None:
    # Issue 1232: the sweep of a hosted agent ran only after its own turn, so an agent without
    # turns (also one no longer hosted) kept its recordings. Every hosted folder is a root.
    state = ensure_private_dir(tmp_path / "state")
    gone = hosted_dir(state, "0192d3a0-0000-7000-8000-0000000000b1")
    stream = gone / "sessions" / "s" / "r.stream.jsonl"
    ensure_private_dir(stream.parent)
    stream.write_text("x")
    _aged(stream)
    (state / "hosted" / "not-an-id").mkdir(mode=0o700)
    elsewhere = ensure_private_dir(tmp_path / "elsewhere")
    (state / "hosted" / "0192d3a0-0000-7000-8000-0000000000b2").symlink_to(elsewhere)
    assert state_roots(state) == [state, gone]
    assert sum(sweep(root, 60.0) for root in state_roots(state)) == 1
    assert not stream.exists()
    assert state_roots(tmp_path / "empty") == [tmp_path / "empty"]
