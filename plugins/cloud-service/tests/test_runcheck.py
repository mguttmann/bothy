# SPDX-License-Identifier: Apache-2.0
"""The check of a run against a stand-in for the server (28-cloud-agents.md 17.6, 20.3)."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from bothy_cloud_service.config import ConfigError, load_config
from bothy_cloud_service.ports import OwnerRun, Refused
from bothy_cloud_service.runcheck import (
    CannotSayError,
    HttpRunSource,
    RunFacts,
    ServerRunCheck,
    server_run_check,
)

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


# CA-T71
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


RUN = "0192f4a0-7b1c-7e44-8a04-5b6c7d8e9f04"
THREAD = "0192f4a0-7b1c-7c02-8a05-5b6c7d8e9f05"
ANSWER = {
    "run_id": RUN,
    "active": True,
    "thread_id": THREAD,
    "channel_id": "0192f4a0-7b1c-7c01-8a06-5b6c7d8e9f06",
}


class Http:
    """A server on this host: answers in turn, the last one again and again."""

    def __init__(self) -> None:
        self.answers: list[tuple[int, Any]] = []
        self.requests: list[tuple[str, str | None]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                outer.requests.append((self.path, self.headers.get("Authorization")))
                more = len(outer.answers) > 1
                status, body = outer.answers.pop(0) if more else outer.answers[0]
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", "/elsewhere")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: Any) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


@pytest.fixture
def http() -> Iterator[Http]:
    server = Http()
    yield server
    server.close()


@pytest.fixture
def token(tmp_path: Path) -> Path:
    path = tmp_path / "token"
    path.write_text("first-token\n")
    path.chmod(0o600)
    return path


def test_the_server_is_asked_with_the_token_of_the_moment(http: Http, token: Path) -> None:
    http.answers = [(200, ANSWER)]
    check = ServerRunCheck(HttpRunSource(http.url + "/", token))
    assert check.confirm(RUN) == OwnerRun(RUN, THREAD)
    token.write_text("second-token")
    http.answers = [(200, ANSWER | {"active": False})]
    assert check.confirm(RUN) == Refused("run_ended")
    path = f"/api/v1/cloud/runs/{RUN}"
    assert http.requests == [(path, "Bearer first-token"), (path, "Bearer second-token")]


def test_404_and_a_name_that_is_no_run_are_a_no_at_once(http: Http, token: Path) -> None:
    http.answers = [(404, {"code": "not_found"})]
    check = ServerRunCheck(HttpRunSource(http.url, token))
    assert check.confirm(RUN) == Refused("run_not_confirmed")
    assert len(http.requests) == 1
    assert check.confirm("../agents/me") == Refused("run_not_confirmed")
    assert len(http.requests) == 1


# CA-T72
@pytest.mark.parametrize(
    ("status", "body", "code"),
    [
        (401, {}, "http_401"),
        (403, {"code": "scope_missing"}, "http_403"),
        (429, {}, "http_429"),
        (503, b"", "http_503"),
        (302, b"", "http_302"),
        (204, b"", "http_204"),
        (200, b"<html>", "answer_not_understood"),
        (200, [ANSWER], "answer_not_understood"),
        (200, ANSWER | {"run_id": THREAD}, "answer_not_understood"),
        (200, ANSWER | {"active": "true"}, "answer_not_understood"),
        (200, ANSWER | {"thread_id": None}, "answer_not_understood"),
        (200, {"run_id": RUN, "active": True, "thread_id": THREAD}, "answer_not_understood"),
        (200, b" " * 70000, "answer_not_understood"),
    ],
)
def test_anything_else_is_asked_again_and_then_no_word(
    http: Http, token: Path, status: int, body: Any, code: str
) -> None:
    http.answers = [(status, body)]
    pauses: list[float] = []
    with pytest.raises(CannotSayError, match=f"^{code}$"):
        ServerRunCheck(HttpRunSource(http.url, token, sleep=pauses.append)).confirm(RUN)
    assert len(http.requests) == 3
    assert pauses == [1.0, 2.0]
    assert {path for path, _ in http.requests} == {f"/api/v1/cloud/runs/{RUN}"}


def test_a_short_failure_is_no_refusal(http: Http, token: Path) -> None:
    http.answers = [(503, b""), (200, ANSWER)]
    source = HttpRunSource(http.url, token, sleep=lambda _: None)
    assert ServerRunCheck(source).confirm(RUN) == OwnerRun(RUN, THREAD)


def test_no_server_and_no_private_token_are_no_word(http: Http, token: Path) -> None:
    http.answers = [(200, ANSWER)]
    token.chmod(0o644)
    source = HttpRunSource(http.url, token, sleep=lambda _: None)
    with pytest.raises(CannotSayError, match="token_file_not_private"):
        source.look(RUN)
    token.unlink()
    with pytest.raises(CannotSayError, match="token_file_unreadable"):
        source.look(RUN)
    assert http.requests == []
    token.write_text("a")
    token.chmod(0o600)
    with pytest.raises(CannotSayError, match="no_answer"):
        HttpRunSource("http://127.0.0.1:1", token, sleep=lambda _: None).look(RUN)


@pytest.mark.parametrize("url", ["", "http://chat.example.com", "ftp://a", "https://u:p@a.example"])
def test_the_token_goes_only_to_a_safe_address(url: str, token: Path) -> None:
    with pytest.raises(ConfigError, match="server_url"):
        HttpRunSource(url, token)
    with pytest.raises(ConfigError, match="server_token_file"):
        HttpRunSource("https://chat.example.com", Path("token"))


def test_the_part_of_the_configuration(http: Http, token: Path, tmp_path: Path) -> None:
    file = tmp_path / "config.toml"
    file.write_text(
        '[cloud]\nclient = "/bin/client"\nstate_dir = "/srv/cloud"\nmodel = "m"\n'
        f'server_url = "{http.url}"\nserver_token_file = "{token}"\n'
    )
    file.chmod(0o600)
    http.answers = [(200, ANSWER)]
    assert server_run_check(load_config(file)).confirm(RUN) == OwnerRun(RUN, THREAD)
