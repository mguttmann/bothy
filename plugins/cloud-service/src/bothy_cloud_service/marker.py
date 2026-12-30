# SPDX-License-Identifier: Apache-2.0
"""The marker that makes every message unique (docs/spec/28-cloud-agents.md section 6).

The marker is the first line of the message: the text then never starts with a dash or a slash,
which the client could read as an option or a command. The client may join messages that waited
together into one prompt, so a marker counts at the start of any line, and `marked` takes that
form away from everything the text itself contains.

Examples:
    >>> marked("0" * 32, "ja").splitlines()
    ['[bothy-message 00000000000000000000000000000000]', 'ja']
    >>> markers_of("ja")
    []
"""

from __future__ import annotations

import re
import secrets

__all__ = ["marked", "markers_of", "new_marker"]

_MARKER = re.compile(r"^[ \t]*\[bothy-message ([0-9a-f]{32})\][ \t]*\r?$", re.MULTILINE)
_OWN_SIGNS = re.compile(r"\[(?=bothy-message)|</?(?=task-notification)")


def new_marker() -> str:
    """Return a random message ID."""
    return secrets.token_hex(16)


def marked(message: str, text: str) -> str:
    """Return `text` as it is sent for the message with the ID `message`.

    A marker, or a tag of the client's reports, that the text quotes gets a space after its
    bracket, so it is none any more.
    """
    quoted = _OWN_SIGNS.sub(r"\g<0> ", text)
    return f"[bothy-message {message}]\n{quoted}"


def markers_of(text: str) -> list[str]:
    """Return the IDs of the messages that `text`, a prompt of the session, consists of."""
    return _MARKER.findall(text)
