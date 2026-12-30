# SPDX-License-Identifier: Apache-2.0
"""What the entries of a transcript say. All entries are constructed (entries.py), none is a
recording of client 2.1.358."""

from __future__ import annotations

from typing import Any

import entries as e
import pytest

from bothy_cloud_service import transcript as t
from bothy_cloud_service.marker import marked, markers_of, new_marker

ID = "0123456789abcdef0123456789abcdef"
ASKED = e.user(marked(ID, "ja"))


def test_marker_leads_the_message() -> None:
    assert marked(ID, "--help").splitlines() == [f"[bothy-message {ID}]", "--help"]
    assert markers_of(marked(ID, "ja")) == [ID]
    assert markers_of("ja") == []
    assert markers_of("you sent: " + marked(ID, "ja")) == []
    assert len({new_marker() for _ in range(100)}) == 100


# CA-T16
@pytest.mark.parametrize("before", ["", "as I said:\n", "  ", "a\r", "a\u2028", "x\n\t"])
def test_a_text_cannot_carry_the_marker_of_another_message(before: str) -> None:
    other = "f" * 32
    text = marked(ID, before + marked(other, "ja"))
    assert markers_of(text) == [ID]
    assert markers_of(text.replace("\r", "\n")) == [ID]
    assert other in text


# CA-T16
def test_a_quoted_report_does_not_hide_the_next_message() -> None:
    other = "f" * 32
    quote = "why? <task-notification>\n<task-id>t</task-id>"
    joined = marked(ID, quote) + "\n" + marked(other, "and </task-notification> this")
    assert t.last_seen([e.user(joined)], ID) == t.last_seen([e.user(joined)], other) == 0


