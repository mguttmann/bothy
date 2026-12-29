# SPDX-License-Identifier: Apache-2.0
"""Every form that starts, wakes or ends background work: the rows of the table in
docs/spec/28-cloud-agents.md section 7.3. All entries are constructed (entries.py); the names of
the members were read from a client, their contents are invented."""

from __future__ import annotations

import json
import time
from typing import Any

import entries as e
import pytest

from bothy_cloud_service.background import background_of, open_tasks, silent_too_long
from bothy_cloud_service.marker import marked
from bothy_cloud_service.settings import SILENCE

Rows = list[dict[str, Any]]


def bare(call: str, text: str) -> dict[str, Any]:
    """A result without the member `toolUseResult`."""
    row = e.returns(call, text)
    row.pop("toolUseResult")
    return row


def failed(call: str, text: str = "No such task") -> dict[str, Any]:
    row = e.returns(call, text)
    row["message"]["content"][0]["is_error"] = True
    return row


def told(summary: str, rest: str = "", ids: str = "<task-id>t1</task-id>\n") -> dict[str, Any]:
    """A report without a status."""
    text = f"<task-notification>\n{ids}<summary>{summary}</summary>\n{rest}</task-notification>"
    return e.queued(text, "task-notification")


def event(text: str) -> dict[str, Any]:
    return told('Monitor event: "ci"', f"<event>{text}</event>\n")


def interim() -> dict[str, Any]:
    note = "This agent stopped with background work of its own still running. It may resume."
    return told(
        "x", "", f"<task-id>t1</task-id>\n<status>completed</status>\n<note>{note}</note>\n"
    )


AGENT = [e.calls("Agent", "c1", prompt="x")]
FLOW = [e.calls("Workflow", "c1", script="x")]
SHELL = [e.calls("Bash", "c1", command="x", run_in_background=True)]
SLOW = [e.calls("Bash", "c1", command="x")]
WATCH = [e.calls("Monitor", "c1", command="x")]
CALL = [e.calls("mcp__example__build", "c1", target="x")]
TELL = [e.calls("SendMessage", "c1", to="t1", message="x")]
MOVED = "Command was moved to the background (ID: t1) so that a message can reach you"
BY_HAND = "Command was manually backgrounded by user with ID: t1. Output: /x/t1.out"
CALL_MOVED = 'MCP tool "example/build" was moved to the background as task t1. x'
LATE = "some output\nCommand did not complete within its 2m timeout and was moved to the background"
WOKEN = {"success": True, "message": "x", "resumedAgentId": "t1"}

