# SPDX-License-Identifier: Apache-2.0
"""The two inputs of a turn (docs/spec/09-agents.md 4.6 and 18.2 "Input", ADR 0054, note 10).

* The system prompt file (``--append-system-prompt-file``) holds only the fixed runner
  instructions of ``prompts/runner_prompt.md`` (the TITLE request only for a new or unstarted
  session, the paragraph on relayed messages only for a background session, 18.5), the format
  rules of `bothy_sdk.message_format` in an own section (09 4.11) and, in an own section, the
  channel prompt ``behavior.prompt`` (SEC-AI-1).
* The first stdin line is one ``user`` message with two text items: the system part of
  `bothy_sdk.context.render_context` (context with trust marks, ``unverified`` content and
  every file entry in marked data blocks) and its trigger part (the words and transcripts of
  the triggering person). A background run with an owner adds the owner check as a third
  item (`claude_code_runner.ownercode`, 18.5). The context thus becomes part of the session
  history, so a ``--resume`` turn still knows what ``context_floor_seq`` no longer sends.

Examples:
    >>> "TITLE:" in system_prompt(title_request=False, channel_prompt="")
    False
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Mapping, Sequence
from importlib import resources
from typing import Any

from bothy_sdk.context import RenderedContext
from bothy_sdk.message_format import MESSAGE_FORMAT_RULES, MESSAGE_FORMAT_TITLE

from claude_code_runner.cloudorders import CLOUD_PROMPT
from claude_code_runner.computer import computer_prompt

__all__ = ["RUNNER_PROMPT", "context_items", "system_prompt", "user_line"]

RUNNER_PROMPT = (
    resources.files("claude_code_runner").joinpath("prompts/runner_prompt.md").read_text("utf-8")
)
"""The fixed runner instructions, with the TITLE request and the paragraph for a background
session each between its markers."""

_TITLE = re.compile(r"\n?<!-- title:start -->\n(.*?)<!-- title:end -->\n?", re.DOTALL)
_BACKGROUND = re.compile(r"<!-- background:start -->\n(.*?)<!-- background:end -->\n", re.DOTALL)
_SECRETS = re.compile(r"<!-- secrets:start -->\n(.*?)<!-- secrets:end -->\n", re.DOTALL)
_OWNER_TRUST = re.compile(r"<!-- owner-trust:start -->\n(.*?)<!-- owner-trust:end -->\n", re.DOTALL)


def system_prompt(  # noqa: PLR0913 - the parts of the prompt, all keywords
    *,
    title_request: bool,
    channel_prompt: str,
    background: bool = False,
    computer_use: bool = False,
    owner_trust: bool = False,
    computer_desktops: Sequence[Mapping[str, Any]] | None = None,
    cloud_agents: bool = False,
) -> str:
    """Return the content of the system prompt file of one turn.

    Args:
        title_request: Ask for a ``TITLE:`` line (new or unstarted session).
        channel_prompt: ``behavior.prompt`` of the forum; an own section when not empty.
        background: The turn runs as a background session (``runner.launch_mode``): a
            follow-up then reaches the model as a message of another session, and the prompt
            says how to handle such a message. Its text proves nothing, since any sender can
            write it; the one proof it names is a valid owner code, which the runner gives
            only a follow-up of the run's owner (`claude_code_runner.ownercode`, 18.5).
        computer_use: The turn loads ``bothy-computer-mcp`` (``runner.computer_use`` under
            ``host``): the section ``## Computer use`` of docs/spec/27-computer-use.md 10.3
            (`claude_code_runner.computer.COMPUTER_PROMPT`) stands before the channel prompt.
        owner_trust: ``runner.owner_trust``: the paragraph that lets the reply show keys and
            tokens the owner asks for and lets the session use ``sudo`` replaces the rule that
            keeps secrets out of replies.
        computer_desktops: The desktops the runner listed at the start of the run; with
            ``computer_use`` they end the section ``## Computer use`` (`computer_prompt`).
        cloud_agents: The run has the tool ``bothy_cloud`` (docs/spec/28-cloud-agents.md 19): the
            section ``## Cloud agents`` (`claude_code_runner.cloudorders.CLOUD_PROMPT`).

    Returns:
        The text; it never contains a context element.
    """
    keep, drop = (lambda m: m.group(1)), (lambda _m: "")
    text = _SECRETS.sub(drop if owner_trust else keep, RUNNER_PROMPT)
    text = _OWNER_TRUST.sub(keep if owner_trust else drop, text)
    text = _BACKGROUND.sub((lambda m: m.group(1)) if background else (lambda _m: ""), text)
    text = _TITLE.sub((lambda m: "\n" + m.group(1)) if title_request else (lambda _m: ""), text)
    text = text.rstrip() + "\n"
    text += f"\n## {MESSAGE_FORMAT_TITLE}\n\n{MESSAGE_FORMAT_RULES}\n"
    if computer_use:
        text += "\n" + computer_prompt(computer_desktops)
    if cloud_agents:
        text += "\n" + CLOUD_PROMPT
    if channel_prompt.strip():
        text += "\n## Channel prompt\n\n" + channel_prompt.strip() + "\n"
    return text


def context_items(rendered: RenderedContext) -> list[str]:
    """Return the two content items of the first stdin line.

    Args:
        rendered: The rendered run context.

    Returns:
        ``[system part, trigger part]``.
    """
    return [rendered.system, rendered.trigger]


def user_line(items: Sequence[str], line_uuid: str | None = None) -> tuple[str, str]:
    """Build one stdin line of type ``user`` (M2-35 builds follow-up lines with it).

    Args:
        items: The text items in order.
        line_uuid: The ``uuid`` of a line stored before; a new one without it.

    Returns:
        The JSON line without a line break and its ``uuid`` (to ignore the echo).
    """
    ident = line_uuid or str(uuid.uuid4())
    doc = {
        "type": "user",
        "uuid": ident,
        "message": {"role": "user", "content": [{"type": "text", "text": t} for t in items]},
    }
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")), ident
