# SPDX-License-Identifier: Apache-2.0
"""Whether a session has the tools of the platform's own server (28-cloud-agents.md 7.4).

With these tools a session could start other sessions, or give itself another repository. They
are denied by a rule in the launch folder; this module sees when the rule did not hold. Only
members in which the client itself names a tool count, never a text.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum

from bothy_cloud_service.rows import Entry, blocks, content_of

__all__ = ["PLATFORM_SERVER", "PlatformTool", "ToolUse", "platform_tools"]

PLATFORM_SERVER = "claude-code-remote"
"""The server that the platform adds to every cloud session."""

_PREFIX = re.compile(r"mcp__claude[-_]code[-_]remote(?:__(.*))?", re.IGNORECASE | re.DOTALL)
_NAME = re.compile(r"[\w-]{1,64}", re.ASCII)
_UNKNOWN = "unknown"


class ToolUse(StrEnum):
    """How a tool shows in the transcript."""

    OFFERED = "offered"
    """The client offered it to the model."""
    CALLED = "called"
    """The model called it, whatever came of it."""


@dataclass(frozen=True)
class PlatformTool:
    """One tool of the platform's server in the transcript.

    Attributes:
        tool: its name without the server, `unknown` when it has not the form of a name.
        use: whether it was only offered, or called.
        entry: `uuid` of the first entry that shows this, empty without one.
    """

    tool: str
    use: ToolUse
    entry: str


def platform_tools(entries: Sequence[Entry]) -> list[PlatformTool]:
    """Every tool of the platform's server that `entries` show, once per tool and use."""
    found: dict[tuple[str, ToolUse], PlatformTool] = {}
    for entry in entries:
        for use, names in ((ToolUse.OFFERED, _offered(entry)), (ToolUse.CALLED, _called(entry))):
            for name in names:
                match = _PREFIX.fullmatch(name) if isinstance(name, str) else None
                if match is None:
                    continue
                short = match[1] or ""
                tool = short if _NAME.fullmatch(short) else _UNKNOWN
                seen = PlatformTool(tool, use, str(entry.get("uuid") or ""))
                found.setdefault((tool, use), seen)
    return list(found.values())


def _offered(entry: Entry) -> Iterator[object]:
    """The names in the tool lists of the client and in the answers of its tool search."""
    attachment = entry.get("attachment")
    if isinstance(attachment, dict):
        # The whole list, tools that the model must search first, and later changes.
        for member in ("tools", "entries", "leadingTools", "addedNames", "readdedNames"):
            listed = attachment.get(member)
            for tool in listed if isinstance(listed, list) else []:
                yield tool.get("name") if isinstance(tool, dict) else tool
    for result in blocks(entry, "tool_result"):
        parts = result.get("content")
        for part in parts if isinstance(parts, list) else []:
            if isinstance(part, dict) and part.get("type") == "tool_reference":
                yield part.get("tool_name")


def _called(entry: Entry) -> Iterator[object]:
    """The names of the calls in an answer, also in that of a subagent."""
    if entry.get("type") == "assistant" and isinstance(content_of(entry), list):
        for call in blocks(entry, "tool_use"):
            yield call.get("name")