STARTS: dict[str, tuple[Rows, str]] = {
    "agent": (
        [*AGENT, e.returns("c1", "Async agent launched", status="async_launched", agentId="t1")],
        "agent",
    ),
    "agent, text only": ([*AGENT, bare("c1", "Async agent launched.\nagentId: t1 (x)")], "agent"),
    "agent elsewhere": (
        [*AGENT, e.returns("c1", "x", status="remote_launched", taskId="t1")],
        "agent",
    ),
    "workflow": (
        [*FLOW, e.returns("c1", "Workflow launched", status="async_launched", taskId="t1")],
        "workflow",
    ),
    "workflow, text only": (
        [*FLOW, bare("c1", "Workflow launched in background. Task ID: t1\nSummary: x")],
        "workflow",
    ),
    "command": ([*SHELL, e.returns("c1", "x", backgroundTaskId="t1")], "command"),
    "command, text only": (
        [*SHELL, bare("c1", "Command running in background with ID: t1. Output: /x/t1.out")],
        "command",
    ),
    "slow command": (
        [*SLOW, e.returns("c1", LATE, backgroundTaskId="t1", timedOutAfterMs=1)],
        "command",
    ),
    "slow command, text only": ([*SLOW, bare("c1", LATE + " (ID: t1).")], "command"),
    "moved command, text only": ([*SLOW, bare("c1", MOVED)], "command"),
    "command moved by hand": (
        [*SLOW, e.returns("c1", BY_HAND, backgroundTaskId="t1", backgroundedByUser=True)],
        "command",
    ),
    "command moved by hand, text only": ([*SLOW, bare("c1", BY_HAND)], "command"),
    "moved call": ([*CALL, e.returns("c1", CALL_MOVED)], "tool"),
    "moved call, text only": ([*CALL, bare("c1", CALL_MOVED)], "tool"),
    "watch": ([*WATCH, e.returns("c1", "x", taskId="t1", persistent=False)], "watch"),
    "watch, text only": ([*WATCH, bare("c1", "Monitor started (task t1, expires in 5m)")], "watch"),
    "woken agent": ([*TELL, e.returns("c1", json.dumps(WOKEN), **WOKEN)], "agent"),
    "woken agent, text only": ([*TELL, bare("c1", json.dumps(WOKEN))], "agent"),
    "woken under a new ID": (
        [*TELL, e.returns("c1", "x", success=True, resumedAgentId="t0", revivedAgentId="t1")],
        "agent",
    ),
    "woken by a person": (
        [
            e.queued(
                "<task-notification>\n<task-id>t1</task-id>\n"
                '<summary>Agent "x" was resumed by the user</summary>\n</task-notification>',
                "task-notification",
            )
        ],
        "agent",
    ),
    "woken by another agent": (
        [told('Agent "x" is working again: another agent (y) sent it a message after it stopped')],
        "agent",
    ),
    "woken by a new client": (
        [told('Agent "x" was restarted after the previous session ended')],
        "agent",
    ),
    "agent that waits for its own work": (
        [*AGENT, e.returns("c1", "x", status="async_launched", agentId="t1"), interim()],
        "agent",
    ),
    "result not in the copy": (
        [*SHELL, bare("c1", "[Tool call result not in this copy, t1]")],
        "command",
    ),
}

STOPPED = {"message": "x", "task_id": "t1", "task_type": "local_workflow", "command": "x"}
SEVERAL = (
    "<task-notification>\n<task-id>t0</task-id>\n<task-id>t1</task-id>\n"
    "<status>stopped</status>\n<summary>x</summary>\n</task-notification>"
)
ENDS: dict[str, Rows] = {
    "report": [e.notice("other", "t1")],
    "failure": [e.notice("other", "t1", "failed")],
    "kill": [e.notice("other", "t1", "killed")],
    "report as a prompt": [e.user(e.notice("other", "t1")["attachment"]["prompt"])],
    "one report for several": [e.queued(SEVERAL, "task-notification")],
    "watch expired": [event("[Monitor expired after 10m with 2 events delivered. Re-arm it.]")],
    "watch expired, one event": [event("[Monitor expired after 10m with 1 event delivered. x]")],
    "watch expired, no events": [event("[Monitor expired after 5m with no events. x]")],
    "watch timed out": [event("[Monitor timed out after 10m. x]")],
    "watch stopped": [event("[Monitor stopped (x) too much output. x]")],
    "subscription over": [event("[Subscription ended: x]")],
    "socket closed": [event("[WebSocket closed: 1000]")],
    "socket failed": [event("[WebSocket error: x]")],
    "no longer tracked": [told("Tracking of a background MCP task stopped.")],
    "no longer checked": [
        told("Claude Code has stopped checking on a background MCP task. Its outcome is not known.")
    ],
    "reports to another agent": [
        told(
            'Agent "x", which was waiting on its own background work, was resumed by another '
            "agent (y) and now reports to that agent."
        )
    ],
    "TaskStop": [e.calls("TaskStop", "s", task_id="t1"), e.returns("s", "x", **STOPPED)],
    "TaskStop, text only": [e.calls("TaskStop", "s"), bare("s", json.dumps(STOPPED))],
    "TaskStop of what is over": [
        e.calls("TaskStop", "s", task_id="t1"),
        failed("s", "<tool_use_error>Task t1 is not running (status: completed)</tool_use_error>"),
    ],
    "TaskStop of what is unknown": [
        e.calls("TaskStop", "s", task_id="t1"),
        failed("s", "No task found with ID: t1"),
    ],
    "KillShell": [e.calls("KillShell", "s", shell_id="t1"), e.returns("s", "x")],
    "TaskOutput": [
        e.calls("TaskOutput", "s", task_id="t1"),
        e.returns(
            "s", "x", retrieval_status="success", task={"task_id": "t1", "status": "completed"}
        ),
    ],
}