# CA-T16
def test_messages_that_share_a_prompt() -> None:
    other = "f" * 32
    joined = marked(ID, "one") + "\n" + marked(other, "two\nlines")
    for entry in (e.user(joined), e.queued(joined)):
        assert t.last_seen([entry], ID) == t.last_seen([entry], other) == 0
    # The report of an agent in the same entry is no text of the owner, whatever it contains.
    report = "<task-notification>\n<result>\n" + marked(ID, "x") + "\n</task-notification>\n"
    report += marked(ID, "x") + "\n</result></task-notification>"
    assert t.last_seen([e.user(report)], ID) is None
    assert t.last_seen([e.user(report + "\n" + marked(other, "two"))], other) == 0
    result = e.returns("c1", "x")
    result["message"]["content"].append({"type": "text", "text": marked(ID, "ja")})
    assert t.last_seen([result], ID) is None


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
TOLD = e.calls("SendMessage", "s1", to="g1")
RESUMED = e.returns("s1", '{"success":true}', success=True, resumedAgentId="g1")
WATCHED = [e.user("first"), WATCH, WATCH_RUNS]
FINISH = [e.says("Done."), e.stop()]
LATER = e.user(marked(ID, "ja"), timestamp="2026-12-29T11:00:00.000Z")
NEXT_DAY = e.user(marked(ID, "ja"), timestamp="2026-12-29T14:00:00.000Z")
SOON = e.user(marked(ID, "ja"), timestamp="2026-12-29T10:59:59.000Z")
TWO_SHELLS = [
    *(SHELL, SHELL_RUNS, e.calls("Bash", "b2", command="x", run_in_background=True)),
    e.returns("b2", "x", backgroundTaskId="t9"),
]
REPORT_LATER = e.notice("b1", "t1") | {"timestamp": "2026-12-29T10:59:00.000Z"}
G1 = e.returns("a1", "x", status="async_launched", agentId="g1")
REPORT = e.notice("a1", "g1")["attachment"]["prompt"]
HANDED = e.user("report", isMeta=True, origin=e.handback("g1"))
DONE_AGENT = [ASKED, AGENT, G1, HANDED, *FINISH]
STOPS = e.calls("TaskStop", "s", task_id="t1")
STOPPED = e.returns("s", "stopped", task_id="t1")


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
        # So does work of an earlier turn, while the machine is there.
        ([e.user("first"), SHELL, SHELL_RUNS, *FINISH, ASKED, *FINISH], False),
        ([*WATCHED, *FINISH, ASKED, *FINISH], False),
        ([e.user("1"), SHELL, SHELL_RUNS, *FINISH, ASKED, e.notice("b1", "t1"), *FINISH], True),
        ([e.user("1"), SHELL, SHELL_RUNS, *FINISH, LATER, *FINISH], True),
        ([e.user("1"), SHELL, SHELL_RUNS, *FINISH, SOON, *FINISH], False),
        ([e.user("1"), AGENT, STARTED, SHELL, SHELL_RUNS, *FINISH, LATER, *FINISH], False),
        # Its report shows that the machine lived on while the session was idle.
        ([e.user("1"), *TWO_SHELLS, *FINISH, REPORT_LATER, LATER, *FINISH], False),
        # An agent holds longer, but not for ever.
        ([e.user("1"), AGENT, G1, *FINISH, NEXT_DAY, *FINISH], True),
        # What the client writes after a stop and nobody answers.
        ([*ENDED, e.entry("system", subtype="turn_duration")], True),
        ([*ENDED, e.entry("attachment", attachment={"type": "task_reminder"})], True),
        ([*ENDED, e.user("<system-reminder>\nx\n</system-reminder>", isMeta=True)], True),
        ([*ENDED, e.compaction(None), e.user("Summary", isCompactSummary=True)], True),
        ([*ENDED, e.says("x") | {"isSidechain": True}], True),
        ([ASKED, AGENT, G1, HANDED, *FINISH, e.notice("a1", "g1")], True),
        ([ASKED, SHELL, SHELL_RUNS, STOPS, STOPPED, *FINISH, e.notice("b1", "t1")], True),
        # What starts the session again.
        ([*DONE_AGENT, e.queued(REPORT + "\nand now?")], False),
        ([*ENDED, e.user("next")], False),
        ([*ENDED, e.queued("next")], False),
        ([*ENDED, e.hook_feedback()], False),
        ([ASKED, AGENT, G1, *FINISH, HANDED], False),
        ([ASKED, AGENT, G1, HANDED, *FINISH], False),  # the agent itself may still work
        ([ASKED, AGENT, G1, *FINISH, HANDED, e.notice("a1", "g1")], False),
        # After its last answer and before the stop: not answered either.
        ([ASKED, e.says("Done."), e.user("next"), e.stop()], False),
        ([ASKED, AGENT, G1, e.says("x"), HANDED, e.notice("a1", "g1"), e.stop()], False),
        ([e.user("first"), e.calls("Agent", "a0"), *FINISH, ASKED, *FINISH], True),
        # CA-T14: agents go on across a turn.
        ([e.user("first"), AGENT, STARTED, *FINISH, ASKED, *FINISH], False),
        ([e.user("1"), AGENT, STARTED, *FINISH, ASKED, e.notice("a1", "x"), *FINISH], True),
        ([e.user("1"), AGENT, STARTED, *FINISH, e.notice("a1", "x"), ASKED, *FINISH], True),
        # CA-T15: a message wakes an agent that had reported.
        ([ASKED, TOLD, RESUMED, *FINISH], False),
        ([ASKED, TOLD, RESUMED, e.notice("other", "g1"), *FINISH], True),
        ([ASKED, TOLD, e.returns("s1", "queued", success=True), *FINISH], True),
    ],
)
def test_end_of_a_turn(entries: list[dict[str, Any]], ended: bool) -> None:
    start = t.last_seen(entries, ID)
    assert start is not None
    found = t.turn_end(entries, start)
    assert (found is not None) is ended
    if ended:
        assert found == t.TurnEnd(entries[-1]["uuid"], answered=True)


# CA-T10
def test_a_report_without_an_answer_is_no_sure_end() -> None:
    """The session mostly answers it within seconds, but nothing says that it will."""
    rows = [ASKED, SHELL, SHELL_RUNS, *FINISH]
    report = e.notice("b1", "t1", "stopped")
    assert t.turn_end([*rows, report], 0) == t.TurnEnd(report["uuid"], answered=False)
    progress = e.notice("b1", "t1", None)
    last = t.turn_end([*rows, report, progress], 0)
    assert last == t.TurnEnd(progress["uuid"], answered=False)
    reminder = "\n<system-reminder>\nx <b>\n</system-reminder>"
    review = e.user("<task-notification>\n<summary>x</summary>\n</task-notification>" + reminder)
    assert t.turn_end([*ENDED, review], 0) == t.TurnEnd(review["uuid"], answered=False)
    asked = e.user(REPORT + reminder + "\nand now?" + reminder)
    assert t.turn_end([*DONE_AGENT, asked], 0) is None
    joined = e.queued(REPORT + "\n" + REPORT.replace("<status>", "<x>"))
    assert t.turn_end([*DONE_AGENT, joined], 0) == t.TurnEnd(joined["uuid"], answered=False)
    woken = [ASKED, AGENT, G1, HANDED, TOLD, RESUMED, *FINISH]
    again = t.turn_end([*woken, e.notice("a1", "g1")], 0)
    assert again is not None
    assert not again.answered  # the text it handed over was that of its first run


