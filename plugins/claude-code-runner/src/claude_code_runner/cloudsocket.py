# SPDX-License-Identifier: Apache-2.0
"""One question to the local cloud service (docs/spec/28-cloud-agents.md 20.2).

The service listens on a Unix socket of the same user: one connection carries one request and
one answer, each a JSON object on one line. The runner, the MCP server of a session
(`claude_code_runner.cloudmcp`) and the hook (`claude_code_runner.cloudguard`) all ask with
`ask`. The standard library only, because the last two are processes of a session.
"""

from __future__ import annotations

import json
import os
import socket
import stat
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

__all__ = [
    "SOCKET_NAME",
    "RefusedError",
    "Report",
    "SilentError",
    "ask",
    "readable",
    "report_of",
    "session_links",
    "unreported",
]

SOCKET_NAME = "service.sock"
"""The socket below ``cloud.state_dir``."""

_ANSWER_BYTES = 16 << 20
_NAMES_MOST = 20


class SilentError(Exception):
    """The service gave no usable answer; whether it did what was asked is not known."""


class RefusedError(Exception):
    """The service refused: `code` is the name of the reason, the message one sentence."""

    def __init__(self, code: str, message: str) -> None:
        """Keep the code and the sentence of the service."""
        super().__init__(message)
        self.code = code


def ask(path: Path, request: Mapping[str, Any], timeout: float) -> dict[str, Any]:
    """Send one request and return the members of the answer without ``ok``.

    Args:
        path: The socket.
        request: ``{"op": ..., ...}``.
        timeout: The longest time for the whole exchange in seconds.

    Returns:
        The answer.

    Raises:
        RefusedError: The service answered with an error.
        SilentError: No service, no answer in time, or an answer that is no answer.
    """
    end = time.monotonic() + timeout
    data = b""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as link:
            link.settimeout(timeout)
            link.connect(os.fspath(path))
            link.sendall(json.dumps(dict(request)).encode() + b"\n")
            while not data.endswith(b"\n"):
                link.settimeout(max(0.01, end - time.monotonic()))
                part = link.recv(1 << 16)
                if not part or len(data) > _ANSWER_BYTES or time.monotonic() > end:
                    raise SilentError("no answer")
                data += part
        answer = json.loads(data)
    except (OSError, ValueError, RecursionError) as error:
        raise SilentError(type(error).__name__) from None
    if not isinstance(answer, dict):
        raise SilentError("no object")
    if answer.pop("ok", None) is True:
        return answer
    problem = answer.get("error")
    if not isinstance(problem, dict) or not isinstance(problem.get("code"), str):
        raise SilentError("no answer of the service")
    raise RefusedError(problem["code"], str(problem.get("message") or ""))


def unreported(view: Mapping[str, Any]) -> str:
    """Return the sentence on background work that never reported, empty without such work.

    Args:
        view: The answer of the service to ``status`` or ``result``.

    Returns:
        One sentence or two of the service.
    """
    said = view.get("unreported")
    return readable(said.get("sentence"), 400) if isinstance(said, dict) else ""


def session_links(view: Mapping[str, Any], quoted: Callable[[str], str]) -> list[str]:
    """Return the sentences on links to the cloud session that a result would publish.

    Args:
        view: The answer of the service to ``result``.
        quoted: How the reader marks a name that the cloud session chose.

    Returns:
        One sentence for commit messages and one for files, each only when there are some.
    """
    said = []
    for member, what, way in (
        ("session_links", "The messages of these commits", "for example with a squash merge"),
        ("session_files", "These changed files, now or in an earlier commit,", "also in history"),
    ):
        found = view.get(member)
        names = [n for n in found if isinstance(n, str)] if isinstance(found, list) else []
        if names:
            shown = ", ".join(quoted(readable(name, 300)) for name in names[:_NAMES_MOST])
            more = len(names) - _NAMES_MOST
            shown += f" and {more} more" if more > 0 else ""
            said.append(
                f"{what} hold a link to the cloud session, which would be published with them:"
                f" {shown}. They were taken as they are. Take the link out before you push, {way}."
            )
    return said


def readable(text: object, most: int) -> str:
    """Return a foreign text without control characters, cut to ``most`` characters.

    Args:
        text: The text; anything else counts as empty.
        most: The largest number of characters.

    Returns:
        The text with its line breaks and tabs.
    """
    if not isinstance(text, str):
        return ""
    plain = text.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(c for c in plain if c in "\n\t" or c.isprintable())[:most]


class Report(NamedTuple):
    """What an ended order left to read."""

    text: str
    """Without control characters, at most as long as asked for."""
    cut: bool
    path: str
    """The file of the committed report, empty without one."""
    missing: bool
    """The file that the service names has no readable text: `text` is the last one of the chat."""


def report_of(view: Mapping[str, Any], most: int) -> Report:
    """Return the committed report of an order, or the last text of its session without one.

    Args:
        view: The answer of the service to ``result``: ``report`` is the path of the file with the
            committed report, ``text`` what the session wrote last in its chat.
        most: The largest number of characters.

    Returns:
        The text to show.
    """
    path = view.get("report")
    path = path if isinstance(path, str) else ""
    text, more = "", False
    if path:
        size = 4 * most + 4  # the longest that `most` characters can be, and one more
        try:
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(path, flags), "rb") as file:
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise OSError
                data = file.read(size + 1)
            more = len(data) > size
            text = readable(data[:size].decode("utf-8", "replace"), most + 1)
        except (OSError, ValueError):
            more = False
    missing = bool(path) and not text.strip()  # also a file of blanks or control characters
    if not text.strip():
        more, text = False, readable(view.get("text"), most + 1)
    return Report(text[:most], more or len(text) > most, readable(path, 1000), missing)
