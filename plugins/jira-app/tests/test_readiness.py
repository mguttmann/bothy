# SPDX-License-Identifier: Apache-2.0
"""The readiness probe ``GET /ready`` (finding integration-apps-11): signed in at the server,
store open, queue depth and the age of the oldest job; ``200`` when ready, ``503`` otherwise.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from jira_app.app import ROUTES, readiness
from jira_app.store.base import NewJob, SeenKey
from jira_app.store.memory_store import MemoryStore
from tests.helpers import World, start_world

pytestmark = pytest.mark.anyio


@pytest.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    w = await start_world(tmp_path)
    try:
        yield w
    finally:
        await w.close()


async def test_ready_answers_200_with_the_conditions(world: World) -> None:
    response = await world.http.get(f"{world.app.url}{ROUTES['ready']}")
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("application/json")
    assert response.json() == {
        "ready": True,
        "authenticated": True,
        "accepting": True,
        "store_open": True,
        "queued_jobs": 0,
        "max_queued_jobs": 10000,
        "oldest_job_age_seconds": None,
    }


async def test_ready_answers_head_and_refuses_other_methods(world: World) -> None:
    url = f"{world.app.url}{ROUTES['ready']}"
    head = await world.http.head(url)
    assert head.status_code == 200
    assert head.content == b""
    post = await world.http.post(url, json={})
    assert post.status_code == 405
    assert post.headers["Allow"] == "GET, HEAD"


async def test_readiness_reports_the_queue_and_its_oldest_job() -> None:
    now = 1_000.0
    store = MemoryStore(now=lambda: now, window=3600.0)
    await store.open()
    try:
        for n in (1, 2):
            await store.admit(
                SeenKey("webhook_id", str(n)), 202, NewJob("jira_event", {"n": n}), 10
            )
        reply = await readiness(
            authenticated=True, stopping=False, store=store, max_jobs=2, now=now + 90.5
        )
        assert reply.status == 503
        assert reply.json == {
            "ready": False,
            "authenticated": True,
            "accepting": True,
            "store_open": True,
            "queued_jobs": 2,
            "max_queued_jobs": 2,
            "oldest_job_age_seconds": 90,
        }
        below = await readiness(
            authenticated=True, stopping=False, store=store, max_jobs=3, now=now
        )
        assert below.status == 200
        signed_out = await readiness(
            authenticated=False, stopping=False, store=store, max_jobs=3, now=now
        )
        assert (signed_out.status, signed_out.json["authenticated"]) == (503, False)
        stopping = await readiness(
            authenticated=True, stopping=True, store=store, max_jobs=3, now=now
        )
        assert (stopping.status, stopping.json["accepting"]) == (503, False)
    finally:
        await store.close()


async def test_readiness_is_503_with_a_closed_store() -> None:
    store = MemoryStore(now=lambda: 0.0, window=3600.0)
    reply = await readiness(authenticated=True, stopping=False, store=store, max_jobs=1, now=0.0)
    assert reply.status == 503
    assert reply.json["store_open"] is False
    assert reply.json["queued_jobs"] == 0
