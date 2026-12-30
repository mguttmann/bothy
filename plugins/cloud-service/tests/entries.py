# SPDX-License-Identifier: Apache-2.0
"""Constructed transcript entries.

None of these is a recording of client 2.1.358. Their members and nesting follow section 7 of
docs/spec/28-cloud-agents.md; every ID, text and time is invented. Recorded ones are in
fixtures/recorded/.
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime
from typing import Any

_numbers = itertools.count(1)


def moment(at: float) -> str:
    return datetime.fromtimestamp(at, UTC).isoformat().replace("+00:00", "Z")


def entry(kind: str, **members: Any) -> dict[str, Any]:
    number = next(_numbers)
    base = {"type": kind, "uuid": f"00000000-0000-4000-8000-{number:012d}", "isSidechain": False}
    return base | {"timestamp": "2026-12-29T10:00:00.000Z"} | members


def user(text: str, **members: Any) -> dict[str, Any]:
    return entry("user", message={"role": "user", "content": text}, **members)


def queued(text: str, mode: str = "prompt") -> dict[str, Any]:
    return entry(
        "attachment", attachment={"type": "queued_command", "prompt": text, "commandMode": mode}
    )


def says(text: str) -> dict[str, Any]:
    content = [{"type": "text", "text": text}]
    return entry("assistant", message={"role": "assistant", "content": content})


def limit() -> dict[str, Any]:
    """The entry with which a turn ends at a usage limit."""
    text = "You've hit your session limit \u00b7 resets 11:20pm (UTC)"
    return says(text) | {"isApiErrorMessage": True, "error": "rate_limit"}


def calls(tool: str, call: str, **arguments: Any) -> dict[str, Any]:
    content = [{"type": "tool_use", "id": call, "name": tool, "input": arguments}]
    return entry("assistant", message={"role": "assistant", "content": content})


def returns(call: str, text: str, **result: Any) -> dict[str, Any]:
    content = [{"type": "tool_result", "tool_use_id": call, "content": text}]
    return entry("user", message={"role": "user", "content": content}, toolUseResult=result)


def notice(call: str, task: str, status: str | None = "completed") -> dict[str, Any]:
    state = f"<status>{status}</status>\n" if status else ""
    return queued(
        f"<task-notification>\n<task-id>{task}</task-id>\n<tool-use-id>{call}</tool-use-id>\n"
        f"{state}<summary>invented</summary>\n</task-notification>",
        "task-notification",
    )


def handback(agent: str) -> dict[str, Any]:
    """The member `origin` of the entry in which an agent hands over its final text."""
    return {"kind": "peer", "from": agent, "senderTaskId": agent, "handback": True}


def stop(**members: Any) -> dict[str, Any]:
    return entry(
        "system", subtype="stop_hook_summary", **{"preventedContinuation": False} | members
    )


def hook_feedback() -> dict[str, Any]:
    return user("Stop hook feedback:\n[command hook]: push first", isMeta=True, rowSource="hook")


def compaction(at: float | None) -> dict[str, Any]:
    made = entry("system", subtype="compact_boundary", content="Conversation compacted")
    made.pop("timestamp")
    if at is None:
        return made
    return made | {"timestamp": moment(at)}
