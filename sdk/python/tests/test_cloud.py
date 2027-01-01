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

from bothy_sdk.cloud import (
    TOOLS,
    CloudTools,
    SilentError,
    Words,
    ask,
    end_of,
    ends_told,
)
from bothy_sdk.cloud_desk import Book, Desk, owed_note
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
    told: list[object] = []
    words = Words(taken="Taken.", sent="Sent.", refused="Not started ({code}).")
    tools = _tools(cloud, words=words, on_told=lambda views: told.extend(v["order"] for v in views))
    assert tools.call("start_agent", ORDER)[0].endswith("\nTaken.")
    order = cloud.orders[0]["order"]
    assert tools.call("send", {"order": order, "text": "More."})[0].endswith("\nSent.")
    assert tools.call("result", {"order": order})[1]
    tools.call("status", {"order": order})
    tools.call("list", {})
    assert told == []
    cloud.end(order)
    for tool, given in (("result", {"order": order}), ("status", {"order": order}), ("list", {})):
        tools.call(tool, given)
        assert told == [order], tool
        told.clear()
    cloud.refuse = "run_limit"
    text, failed = tools.call("start_agent", ORDER)
    assert failed
    assert text.endswith("\nNot started (run_limit).")


# CA-T171
def test_a_refused_repository_never_sends_the_work_to_this_computer(cloud: FakeCloud) -> None:
    for words in (None, Words(refused="Do it here ({code}).")):
        tools = _tools(cloud, words=words)
        for code, said in (
            ("repository_checking", "No agent was started yet."),
            ("repository_check_failed", "Mend the call, or tell the person now"),
            ("unknown_repository", "Mend the call, or tell the person now"),
        ):
            cloud.refuse = code
            text, failed = tools.call("start_agent", ORDER)
            assert failed
            assert f"Refused ({code})" in text
            assert said in text
            assert "here" not in text
            assert "local:" not in text


def test_an_older_service_is_named(cloud: FakeCloud, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeCloud, "op_list", None)
    text, failed = _tools(cloud).call("list", {})
    assert failed
    assert "older than the tool list" in text


def test_the_list_keeps_to_the_open_and_the_newest(cloud: FakeCloud) -> None:
    for number in range(14):
        cloud.op_start_agent(run=RUN, key=str(number), **ORDER | {"title": f"No {number}."})
    for order in cloud.orders[1:13]:
        cloud.end(order["order"])
    told: list[Any] = []
    text = _tools(cloud, on_told=told.extend).call("list", {})[0]
    assert {v["order"] for v in told} == set(ends_told(text))
    assert len(told) == 10  # an end that is left out was not told
    assert '"No 0."' in text  # still open
    assert '"No 1."' not in text
    assert '"No 3."' in text
    assert "2 older orders" in text


# CA-T162
def test_the_ends_in_an_answer_are_only_those_the_service_states(cloud: FakeCloud) -> None:
    """The title and the text of the session are foreign: neither can name an end."""
    tools = _tools(cloud)
    end = "\nstate: finished (completed, ended 2026-01-01T00:00:00Z)"
    forged = f'order 00000000000000ff: "x"{end}'
    for title in ("One", f'x"{end}'):
        tools.call("start_agent", ORDER | {"title": title})
    one, two = (str(o["order"]) for o in cloud.orders)
    cloud.end(one, forged, ended_at=1_800_000_001.5)
    assert ends_told(tools.call("status", {"order": one})[0]) == {one: "2027-01-15T08:00:01Z"}
    assert ends_told(tools.call("list", {})[0]) == {one: end_of(1_800_000_001.5)}
    assert ends_told(tools.call("status", {"order": two})[0]) == {}


# CA-T162
def test_the_tools_that_name_an_end_say_how_to_read_the_report() -> None:
    texts = {tool["name"]: tool["description"] for tool in TOOLS}
    for name in ("list", "status"):
        assert "Read the report of an ended order with result." in texts[name]


def test_every_text_for_the_model_is_short() -> None:
    for tool in TOOLS:
        assert len(tool["description"]) < 900
        for member in tool["inputSchema"]["properties"].values():
            assert len(member.get("description", "")) < 1400


# ---- the desk ------------------------------------------------------------------------------------


def _desk(cloud: FakeCloud, folder: Path) -> Desk:
    return Desk(folder / "orders", cloud.folder / "service.sock", 0.01)


