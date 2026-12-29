# SPDX-License-Identifier: Apache-2.0
"""Which background work of a session is still open (docs/spec/28-cloud-agents.md 7.3).

The table of 7.3 names every form in which work starts, is woken and ends. A result has its facts
in the member `toolUseResult`; where the copy has none, they stand in the text of the result.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from bothy_cloud_service.rows import Entry, blocks, content_of, text_of, time_of

__all__ = ["OpenTask", "open_tasks"]

_AGENT, _WORKFLOW, _COMMAND, _WATCH = "agent", "workflow", "command", "watch"
_KINDS = {
    "Agent": _AGENT,
    "Task": _AGENT,
    "SendMessage": _AGENT,
    "Workflow": _WORKFLOW,
    "Bash": _COMMAND,
    "Monitor": _WATCH,
}
# These end with the turn that started them, because the machine sleeps between turns.
_OF_ONE_TURN = frozenset({_COMMAND, _WATCH})
_STOP_TOOLS = frozenset({"TaskStop", "KillShell"})
# The text of their results is JSON with the same members.
_JSON_TOOLS = _STOP_TOOLS | {"SendMessage"}
_FINISHED = frozenset({"completed", "failed", "killed", "stopped"})
# The members of a result that hold the ID of a task which goes on.
_ID_MEMBERS = ("backgroundTaskId", "resumedAgentId", "revivedAgentId", "agentId", "taskId")
_STARTED = re.compile(
    r"\s*(?:Async agent launched|Command running in background|Monitor started"
    r"|Workflow launched in background|\[Tool call result not in this copy)"
)
# This line stands behind what the command had printed until then.
_SLOW = re.compile(
    r"^Command did not complete within [^\n]{0,80} moved to the background", re.MULTILINE
)
_NOTICE_HEAD_ENDS = re.compile(r"<summary>|</task-notification>")
_NOTICE_IDS = re.compile(r"<(?:tool-use-id|task-id)>([^<]+)<")
_WOKEN = re.compile(
    r"<task-notification>\s*<task-id>([^<]+)</task-id>\s*"
    r"<summary>[^<]* was resumed by the user</summary>"
)
_WORD = re.compile(r"[\w-]+")


@dataclass(frozen=True)
class OpenTask:
    """Work that goes on in the background.

    Attributes:
        kind: `agent`, `workflow`, `command` or `watch`.
        since: Unix time of its start, or of the message that woke it; None when unknown.
        ids: every ID by which a later entry can name it.
    """

    kind: str
    since: float | None
    ids: frozenset[str]


def open_tasks(entries: Sequence[Entry], begin: int) -> list[OpenTask]:
    """Return the work that is still open after `entries`, the oldest first.

    Agents and workflows go on across turns. Commands and watches from before `begin`, where the
    turn starts, and calls that got no result there are over.
    """
    calls: dict[str, tuple[Entry, float | None]] = {}
    tasks: list[OpenTask] = []
    for index, entry in enumerate(entries):
        if index == begin:
            calls = {}
            tasks = [task for task in tasks if task.kind not in _OF_ONE_TURN]
        if entry.get("isSidechain"):
            continue
        ended = set(_reported(entry))
        for call in blocks(entry, "tool_use"):
            calls[str(call.get("id"))] = (call, time_of(entry))
        started = _woken(entry)
        for result in blocks(entry, "tool_result"):
            call, _ = calls.pop(str(result.get("tool_use_id")), ({}, None))
            if result.get("is_error"):
                continue
            text = text_of(result.get("content"))
            facts = _facts(call, entry.get("toolUseResult"), text)
            ended |= _stopped(call, facts or {})
            started += _started(call, facts, text, time_of(entry))
        tasks = [task for task in tasks if not task.ids & ended] + started
    for name, (call, since) in calls.items():
        if _is_background_call(call):
            tasks.append(OpenTask(_KINDS[str(call.get("name"))], since, frozenset({name})))
    return sorted(tasks, key=lambda task: task.since or 0.0)


def _facts(call: Entry, details: object, text: str) -> Mapping[str, Any] | None:
    """The members of the result of `call`, None when the copy has only its text."""
    if isinstance(details, dict) and details:
        return details
    if call.get("name") not in _JSON_TOOLS:
        return None
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


def _started(
    call: Entry, facts: Mapping[str, Any] | None, text: str, since: float | None
) -> list[OpenTask]:
    """The work that goes on after this result of `call`: one task or none."""
    name = str(call.get("name"))
    ids = {str(facts[member]) for member in _ID_MEMBERS if facts and facts.get(member)}
    if facts and (
        facts.get("backgroundTaskId")
        or facts.get("resumedAgentId")
        or facts.get("status") == "async_launched"
        or name == "Monitor"
    ):
        goes_on = True
    else:
        # What a command printed can look like anything, so with members only they count.
        goes_on = (
            name in _KINDS
            and (facts is None or name != "Bash")
            and bool(_STARTED.match(text) or (name == "Bash" and _SLOW.search(text)))
        )
    if not goes_on:
        return []
    ids = ids or set(_WORD.findall(text))
    return [OpenTask(_KINDS.get(name, _AGENT), since, frozenset({*ids, str(call.get("id"))}))]


def _stopped(call: Entry, facts: Mapping[str, Any]) -> set[str]:
    """The IDs of the task that this successful result of `call` shows to be over."""
    asked = call.get("input")
    asked = asked if isinstance(asked, dict) else {}
    found: list[object] = []
    if call.get("name") in _STOP_TOOLS:
        found = [asked.get("task_id"), asked.get("shell_id"), facts.get("task_id")]
    elif call.get("name") == "TaskOutput":
        task = facts.get("task")
        if isinstance(task, dict) and task.get("status") in _FINISHED:
            found = [task.get("task_id")]
    return {str(one) for one in found if one}


def _notices(entry: Entry) -> str:
    """The text of `entry` if it can hold reports of the client about background work."""
    queued = entry.get("attachment")
    if entry.get("type") not in ("user", "attachment"):
        return ""
    return text_of(queued.get("prompt") if isinstance(queued, dict) else content_of(entry))


def _reported(entry: Entry) -> Iterator[str]:
    """The IDs of every task whose end this entry reports; a report without a status is none."""
    # Split first: a search from every opening tag to an end that is missing takes far too long.
    for notice in _notices(entry).split("<task-notification>")[1:]:
        end = _NOTICE_HEAD_ENDS.search(notice)
        if end is not None and "<status>" in notice[: end.start()]:
            yield from _NOTICE_IDS.findall(notice[: end.start()])


def _woken(entry: Entry) -> list[OpenTask]:
    """The agents that a person woke again, by the client's report about it."""
    names = _WOKEN.findall(_notices(entry))
    return [OpenTask(_AGENT, time_of(entry), frozenset({name})) for name in names]


def _is_background_call(call: Entry) -> bool:
    """Whether a call that has no result yet is work of its own."""
    asked = call.get("input")
    wanted = isinstance(asked, dict) and str(asked.get("run_in_background")).lower() == "true"
    return call.get("name") in ("Agent", "Task", "Workflow", "Monitor") or (
        call.get("name") == "Bash" and wanted
    )
