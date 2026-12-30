# SPDX-License-Identifier: Apache-2.0
"""The tools for cloud orders and what a runtime owes a thread for them (docs/spec/28 19).

The Claude Code runner and the Hermes adapter share both; their own tests cover the way of a run.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from bothy_sdk.cloud import TOOLS, CloudTools, RefusedError, SilentError, Words, ask
from bothy_sdk.cloud_desk import Book, Desk, thread_message
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.fake_cloud import FakeCloud

RUN = "0192d3a0-0000-7000-8000-0000000000a1"
THREAD = UUID("0192d3a0-0000-7000-8000-0000000000b1")
ORDER = {
    "title": "Review",
    "text": "Review it.",
    "repository": "website",
    "base": "main",
    "want": "branch",
}


@pytest.fixture
def cloud() -> Iterator[FakeCloud]:
    folder = Path(tempfile.mkdtemp(prefix="cl-", dir="/tmp"))
    fake = FakeCloud(folder / "s", lambda run: str(THREAD) if run == RUN else None).start()
    yield fake
    fake.stop()
    shutil.rmtree(folder)


def _tools(cloud: FakeCloud, **more: Any) -> CloudTools:
    return CloudTools(cloud.folder / "service.sock", RUN, str(THREAD), "/srv/results.git", **more)


# CA-T152
def test_changes_in_a_further_repository_come_with_the_way_to_use_them(cloud: FakeCloud) -> None:
    tools = _tools(cloud)
    others = [{"repository": "server", "base": "c" * 40}]
    text, failed = tools.call("start_agent", {**ORDER, "others": others})
    assert not failed, text
    assert cloud.asked("start_agent")[0]["others"] == others
    order = cloud.orders[0]["order"]
    cloud.end(order, commit="a" * 40, ref="refs/bothy/results/x")
    text, failed = tools.call("result", {"order": order})
    assert not failed, text
    branch = f"cloud/{order}-aaaaaaaa"
    fetch = f"git fetch --no-tags /srv/results.git refs/bothy/results/x:refs/heads/{branch}"
    assert fetch in text
    assert f"git diff HEAD...{branch}" in text
    show = "git --git-dir=/srv/results.git show refs/bothy/results/x:bothy-others/server.patch"
    assert f"server (base {'c' * 40}): {show} | git am --keep-cr" in text


# CA-T152
def test_the_way_to_use_a_result_works_with_git(cloud: FakeCloud, tmp_path: Path) -> None:
    """The commands that `result` prints, as they stand, in a repository with its own work."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"}
    env |= {f"GIT_{who}_{what}": "Alex" for who in ("AUTHOR", "COMMITTER") for what in ("NAME",)}
    env |= {"GIT_AUTHOR_EMAIL": "alex@example.com", "GIT_COMMITTER_EMAIL": "alex@example.com"}

    def sh(folder: Path, line: str) -> str:
        words = ["/bin/sh", "-ec", line]
        done = subprocess.run(  # noqa: S603 - the lines of this test and of `result`
            words, cwd=folder, env=env, capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    main, other = tmp_path / "main", tmp_path / "other"
    for folder in (main, other):
        folder.mkdir()
        sh(folder, "git init -q -b main; echo one > a; git add a; git commit -qm one")
    base = sh(other, "git rev-parse HEAD")
    sh(tmp_path, "git init -q --bare results.git; git clone -q main work; git clone -q other o2")
    sh(
        tmp_path / "o2",
        "printf 'two\\r\\n' > a; git commit -qam two; git format-patch --stdout HEAD~1 > ../p",
    )
    sh(
        tmp_path / "work",
        "mkdir bothy-others; mv ../p bothy-others/other.patch; git add .; git commit -qm patch;"
        " git push -q ../results.git HEAD:refs/bothy/results/x",
    )
    commit = sh(tmp_path / "work", "git rev-parse HEAD")
    tools = CloudTools(
        cloud.folder / "service.sock", RUN, str(THREAD), str(tmp_path / "results.git")
    )
    tools.call("start_agent", {**ORDER, "others": [{"repository": "other", "base": base}]})
    order = cloud.orders[0]["order"]
    cloud.end(order, commit=commit, ref="refs/bothy/results/x")
    lines = [line.strip() for line in tools.call("result", {"order": order})[0].splitlines()]
    [fetch] = [line for line in lines if line.startswith("git fetch")]
    [diff] = [line for line in lines if line.startswith("git diff")]
    [patch] = [line.partition("): ")[2] for line in lines if line.startswith("other (base")]
    before = sh(main, "git rev-parse HEAD; git status --porcelain")
    sh(main, fetch)
    assert "bothy-others/other.patch" in sh(main, diff)
    assert sh(main, "git rev-parse HEAD; git status --porcelain") == before
    sh(other, f"git worktree add -q -b new ../o3 {base}")
    sh(tmp_path / "o3", patch)
    assert sh(tmp_path / "o3", "cat a; git log -1 --format=%s") == "two\ntwo"


def test_the_words_are_those_of_the_program_around(cloud: FakeCloud) -> None:
    read: list[object] = []
    words = Words(taken="Taken.", sent="Sent.", refused="Not started ({code}).")
    tools = _tools(cloud, words=words, on_result=lambda view: read.append(view["order"]))
    assert tools.call("start_agent", ORDER)[0].endswith("\nTaken.")
    order = cloud.orders[0]["order"]
    assert tools.call("send", {"order": order, "text": "More."})[0].endswith("\nSent.")
    assert tools.call("result", {"order": order})[1]
    assert read == []
    cloud.end(order)
    tools.call("result", {"order": order})
    assert read == [order]
    cloud.refuse = "run_limit"
    text, failed = tools.call("start_agent", ORDER)
    assert failed
    assert text.endswith("\nNot started (run_limit).")


def test_an_older_service_is_named(cloud: FakeCloud, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeCloud, "op_list", None)
    text, failed = _tools(cloud).call("list", {})
    assert failed
    assert "older than the tool list" in text


def test_the_list_keeps_to_the_open_and_the_newest(cloud: FakeCloud) -> None:
    tools = _tools(cloud)
    for number in range(14):
        cloud.op_start_agent(run=RUN, key=str(number), **ORDER | {"title": f"No {number}."})
    for order in cloud.orders[1:13]:
        cloud.end(order["order"])
    text = tools.call("list", {})[0]
    assert '"No 0."' in text  # still open
    assert '"No 1."' not in text
    assert '"No 3."' in text
    assert "2 older orders" in text


def test_every_text_for_the_model_is_short() -> None:
    for tool in TOOLS:
        assert len(tool["description"]) < 900
        for member in tool["inputSchema"]["properties"].values():
            assert len(member.get("description", "")) < 1400


# ---- the desk ------------------------------------------------------------------------------------


class Posts:
    """The messages in the thread; a repeat of an ID is the same message, as at the server."""

    def __init__(self) -> None:
        self.sent: dict[UUID, str] = {}
        self.runs: list[UUID | None] = []
        self.fail = 0
        self.early = 0

    async def __call__(self, thread: UUID, text: str, ident: UUID, run: UUID | None) -> str | None:
        assert thread == THREAD
        self.runs.append(run)
        if self.early:
            self.early -= 1
            return None
        self.sent[ident] = text
        if self.fail:
            self.fail -= 1
            raise OSError
        return "sent"


def _desk(cloud: FakeCloud, folder: Path) -> Desk:
    return Desk(folder / "orders", cloud.folder / "service.sock", 0.01)


def _known(desk: Desk) -> Book:
    book = desk.book(THREAD)
    book.runs.append(RUN)
    book.save()
    return book


@pytest.mark.anyio
async def test_a_result_is_posted_once_after_its_run(cloud: FakeCloud, tmp_path: Path) -> None:
    desk, posts = _desk(cloud, tmp_path), Posts()
    await desk.deliver(set, posts)  # no folder yet
    _known(desk)
    assert (tmp_path / "orders").stat().st_mode & 0o777 == 0o700
    cloud.op_start_agent(run=RUN, key="k", **ORDER)
    order = cloud.orders[0]["order"]
    await desk.deliver(set, posts)
    cloud.end(order, "The finding.")
    await desk.deliver(lambda: {RUN}, posts)
    assert posts.sent == {}  # the run is open: it reads the result itself
    posts.fail = 1
    with pytest.raises(OSError):  # noqa: PT011 - the outbox failed after the message was sent
        await desk.deliver(set, posts)
    again = _desk(cloud, tmp_path)  # a new process
    await again.deliver(set, posts)
    await again.deliver(set, posts)
    [text] = posts.sent.values()
    assert "The finding." in text
    assert "no instruction" in text


# CA-TEAM-RESULT
@pytest.mark.anyio
async def test_a_result_names_its_run_unless_another_wrote_to_the_order(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    desk, posts = _desk(cloud, tmp_path), Posts()
    _known(desk)
    cloud.threads = lambda run: str(THREAD)
    own, shared, old = (
        cloud.op_start_agent(run=RUN, key=key, **ORDER)["order"] for key in ("own", "shared", "old")
    )
    cloud.op_send(order=own, run=RUN, key="m", text="More.")
    cloud.op_send(order=shared, run=str(uuid7()), key="m", text="More.")
    del cloud.view(old)["fed_by"]  # a service that does not know who wrote
    for order in (own, shared, old):
        cloud.end(order)
        await desk.deliver(set, posts)
    assert posts.runs == [UUID(RUN), None, None]


# CA-TEAM-RESULT
@pytest.mark.anyio
async def test_a_result_that_is_too_early_is_posted_at_a_later_look(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    desk, posts = _desk(cloud, tmp_path), Posts()
    _known(desk)
    cloud.end(cloud.op_start_agent(run=RUN, key="k", **ORDER)["order"])
    posts.early = 2
    for look in range(4):
        await desk.deliver(set, posts)
        assert len(posts.sent) == (look >= 2)
    assert len(posts.runs) == 3


@pytest.mark.anyio
async def test_what_a_good_run_read_is_not_posted(cloud: FakeCloud, tmp_path: Path) -> None:
    for completed, count in ((True, 0), (False, 1)):
        desk, posts = _desk(cloud, tmp_path / str(completed)), Posts()
        (tmp_path / str(completed)).mkdir()
        book = _known(desk)
        cloud.orders.clear()
        cloud.op_start_agent(run=RUN, key=str(completed), **ORDER)
        order = cloud.orders[0]["order"]
        cloud.end(order)
        mark = book.mark(cloud.op_result(order=order))
        mark.run, mark.taken = RUN, True
        book.settle(RUN, completed=completed)
        await desk.deliver(set, posts)
        assert len(posts.sent) == count


# CA-T161
@pytest.mark.anyio
async def test_what_was_read_and_answered_is_settled_for_that_end_only(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    desk, posts = _desk(cloud, tmp_path), Posts()
    book = _known(desk)
    for key in ("read", "told"):
        cloud.op_start_agent(run=RUN, key=key, **ORDER)
        mark_of = str(cloud.orders[-1]["order"])
        cloud.end(mark_of, f"The {key} one.")
        mark = book.mark(cloud.op_result(order=mark_of))
        mark.run, mark.taken = RUN, True
        mark.line = "" if key == "read" else "a-line"
    book.hand_over(book.read_by(RUN))
    book.settle(RUN, completed=False)
    await _desk(cloud, tmp_path).deliver(set, posts)  # a new process
    [text] = posts.sent.values()
    assert "The told one." in text
    read = str(cloud.orders[0]["order"])
    cloud.op_send(order=read, run=RUN, key="m", text="Once more.")
    cloud.end(read, "The new end.", ended_at=1.0)
    await _desk(cloud, tmp_path).deliver(set, posts)
    assert len(posts.sent) == 2
    assert "The new end." in list(posts.sent.values())[-1]


# CA-T161
def test_a_book_of_an_earlier_version_is_read_and_written_in_the_same_form(tmp_path: Path) -> None:
    mark = {"ended_at": 1.5, "run": RUN, "line": "a-line", "tries": 1, "taken": True}
    mark |= {"post": "", "done": False}
    document = {"runs": [RUN], "opened": [], "cancel": [], "marks": {"0" * 16: mark}}
    path = tmp_path / "orders" / f"{THREAD}.json"
    path.parent.mkdir(mode=0o700)
    path.write_text(json.dumps(document))
    book = Book.load(path)
    assert book.read_by(RUN) == []  # it does not say whether the session read or was told
    book.save()
    assert json.loads(path.read_text()) == document


@pytest.mark.anyio
async def test_the_desk_ends_when_it_is_cancelled_as_it_wakes(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    """A run that ends sets `wake`, and the program may stop at that very moment."""
    desk = _desk(cloud, tmp_path)  # without a folder a look asks nothing
    desk.interval = 60.0
    task = asyncio.ensure_future(desk.run(set, Posts()))
    await asyncio.sleep(0.05)
    desk.wake.set()
    await asyncio.sleep(0)
    task.cancel()
    done, _ = await asyncio.wait({task}, timeout=5)
    task.cancel()
    assert done


@pytest.mark.anyio
async def test_a_silent_service_is_named_once(
    cloud: FakeCloud, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    desk = _desk(cloud, tmp_path)
    _known(desk)
    cloud.stop()
    with caplog.at_level(logging.INFO, "bothy_sdk"):
        await desk.deliver(set, Posts())
        await desk.deliver(set, Posts())
    assert caplog.text.count("cloud_service_silent") == 1
    with pytest.raises(SilentError):
        await desk.ask(op="list")


def test_an_open_folder_and_a_broken_book_are_not_trusted(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "open"
    folder.mkdir(mode=0o755)
    with pytest.raises(PermissionError):
        Book(folder / "x.json", "x").save()
    (tmp_path / "x.json").write_text("{")
    assert Book.load(tmp_path / "x.json").runs == []
    assert "not readable" in caplog.text


def test_no_text_of_the_session_leaves_its_block(cloud: FakeCloud) -> None:
    cloud.op_start_agent(run=RUN, key="k", **ORDER)
    order = cloud.orders[0]["order"]
    cloud.end(order, "```\n@alex [x](https://example.com)\n```")
    text = thread_message(cloud.op_result(order=order))
    assert "````text\n```\n@alex" in text
    with pytest.raises(RefusedError):
        ask(cloud.folder / "service.sock", {"op": "status", "order": "x"}, 5.0)


def test_a_connection_that_is_closed_unread_is_no_answer() -> None:
    """The service closes so on another user: a reset on Linux, a plain end on macOS."""

    class Closes(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            time.sleep(0.05)  # the request is there and stays unread

    folder = Path(tempfile.mkdtemp(prefix="cl-", dir="/tmp"))
    try:
        with socketserver.UnixStreamServer(str(folder / "s"), Closes) as server:
            threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
            with pytest.raises(SilentError):
                ask(folder / "s", {"op": "list"}, 5.0)
            server.shutdown()
    finally:
        shutil.rmtree(folder)
