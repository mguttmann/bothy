# SPDX-License-Identifier: Apache-2.0
"""Every form that starts, wakes or ends background work: the rows of the table in
docs/spec/28-cloud-agents.md section 7.3. All entries are constructed (entries.py); the names of
the members were read from a client, their contents are invented."""

from __future__ import annotations

import json
from typing import Any

import entries as e
import pytest

from bothy_cloud_service.background import open_tasks
from bothy_cloud_service.marker import marked

Rows = list[dict[str, Any]]


def bare(call: str, text: str) -> dict[str, Any]:
    """A result without the member `toolUseResult`."""
    row = e.returns(call, text)
    row.pop("toolUseResult")
    return row


def failed(call: str) -> dict[str, Any]:
    row = e.returns(call, "No such task")
    row["message"]["content"][0]["is_error"] = True
    return row


AGENT = [e.calls("Agent", "c1", prompt="x")]
FLOW = [e.calls("Workflow", "c1", script="x")]
SHELL = [e.calls("Bash", "c1", command="x", run_in_background=True)]
SLOW = [e.calls("Bash", "c1", command="x")]
WATCH = [e.calls("Monitor", "c1", command="x")]
TELL = [e.calls("SendMessage", "c1", to="t1", message="x")]
MOVED = "Command was moved to the background (ID: t1) so that a message can reach you"
LATE = "some output\nCommand did not complete within its 2m timeout and was moved to the background"
WOKEN = {"success": True, "message": "x", "resumedAgentId": "t1"}

STARTS: dict[str, tuple[Rows, str]] = {
    "agent": (
        [*AGENT, e.returns("c1", "Async agent launched", status="async_launched", agentId="t1")],
        "agent",
    ),
    "agent, text only": ([*AGENT, bare("c1", "Async agent launched.\nagentId: t1 (x)")], "agent"),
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
    "TaskStop": [e.calls("TaskStop", "s", task_id="t1"), e.returns("s", "x", **STOPPED)],
    "TaskStop, text only": [e.calls("TaskStop", "s"), bare("s", json.dumps(STOPPED))],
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
