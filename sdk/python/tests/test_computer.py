# SPDX-License-Identifier: Apache-2.0
"""The request folder of computer use (docs/spec/27-computer-use.md 10.2), shared by the Claude
Code runner and the Hermes adapter: the check of a request, the answers, the folder service."""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path
from typing import Any

import pytest

from bothy_sdk import computer
from bothy_sdk.errors import ProblemError
from bothy_sdk.testing._patience import eventually

NONCE = "n" * 43
HOST = "0192d3a0-0000-7000-8000-0000000000d1"
RID = "00000000-0000-4000-8000-000000000001"


def test_the_environment_of_c1_has_exactly_the_variables_of_10_1(tmp_path: Path) -> None:
    env = computer.server_env(tmp_path / "r", NONCE, 1.5, tmp_path / "p", "https://x")
    assert tuple(env) == computer.ENV_NAMES
    assert env["BOTHY_COMPUTER_TIMEOUT_MS"] == "1500"
    ca = tmp_path / "ca.pem"
    ca.write_text("x", encoding="utf-8")
    assert computer.ca_file_of({"SSL_CERT_FILE": str(ca)}) == str(ca)
    assert computer.ca_file_of({"SSL_CERT_FILE": "ca.pem"}) is None
    with_ca = computer.server_env(tmp_path, NONCE, 1, tmp_path, "https://x", ca_file=str(ca))
    assert with_ca[computer.CA_FILE_ENV] == str(ca)
    assert len(computer.new_nonce()) >= 43


@pytest.mark.parametrize(
    "body",
    [
        b"[]",
        b'{"v": 2, "nonce": "' + NONCE.encode() + b'", "op": "list"}',
        b'{"v": 1, "nonce": "other", "op": "list"}',
        b'{"v": 1, "nonce": "' + NONCE.encode() + b'", "op": "list", "x": 1}',
        b'{"v": 1, "v": 1, "nonce": "' + NONCE.encode() + b'", "op": "list"}',
        b'{"v": 1, "nonce": "' + NONCE.encode() + b'", "op": "open"}',
        b"not json",
    ],
)
def test_a_malformed_or_foreign_request_is_refused(body: bytes) -> None:
    assert computer.parse_request(RID, body, NONCE) is None


def test_an_open_request_is_read() -> None:
    body = {
        "v": 1,
        "nonce": NONCE,
        "op": "open",
        "host_id": HOST,
        "client_ephemeral_key_hash": "h",
        "pin_changed": True,
    }
    request = computer.parse_request(RID, json.dumps(body).encode(), NONCE)
    assert request == computer.ComputerRequest(RID, "open", HOST, "h", True)


def test_only_the_members_of_12_2_pass() -> None:
    desktop = {"host_id": HOST, "name": "D", "platform": "macos", "online": True}
    desktop |= {"locked": False, "busy": False}
    assert computer.project_result("list", {"items": [{**desktop, "x": 1}], "cursor": None}) == {
        "items": [desktop]
    }
    with pytest.raises(ValueError, match="lacks a member"):
        computer.project_result("open", {"session_id": "s"})


class _Response:
    def __init__(self, body: Any) -> None:
        self.content = json.dumps(body).encode()


class _Client:
    def __init__(self, outcome: Any) -> None:
        self.outcome = outcome
        self.bound = 0

    async def call_detailed(self, operation: Any, **kwargs: Any) -> _Response:
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return _Response(self.outcome)


@pytest.mark.anyio
async def test_the_folder_answers_each_request_once_with_the_runs_binding(tmp_path: Path) -> None:
    grant = {
        "session_id": "s",
        "token": "t",
        "attach_path": "/a",
        "noise_public_key": "k",
        "key_fingerprint": "f",
        "key_generation": 1,
        "expires_at": "2026-12-02T00:00:00Z",
    }
    client = _Client(grant)

    @contextlib.contextmanager
    def bound() -> Any:
        client.bound += 1
        yield True

    folder = tmp_path / "f"
    folder.mkdir(mode=0o700)
    service = computer.RequestFolder(
        folder, NONCE, computer.server_call(client, bound), poll=0.01, mark=lambda: {"a": "b"}
    )
    body = {
        "v": 1,
        "nonce": NONCE,
        "op": "open",
        "host_id": HOST,
        "client_ephemeral_key_hash": "h",
        "pin_changed": False,
    }
    (folder / f"{RID}.request.json").write_text(json.dumps(body), encoding="utf-8")
    other = "00000000-0000-4000-8000-000000000002"
    (folder / f"{other}.request.json").write_text('{"v": 1}', encoding="utf-8")
    task = asyncio.ensure_future(service.serve())
    try:
        await eventually(
            lambda: (
                (folder / f"{RID}.answer.json").exists()
                and (folder / f"{other}.answer.json").exists()
            ),
            "both answers",
        )
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    answer = json.loads((folder / f"{RID}.answer.json").read_text(encoding="utf-8"))
    assert answer == {"v": 1, "ok": True, "result": grant}
    assert json.loads((folder / f"{other}.answer.json").read_text(encoding="utf-8")) == (
        computer.REFUSED_ANSWER
    )
    assert client.bound == 1
    assert service.opened
    assert json.loads((folder / computer.OPENED_MARK).read_text(encoding="utf-8")) == {"a": "b"}
    assert (folder / f"{RID}.answer.json").stat().st_mode & 0o777 == 0o600


@pytest.mark.anyio
async def test_a_refusal_and_a_failure_of_the_server(tmp_path: Path) -> None:
    @contextlib.contextmanager
    def bound() -> Any:
        yield True

    refused = computer.server_call(_Client(ProblemError(409, "conflict", reason="b")), bound)
    assert await refused(computer.ComputerRequest(RID, "list")) == computer.answer_of_problem(
        409, "conflict", "b"
    )
    bad_host = computer.server_call(_Client({}), bound)
    request = computer.ComputerRequest(RID, "open", "not-a-uuid", "h", False)
    assert await bad_host(request) == computer.REFUSED_ANSWER


def test_a_nonce_that_is_no_utf8_text_is_refused() -> None:
    body = b'{"v": 1, "nonce": "\\ud800", "op": "list"}'
    assert computer.parse_request(RID, body, NONCE) is None


@pytest.mark.anyio
async def test_an_answer_that_is_no_json_is_a_failure_not_a_refusal() -> None:
    @contextlib.contextmanager
    def bound() -> Any:
        yield True

    class _Broken:
        async def call_detailed(self, operation: Any, **kwargs: Any) -> Any:
            class _R:
                content = b"not json"

            return _R()

    call = computer.server_call(_Broken(), bound)
    with pytest.raises(ValueError, match=r"Expecting value"):
        await call(computer.ComputerRequest(RID, "list"))