NO_ENDS: dict[str, Rows] = {
    "progress": [e.notice("c1", "t1", None)],
    "event": [event("build 3 of 5")],
    "events left out": [event("[4 events suppressed. x]")],
    "event that quotes an end": [event("log: [Monitor expired after 10m with no events. x]")],
    "end with more behind it": [event("[Monitor stopped (x) x]\nnext line")],
    "end with more before it": [event("line\n[Monitor stopped (x) x]")],
    "end in the name of a watch": [told('Monitor event: "[Monitor stopped (x) x]"')],
    "end in the name of an agent": [
        told('Agent "Tracking of a background MCP task stopped." has news')
    ],
    "status in an event": [event("&lt;status>completed&lt;/status>")],
    "status behind the event": [
        told('Monitor event: "ci"', "<event>a < b</event>\n<status>failed</status>\n")
    ],
    "still checked": [
        told("Claude Code cannot follow a background MCP task on its server. It is still checking.")
    ],
    "agent waits for its own work": [interim()],
    "report of another": [e.notice("other", "t10")],
    "quote of the owner": [
        e.user(marked("0" * 32, "look: " + e.notice("c1", "t1")["attachment"]["prompt"]))
    ],
    "failed TaskStop": [e.calls("TaskStop", "s", task_id="t1"), failed("s")],
    "TaskOutput too early": [
        e.calls("TaskOutput", "s", task_id="t1"),
        e.returns(
            "s", "x", retrieval_status="timeout", task={"task_id": "t1", "status": "running"}
        ),
    ],
}


# CA-T14, CA-T15
@pytest.mark.parametrize("end", ENDS)
@pytest.mark.parametrize("start", STARTS)
def test_every_start_with_every_end(start: str, end: str) -> None:
    rows, kind = STARTS[start]
    [task] = open_tasks(rows, 0)
    assert task.kind == kind
    assert open_tasks([*rows, *ENDS[end]], 0) == []


@pytest.mark.parametrize("start", STARTS)
@pytest.mark.parametrize("row", NO_ENDS)
def test_what_ends_nothing(row: str, start: str) -> None:
    assert len(open_tasks([*STARTS[start][0], *NO_ENDS[row]], 0)) == 1


@pytest.mark.parametrize("start", STARTS)
def test_all_work_outlives_its_turn(start: str) -> None:
    rows, kind = STARTS[start]
    assert [task.kind for task in open_tasks([*rows, e.says("x")], len(rows))] == [kind]


@pytest.mark.parametrize(
    "rows",
    [
        [*AGENT, e.returns("c1", "report", status="completed", agentId="t1")],
        [*AGENT, bare("c1", "report")],
        [*AGENT, failed("c1")],
        [*FLOW, failed("c1")],
        [*WATCH, failed("c1")],
        [*TELL, e.returns("c1", "x", success=True, message="queued")],
        [*TELL, bare("c1", '{"success":true}')],
        [*SLOW, e.returns("c1", "Command running in background with ID: t1", stdout="x")],
        [*SLOW, bare("c1", "x: Command running in background with ID: t1")],
        [*SLOW, bare("c1", '{"backgroundTaskId":"t1"}')],
        [e.calls("TaskCreate", "c1"), e.returns("c1", "x", taskId="t1")],
    ],
)
def test_what_starts_nothing(rows: Rows) -> None:
    assert open_tasks(rows, 0) == []


@pytest.mark.parametrize("call", [AGENT, FLOW, SHELL, WATCH])
def test_a_call_without_its_result(call: Rows) -> None:
    assert len(open_tasks(call, 0)) == 1
    assert open_tasks([*call, e.says("x")], 1) == []


