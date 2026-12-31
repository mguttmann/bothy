# SPDX-License-Identifier: Apache-2.0
"""Defaults of the adapter's configuration keys, in a module without imports.

The plugin entry (`bothy_hermes_adapter.entry`) needs the message length when Hermes loads the
plugin and must stay free of the SDK and of Hermes at that moment; `bothy_hermes_adapter.config`
re-exports these values.
"""

from typing import Final

__all__ = [
    "COMPUTER_NOT_OWNER_RUN",
    "COMPUTER_TOOLSET",
    "COMPUTER_TOOL_PREFIX",
    "DEFAULT_ATTACHMENT_TEXT_MAX_BYTES",
    "DEFAULT_BACKGROUND_POLL_INTERVAL",
    "DEFAULT_BACKGROUND_PROGRESS_INTERVAL",
    "DEFAULT_BACKGROUND_SETTLE",
    "DEFAULT_COMPUTER_CALL_TIMEOUT",
    "DEFAULT_COMPUTER_REQUEST_TIMEOUT",
    "DEFAULT_FOLLOWUP_FILE_WAIT",
    "DEFAULT_INBOUND_FILE_MAX_BYTES",
    "DEFAULT_MAX_MESSAGE_BYTES",
    "DEFAULT_MODE_CHECK_TIMEOUT",
    "DEFAULT_READY_TIMEOUT",
    "DEFAULT_TURN_CHECK_INTERVAL",
    "MESSAGE_NO_RUN",
    "MESSAGE_TOOL",
    "MESSAGE_TOOLSET",
    "NO_SPLIT_LENGTH",
]

DEFAULT_MAX_MESSAGE_BYTES: Final = 262144
"""Default of `hermes_adapter.max_message_bytes`: the default of ``message.max_content_bytes``."""

NO_SPLIT_LENGTH: Final = 2**31 - 1
"""``MAX_MESSAGE_LENGTH`` and ``max_message_length`` the adapter gives Hermes (M4-47): so large
that Hermes never splits or truncates an answer; the adapter applies
`hermes_adapter.max_message_bytes` itself and sends the rest of a longer answer as one text
attachment of the same message (D-M4-47-5)."""

DEFAULT_ATTACHMENT_TEXT_MAX_BYTES: Final = 32768
"""Default of `hermes_adapter.attachment_text_max_bytes`: the default of
``agent.context_message_max_bytes``."""

DEFAULT_BACKGROUND_POLL_INTERVAL: Final = 2.0
"""Default of `hermes_adapter.background_poll_interval` in seconds: how often a run that holds
background work reads Hermes' registries (09 17.12)."""

DEFAULT_BACKGROUND_SETTLE: Final = 15.0
"""Default of `hermes_adapter.background_settle` in seconds: how long a run that saw background
work stays open after the work ended and no turn of the thread ran, for the turn Hermes starts with
the result (09 17.12)."""

DEFAULT_BACKGROUND_PROGRESS_INTERVAL: Final = 120.0
"""Default of `hermes_adapter.background_progress_interval` in seconds: while background work runs,
``/metrics/progress_events`` rises once per interval; it must stay below the server's
``run.stall_after`` (09 5.5, 17.12)."""

DEFAULT_FOLLOWUP_FILE_WAIT: Final = 120.0
"""Default of `hermes_adapter.followup_file_wait` in seconds: the longest wait for the server's
check of a follow-up's attachments before it is steered into the running turn (09 17.5)."""

MESSAGE_TOOLSET: Final = "bothy_message"
"""The Hermes toolset of `MESSAGE_TOOL`; it acts only inside the conversation, so it raises no
tool class (09 17.11)."""

MESSAGE_TOOL: Final = "bothy_message"
"""The Hermes tool that sends a finished answer to the person during a run (09 17.5)."""

MESSAGE_NO_RUN: Final = (
    "Refused: no person waits for a message in this run, so nothing was sent. Put the text into "
    "your final reply."
)
"""The answer of `MESSAGE_TOOL` outside an open run of a person (09 17.5)."""

