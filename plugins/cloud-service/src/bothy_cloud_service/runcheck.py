# SPDX-License-Identifier: Apache-2.0
"""The check of a run at the Bothy server (docs/spec/28-cloud-agents.md 17.3).

`ServerRunCheck` decides, a `RunSource` asks. The server names a run only when an active owner
triggered it and says nothing about any other run, so a run without facts is refused. The source
over HTTP, with the scope `cloud:report`, is not part of this module yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from bothy_cloud_service.ports import OwnerRun, Refused

__all__ = ["RunFacts", "RunSource", "ServerRunCheck"]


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
