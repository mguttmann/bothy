# SPDX-License-Identifier: Apache-2.0
"""The check of a run at the Bothy server (docs/spec/28-cloud-agents.md 17.6 and 20.3).

`ServerRunCheck` decides, a `RunSource` asks. The server names a run only when an active owner
triggered it and says nothing about any other run, so a run without facts is refused.
`HttpRunSource` is the way over `checkCloudRun`, with the token of an app whose one scope is
`cloud:report`. Only 200 and 404 are a word; after anything else it asks again a few times and then
says that the server cannot say.
"""

from __future__ import annotations

import json
import os
import re
import stat
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

from bothy_cloud_service.config import ConfigError, ServiceConfig
from bothy_cloud_service.journal import note
from bothy_cloud_service.ports import OwnerRun, Refused

__all__ = [
    "CannotSayError",
    "HttpRunSource",
    "RunFacts",
    "RunSource",
    "ServerRunCheck",
    "server_run_check",
]

_PAUSES = (1.0, 2.0)
"""Seconds before the second and the third question; all of it ends before a caller gives up."""
_ASK_SECONDS = 10.0
_ANSWER_BYTES = 1 << 16
_TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}")


class CannotSayError(Exception):
    """The server gave no word on the run; the argument is a short code."""


@dataclass(frozen=True)
class RunFacts:
    """What the server says about a run that an active owner triggered.

    Attributes:
        run: the run the answer is about.
        active: whether the run still works or waits.
        thread: the thread of the run.
        channel: the channel of the thread.
    """

    run: str
    active: bool
    thread: str
    channel: str


class RunSource(Protocol):
    """The way to the server."""

    def look(self, run: str) -> RunFacts | None:
        """Return the facts, None when the server names no such run of an owner.

        Raise when the server cannot say now: no connection, a refused credential, an answer that
        is not understood.
        """


class ServerRunCheck:
    """The `RunCheck` of the product.

    >>> class Nobody:
    ...     def look(self, run: str) -> RunFacts | None:
    ...         return None
    >>> ServerRunCheck(Nobody()).confirm("r1")
    Refused(code='run_not_confirmed')
    """

    def __init__(self, source: RunSource) -> None:
        """Take the way to the server."""
        self._source = source

    def confirm(self, run: str) -> OwnerRun | Refused:
        """Return the run when it is active and the owner's; an error of the source passes through.

        Args:
            run: the run that a caller of the socket names.

        Raises:
            ValueError: the answer is about another run or names no thread.
        """
        facts = self._source.look(run)
        if facts is None:
            return Refused("run_not_confirmed")
        if facts.run != run or not facts.thread:
            raise ValueError("the answer does not fit the run")
        if facts.active is not True:
            return Refused("run_ended")
        return OwnerRun(run, facts.thread)


class HttpRunSource:
    """Asks `GET /api/v1/cloud/runs/{run_id}`.

    The token is read from its file for each question, so a renewed one counts at once. It goes to
    the configured server only: a redirect is not followed and no proxy is used.

    Args:
        server: the address of the server, https, or http on this host.
        token_file: private file with the token of the app.
        sleep: waits between two questions.

    Raises:
        ConfigError: the address or the path cannot be used.
    """

    def __init__(
        self, server: str, token_file: Path, *, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        """Take the address and the place of the token."""
        found = urlsplit(server)
        local = found.scheme == "http" and found.hostname in ("127.0.0.1", "::1", "localhost")
        if not (found.scheme == "https" or local) or not found.hostname or found.username:
            raise ConfigError("cloud.server_url must be an https address")
        if not token_file.is_absolute():
            raise ConfigError("cloud.server_token_file must be an absolute path")
        self._server, self._token_file = server.rstrip("/"), token_file
        self._sleep = sleep
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def look(self, run: str) -> RunFacts | None:
        """Return the facts, None for 404.

        Raises:
            CannotSayError: no other answer than 200 and 404 came, or none that can be read.
        """
        try:
            run_id = str(uuid.UUID(run))
        except ValueError:
            return None  # no run of the server has such a name
        for pause in (*_PAUSES, None):
            try:
                return self._ask(run_id, run)
            except CannotSayError as error:
                note("run_check_failed", code=str(error))
                if pause is None:
                    raise
                self._sleep(pause)
        raise AssertionError  # the last pause is None

    def _ask(self, run_id: str, run: str) -> RunFacts | None:
        request = urllib.request.Request(  # noqa: S310 - the scheme was checked
            f"{self._server}/api/v1/cloud/runs/{run_id}",
            headers={"Authorization": f"Bearer {self._token()}", "Accept": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=_ASK_SECONDS) as answer:
                if answer.status != 200:
                    raise CannotSayError(f"http_{answer.status}")
                return _facts(answer.read(_ANSWER_BYTES + 1), run_id, run)
        except urllib.error.HTTPError as error:
            with error:
                if error.code == 404:
                    return None
                raise CannotSayError(f"http_{error.code}") from None
        except (OSError, HTTPException):
            raise CannotSayError("no_answer") from None

    def _token(self) -> str:
        try:
            with self._token_file.open("rb") as file:
                found = os.fstat(file.fileno())
                if found.st_uid != os.getuid() or stat.S_IMODE(found.st_mode) & 0o077:
                    raise CannotSayError("token_file_not_private")
                text = file.read(8192).decode("ascii").strip()
        except (OSError, UnicodeDecodeError):
            raise CannotSayError("token_file_unreadable") from None
        if not _TOKEN.fullmatch(text):
            raise CannotSayError("token_file_unreadable")
        return text


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        """Follow nothing: the token must not reach another address."""
        del args, kwargs


def _facts(body: bytes, run_id: str, run: str) -> RunFacts:
    """The members of the answer; one that does not fit is no word."""
    try:
        data = json.loads(body) if len(body) <= _ANSWER_BYTES else None
        if not isinstance(data, dict) or uuid.UUID(data["run_id"]) != uuid.UUID(run_id):
            raise ValueError
        thread, channel = str(uuid.UUID(data["thread_id"])), str(uuid.UUID(data["channel_id"]))
        active = data["active"]
        if not isinstance(active, bool):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise CannotSayError("answer_not_understood") from None
    return RunFacts(run, active, thread, channel)


def server_run_check(config: ServiceConfig) -> ServerRunCheck:
    """The part for `cloud.run_check = "bothy_cloud_service.runcheck:server_run_check"`.

    Raises:
        ConfigError: `cloud.server_url` or `cloud.server_token_file` cannot be used.
    """
    return ServerRunCheck(HttpRunSource(config.server_url, Path(config.server_token_file)))
