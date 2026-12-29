# SPDX-License-Identifier: Apache-2.0
"""Read the transcript of a session without a model call (docs/spec/28-cloud-agents.md 5.5).

The client gets control requests only, one per page, and never a user message: the read starts no
turn and does not wake the session. The request is internal to the client and can change with its
version, so everything that has not the expected form ends the read with a reason.
"""

from __future__ import annotations

import contextlib
import json
import os
import secrets
import select
import subprocess  # nosec B404 - only the pipe constant; clients start in process.py
import tempfile
import time
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import IO, Any

from bothy_cloud_service import process
from bothy_cloud_service.clientenv import client_environment
from bothy_cloud_service.settings import ClientSettings

__all__ = ["ControlChannel", "ReadError", "control_channel", "read_transcript"]

_ARGUMENTS = (
    *("-p", "--input-format", "stream-json", "--output-format", "stream-json"),
    *("--verbose", "--setting-sources", "user"),
)
_REQUEST = "get_cloud_session_transcript"

Entry = dict[str, Any]


class ReadError(Exception):
    """The transcript could not be read to its end; the message says why."""


def read_transcript(
    settings: ClientSettings, session: str, page: Callable[[list[Entry]], None]
) -> None:
    """Hand every page of the transcript of `session` to `page`, oldest entries first.

    Raises:
        ReadError: no answer in time, a refusal, or an answer of another form. The pages before
            it were handed over.
    """
    with control_channel(settings, settings.transcript_max_bytes) as channel:
        _pages(channel, settings, session, page)


@contextlib.contextmanager
def control_channel(settings: ClientSettings, max_bytes: int) -> Iterator[ControlChannel]:
    """Start one client that answers control requests only, and end it afterwards.

    Raises:
        ReadError: what went wrong inside, with the end of the client's standard error.
    """
    settings.work_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    environment = client_environment(settings.config_dir, terminal=False)
    with (
        tempfile.TemporaryDirectory(dir=settings.work_dir, ignore_cleanup_errors=True) as folder,
        tempfile.TemporaryFile(dir=settings.work_dir) as errors,
    ):
        client = process.start(
            [str(settings.client), *_ARGUMENTS],
            environment,
            Path(folder),
            timeout=settings.read_timeout,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors.fileno(),
        )
        try:
            yield ControlChannel(client, settings.read_timeout, max_bytes)
        except ReadError as error:
            raise ReadError(f"{error}{_tail(errors)}") from None
        finally:
            for pipe in (client.stdin, client.stdout):
                with contextlib.suppress(OSError):
                    if pipe is not None:
                        pipe.close()
            process.end(client, grace=settings.kill_grace)


def _tail(errors: IO[bytes]) -> str:
    """The end of the client's standard error, for the reason of a failure."""
    size = errors.seek(0, os.SEEK_END)
    errors.seek(max(0, size - 500))
    text = errors.read().decode("utf-8", "replace").replace(process.NEVER_STARTED, "").strip()
    return f" ({text})" if text else ""


def _pages(
    channel: ControlChannel,
    settings: ClientSettings,
    session: str,
    page: Callable[[list[Entry]], None],
) -> None:
    """Ask for page after page until the answer names no further one."""
    request: dict[str, object] = {
        "subtype": _REQUEST,
        "session_id": session,
        "limit": settings.transcript_page_entries,
    }
    seen: set[str] = set()
    while True:
        answer = channel.ask(request)
        if answer.get("status") != "ok":
            state, reason = answer.get("status"), answer.get("reason")
            raise ReadError(f"the service answered {str(state)[:100]!r}: {str(reason)[:200]}")
        entries = answer.get("entries")
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            raise ReadError("a page is not of the expected form")
        page(entries)
        cursor = answer.get("next_cursor")
        if not cursor:
            return
        if not isinstance(cursor, str) or cursor in seen:
            raise ReadError("the pages do not end")
        seen.add(cursor)
        request["cursor"] = cursor


class ControlChannel:
    """Control requests to one client and their answers, under one limit for all."""

    def __init__(self, client: subprocess.Popen[bytes], limit: float, max_bytes: int) -> None:
        """Speak with `client` for at most `limit` seconds and `max_bytes` bytes of answers."""
        if client.stdin is None or client.stdout is None:
            raise ValueError("the client needs pipes")
        self._to, self._from = client.stdin, client.stdout.fileno()
        self._limit = limit
        self._end = time.monotonic() + limit
        self._bytes_left = self._bytes = max_bytes
        self._rest = b""

    def ask(self, request: Mapping[str, object]) -> dict[str, Any]:
        """Send one request and return the body of its answer."""
        name = secrets.token_hex(8)
        message = {"type": "control_request", "request_id": name, "request": request}
        try:
            self._to.write(json.dumps(message).encode() + b"\n")
            self._to.flush()
        except OSError:
            raise ReadError("the client ended before it was asked") from None
        while True:
            answer = _answer(self._line(), name)
            if answer is None:
                continue  # another message of the client
            if answer.get("subtype") != "success":
                raise ReadError(f"the client refused: {str(answer.get('error'))[:200]}")
            body = answer.get("response")
            if not isinstance(body, dict):
                raise ReadError("an answer is not of the expected form")
            return body

    def _line(self) -> bytes:
        parts = [self._rest]
        while b"\n" not in parts[-1]:
            wait = self._end - time.monotonic()
            if wait <= 0:
                raise ReadError(f"no answer within {self._limit:g} s")
            if not select.select([self._from], [], [], wait)[0]:
                continue
            data = os.read(self._from, 1 << 20)
            if not data:
                raise ReadError("the client ended before it answered")
            self._bytes_left -= len(data)
            if self._bytes_left < 0:
                raise ReadError(f"the answer is larger than {self._bytes} bytes")
            parts.append(data)
        line, self._rest = b"".join(parts).split(b"\n", 1)
        return line


def _answer(line: bytes, name: str) -> dict[str, Any] | None:
    """The control response to the request `name`, None for any other line."""
    try:
        message = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(message, dict) or message.get("type") != "control_response":
        return None
    response = message.get("response")
    if not isinstance(response, dict) or response.get("request_id") != name:
        return None
    return response
