# SPDX-License-Identifier: Apache-2.0
"""The result of an ended run (CA-TEAM-RESULT, docs/spec/28-cloud-agents.md 19.2).

`post_result` names the run with its token when the server takes that, and posts exactly one
message in every other case, as before.
"""

from __future__ import annotations

import json
import logging
import stat
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from importlib import resources
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest

from bothy_sdk.adapter import Adapter, AdapterConfig
from bothy_sdk.auth import Credentials, Secret
from bothy_sdk.cloud_desk import RESULT_OF_RUN, post_result
from bothy_sdk.ids import uuid7
from bothy_sdk.inbox import EntryState, InboxEntry
from bothy_sdk.settings import SdkSettings
from bothy_sdk.testing.doubles import RecordingHandler

pytestmark = pytest.mark.anyio

RUN = UUID("01900000-0000-7000-8000-000000000101")
THREAD = UUID("01900000-0000-7000-8000-00000000a001")
AGENT = "01900000-0000-7000-8000-000000000301"
TOKEN = "the-token-of-the-ended-run"  # noqa: S105 - an invented token  # nosec B105


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _fixture(name: str) -> dict[str, Any]:
    text = (resources.files("bothy_sdk.testing") / "fixtures" / name).read_text("utf-8")
    loaded: dict[str, Any] = json.loads(text)
    return loaded


def _problem(status: int, code: str, reason: str | None = None) -> httpx.Response:
    body = {"type": "about:blank", "title": code, "status": status, "code": code}
    body["correlation_id"] = "01900000-0000-7000-8000-00000000e001"
    if reason is not None:
        body["reason"] = reason
    return httpx.Response(status, json=body, headers={"Content-Type": "application/problem+json"})


