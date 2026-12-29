# SPDX-License-Identifier: Apache-2.0
"""The check of a run at the Bothy server (docs/spec/28-cloud-agents.md 17.6 and 20.3).

`ServerRunCheck` decides, a `RunSource` asks. The server names a run only when an active owner
triggered it and says nothing about any other run, so a run without facts is refused.
`HttpRunSource` is the way over `checkCloudRun`, with the token of an app whose one scope is
`cloud:report`. Only 200 and 404 are a word; after anything else it asks again a few times and then
says that the server cannot say.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.journal import note
from bothy_cloud_service.ports import OwnerRun, Refused
from bothy_cloud_service.serverlink import NoAnswerError, ServerLink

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
        self._link, self._sleep = ServerLink(server, token_file), sleep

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
        try:
            reply = self._link.get(f"/api/v1/cloud/runs/{run_id}")
        except NoAnswerError as error:
            raise CannotSayError(str(error)) from None
        if reply.status == 404:
            return None
        if reply.status != 200:
            raise CannotSayError(f"http_{reply.status}")
        return _facts(reply.data, run_id, run)


def _facts(data: Mapping[str, Any], run_id: str, run: str) -> RunFacts:
    """The members of the answer; one that does not fit is no word."""
    try:
        if uuid.UUID(data["run_id"]) != uuid.UUID(run_id):
            raise ValueError
        thread, channel = str(uuid.UUID(data["thread_id"])), str(uuid.UUID(data["channel_id"]))
        active = data["active"]
        if not isinstance(active, bool):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError):
        raise CannotSayError("answer_not_understood") from None
    return RunFacts(run, active, thread, channel)


def server_run_check(config: ServiceConfig) -> ServerRunCheck:
    """The part for `cloud.run_check = "bothy_cloud_service.runcheck:server_run_check"`.

    Raises:
        ConfigError: `cloud.server_url` or `cloud.server_token_file` cannot be used.
    """
    return ServerRunCheck(HttpRunSource(config.server_url, Path(config.server_token_file)))