# CA-T93
@pytest.mark.parametrize("form", ["expired after 10m with no events.", "timed out after 10m."])
def test_a_time_limit_that_is_not_reached_is_an_echo(form: str) -> None:
    """The one form of an end whose truth can be checked: the start names the limit."""
    begun = e.returns("c1", "x", taskId="t1", timeoutMs=600000, persistent=False)
    begun["timestamp"] = e.moment(1000.0)
    row = event(f"[Monitor {form}]")
    assert len(open_tasks([*WATCH, begun, row | {"timestamp": e.moment(1500.0)}], 0)) == 1
    assert open_tasks([*WATCH, begun, row | {"timestamp": e.moment(1600.0)}], 0) == []


def test_a_moved_call_ends_with_its_late_result() -> None:
    work = background_of([*STARTS["moved call"][0], e.returns("c1", "the outcome")], 0)
    assert work.open == []
    assert work.reports == {2}
    copied = STARTS["command"][0]  # the same result again says nothing new
    assert len(open_tasks([*copied, copied[-1]], 0)) == 1


@pytest.mark.parametrize("limit", [10**400, 2**70, -1, 0, True, 1e300, "x", None])
def test_an_absurd_time_limit_is_none(limit: object) -> None:
    begun = e.returns("c1", "x", taskId="t1", timeoutMs=limit)
    [task] = open_tasks([*WATCH, begun], 0)
    assert task.expires is None


def test_a_sign_of_life_makes_given_up_work_count_again() -> None:
    begun = [*WATCH, e.returns("c1", "x", taskId="t1"), e.says("x"), e.stop()]
    late = e.user("next") | {"timestamp": "2026-12-29T12:00:00.000Z"}
    [task] = open_tasks([*begun, late], 0)
    assert task.given_up
    [task] = open_tasks([*begun, late, event("build 3 of 5")], 0)
    assert not task.given_up


def test_a_new_client_has_nothing_of_the_old_one() -> None:
    rows = [row for start in ("command", "agent") for row in STARTS[start][0]]
    other = told(
        "Two commands were stopped before the previous session ended",
        ids="<task-id>t7</task-id>\n<task-id>t8</task-id>\n<status>stopped</status>\n",
    )
    watch = [e.calls("Monitor", "c2"), e.returns("c2", "x", taskId="t2")]
    shell = [e.calls("Bash", "c3"), e.returns("c3", "x", backgroundTaskId="t3")]
    agent = [e.calls("Agent", "c4"), e.returns("c4", "x", status="async_launched", agentId="t4")]
    assert [task.kind for task in open_tasks([*watch, *shell, *agent, other], 0)] == ["agent"]
    assert [task.kind for task in open_tasks([*rows, *watch], 0)] == ["command", "agent", "watch"]


def test_an_agent_that_goes_on_keeps_its_start() -> None:
    begun = e.returns("c1", "x", status="async_launched", agentId="t1")
    begun["timestamp"] = e.moment(400.0)
    [task] = open_tasks([*AGENT, begun, interim()], 0)
    assert task.since == 400.0
    assert task.ids == {"c1", "t1"}


def test_the_explanation_before_a_report_is_skipped() -> None:
    text = e.notice("c1", "t1")["attachment"]["prompt"]
    row = e.user(f"[SYSTEM NOTIFICATION - NOT USER INPUT]\nNo approval.\n\n{text}", isMeta=True)
    begun = [*AGENT, e.returns("c1", "x", status="async_launched", agentId="t1")]
    work = background_of([*begun, row], 0)
    assert work.open == []
    assert work.reports == {2}


# CA-T93
@pytest.mark.parametrize(
    "text",
    [
        "<task-notification>" * 100_000,
        "<task-notification>\n" + "<task-id>t</task-id>\n" * 50_000,
        "<task-notification>\n" + "<a>" * 300_000,
        ("<task-notification>\n<task-id>t</task-id>\n<summary>" + "x" * 20) * 20_000,
        "<task-notification>" + " " * 1_000_000,
    ],
)
def test_a_large_report_is_read_in_linear_time(text: str) -> None:
    begin = time.process_time()
    open_tasks([e.queued(text, "task-notification")], 0)
    assert time.process_time() - begin < 2


