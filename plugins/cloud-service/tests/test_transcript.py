# SPDX-License-Identifier: Apache-2.0
"""What the entries of a transcript say. All entries are constructed (entries.py), none is a
recording of client 2.1.358."""

from __future__ import annotations

from typing import Any

import entries as e
import pytest

from bothy_cloud_service import transcript as t
from bothy_cloud_service.marker import marked, marker_of, new_marker

ID = "0123456789abcdef0123456789abcdef"
ASKED = e.user(marked(ID, "ja"))


def test_marker_leads_the_message() -> None:
    assert marked(ID, "--help").splitlines() == [f"[bothy-message {ID}]", "--help"]
    assert marker_of(marked(ID, "ja")) == ID
    assert marker_of("ja") is None
    assert marker_of("you sent:\n" + marked(ID, "ja")) is None
    assert len({new_marker() for _ in range(100)}) == 100


def test_where_a_message_counts_as_seen() -> None:
    text = marked(ID, "ja")
    blocks = e.entry("user", message={"role": "user", "content": [{"type": "text", "text": text}]})
    for entry in (e.user(text), e.queued(text), blocks):
        assert t.last_seen([e.says("x"), entry], ID) == 1


@pytest.mark.parametrize(
    "quote",
    [
        e.says(marked(ID, "ja")),
        e.returns("c1", marked(ID, "ja")),
        e.calls("Bash", "c1", command=marked(ID, "ja")),
        e.user(marked(ID, "ja"), isMeta=True),
        e.user(marked(ID, "ja"), isSidechain=True),
        e.user(marked(ID, "ja"), isCompactSummary=True),
        e.user(marked(ID, "ja"), rowSource="hook"),
        e.queued(marked(ID, "ja"), "task-notification"),
        e.user("quote: " + marked(ID, "ja")),
        {"type": "user", "message": None},
    ],
)
def test_a_quoted_marker_is_no_message(quote: dict[str, Any]) -> None:
    assert t.last_seen([quote], ID) is None


ENDED = [ASKED, e.says("Done."), e.stop()]
AGENT = e.calls("Agent", "a1", prompt="x")
STARTED = e.returns("a1", "Async agent launched successfully.", status="async_launched")
SHELL = e.calls("Bash", "b1", command="make", run_in_background=True)
SHELL_RUNS = e.returns("b1", "Command running in background with ID: t1.", backgroundTaskId="t1")
WATCH = e.calls("Monitor", "m1", command="until x")
WATCH_RUNS = e.returns("m1", "Monitor started (task t2).", taskId="t2")
FINISH = [e.says("Done."), e.stop()]


# CA-T10
@pytest.mark.parametrize(
    ("entries", "ended"),
    [
        (ENDED, True),
        (ENDED[:2], False),
        ([ASKED, e.stop()], False),  # nothing answered yet
        ([e.says("Old."), e.stop(), ASKED], False),  # the end of an earlier turn
        ([*ENDED, e.says("More.")], False),
        ([ASKED, e.says("Done."), e.stop(preventedContinuation=True)], False),
        ([ASKED, e.says("Done."), e.hook_feedback(), e.stop()], False),
        ([ASKED, e.says("Done."), e.hook_feedback(), e.stop(), *FINISH], True),
        ([ASKED, AGENT, *FINISH], False),
        ([ASKED, AGENT, e.returns("a1", "report", status="completed"), *FINISH], True),
        ([ASKED, AGENT, STARTED, *FINISH], False),
        ([ASKED, AGENT, STARTED, e.notice("a1", "x"), *FINISH], True),
        ([ASKED, SHELL, SHELL_RUNS, *FINISH], False),
        ([ASKED, SHELL, SHELL_RUNS, e.notice("b1", "t1", None), *FINISH], False),
        ([ASKED, SHELL, SHELL_RUNS, e.notice("b1", "t1"), *FINISH], True),
        ([ASKED, SHELL, SHELL_RUNS, e.notice("other", "t1", "failed"), *FINISH], True),
        ([ASKED, WATCH, WATCH_RUNS, *FINISH], False),
        ([ASKED, e.calls("TaskCreate", "c"), e.returns("c", "ok", taskId="3"), *FINISH], True),
        (
            [
                ASKED,
                SHELL,
                SHELL_RUNS,
                e.calls("TaskStop", "s", task_id="t1"),
                e.returns("s", "stopped"),
                *FINISH,
            ],
            True,
        ),
        # A follow-up read in the middle of a turn: the work of that turn counts.
        ([e.user("first"), SHELL, SHELL_RUNS, e.queued(marked(ID, "ja")), *FINISH], False),
        # Work of an earlier turn does not: the machine slept and its processes are gone.
        ([e.user("first"), SHELL, SHELL_RUNS, *FINISH, ASKED, *FINISH], True),
    ],
)
def test_end_of_a_turn(entries: list[dict[str, Any]], ended: bool) -> None:
    start = t.last_seen(entries, ID)
    assert start is not None
    found = t.turn_end(entries, start)
    assert (found is not None) is ended
    if ended:
        assert found == entries[-1]["uuid"]


def test_last_text() -> None:
    entries = [e.says("Before."), ASKED, e.says("One."), e.calls("Bash", "c"), e.says("Two.")]
    assert t.last_text(entries, 1) == "Two."
    assert t.last_text(entries[:2], 1) == ""


def test_compactions() -> None:
    entries = [e.compaction(100.0), e.says("x"), e.compaction(200.0)]
    assert t.compacted_since(entries, 150.0) == 2
    assert t.compacted_since(entries, 50.0) == 0
    assert t.compacted_since(entries, 250.0) is None
    assert t.compacted_since([e.compaction(None)], 250.0) == 0  # no time: it may be later