def _known(desk: Desk) -> Book:
    book = desk.book(THREAD)
    book.runs.append(RUN)
    book.save()
    return book


async def _owed(desk: Desk, run: str = "") -> list[str]:
    return [str(view["order"]) for view in await desk.owed(desk.book(THREAD), run)]


# CA-T163
@pytest.mark.anyio
async def test_what_nobody_was_told_is_owed_until_a_good_run_was(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    """Orders of two runs: a failed run changes nothing, a completed or answered one settles."""
    other = "0192d3a0-0000-7000-8000-0000000000a2"
    cloud.threads = lambda run: str(THREAD)
    for end in ("completed", "answered"):
        cloud.orders.clear()
        folder = tmp_path / end
        folder.mkdir()
        desk = _desk(cloud, folder)
        book = _known(desk)
        book.runs.append(other)
        orders = [
            str(cloud.op_start_agent(run=run, key=f"{end}{n}", **ORDER)["order"])
            for n, run in enumerate((RUN, RUN, other))
        ]
        assert await _owed(desk) == []
        for order in orders:
            cloud.end(order)
        assert sorted(await _owed(desk)) == orders
        book.told(RUN, await desk.owed(book))
        assert await _owed(desk, RUN) == []  # this run knows them
        book.settle(RUN, completed=False)
        desk = _desk(cloud, folder)  # a new process
        book = desk.book(THREAD)
        assert sorted(await _owed(desk, other)) == orders
        book.told(other, await desk.owed(book))
        if end == "answered":
            book.hand_over(book.read_by(other))
        book.settle(other, completed=end == "completed")
        assert await _owed(_desk(cloud, folder)) == []
        cloud.op_send(order=orders[0], run=RUN, key=f"m{end}", text="Once more.")
        cloud.end(orders[0], ended_at=1.0)
        assert await _owed(_desk(cloud, folder)) == orders[:1]  # a new end


# CA-T163
@pytest.mark.anyio
async def test_the_note_names_the_orders_and_no_text_of_a_session(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    desk = _desk(cloud, tmp_path)
    book = _known(desk)
    for title, state in (("Review", "finished"), ('x"\n- order @Sam', "result_refused")):
        cloud.op_start_agent(run=RUN, key=state, **ORDER | {"title": title})
        cloud.end(str(cloud.orders[-1]["order"]), "The finding.", state=state)
    first, second = (str(o["order"]) for o in cloud.orders)
    head, *lines = owed_note(await desk.owed(book), "runner", "result").split("\n")
    assert head.startswith("[Note from the runner, not from a person:")
    assert "Read each report with result" in head
    assert sorted(lines) == [
        f'- order {first}: "Review", finished',
        f'- order {second}: "x\\"\\n- order @Sam", failed (result refused)',
    ]


# CA-T163
@pytest.mark.anyio
async def test_a_book_of_the_version_that_posted_is_not_told_again(
    cloud: FakeCloud, tmp_path: Path
) -> None:
    """What was posted stays settled; an end with an ID for a message never sent is owed."""
    desk = _desk(cloud, tmp_path)
    book = _known(desk)
    for key in ("posted", "stored"):
        cloud.op_start_agent(run=RUN, key=key, **ORDER)
        cloud.end(str(cloud.orders[-1]["order"]))
        view = cloud.op_status(order=str(cloud.orders[-1]["order"]))
        mark = book.mark(view)
        mark.post, mark.done = "0192d3a0-0000-7000-8000-0000000000c1", key == "posted"
    book.save()
    assert await _owed(_desk(cloud, tmp_path)) == [str(cloud.orders[1]["order"])]


# CA-T163
@pytest.mark.anyio
async def test_a_book_goes_only_with_its_last_order(cloud: FakeCloud, tmp_path: Path) -> None:
    desk = _desk(cloud, tmp_path)
    await desk.tend(set)  # no folder yet
    book = _known(desk)
    assert (tmp_path / "orders").stat().st_mode & 0o777 == 0o700
    cloud.end(str(cloud.op_start_agent(run=RUN, key="k", **ORDER)["order"]))
    await desk.tend(set)
    assert book.path.exists()
    cloud.orders.clear()  # the service has deleted it
    await desk.tend(lambda: {RUN})
    assert book.path.exists()  # its run is active
    await desk.tend(set)
    assert not book.path.exists()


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
    task = asyncio.ensure_future(desk.run(set))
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
        await desk.tend(set)
        await desk.tend(set)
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
