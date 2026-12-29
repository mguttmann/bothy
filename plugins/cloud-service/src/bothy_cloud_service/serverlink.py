# SPDX-License-Identifier: Apache-2.0
"""The way to the Bothy server: one request, one answer (docs/spec/28-cloud-agents.md 17.6, 20.8).

The token is read from its file for each request, so a renewed one counts at once. It goes to the
configured server only: a redirect is not followed and no proxy is used.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from bothy_cloud_service.config import ConfigError

__all__ = ["NoAnswerError", "Reply", "ServerLink"]

_ANSWER_BYTES = 1 << 20
_TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}")
_SECONDS = re.compile(r"[0-9]{1,6}")


class NoAnswerError(Exception):
    """The server gave no answer that can be read; the argument is a short code."""


@dataclass(frozen=True)
class Reply:
    """What the server answered.

    Attributes:
        status: the HTTP status.
        data: the JSON object, empty when there is none; not shown, it can hold a code.
        retry_after: seconds the server asks to wait, 0 when it does not.
    """

    status: int
    data: Mapping[str, Any] = field(repr=False)
    retry_after: float = 0.0


class ServerLink:
    """Requests to one server with the token of one app.

    Args:
        server: the address of the server, https, or http on this host.
        token_file: private file with the token of the app.
        timeout: seconds for one request.

    Raises:
        ConfigError: the address or the path cannot be used.
    """

    def __init__(self, server: str, token_file: Path, *, timeout: float = 10.0) -> None:
        """Take the address and the place of the token."""
        try:
            found = urlsplit(server)
            host = found.hostname
        except ValueError:
            raise ConfigError("cloud.server_url must be an https address") from None
        local = found.scheme == "http" and host in ("127.0.0.1", "::1", "localhost")
        if not (found.scheme == "https" or local) or not host or found.username is not None:
            raise ConfigError("cloud.server_url must be an https address")
        if not token_file.is_absolute():
            raise ConfigError("cloud.server_token_file must be an absolute path")
        self._server, self._token_file = server.rstrip("/"), token_file
        self._timeout = timeout
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def post(self, path: str, body: Mapping[str, Any]) -> Reply:
        """Send `body` as a request of its own and return the answer, whatever its status.

        Raises:
            NoAnswerError: no connection, no usable token, or an answer that is too long.
        """
        headers = {"Content-Type": "application/json", "Idempotency-Key": _uuid7()}
        return self._ask("POST", path, json.dumps(body).encode(), headers)

    def take_code(self, path: str) -> Reply:
        """Ask for the code of a sign-in, which the server hands out once (17.8).

        There is no idempotency key: with one the server would keep a copy for a repetition.

        Raises:
            NoAnswerError: as for `post`.
        """
        return self._ask("POST", path, b"", {"Content-Type": "application/json"})

    def get(self, path: str) -> Reply:
        """Ask for `path` and return the answer, whatever its status.

        Raises:
            NoAnswerError: as for `post`.
        """
        return self._ask("GET", path, None, {})

    def _ask(self, method: str, path: str, body: bytes | None, headers: Mapping[str, str]) -> Reply:
        own = {"Authorization": f"Bearer {self._token()}", "Accept": "application/json"}
        request = urllib.request.Request(  # noqa: S310 - the scheme was checked
            self._server + path, data=body, headers={**own, **headers}, method=method
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as answer:
                return _reply(answer.status, answer.headers, answer.read(_ANSWER_BYTES + 1))
        except urllib.error.HTTPError as error:
            with error:
                try:
                    said = error.read(_ANSWER_BYTES + 1)
                except (OSError, HTTPException):
                    said = b""
                return _reply(error.code, error.headers, said)
        except (OSError, HTTPException):
            raise NoAnswerError("no_answer") from None

    def _token(self) -> str:
        try:
            with self._token_file.open("rb") as file:
                found = os.fstat(file.fileno())
                if found.st_uid != os.getuid() or stat.S_IMODE(found.st_mode) & 0o077:
                    raise NoAnswerError("token_file_not_private")
                text = file.read(8192).decode("ascii").strip()
        except (OSError, UnicodeDecodeError):
            raise NoAnswerError("token_file_unreadable") from None
        if not _TOKEN.fullmatch(text):
            raise NoAnswerError("token_file_unreadable")
        return text


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        """Follow nothing: the token must not reach another address."""
        del args, kwargs


def _reply(status: int, headers: Any, body: bytes) -> Reply:
    if len(body) > _ANSWER_BYTES:
        raise NoAnswerError("answer_too_long")
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        data = None
    wait = str(headers.get("Retry-After") or "")
    return Reply(
        status,
        data if isinstance(data, dict) else {},
        float(wait) if _SECONDS.fullmatch(wait) else 0.0,
    )


def _uuid7() -> str:
    """A UUID of version 7, the only kind the server takes as an idempotency key."""
    number = int(time.time() * 1000) << 80 | secrets.randbits(80)
    number = number & ~(0xF << 76) | 7 << 76
    number = number & ~(0b11 << 62) | 0b10 << 62
    return str(uuid.UUID(int=number))