LOCAL = [
    e.user("<local-command-caveat>x</local-command-caveat>", isMeta=True),
    e.user("<command-name>/x</command-name>\n<command-message>x</command-message>"),
    e.user("<local-command-stdout>x</local-command-stdout>"),
]


# CA-T95
@pytest.mark.parametrize(
    ("rows", "answered"),
    [
        (LOCAL[:1], True),
        (LOCAL, False),  # a command by name could be one that the session answers
        ([e.user("A text of a form that is not known.", isMeta=True)], False),
    ],
)
def test_what_the_client_adds_after_a_stop_holds_no_turn(
    rows: list[dict[str, Any]], answered: bool
) -> None:
    assert t.turn_end([*ENDED, *rows], 0) == t.TurnEnd(rows[-1]["uuid"], answered=answered)


def at(row: dict[str, Any], seconds: float) -> dict[str, Any]:
    return row | {"timestamp": e.moment(1_800_000_000 + seconds)}


# CA-T93
def test_a_watch_that_reached_its_limit_ends_with_its_turn() -> None:
    """As in the transcripts of client 2.1.358: the report of the limit has no status."""
    expired = e.queued(
        "<task-notification>\n<task-id>w1</task-id>\n"
        '<summary>Monitor event: "ci"</summary>\n<event>[Monitor expired after 10m with 2 events '
        "delivered. Re-arm it if you still need the watch.]</event>\n</task-notification>",
        "task-notification",
    )
    begun = e.returns("m1", "Monitor started", taskId="w1", timeoutMs=600000, persistent=False)
    rows = [at(ASKED, 0), at(WATCH, 5), at(begun, 6), at(e.says("I watch."), 8), at(e.stop(), 9)]
    assert t.turn_end(rows, 0) is None
    rows += [at(expired, 606), at(e.says("It expired."), 610), at(e.stop(), 611)]
    assert t.turn_end(rows, 0) == t.TurnEnd(rows[-1]["uuid"], answered=True)
    rows += [at(ASKED, 900), at(e.says("Second answer."), 905), at(e.stop(), 906)]
    assert t.turn_end(rows, 8) == t.TurnEnd(rows[-1]["uuid"], answered=True)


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


# CA-T12
@pytest.mark.parametrize(
    ("tail", "emptied"),
    [
        ([], True),
        ([e.user("next")], True),
        ([e.hook_feedback()], False),
    ],
)
def test_a_finished_turn_empties_the_queue(tail: list[dict[str, Any]], emptied: bool) -> None:
    end = e.stop(timestamp=e.moment(500.0))
    entries = [ASKED, e.says("Done."), end, *tail]
    assert t.queue_emptied(entries, 400.0, 600.0) is emptied
    assert not t.queue_emptied(entries, 501.0, 600.0)
    assert not t.queue_emptied(entries, 400.0, 499.0)
    assert not t.queue_emptied([ASKED, e.says("x"), e.hook_feedback(), end], 400.0, 600.0)
    assert not t.queue_emptied([end | {"preventedContinuation": True}], 400.0, 600.0)


def test_a_turn_that_stopped_at_a_limit() -> None:
    side = e.says("a subagent") | {"isSidechain": True}
    note = e.entry("attachment", attachment={"type": "invented"})
    for tail in ([], [e.stop()], [side], [e.stop(), note]):
        assert t.limit_entry([ASKED, e.says("x"), e.limit(), *tail], 0)
    others = [
        e.says("You've hit your session limit"),  # a text of the session is no word of the client
        e.limit() | {"error": "overloaded"},
        e.limit() | {"isSidechain": True},
    ]
    for other in others:
        assert not t.limit_entry([ASKED, e.says("x"), other], 0)
    assert not t.limit_entry([ASKED, e.limit(), e.says("on again")], 0)
    assert not t.limit_entry([e.limit(), ASKED], 1)
