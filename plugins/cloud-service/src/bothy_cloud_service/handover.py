# SPDX-License-Identifier: Apache-2.0
"""What a session said it handed over (docs/spec/28-cloud-agents.md 16.5).

Every session can write below `work/`, but not into the transcript of another one. So a commit
counts only when the output of our tool names it there. The output of any other command is a quote:
a session can read a file that holds such a line.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from bothy_cloud_service.transcript import tool_outputs

__all__ = ["Finished", "find_result", "find_saved"]

_LINE = re.compile(
    r"\[bothy-(result|saved) order=([0-9a-z-]{8,64}) commit=([0-9a-f]{40}) tree=([0-9a-f]{40})\]"
)
_COMMAND_MAX = 4096
_COMMAND = re.compile(
    r"""\s*(?:cd\s+(?:"[^"$`\\]*"|[^\s"'$`;&|<>()#\\]+)\s*&&\s*)?"""
    r"""python3\s+(?:"(?:[^"$`\\]*/)?\.bothy/order\.py"|(?:[^\s"'$`;&|<>()#\\]*/)?\.bothy/order\.py)"""
    r"""\s+(finish|save)\s*"""
)


@dataclass(frozen=True)
class Finished:
    """What the tool of a session said it pushed: a result or saved work."""

    order: str
    commit: str
    tree: str


def find_result(entries: Sequence[dict[str, Any]], order: str) -> Finished | None:
    """Return the last result of `order` that a call of `finish` printed, None without one."""
    texts = (text for _, command, text in tool_outputs(entries) if _called(command) == "finish")
    return _last(texts, "result", order)


def find_saved(entries: Sequence[dict[str, Any]], order: str) -> Finished | None:
    """Return the last saved work of `order` that `save` or the hook of a turn's end printed.

    The host names its commit to a session whose machine was rebuilt.
    """
    return _last(_saving(entries), "saved", order)


def _saving(entries: Sequence[dict[str, Any]]) -> Iterator[str]:
    """The texts of `save` and of the summaries of the stop hooks, in their order."""
    printed = {
        index: text for index, command, text in tool_outputs(entries) if _called(command) == "save"
    }
    for index, entry in enumerate(entries):
        if index in printed:
            yield printed[index]
        elif entry.get("type") == "system" and entry.get("subtype") == "stop_hook_summary":
            yield from _strings(entry)


def _called(command: str) -> str | None:
    found = _COMMAND.fullmatch(command) if len(command) <= _COMMAND_MAX else None
    return found.group(1) if found else None


def _strings(value: object) -> Iterator[str]:
    waiting = [value]
    while waiting:
        part = waiting.pop()
        if isinstance(part, str):
            yield part
        elif isinstance(part, dict | list):
            waiting += reversed([*(part.values() if isinstance(part, dict) else part)])


def _last(texts: Iterable[str], kind: str, order: str) -> Finished | None:
    found = None
    for text in texts:
        for match in _LINE.finditer(text):
            if match.group(1, 2) == (kind, order):
                found = Finished(*match.group(2, 3, 4))
    return found
