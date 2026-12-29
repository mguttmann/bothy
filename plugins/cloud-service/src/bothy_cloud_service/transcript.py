# SPDX-License-Identifier: Apache-2.0
"""What the entries of a transcript say (docs/spec/28-cloud-agents.md section 7).

Pure functions over the entries in the order in which they were stored. The text of an entry is
data of the session: it decides where a message stands and whether a turn is over, nothing else.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Any

from bothy_cloud_service.marker import markers_of, text_before_markers

__all__ = ["compacted_since", "last_seen", "last_text", "queue_emptied", "turn_end"]

Entry = dict[str, Any]

_NOTICE = re.compile(r"<task-notification>(.*?)(?:<summary>|</task-notification>)", re.DOTALL)
# Greedy: a report may quote the closing tag, and nothing it says is a message.
_NOTICES = re.compile(r"<task-notification>(?:.*</task-notification>|.*)", re.DOTALL)
_NOTICE_IDS = re.compile(r"<(?:tool-use-id|task-id)>([^<]+)<")
_AGENT_TOOLS = frozenset({"Agent", "Task"})
_STOP_TOOLS = frozenset({"TaskStop", "KillShell"})
_IN_BACKGROUND = re.compile(
    r"\s*(?:Async agent launched|Command running in background|Monitor started"
    r"|Workflow launched in background"
    r"|Command did not complete within [^\n]{0,80} moved to the background)"
)


def last_seen(entries: Sequence[Entry], message: str) -> int | None:
    """Index of the last prompt that holds the message with the ID `message`, None without one."""
    for index in range(len(entries) - 1, -1, -1):
        text = _message_text(entries[index])
        if text is not None and message in markers_of(text):
            return index
    return None


def compacted_since(entries: Sequence[Entry], moment: float) -> int | None:
    """Index of the first compaction at or after `moment` (Unix time), None without one.

    After a compaction the service returns only the rows it kept, so a message from before it can
    be missing. A compaction without a readable time counts, because it may be a later one.
    """
    for index, entry in enumerate(entries):
        if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
            at = _time(entry)
            if at is None or at >= moment:
                return index
    return None


def queue_emptied(entries: Sequence[Entry], after: float, before: float) -> bool:
    """Whether a turn came to its end between the Unix times `after` and `before`.

    A busy session puts a message into its transcript only when it comes to it, at the latest
    after the end of the turn it is in. A turn that a stop hook carried on is not at its end.
    """
    for index, entry in enumerate(entries):
        at = _time(entry) if _is_stop(entry) and not entry.get("preventedContinuation") else None
        if at is None or not after <= at <= before:
            continue
        answer = _last_answer(entries[:index], -1)
        around = entries[index if answer is None else answer : index + 2]
        if not any(_is_hook_feedback(near) for near in around):
            return True
    return False


def turn_end(entries: Sequence[Entry], start: int) -> str | None:
    """ID of the entry that ends the turn of the message at `start`, None while it works.

    The turn looks ended when the last entry is a stop summary that nothing holds up, the session
    answered after the message, and no work of the turn is still open. A stop hook can let the
    turn go on after such a summary, so one look is no proof; the caller looks twice.
    """
    last = entries[-1]
    if not _is_stop(last) or last.get("preventedContinuation"):
        return None
    answer = _last_answer(entries, start)
    if answer is None or any(_is_hook_feedback(entry) for entry in entries[answer:]):
        return None
    begin = max((i + 1 for i in range(start) if _is_stop(entries[i])), default=0)
    if _open_work(entries, begin):
        return None
    return str(last.get("uuid") or len(entries))


def last_text(entries: Sequence[Entry], start: int) -> str:
    """The last text the session wrote after the entry at `start`, empty without one."""
    for entry in reversed(entries[start + 1 :]):
        if entry.get("type") == "assistant" and not entry.get("isSidechain"):
            text = _text(_content(entry))
            if text.strip():
                return text
    return ""


def _content(entry: Entry) -> object:
    message = entry.get("message")
    return message.get("content") if isinstance(message, dict) else None


def _blocks(entry: Entry, kind: str) -> Iterator[Entry]:
    content = _content(entry)
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == kind:
            yield block


def _text(content: object) -> str:
    """The text of a string or of a list of content blocks."""
    if isinstance(content, str):
        return content
    blocks = content if isinstance(content, list) else []
    texts = (block.get("text") for block in blocks if isinstance(block, dict))
    return "\n".join(text for text in texts if isinstance(text, str))


def _message_text(entry: Entry) -> str | None:
    """The text of an entry that somebody sent to the session, None for anything else."""
    if entry.get("isSidechain") or entry.get("isMeta") or entry.get("isCompactSummary"):
        return None
    if entry.get("rowSource") in ("hook", "harness"):
        return None
    if entry.get("type") == "user":
        if next(_blocks(entry, "tool_result"), None) is not None:
            return None
        return _NOTICES.sub("", _text(_content(entry)))
    queued = entry.get("attachment")
    if (
        entry.get("type") == "attachment"
        and isinstance(queued, dict)
        and queued.get("type") == "queued_command"
        and queued.get("commandMode", "prompt") == "prompt"
    ):
        return _text(queued.get("prompt"))
    return None


def _time(entry: Entry) -> float | None:
    try:
        return datetime.fromisoformat(str(entry.get("timestamp"))).timestamp()
    except ValueError:
        return None


def _is_stop(entry: Entry) -> bool:
    return entry.get("type") == "system" and entry.get("subtype") == "stop_hook_summary"


def _is_hook_feedback(entry: Entry) -> bool:
    return entry.get("type") == "user" and (
        entry.get("rowSource") == "hook" or _text(_content(entry)).startswith("Stop hook feedback:")
    )


def _last_answer(entries: Sequence[Entry], start: int) -> int | None:
    for index in range(len(entries) - 1, start, -1):
        if entries[index].get("type") == "assistant" and not entries[index].get("isSidechain"):
            return index
    return None


def _open_work(entries: Sequence[Entry], begin: int) -> bool:
    """Whether an agent has not reported yet or something of this turn runs in the background.

    Agents go on across turns and are counted from the first entry. Commands and watches from
    before `begin`, where this turn starts, and calls that got no result there are over.
    """
    calls: dict[str, Entry] = {}
    running: dict[str, str] = {}  # ID of the call -> ID of its task, empty when unknown
    processes: set[str] = set()  # the calls in `running` that are commands and watches
    for index, entry in enumerate(entries):
        if index == begin:
            calls = {}
            running = {call: task for call, task in running.items() if call not in processes}
        if entry.get("isSidechain"):
            continue
        for ended in _ended_tasks(entry):
            running = {
                call: task
                for call, task in running.items()
                if call not in ended and task not in ended
            }
        for call in _blocks(entry, "tool_use"):
            calls[str(call.get("id"))] = call
        for result in _blocks(entry, "tool_result"):
            name = str(result.get("tool_use_id"))
            call = calls.pop(name, {})
            if result.get("is_error"):
                continue
            if call.get("name") in _STOP_TOOLS:
                stopped = _stopped_task(call)
                running = {call: task for call, task in running.items() if task != stopped}
            task = _background_task(call, result, entry.get("toolUseResult"))
            if task is not None:
                running[name] = task
                if _is_process(call, result, entry.get("toolUseResult")):
                    processes.add(name)
    return bool(running) or any(call.get("name") in _AGENT_TOOLS for call in calls.values())


def _ended_tasks(entry: Entry) -> Iterator[set[str]]:
    """The IDs of every task whose end this entry reports; a notice without a status is none."""
    queued = entry.get("attachment")
    text = _text(queued.get("prompt") if isinstance(queued, dict) else _content(entry))
    if entry.get("type") not in ("user", "attachment"):
        return
    for notice in _NOTICE.findall(text_before_markers(text)):
        if "<status>" in notice:
            yield set(_NOTICE_IDS.findall(notice))


def _stopped_task(call: Entry) -> str | None:
    arguments = call.get("input")
    if not isinstance(arguments, dict):
        return None
    return str(arguments.get("task_id") or arguments.get("shell_id"))


def _background_task(call: Entry, result: Entry, details: object) -> str | None:
    """ID of the task that goes on after this result, empty without an ID, None for no task."""
    known = details if isinstance(details, dict) else {}
    resumed = known.get("resumedAgentId")  # a message woke an agent that had reported
    task = known.get("backgroundTaskId") or resumed or known.get("agentId")
    if call.get("name") == "Monitor":
        return str(known.get("taskId") or "")
    if (
        known.get("backgroundTaskId")
        or resumed
        or known.get("status") == "async_launched"
        or _IN_BACKGROUND.match(_text(result.get("content")))
    ):
        return str(task or "")
    return None


def _is_process(call: Entry, result: Entry, details: object) -> bool:
    """Whether the task is a command or a watch, which ends with its turn, and no agent."""
    if call.get("name") == "Monitor" or (
        isinstance(details, dict) and details.get("backgroundTaskId")
    ):
        return True
    return _text(result.get("content")).lstrip().startswith(("Command ", "Monitor "))
