# SPDX-License-Identifier: Apache-2.0
"""Which background work of a session is still open (docs/spec/28-cloud-agents.md 7.3).

The table of 7.3 names every form in which work starts, is woken and ends. A result has its facts
in the member `toolUseResult`; where the copy has none, they stand in the text of the result.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from bothy_cloud_service.notices import Meaning, Notice, notices_in
from bothy_cloud_service.rows import Entry, blocks, content_of, is_stop, text_of, time_of
from bothy_cloud_service.settings import CLOCK_SKEW, SILENCE, Silence

__all__ = ["Background", "OpenTask", "background_of", "open_tasks", "silent_too_long"]

_AGENT, _WORKFLOW, _COMMAND, _WATCH, _TOOL = "agent", "workflow", "command", "watch", "tool"
_WAKEUP = "wakeup"
_KINDS = {
    "Agent": _AGENT,
    "Task": _AGENT,
    "SendMessage": _AGENT,
    "Workflow": _WORKFLOW,
    "Bash": _COMMAND,
    "Monitor": _WATCH,
}
# These run in the client or on its machine alone and end with it.
_OF_THE_MACHINE = frozenset({_COMMAND, _WATCH, _TOOL})
_STOP_TOOLS = frozenset({"TaskStop", "KillShell"})
# What they answer for a task that is over already, by the program text of client 2.1.358.
_NOT_THERE = re.compile(
    r"\s*(?:<tool_use_error>)?(?:Error: )?"
    r"(?:No task found with ID: |Task [\w-]+ is not running \(status: )"
)
_PLANNED = re.compile(r"Next wakeup scheduled for [\d:]{4,8} \(in (\d{1,6})s\)")
# The text of their results is JSON with the same members.
_JSON_TOOLS = _STOP_TOOLS | {"SendMessage"}
_LAUNCHED = ("async_launched", "remote_launched")
_FINISHED = frozenset({"completed", "failed", "killed", "stopped"})
# The members of a result that hold the ID of a task which goes on.
_ID_MEMBERS = ("backgroundTaskId", "resumedAgentId", "revivedAgentId", "agentId", "taskId")
_STARTED = re.compile(
    r"\s*(?:Async agent launched|Command running in background|Monitor started"
    r"|Workflow launched in background|\[Tool call result not in this copy)"
)
# This line stands behind what the command had printed until then.
_SLOW = re.compile(
    r"^Command (?:did not complete within [^\n]{0,80} moved to the background"
    r"|was moved to the background|was manually backgrounded by user)",
    re.MULTILINE,
)
_MOVED_CALL = re.compile(r"MCP tool \"[^\n]* the background as task ([\w-]+)")
_LONGEST = 10**12  # milliseconds; a time limit above that is none
_WORD = re.compile(r"[\w-]+")
_WAKEUP_GRACE = 600.0
"""Seconds of silence after its time until a wake-up that did not come is taken for lost."""


@dataclass(frozen=True)
class OpenTask:
    """Work that goes on in the background.

    Attributes:
        kind: `agent`, `workflow`, `command`, `watch`, `tool` for a call of an MCP tool, or
            `wakeup` for a turn that the session planned for itself.
        since: Unix time of its start, or of the message that woke it; None when unknown.
        ids: every ID by which a later entry can name it.
        handed_over: whether an agent gave its text to the session already.
        expires: Unix time at which a watch ends by itself or a wake-up is due, None without a
            known one.
        given_up: whether a message came after a silence longer than its limit. It holds no turn
            any more, but its outcome is still not known.
        prompt: the text with which a wake-up comes.
    """

    kind: str
    since: float | None
    ids: frozenset[str]
    handed_over: bool = False
    expires: float | None = None
    given_up: bool = False
    prompt: str = ""


@dataclass(frozen=True)
class Background:
    """The background work of a session.

    Attributes:
        open: the work without an end, the oldest first and given up work last.
        reports: indexes of the entries that only report about background work, and of the late
            results of calls that went there.
        settled: those of them whose outcome the session had before; it answers none of them.
    """

    open: list[OpenTask]
    reports: frozenset[int]
    settled: frozenset[int]


def open_tasks(
    entries: Sequence[Entry], begin: int, limits: Silence = SILENCE, silence: float = 0.0
) -> list[OpenTask]:
    """Return the work without an end after `entries`: oldest first, given up work last."""
    return background_of(entries, begin, limits, silence).open


def background_of(
    entries: Sequence[Entry], begin: int, limits: Silence = SILENCE, silence: float = 0.0
) -> Background:
    """Return the background work of `entries`, `silence` seconds after the last of them.

    Work goes on across turns until it ends. Calls from before `begin`, where the turn starts,
    that got no result there are over. Work is given up when a message comes after an idle time
    that is longer than its limit. A wake-up that did not come is no work at all: the session does
    nothing for it, and nothing can come of it later that the order would have to wait for.
    """
    walk = _Walk(limits)
    for index, entry in enumerate(entries):
        if index == begin:
            walk.calls = {}
        if not entry.get("isSidechain"):
            walk.see(index, entry)
    last = next((at for entry in reversed(entries) if (at := time_of(entry)) is not None), None)
    if last is not None:
        walk.drop_lost_wakeups(last, last + silence)
    waiting = [
        OpenTask(_kind(call), since, frozenset({name}))
        for name, (call, since) in walk.calls.items()
        if _is_background_call(call)
    ]
    tasks = sorted([*walk.tasks, *waiting], key=lambda task: (task.given_up, task.since or 0.0))
    return Background(tasks, frozenset(walk.reports | walk.settled), frozenset(walk.settled))


def silent_too_long(tasks: Sequence[OpenTask], silence: float, limits: Silence) -> bool:
    """Whether none of `tasks` counts any more after `silence` seconds without a new entry.

    An agent that still counts keeps the machine, and so the other work, alive. A wake-up counts as
    long as it is in `tasks`.
    """
    kinds = {task.kind for task in tasks if not task.given_up}
    limit = limits.command if kinds <= _OF_THE_MACHINE else limits.agent
    return not kinds or (_WAKEUP not in kinds and silence >= limit)


class _Walk:
    """The state of the background work while the entries are read in their order."""

    def __init__(self, limits: Silence) -> None:
        self.calls: dict[str, tuple[Entry, float | None]] = {}
        self.tasks: list[OpenTask] = []
        self.reports: set[int] = set()
        self.settled: set[int] = set()
        self._limits = limits
        self._over: set[str] = set()
        self._idle: float | None = None  # last sign of life after a stop

    def see(self, index: int, entry: Entry) -> None:
        """Take up one entry."""
        now = time_of(entry)
        text = _client_text(entry)
        notices, alone = notices_in(text)
        if is_stop(entry):
            self._idle = now
        elif entry.get("type") == "assistant":
            self._idle = None
        elif notices and self._idle is not None:
            self._idle = now
        elif _is_message(entry) and self._idle is not None and now is not None:
            self.drop_lost_wakeups(self._idle, now)
            if silent_too_long(self.tasks, now - self._idle, self._limits):
                self.tasks = [replace(task, given_up=True) for task in self.tasks]
        if entry.get("isMeta") or entry.get("type") == "attachment":
            self._wake(text)
        self.tasks = _handed_over(self.tasks, entry)
        if alone:
            self.reports.add(index)
            if all(self._is_settled(notice, now) for notice in notices):
                self.settled.add(index)
        for notice in notices:
            self._report(notice, now)
        for call in blocks(entry, "tool_use"):
            self.calls[str(call.get("id"))] = (call, now)
        for result in blocks(entry, "tool_result"):
            self._result(index, result, entry.get("toolUseResult"), now)

    def drop_lost_wakeups(self, since: float, now: float) -> None:
        """Forget the wake-ups that did not come, in a silence that goes on `since` then."""
        self.tasks = [
            task
            for task in self.tasks
            if task.kind != _WAKEUP or now < max(since, task.expires or since) + _WAKEUP_GRACE
        ]

    def _wake(self, text: str) -> None:
        """Close the wake-up that comes with `text`; of several alike the one that is due first."""
        due = [task for task in self.tasks if task.kind == _WAKEUP and task.prompt == text.strip()]
        if due:
            self._end(min(due, key=lambda task: task.expires or 0.0).ids)

    def _result(self, index: int, result: Entry, details: object, now: float | None) -> None:
        """Take up the result of a call: it starts or ends work, or comes late from there."""
        name = str(result.get("tool_use_id"))
        if name not in self.calls:
            if any(name in task.ids and task.kind == _TOOL for task in self.tasks):
                self.reports.add(index)
                self._end({name})
            return
        call, _ = self.calls.pop(name)
        text = text_of(result.get("content"))
        if result.get("is_error"):
            if call.get("name") in _STOP_TOOLS and _NOT_THERE.match(text):
                self._end(_stopped(call, {}))
            return
        if call.get("name") == "ScheduleWakeup":
            self._plan(call, details, text, now)
            return
        facts = _facts(call, details, text)
        self._end(_stopped(call, facts or {}))
        self.tasks += _started(call, facts, text, now)

    def _plan(self, call: Entry, details: object, text: str, now: float | None) -> None:
        """Take up a wake-up that the session set for itself, or the end of all of them."""
        asked = call.get("input")
        asked = asked if isinstance(asked, dict) else {}
        if asked.get("stop") is True:
            self._end({one for t in self.tasks if t.kind == _WAKEUP for one in t.ids})
            return
        at = details.get("scheduledFor") if isinstance(details, dict) else None
        planned = _PLANNED.match(text)
        if type(at) is int and 0 < at <= _LONGEST * 100:
            expires: float | None = at / 1000
        elif planned is not None:
            expires = None if now is None else now + int(planned[1])
        else:
            return
        own, prompt = frozenset({str(call.get("id"))}), str(asked.get("prompt")).strip()
        self.tasks.append(OpenTask(_WAKEUP, now, own, expires=expires, prompt=prompt))

    def _report(self, notice: Notice, now: float | None) -> None:
        """Take up what the client says about work."""
        if notice.new_process:
            self._end({one for t in self.tasks if t.kind in _OF_THE_MACHINE for one in t.ids})
        if self._ends(notice, now):
            self._end(notice.ids)
        elif notice.meaning is Meaning.GOES_ON and notice.ids:
            known = [task for task in self.tasks if task.ids & notice.ids]
            since = min((task.since for task in known if task.since is not None), default=now)
            ids = notice.ids.union(*(task.ids for task in known))
            self.tasks = [task for task in self.tasks if task not in known]
            kind = known[0].kind if known else _AGENT
            self.tasks.append(OpenTask(kind, since, ids))
        else:  # whatever else it says, the work gave a sign of life
            self.tasks = [
                replace(task, given_up=False) if task.ids & notice.ids else task
                for task in self.tasks
            ]

    def _ends(self, notice: Notice, now: float | None) -> bool:
        """Whether the work that `notice` names is over; a time limit counts only once reached."""
        if notice.meaning is not Meaning.TIME_UP:
            return notice.meaning is Meaning.OVER
        limits = [t.expires for t in self.tasks if t.ids & notice.ids and t.expires is not None]
        return now is None or all(now >= limit - CLOCK_SKEW for limit in limits)

    def _end(self, ids: frozenset[str] | set[str]) -> None:
        """Close all work that one of `ids` names."""
        ended = [task for task in self.tasks if task.ids & ids]
        self._over |= ids.union(*(task.ids for task in ended))
        self.tasks = [task for task in self.tasks if not task.ids & ids]

    def _is_settled(self, notice: Notice, now: float | None) -> bool:
        """Whether the session knew the outcome of all work that `notice` ends."""
        named = [task for task in self.tasks if task.ids & notice.ids]
        known = self._over.union(*(task.ids for task in named))
        handed = all(task.handed_over for task in named)
        return self._ends(notice, now) and handed and bool(notice.ids) and notice.ids <= known


def _kind(call: Entry) -> str:
    """What kind of work `call` starts."""
    name = str(call.get("name"))
    return _TOOL if name.startswith("mcp__") else _KINDS.get(name, _AGENT)


def _is_message(entry: Entry) -> bool:
    """Whether somebody sent this entry to the session."""
    return (
        entry.get("type") == "user"
        and not entry.get("isMeta")
        and next(blocks(entry, "tool_result"), None) is None
    )


def _handed_over(tasks: list[OpenTask], entry: Entry) -> list[OpenTask]:
    """`tasks` after an entry in which an agent may give its final text to the session."""
    origin = entry.get("origin")
    if not isinstance(origin, dict) or origin.get("kind") != "peer" or not origin.get("handback"):
        return tasks
    agent = origin.get("senderTaskId")
    return [replace(task, handed_over=True) if agent in task.ids else task for task in tasks]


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
        or facts.get("status") in _LAUNCHED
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
    moved = _MOVED_CALL.match(text) if _kind(call) == _TOOL else None
    if not goes_on and moved is None:
        return []
    ids = {moved[1]} if moved else ids or set(_WORD.findall(text))
    own = frozenset({*ids, str(call.get("id"))})
    return [OpenTask(_kind(call), since, own, expires=_expiry(facts, since))]


def _expiry(facts: Mapping[str, Any] | None, since: float | None) -> float | None:
    """When a watch ends by itself."""
    limit = facts.get("timeoutMs") if facts and not facts.get("persistent") else None
    if since is None or type(limit) is not int or not 0 < limit <= _LONGEST:
        return None
    return since + limit / 1000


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


def _client_text(entry: Entry) -> str:
    """The text of `entry` if it can hold reports of the client about background work."""
    queued = entry.get("attachment")
    if entry.get("type") not in ("user", "attachment"):
        return ""
    return text_of(queued.get("prompt") if isinstance(queued, dict) else content_of(entry))


def _is_background_call(call: Entry) -> bool:
    """Whether a call that has no result yet is work of its own."""
    asked = call.get("input")
    wanted = isinstance(asked, dict) and str(asked.get("run_in_background")).lower() == "true"
    return call.get("name") in ("Agent", "Task", "Workflow", "Monitor") or (
        call.get("name") == "Bash" and wanted
    )