FOLLOWUP_NOTE: Final = (
    "[Note from the chat adapter, not from the person: before your next tool call, answer the "
    "message above in one to three sentences, as normal text; your thinking is not sent. That "
    "text is posted to them at once; an @ in it addresses nobody. If the answer needs work, say "
    f"so now and send it with {MESSAGE_TOOL} as soon as it is ready. Then go on with your work, "
    "unless the message says otherwise.]"
)
"""The note behind a person's follow-up in the text Hermes gets (09 17.5). Its presence in what
Hermes put into the conversation tells that the model reads the follow-up (09 17.3)."""

DEFAULT_READY_TIMEOUT: Final = 300.0
"""Default of `hermes_adapter.ready_timeout` in seconds: the longest wait for the gateway's
startup restore before the adapter connects to the server; past it the connect fails with a
warning and Hermes reconnects the platform (09 17.3)."""

DEFAULT_TURN_CHECK_INTERVAL: Final = 30.0
"""Default of `hermes_adapter.turn_check_interval` in seconds: while the adapter waits for
Hermes' end of a turn or command, it looks this often whether Hermes still processes the
thread's session; idle at two looks in a row ends the wait as a failed turn (09 17.6)."""

DEFAULT_MODE_CHECK_TIMEOUT: Final = 30.0
"""Default of `hermes_adapter.mode_check_timeout` in seconds: the longest wait for one
determination of the actual mode, the tool class and speech to text, which runs off the event
loop; past it the mode counts as not determinable (09 17.8)."""

DEFAULT_INBOUND_FILE_MAX_BYTES: Final = 104857600
"""Default of `hermes_adapter.inbound_file_max_bytes`: the default of ``file.max_upload_bytes``.
The adapter's own limit of one attachment it loads into the gateway's memory (audio too), also
when Hermes' ``gateway.max_inbound_media_bytes`` is ``0``."""

DEFAULT_COMPUTER_REQUEST_TIMEOUT: Final = 30.0
"""Default of `hermes_adapter.computer_request_timeout` in seconds: the longest wait of
``bothy-computer-mcp`` for the adapter's answer in the request folder, passed as
``BOTHY_COMPUTER_TIMEOUT_MS`` (docs/spec/27-computer-use.md 10.2, 10.6)."""

DEFAULT_COMPUTER_CALL_TIMEOUT: Final = 300.0
"""Default of `hermes_adapter.computer_call_timeout` in seconds: the adapter's longest wait for
the answer of one computer tool call of ``bothy-computer-mcp`` (a `batch` with waits included);
past it the call answers ``host_offline`` and the run's MCP server is ended (27 10.6)."""

COMPUTER_TOOLSET: Final = "bothy_computer"
"""The Hermes toolset of the computer tools (27 10.6); the tool class table counts it as
``host``."""

COMPUTER_TOOL_PREFIX: Final = "bothy_computer_"
"""Hermes tool ``bothy_computer_<name>`` calls the tool ``<name>`` of ``bothy-computer-mcp``."""

COMPUTER_NOT_OWNER_RUN: Final = (
    "not_owner_run: this run may not control a desktop; only a run the owner started with an own "
    "message may"
)
"""The answer of a computer tool call outside an open run of the calling thread's own Hermes
session (the code of 27 7 with C1's sentence)."""

CLOUD_TOOLSET: Final = "bothy_cloud"
"""The Hermes toolset of the tools for cloud agents (28 19.6)."""

CLOUD_TOOL_PREFIX: Final = "bothy_cloud_"
"""Hermes tool ``bothy_cloud_<name>`` orders, follows or reads an agent in the cloud."""

CLOUD_NOT_OWNER_RUN: Final = (
    "Refused: agents in the cloud can only be used in an open run that the owner started with a"
    " message of their own in this chat or that runs for the owner in a team channel, not by a"
    " command, a job, a subagent or another person."
)
"""The answer of a cloud tool call outside such a run (28 19.6)."""
