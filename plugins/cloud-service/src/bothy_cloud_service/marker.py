# SPDX-License-Identifier: Apache-2.0
"""The marker that makes every message unique (docs/spec/28-cloud-agents.md section 6).

The marker is the first line of the message, not the last: the text then never starts with a dash
or a slash, which the client could read as an option or a command, and a marker that somebody
quotes further down never counts.

Examples:
    >>> marked("0" * 32, "ja").splitlines()
    ['[bothy-message 00000000000000000000000000000000]', 'ja']
    >>> marker_of("ja") is None
    True
"""

from __future__ import annotations

import re
import secrets

__all__ = ["marked", "marker_of", "new_marker"]

_MARKER = re.compile(r"\s*\[bothy-message ([0-9a-f]{32})\](?:\s|\Z)")


def new_marker() -> str:
    """Return a random message ID."""
    return secrets.token_hex(16)


def marked(message: str, text: str) -> str:
    """Return `text` as it is sent for the message with the ID `message`."""
    return f"[bothy-message {message}]\n{text}"


def marker_of(text: str) -> str | None:
    """Return the message ID that `text` starts with, None for any other text."""
    found = _MARKER.match(text)
    return found.group(1) if found else None
