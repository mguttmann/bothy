# SPDX-License-Identifier: Apache-2.0
"""The way to the server, and the whole program with it (docs/spec/28-cloud-agents.md 20.8)."""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_service import SECRET, START, Program, program

from bothy_cloud_service.config import ConfigError
from bothy_cloud_service.serverlink import NoAnswerError, Reply, ServerLink

__all__ = ["program"]

WISHES = {
    "settings": {"starts_paused": True, "default_place": "local"},
    "paused_account_ids": [],
    "stop_session_ids": [],
    "stop_requests": [],
    "message_answers": [],
    "skipped": [],
}


class Http:
    """A server on this host that gives one answer to everything and keeps the requests."""

    def __init__(self) -> None:
        self.status, self.body = 200, json.dumps(WISHES).encode()
        self.headers: dict[str, str] = {}
        self.requests: list[tuple[str, dict[str, str], Any]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
                body = json.loads(self.rfile.read(size) or "null")
                outer.requests.append((self.path, dict(self.headers.items()), body))
                self.send_response(outer.status)
                for name, value in outer.headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(outer.body)))
                self.end_headers()
                self.wfile.write(outer.body)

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


# CA-T106
def test_each_request_has_the_token_of_the_moment_and_a_key_of_its_own(
    http: Http, token: Path
) -> None:
    link = ServerLink(http.url + "/", token)
    assert link.post("/x", {"a": 1}) == Reply(200, WISHES)
    token.write_text("second-token")
    link.post("/x", {})
    heads = [head for _, head, _ in http.requests]
    assert [head["Authorization"] for head in heads] == [
        "Bearer first-token",
        "Bearer second-token",
    ]
    keys = [uuid.UUID(head["Idempotency-Key"]) for head in heads]
    assert keys[0] != keys[1]
    assert all((key.version, key.variant) == (7, uuid.RFC_4122) for key in keys)
    assert [(path, body) for path, _, body in http.requests] == [("/x", {"a": 1}), ("/x", {})]


def test_an_answer_of_any_status_is_handed_on(http: Http, token: Path) -> None:
    link = ServerLink(http.url, token)
    http.status, http.body, http.headers = 429, b'{"code": "x"}', {"Retry-After": "7"}
    assert link.post("/x", {}) == Reply(429, {"code": "x"}, 7.0)
    http.status, http.body, http.headers = 302, b"<html>", {"Location": "/elsewhere"}
    assert link.post("/x", {}) == Reply(302, {})
    assert len(http.requests) == 2  # the redirect was not followed
    http.status, http.body = 200, b" " * (1 << 20) + b"{}"
    with pytest.raises(NoAnswerError, match="answer_too_long"):
        link.post("/x", {})


def test_the_code_of_a_sign_in_is_asked_for_without_a_key(http: Http, token: Path) -> None:
    """No key, so that no copy of the code is kept for a repetition (17.8)."""
    http.body = b'{"answer": "EXAMPLE-CODE"}'
    got = ServerLink(http.url, token).take_code("/y")
    assert got.data == {"answer": "EXAMPLE-CODE"}
    assert "EXAMPLE-CODE" not in repr(got)
    path, head, body = http.requests[0]
    assert (path, body, head["Authorization"]) == ("/y", None, "Bearer first-token")
    assert "Idempotency-Key" not in head


def test_no_server_and_no_private_token(http: Http, token: Path) -> None:
    with pytest.raises(NoAnswerError, match="no_answer"):
        ServerLink("http://127.0.0.1:1", token).post("/x", {})
    link = ServerLink(http.url, token)
    token.write_text("two\nlines")
    with pytest.raises(NoAnswerError, match="token_file_unreadable"):
        link.post("/x", {})
    token.chmod(0o640)
    with pytest.raises(NoAnswerError, match="token_file_not_private"):
        link.post("/x", {})
    token.unlink()
    with pytest.raises(NoAnswerError, match="token_file_unreadable"):
        link.post("/x", {})
    assert http.requests == []


@pytest.mark.parametrize(
    "url", ["", "http://chat.example.com", "ftp://a", "https://u:p@a.example", "https://[x"]
)
def test_the_token_goes_only_to_a_safe_address(url: str, token: Path) -> None:
    with pytest.raises(ConfigError, match="server_url"):
        ServerLink(url, token)
    with pytest.raises(ConfigError, match="server_token_file"):
        ServerLink("https://chat.example.com", Path("token"))


def test_the_program_reports_and_follows(program: Program, http: Http, token: Path) -> None:
    lines = f'[cloud]\nserver_url = "{http.url}"\nserver_token_file = "{token}"\n'
    lines += "server_interval = 0.5\n"
    program.config.write_text(program.config.read_text().replace("[cloud]\n", lines))
    program.start()
    program.until((program.state / "server.json").exists)
    order = program.asks(START)["order"]
    program.until(lambda: program.asks({"op": "status", "order": order})["state"] != "launching")
    program.until(
        lambda: any(
            one["state"] == "starts_paused"
            for _, _, body in list(http.requests)
            for one in body.get("sessions", ())
        )
    )
    assert program.world.calls("launch") == []
    assert program.end() == 0
    health = json.loads((program.state / "health.json").read_text())
    assert health["server"]["failures"] == 0
    assert health["server"]["reported_at"] > 0
    assert (program.state / "server.json").stat().st_mode & 0o077 == 0
    said = json.dumps([body for _, _, body in http.requests])
    log = (program.state / "service.log").read_text()
    for hidden in (SECRET, "first-token", str(program.folder), "Audit"):
        assert hidden not in said
        assert hidden not in log


def test_a_server_without_a_token_file_ends_the_start(program: Program) -> None:
    text = program.config.read_text()
    program.config.write_text(
        text.replace("[cloud]\n", '[cloud]\nserver_url = "https://chat.example.com"\n')
    )
    process = program.spawn()
    _, errors = process.communicate(timeout=20)
    assert (process.returncode, b"server_token_file" in errors) == (2, True)