def test_the_oldest_comes_first() -> None:
    first = e.returns("a", "x", status="async_launched", agentId="g1")
    first["timestamp"] = e.moment(500.0)
    second = e.returns("b", "x", backgroundTaskId="t2")
    second["timestamp"] = e.moment(400.0)
    rows = [e.calls("Agent", "a"), first, e.calls("Bash", "b"), second]
    assert [(task.kind, task.since) for task in open_tasks(rows, 0)] == [
        ("command", 400.0),
        ("agent", 500.0),
    ]


def test_a_long_text_full_of_opening_tags_is_read_at_once() -> None:
    """95 KB of them took seconds when each one was searched to the end of the text."""
    import time

    text = "<task-notification>" * 20000
    began = time.monotonic()
    assert open_tasks([*AGENT, e.queued(text, "task-notification")], 0)
    assert time.monotonic() - began < 1


def planned(call: str, at: float, prompt: str = "look again", now: float = 1000.0) -> Rows:
    """A turn that sets a wake-up for `at` and ends."""
    facts = {"scheduledFor": int(at * 1000), "clampedDelaySeconds": 60}
    rows = [
        e.calls("ScheduleWakeup", call, delaySeconds=60, prompt=prompt),
        e.returns(call, "Next wakeup scheduled for 10:00:00 (in 200s).", **facts),
        e.says("later"),
        e.stop(),
    ]
    return [row | {"timestamp": e.moment(now)} for row in rows]


def wakes(at: float, prompt: str = "look again") -> dict[str, Any]:
    return e.user(prompt, isMeta=True) | {"timestamp": e.moment(at)}


# CA-T111
def test_a_wake_up_is_open_until_it_comes() -> None:
    rows = planned("c1", 1200.0)
    [task] = open_tasks(rows, 0)
    assert (task.kind, task.expires, task.since) == ("wakeup", 1200.0, 1000.0)
    assert not silent_too_long([task], 1e6, SILENCE)
    assert open_tasks([*rows, wakes(1200.0)], 0) == []
    queued = e.queued("look again") | {"timestamp": e.moment(1200.0)}
    assert open_tasks([*rows, queued], 0) == []
    assert len(open_tasks([*rows, wakes(1200.0, "another text")], 0)) == 1
    owner = e.user("look again") | {"timestamp": e.moment(1100.0)}
    assert len(open_tasks([*rows, owner], 0)) == 1


def test_a_wake_up_without_members() -> None:
    rows = planned("c1", 0.0)
    del rows[1]["toolUseResult"]
    [task] = open_tasks(rows, 0)
    assert task.expires == 1200.0


def test_of_two_wake_ups_alike_the_first_one_comes() -> None:
    rows = [*planned("c1", 1900.0), *planned("c2", 1200.0)]
    [task] = open_tasks([*rows, wakes(1200.0)], 0)
    assert task.expires == 1900.0


def test_a_cancelled_wake_up_is_over() -> None:
    rows = [*planned("c1", 1200.0), *planned("c2", 1900.0, "other")]
    cancel = e.calls("ScheduleWakeup", "c3", stop=True)
    assert open_tasks([*rows, cancel, bare("c3", "Cancelled 2 pending wakeups.")], 0) == []
    assert len(open_tasks([*rows, cancel, failed("c3")], 0)) == 2


@pytest.mark.parametrize("last", [1000.0, 1500.0])
def test_a_wake_up_that_never_comes_holds_nothing(last: float) -> None:
    """Ten minutes of silence after its time; a session at work gets it only at its next stop."""
    end = e.stop() | {"timestamp": e.moment(last)}
    rows = [*planned("c1", 1200.0), end]
    due = max(1200.0, last) + 600.0
    assert len(open_tasks(rows, 0, silence=due - last - 1)) == 1
    assert open_tasks(rows, 0, silence=due - last) == []
    late = e.user("next") | {"timestamp": e.moment(due)}
    assert open_tasks([*rows, late], 0) == []
