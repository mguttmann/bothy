# SPDX-License-Identifier: Apache-2.0
"""How to reach the parts of one transcript entry (docs/spec/28-cloud-agents.md section 7)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any

__all__ = ["Entry", "blocks", "content_of", "is_stop", "text_of", "time_of"]

Entry = dict[str, Any]


def content_of(entry: Entry) -> object:
    """The content of the message in `entry`, None without one."""
    message = entry.get("message")
    return message.get("content") if isinstance(message, dict) else None


def blocks(entry: Entry, kind: str) -> Iterator[Entry]:
    """The content blocks of the type `kind`."""
    content = content_of(entry)
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == kind:
            yield block


def text_of(content: object) -> str:
    """The text of a string or of a list of content blocks."""
    if isinstance(content, str):
        return content
    parts = content if isinstance(content, list) else []
    texts = (part.get("text") for part in parts if isinstance(part, dict))
    return "\n".join(text for text in texts if isinstance(text, str))


def is_stop(entry: Entry) -> bool:
    """Whether `entry` is the summary that the client writes when the session stops."""
    return entry.get("type") == "system" and entry.get("subtype") == "stop_hook_summary"


def time_of(entry: Entry) -> float | None:
    """The Unix time of `entry`, None without a readable one."""
    try:
        return datetime.fromisoformat(str(entry.get("timestamp"))).timestamp()
    except ValueError:
        return None
