# SPDX-License-Identifier: Apache-2.0
"""The signal that a session has or called tools of the platform's server (CA-T91)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import entries as e
import pytest
from conftest import SESSION, World

from bothy_cloud_service.conversation import Conversation
from bothy_cloud_service.platform_tools import PlatformTool, ToolUse, platform_tools

NAME = "mcp__claude-code-remote__create_session"


def lists(**members: Any) -> dict[str, Any]:
    return e.entry("attachment", attachment={"type": "invented"} | members)


def finds(name: str) -> dict[str, Any]:
    row = e.returns("s", "x")
    row["message"]["content"][0]["content"] = [{"type": "tool_reference", "tool_name": name}]
    return row


# CA-T91
@pytest.mark.parametrize(
    ("entry", "use"),
    [
        (lists(tools=[{"name": "Bash"}, {"name": NAME, "server": "x"}]), ToolUse.OFFERED),
        (lists(entries=[{"name": NAME}]), ToolUse.OFFERED),
        (lists(leadingTools=[NAME]), ToolUse.OFFERED),
        (lists(addedNames=["Bash", NAME]), ToolUse.OFFERED),
        (lists(readdedNames=[NAME]), ToolUse.OFFERED),
        (finds(NAME), ToolUse.OFFERED),
        (e.calls(NAME, "c1", prompt="secret"), ToolUse.CALLED),
        (e.calls(NAME, "c1") | {"isSidechain": True}, ToolUse.CALLED),
        (e.calls(NAME.replace("-", "_"), "c1"), ToolUse.CALLED),
    ],
)
def test_the_client_names_a_tool(entry: dict[str, Any], use: ToolUse) -> None:
    once = PlatformTool("create_session", use, entry["uuid"])
    assert platform_tools([entry, entry | {"uuid": "later"}]) == [once]


# CA-T91
@pytest.mark.parametrize(
    "entry",
    [
        e.user(f"Never call {NAME}."),
        e.queued(NAME),
        e.says(NAME),
        e.calls("ToolSearch", "s", query=f"select:{NAME}"),
        e.calls("Bash", "b", command=NAME),
        e.returns("b", NAME, stdout=NAME, query=NAME),
        lists(text=f"- {NAME}", systemPrompt=[NAME], removedNames=[NAME]),
        lists(tools=[{"name": "Bash", "description": NAME}, {"name": "mcp__other__x"}]),
        lists(tools="broken", entries=[None, 3]),
        e.calls("mcp__claude-code-remote-tools__x", "c"),
        e.entry(
            "user", message={"role": "user", "content": e.calls(NAME, "c")["message"]["content"]}
        ),
    ],
)
def test_a_text_that_names_a_tool_is_no_sign(entry: dict[str, Any]) -> None:
    assert platform_tools([entry]) == []


def test_only_the_form_of_a_name_is_passed_on() -> None:
    entry = e.calls("mcp__claude-code-remote__my secret text", "c")
    assert [one.tool for one in platform_tools([entry])] == ["unknown"]


def test_the_conversation_keeps_the_signal(world: World, tmp_path: Path) -> None:
    conversation = Conversation(world.settings, tmp_path / "talk")
    conversation.adopt(SESSION)
    world.add(e.calls(NAME, "c1"))
    conversation.refresh()
    [found] = conversation.platform_tools()
    assert (found.tool, found.use) == ("create_session", ToolUse.CALLED)
    again = Conversation(world.settings, tmp_path / "talk")
    assert again.platform_tools() == [found]  # also after a restart
