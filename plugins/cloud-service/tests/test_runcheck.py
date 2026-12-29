# SPDX-License-Identifier: Apache-2.0
"""The check of a run against a stand-in for the server (28-cloud-agents.md 17.3)."""

from __future__ import annotations

import pytest

from bothy_cloud_service.ports import OwnerRun, Refused
from bothy_cloud_service.runcheck import RunFacts, ServerRunCheck

FACTS = RunFacts("run-1", active=True, thread="thread-1", channel="channel-1")


class Server:
    """Answers with what the test set; an exception is raised."""

    def __init__(self, answer: RunFacts | Exception | None) -> None:
        self.answer = answer
        self.asked: list[str] = []

    def look(self, run: str) -> RunFacts | None:
        self.asked.append(run)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_an_active_run_of_the_owner_is_confirmed_each_time_anew() -> None:
    server = Server(FACTS)
    check = ServerRunCheck(server)
    assert check.confirm("run-1") == OwnerRun("run-1", "thread-1")
    server.answer = RunFacts("run-1", active=False, thread="thread-1", channel="channel-1")
    assert check.confirm("run-1") == Refused("run_ended")
    assert server.asked == ["run-1", "run-1"]


def test_a_run_the_server_does_not_name_is_refused() -> None:
    assert ServerRunCheck(Server(None)).confirm("run-1") == Refused("run_not_confirmed")


@pytest.mark.parametrize(
    "answer",
    [
        ConnectionError("no server"),
        RunFacts("run-2", active=True, thread="thread-1", channel="channel-1"),
        RunFacts("run-1", active=True, thread="", channel="channel-1"),
    ],
)
def test_no_word_or_a_wrong_one_is_no_yes(answer: RunFacts | Exception) -> None:
    with pytest.raises((ConnectionError, ValueError)):
        ServerRunCheck(Server(answer)).confirm("run-1")
