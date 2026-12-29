# SPDX-License-Identifier: Apache-2.0
"""The reports of the client about background work (docs/spec/28-cloud-agents.md 7.3).

A report is an own entry, or the first part of one. The client escapes `<` in everything that it
quotes there, so each member ends at the next tag, and no output of a command can look like a
member. The wordings are those of client 2.1.358.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

__all__ = ["Meaning", "Notice", "notices_in"]

_OPEN, _CLOSE = "<task-notification>", "</task-notification>"
# In the transcript of an agent the client puts this explanation before a report.
_FRAME = "[SYSTEM NOTIFICATION - NOT USER INPUT]"
_MEMBER = re.compile(r"\s*<([a-z-]+)>([^<]*)</\1>")
_SPACE = re.compile(r"\s*")
# The client may put one behind a report, in the same entry.
_REMINDER = re.compile(r"<system-reminder>(?:[^<]|<(?!/system-reminder>))*+</system-reminder>")
# An event that is nothing but one line of the client in brackets: the watch is over.
_WATCH_OVER = re.compile(
    r"\[(?:Monitor (?:stopped|timed out|expired)\b|Subscription (?:ended|stopped): "
    r"|WebSocket (?:closed|error|upgrade rejected): |Dropped \d+-byte frame )[^\n]*\]"
)
_TIME_UP = ("[Monitor timed out", "[Monitor expired")
# Behind the quoted name of the work, or the whole summary when it names none.
_GIVEN_UP = re.compile(
    r"Tracking of a background MCP task stopped\."
    r"|Claude Code has stopped checking on a background MCP task\..*"
    r"|,? which was waiting on its own background work, was resumed by another agent\b.*",
    re.DOTALL,
)
_AWAKE = re.compile(
    r" was resumed by the user| is working again: another agent\b.*"
    r"| was restarted after the previous session ended",
    re.DOTALL,
)
_NEW_PROCESS = re.compile(r"(?:before|after) the previous session ended")
_INTERIM = "This agent stopped with background work of its own still running."


class Meaning(StrEnum):
    """What a report says about the work that it names."""

    OVER = "over"
    TIME_UP = "time_up"
    """A watch reached its own time limit."""
    GOES_ON = "goes_on"
    """An agent works again, or paused only until its own background work is done."""
    PROGRESS = "progress"


@dataclass(frozen=True)
class Notice:
    """One report.

    Attributes:
        ids: the IDs of the work and of its calls.
        meaning: what became of that work.
        new_process: whether the client itself was started anew before this report.
    """

    ids: frozenset[str]
    meaning: Meaning
    new_process: bool


def notices_in(text: str) -> tuple[list[Notice], bool]:
    """Return the reports at the start of `text`, and whether nobody else added a text."""
    text = text.strip()
    at = max(0, text.find(_OPEN)) if text.startswith(_FRAME) else 0
    found: list[Notice] = []
    while text.startswith(_OPEN, at):
        at += len(_OPEN)
        ids: set[str] = set()
        members: dict[str, str] = {}
        while member := _MEMBER.match(text, at):
            at = member.end()
            if member[1] in ("task-id", "tool-use-id"):
                ids.add(member[2].strip())
            members.setdefault(member[1], member[2].strip())
        found.append(_notice(frozenset(ids), members))
        at = text.find(_CLOSE, at)
        if at < 0:
            return found, False
        space = _SPACE.match(text, at + len(_CLOSE))
        at = space.end() if space else len(text)
    alone = at == len(text) or _REMINDER.fullmatch(text, at) is not None
    return found, bool(found) and alone


def _notice(ids: frozenset[str], members: dict[str, str]) -> Notice:
    summary = members.get("summary", "")
    behind = summary.rpartition('"')[2]
    event = members.get("event", "")
    meaning = Meaning.PROGRESS
    if members.get("note", "").startswith(_INTERIM) or _AWAKE.fullmatch(behind):
        meaning = Meaning.GOES_ON
    elif members.get("status") or _GIVEN_UP.fullmatch(behind):
        meaning = Meaning.OVER
    elif summary.startswith("Monitor event: ") and _WATCH_OVER.fullmatch(event):
        meaning = Meaning.TIME_UP if event.startswith(_TIME_UP) else Meaning.OVER
    return Notice(ids, meaning, _NEW_PROCESS.search(behind) is not None)
