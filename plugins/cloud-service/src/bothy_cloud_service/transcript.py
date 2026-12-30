# SPDX-License-Identifier: Apache-2.0
"""What the entries of a transcript say (docs/spec/28-cloud-agents.md section 7).

Pure functions over the entries in the order in which they were stored. The text of an entry is
data of the session: it decides where a message stands and whether a turn is over, nothing else.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from bothy_cloud_service.background import background_of, silent_too_long
from bothy_cloud_service.marker import markers_of
from bothy_cloud_service.rows import Entry, blocks, content_of, is_stop, text_of, time_of
from bothy_cloud_service.settings import SILENCE, Silence

__all__ = [
    "TurnEnd",
    "compacted_since",
    "last_seen",
    "last_text",
    "limit_entry",
    "queue_emptied",
    "tool_outputs",
    "turn_begin",
    "turn_end",
]

# Greedy: a report may quote the closing tag, and nothing it says is a message.
_NOTICES = re.compile(r"<task-notification>(?:.*</task-notification>|.*)", re.DOTALL)

# How the entries of a command that the client itself carries out begin.
_LOCAL_COMMAND = ("<command-name>", "<local-command-")


@dataclass(frozen=True)
class TurnEnd:
    """What the end of a turn looks like.

    Attributes:
        entry: ID of the last entry; another one means that something happened since.
        answered: False when the session has not answered a report of background work, or another
            entry of the client that it may answer. Mostly it does so within seconds.
    """

    entry: str
    answered: bool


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
            at = time_of(entry)
            if at is None or at >= moment:
                return index
    return None


def queue_emptied(entries: Sequence[Entry], after: float, before: float) -> bool:
    """Whether a turn came to its end between the Unix times `after` and `before`.

    A busy session puts a message into its transcript only when it comes to it, at the latest
    after the end of the turn it is in. A turn that a stop hook carried on is not at its end.
    """
    for index, entry in enumerate(entries):
        at = time_of(entry) if is_stop(entry) and not entry.get("preventedContinuation") else None
        if at is None or not after <= at <= before:
            continue
        answer = _last_answer(entries[:index], -1)
        around = entries[index if answer is None else answer : index + 2]
        if not any(_is_hook_feedback(near) for near in around):
            return True
    return False


def turn_end(
    entries: Sequence[Entry], start: int, silence: float = 0.0, limits: Silence = SILENCE
) -> TurnEnd | None:
    """Where the turn of the message at `start` seems to end, None while it works.

    The turn looks ended when the session answered after the message, nothing after its last
    answer wants another one, it stopped after that, and no background work is open. The client
    writes more after a stop, for example the report of an agent whose text the session had
    before. A stop hook can let the turn go on after such a summary, so one look is no proof; the
    caller looks twice.

    Args:
        entries: the transcript.
        start: index of the message.
        silence: seconds since the last entry came.
        limits: how long a silence open background work outlives.
    """
    answer = _last_answer(entries, start)
    if answer is None:
        return None
    work = background_of(entries, turn_begin(entries, start), limits, silence)
    if not silent_too_long(work.open, silence, limits):
        return None
    stopped, answered = False, True
    for index in range(answer + 1, len(entries)):
        if is_stop(entries[index]):
            stopped = not entries[index].get("preventedContinuation")
        elif index in work.reports:
            answered = answered and index in work.settled
        elif _wants_answer(entries[index]):
            return None
        elif _may_want_answer(entries[index]):
            answered = False
    if not stopped:
        return None
    return TurnEnd(str(entries[-1].get("uuid") or len(entries)), answered)


def limit_entry(entries: Sequence[Entry], start: int) -> Entry | None:
    """The client's word on a usage limit, if that is the last answer and nothing wants another.

    The form is constructed after the program text of the client; no live proof met a limit.
    """
    for entry in reversed(entries[start + 1 :]):
        if entry.get("type") == "assistant" and not entry.get("isSidechain"):
            marked = entry.get("isApiErrorMessage") is True and entry.get("error") == "rate_limit"
            return entry if marked else None
        if _wants_answer(entry):
            return None
    return None


def turn_begin(entries: Sequence[Entry], start: int) -> int:
    """Index of the first entry of the turn that holds the message at `start`."""
    return max((i + 1 for i in range(start) if is_stop(entries[i])), default=0)


def last_text(entries: Sequence[Entry], start: int) -> str:
    """The last text the session wrote after the entry at `start`, empty without one."""
    for entry in reversed(entries[start + 1 :]):
        if entry.get("type") == "assistant" and not entry.get("isSidechain"):
            text = text_of(content_of(entry))
            if text.strip():
                return text
    return ""


def tool_outputs(entries: Sequence[Entry]) -> Iterator[tuple[int, str, str]]:
    """Every shell command of the session itself that succeeded: index of its result, command, text.

    Subagents are left out, and so is a result whose call is not in `entries`.
    """
    commands: dict[str, str] = {}
    for index, entry in enumerate(entries):
        if entry.get("isSidechain"):
            continue
        if entry.get("type") == "assistant":
            for call in blocks(entry, "tool_use"):
                arguments = call.get("input")
                if call.get("name") == "Bash" and isinstance(arguments, dict):
                    commands[str(call.get("id"))] = str(arguments.get("command"))
        elif entry.get("type") == "user":
            for result in blocks(entry, "tool_result"):
                command = commands.pop(str(result.get("tool_use_id")), None)
                if command is not None and not result.get("is_error"):
                    yield index, command, text_of(result.get("content"))


def _message_text(entry: Entry) -> str | None:
    """The text of an entry that somebody sent to the session, None for anything else."""
    if entry.get("isSidechain") or entry.get("isMeta") or entry.get("isCompactSummary"):
        return None
    if entry.get("rowSource") in ("hook", "harness"):
        return None
    if entry.get("type") == "user":
        if next(blocks(entry, "tool_result"), None) is not None:
            return None
        return _NOTICES.sub("", text_of(content_of(entry)))
    queued = entry.get("attachment")
    if (
        entry.get("type") == "attachment"
        and isinstance(queued, dict)
        and queued.get("type") == "queued_command"
        and queued.get("commandMode", "prompt") == "prompt"
    ):
        return text_of(queued.get("prompt"))
    return None


def _wants_answer(entry: Entry) -> bool:
    """Whether the session goes on because of `entry`, which stands after its last answer."""
    if entry.get("isSidechain") or entry.get("isCompactSummary"):
        return False
    queued = entry.get("attachment")
    if entry.get("type") == "attachment" and isinstance(queued, dict):
        return queued.get("type") == "queued_command"
    if entry.get("type") != "user" or next(blocks(entry, "tool_result"), None) is not None:
        return False
    if entry.get("isMeta"):
        return bool(entry.get("origin")) or _is_hook_feedback(entry)
    return not text_of(content_of(entry)).startswith(_LOCAL_COMMAND)


def _may_want_answer(entry: Entry) -> bool:
    """Whether the session may go on because of `entry`, which `_wants_answer` does not name.

    The client puts a reminder before the next entry, and what a local command printed stands
    there for later; alone they start nothing. For any other text of the client that is not known.
    """
    if entry.get("type") != "user" or entry.get("isSidechain") or entry.get("isCompactSummary"):
        return False
    if next(blocks(entry, "tool_result"), None) is not None:
        return False
    return not text_of(content_of(entry)).startswith(("<system-reminder>", "<local-command-"))


def _is_hook_feedback(entry: Entry) -> bool:
    return entry.get("type") == "user" and (
        entry.get("rowSource") == "hook"
        or text_of(content_of(entry)).startswith("Stop hook feedback:")
    )


def _last_answer(entries: Sequence[Entry], start: int) -> int | None:
    for index in range(len(entries) - 1, start, -1):
        if entries[index].get("type") == "assistant" and not entries[index].get("isSidechain"):
            return index
    return None
