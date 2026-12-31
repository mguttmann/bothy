# SPDX-License-Identifier: Apache-2.0
"""What the Fake-Hermes tests of answers to a person's follow-up share (FIX-HERMES-ANSWER-FIRST)."""

from __future__ import annotations

import json
from typing import Any

from fake_hermes_kit import HermesRig, Profile, gateway_log
from hermes_harness.fake_model import ScriptTurn

QUESTION = "How far is the build?"
WRITING = "Now I wait for the build."
REPLY = "The build is at step three; nothing failed so far."
PROGRESS = "Now I look at the test report."
FINAL = "The build passed."
TODO = {
    "name": "todo_list",
    "arguments": {"todos": [{"content": "Build", "id": "1", "status": "pending"}]},
}
STREAMING: dict[str, dict[str, Any]] = {
    "draft": {"enabled": True},
    "edit": {"enabled": True, "transport": "edit"},
    "commentary": {"enabled": False},
}


def followup_profile(way: str) -> Profile:
    """The profile of a delivery mode of `STREAMING`; Hermes also masks what it sends here."""
    return Profile(
        toolsets=("todo", "terminal"),
        config={
            "streaming": STREAMING[way],
            "approvals": {"mode": "off"},
            "security": {"redact_secrets": False},
        },
    )


def texts(rig: HermesRig) -> list[str]:
    """The texts of the case's messages, in order."""
    return [m["content_md"] for m in rig.fake.messages]


async def until(rig: HermesRig, predicate: Any, what: str) -> None:
    """`HermesRig.until` with the gateway's log in the error."""
    try:
        await rig.until(predicate, what)
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


def delivered(rig: HermesRig, message_id: Any) -> bool:
    """Whether a follow-up was reported as delivered."""
    return any(
        op["path"] == f"/followups/{message_id}/state" and op["value"] == "delivered"
        for q in rig.requests("patchRun")
        for op in q.json["ops"]
    )


def results(rig: HermesRig) -> str:
    """What the model was sent in the case, tool results among it."""
    return json.dumps(rig.model.raw)


def terminal(command: str) -> dict[str, Any]:
    """A call of Hermes' terminal tool."""
    return {"name": "terminal", "arguments": {"command": command}}


def message_call(text: str) -> dict[str, Any]:
    """A call of ``bothy_message``."""
    return {"name": "bothy_message", "arguments": {"text": text}}


FIRST = ScriptTurn(tool_calls=(TODO,), hold="first")
LAST = ScriptTurn(text=(FINAL,), hold="final", paced=True)
WORKS = ScriptTurn(tool_calls=(TODO,))