class _Server:
    """Answers discovery, ``getRun`` and ``createMessage`` as the server does."""

    def __init__(self) -> None:
        self.features = [RESULT_OF_RUN]
        self.run_state = "completed"
        self.refuse: Callable[[], httpx.Response] | None = None
        """The answer to a message that names a run."""
        self.fail = 0
        """Messages that are stored although their answer is lost."""
        self.asked: list[tuple[str, str | None]] = []
        """The run named by every message request and its token."""
        self.stored: dict[str, str | None] = {}
        """The messages by ``client_msg_id`` with the run they are linked to."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, token = request.url.path, request.headers.get("Invocation-Token")
        if path.endswith("/instance/discovery"):
            assert token is None
            found = _fixture("discovery.json") | {"features": self.features}
            return httpx.Response(200, json=found)
        if "/runs/" in path:
            assert token is None
            if self.run_state == "hidden":
                return _problem(404, "not_found")
            return httpx.Response(200, json=_fixture("run.json") | {"state": self.run_state})
        body = json.loads(request.content)
        run = body.get("result_of_run_id")
        self.asked.append((run or "", token))
        if run is None:
            assert token is None  # a message of no run is the agent's own
        elif RESULT_OF_RUN not in self.features:
            return _problem(400, "validation_failed")
        elif self.refuse is not None:
            return self.refuse()
        self.stored.setdefault(body["client_msg_id"], run)
        if self.fail:
            self.fail -= 1
            raise httpx.ReadError("the answer is lost")
        return httpx.Response(201, json=_message(body))


def _message(body: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(uuid7()),
        "thread_id": str(THREAD),
        "channel_id": "01900000-0000-7000-8000-000000000103",
        "thread_seq": 1,
        "author": {"id": AGENT, "kind": "agent", "handle": "lotse", "display_name": "Lotse"},
        "client_msg_id": body["client_msg_id"],
        "origin": "agent",
        "kind": "text",
        "content_md": body["content_md"],
        "content_format": 1,
        "silent": False,
        "attachments": [],
        "mention_ids": [],
        "reactions": [],
        "pinned": False,
        "components": [],
        "version": 1,
        "created_at": "2026-01-01T00:00:00Z",
    }


@asynccontextmanager
async def _adapter(server: _Server, state: Path) -> AsyncIterator[Adapter]:
    """A process of the adapter with its files in `state`."""
    config = AdapterConfig(
        base_url="https://example.com/api/v1",
        instance_id=UUID("01900000-0000-7000-8000-000000000002"),
        agent_id=UUID(AGENT),
        credentials=Credentials(Secret("api")),
        consumer="test",
        state_dir=state,
        settings=SdkSettings(retry_max_attempts=1),
    )
    adapter = Adapter(config, RecordingHandler(), http_transport=httpx.MockTransport(server))
    try:
        yield adapter
    finally:
        await adapter._close()


async def _invoked(adapter: Adapter) -> None:
    """The invocation of the run, as the adapter stored it."""
    await adapter.inbox.add(
        InboxEntry(
            event_id=uuid4(),
            seq=1,
            type="agent.invocation",
            run_id=RUN,
            envelope={},
            token=Secret(TOKEN),
            token_iat=1,
            token_jti=None,
            state=EntryState.CLOSED,
            deliveries=1,
        )
    )


async def test_a_result_goes_out_with_the_token_of_its_run_after_a_restart(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    server = _Server()
    async with _adapter(server, tmp_path) as before:
        await _invoked(before)
    async with _adapter(server, tmp_path) as adapter:
        message = uuid7()
        assert await post_result(adapter, THREAD, "Done.", message, RUN) == "sent"
        assert await post_result(adapter, THREAD, "Done.", message, RUN) == "sent"
    assert server.asked == [(str(RUN), TOKEN)]
    assert server.stored == {str(message): str(RUN)}
    # The token stays in the inbox alone, a file for this user only.
    assert TOKEN not in caplog.text
    holds = {p.name for p in tmp_path.iterdir() if TOKEN.encode() in p.read_bytes()}
    assert all(name.startswith("inbox.sqlite3") for name in holds)
    assert stat.S_IMODE((tmp_path / "inbox.sqlite3").stat().st_mode) == 0o600


async def test_an_older_server_gets_the_message_as_before(tmp_path: Path) -> None:
    server = _Server()
    server.features = []
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        assert await post_result(adapter, THREAD, "Done.", uuid7(), RUN) == "sent"
    assert server.asked == [("", None)]


async def test_a_result_of_no_run_asks_nothing_and_names_none(tmp_path: Path) -> None:
    server = _Server()
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        assert await post_result(adapter, THREAD, "Done.", uuid7(), None) == "sent"
    assert server.asked == [("", None)]


async def test_without_the_token_the_message_goes_out_as_before(tmp_path: Path) -> None:
    server = _Server()
    async with _adapter(server, tmp_path) as adapter:
        assert await post_result(adapter, THREAD, "Done.", uuid7(), RUN) == "sent"
    assert server.asked == [("", None)]


@pytest.mark.parametrize(
    "refusal",
    [
        (400, "validation_failed", None),
        (403, "forbidden", None),
        (403, "invocation_token_invalid", "invalid"),
        (403, "invocation_token_invalid", "run_inactive"),
        (409, "conflict", "run_result_refused"),
    ],
)
async def test_a_refused_result_goes_out_once_as_before(
    tmp_path: Path, refusal: tuple[int, str, str | None]
) -> None:
    server = _Server()
    server.refuse = lambda: _problem(*refusal)
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        message = uuid7()
        assert await post_result(adapter, THREAD, "Done.", message, RUN) == "sent"
        assert await adapter.outbox.failed() == []
    assert server.asked == [(str(RUN), TOKEN), ("", None)]
    assert server.stored == {str(message): None}


async def test_a_transient_refusal_keeps_the_run(tmp_path: Path) -> None:
    server = _Server()
    server.refuse = lambda: _problem(503, "service_unavailable")
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        assert await post_result(adapter, THREAD, "Done.", uuid7(), RUN) == "pending"
    server.refuse = None
    async with _adapter(server, tmp_path) as adapter:  # the next process
        await adapter.outbox.flush()
        assert await adapter.outbox.store.pending() == []
    assert server.asked == [(str(RUN), TOKEN)] * 2
    assert list(server.stored.values()) == [str(RUN)]


async def test_a_lost_answer_makes_no_second_message(tmp_path: Path) -> None:
    server = _Server()
    server.fail = 1
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        assert await post_result(adapter, THREAD, "Done.", uuid7(), RUN) == "pending"
        await adapter.outbox.flush()
        assert await adapter.outbox.store.pending() == []
    assert list(server.stored.values()) == [str(RUN)]


async def test_a_result_waits_for_the_end_of_its_run_but_not_for_ever(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _Server()
    server.run_state = "running"
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        first, second = uuid7(), uuid7()
        assert await post_result(adapter, THREAD, "Done.", first, RUN) is None
        assert server.asked == []
        server.run_state = "failed"
        assert await post_result(adapter, THREAD, "Done.", first, RUN) == "sent"
        server.run_state = "running"
        server.refuse = lambda: _problem(409, "conflict", "run_result_refused")
        now = time.time() + 1201
        monkeypatch.setattr("bothy_sdk.cloud_desk.time.time", lambda: now)
        assert await post_result(adapter, THREAD, "Done.", second, RUN) == "sent"
    assert server.stored == {str(first): str(RUN), str(second): None}


async def test_a_run_the_agent_cannot_read_is_named_all_the_same(tmp_path: Path) -> None:
    server = _Server()
    server.run_state = "hidden"
    async with _adapter(server, tmp_path) as adapter:
        await _invoked(adapter)
        assert await post_result(adapter, THREAD, "Done.", uuid7(), RUN) == "sent"
    assert server.asked == [(str(RUN), TOKEN)]
