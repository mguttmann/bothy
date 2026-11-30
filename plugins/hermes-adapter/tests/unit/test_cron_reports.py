# SPDX-License-Identifier: Apache-2.0
"""Cron deliveries collected in one place (09 17.9, FIX-cron-reports-collect).

A Hermes cron job reports without a run. Before this fix every run opened a new post in the
channel Hermes named (its home channel or the job's origin), so the job's posts filled the
projects people work in. Now a cron delivery goes to the collect channel and, inside a forum,
into one continuous post per job; other reports keep their target.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from adapter_kit import Rig, rig, settings_for
from bothy_sdk.testing.fakeserver import FakeServer

from bothy_hermes_adapter.config import ConfigError, load_settings
from bothy_hermes_adapter.reports import COLLECT_NAME, cron_job, standalone_send


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


pytestmark = pytest.mark.anyio


def _wrapped(name: str, body: str, job_id: str = "a1b2c3") -> str:
    """The text Hermes delivers for a cron job with ``cron.wrap_response`` on (its default)."""
    return (
        f"Cronjob Response: {name}\n(job_id: {job_id})\n-------------\n\n{body}\n\n"
        f'To stop or manage this job, send me a new message (e.g. "stop reminder {name}").'
    )


def _texts(r: Rig | FakeServer, thread: UUID) -> list[str]:
    fake = r.fake if isinstance(r, Rig) else r
    return [m["content_md"] for m in fake.world.messages.values() if m["thread_id"] == str(thread)]


def test_cron_job_reads_the_wrapper_or_the_job_id() -> None:
    assert cron_job(_wrapped("Disk check", "ok"), None) is not None
    assert cron_job(_wrapped("Disk check", "ok"), None).title == "Disk check"  # type: ignore[union-attr]
    assert cron_job("Plain report", "f00d").title == "Cronjob f00d"  # type: ignore[union-attr]
    assert cron_job("Plain report", None) is None
    assert cron_job("Cronjob Response: x but no job line", None) is None
    assert len(cron_job(_wrapped("n" * 500, "ok"), None).title) == 200  # type: ignore[union-attr]


def test_cron_channel_setting() -> None:
    base = {
        "hermes_adapter.server_url": "https://example.com/api/v1",
        "hermes_adapter.instance_id": "0192f4a0-7b1c-7000-8000-000000000001",
        "hermes_adapter.token_file": "/srv/hermes/bothy/token",
    }
    assert (load_settings(base).cron_collect, load_settings(base).cron_channel) == (True, None)
    for value in ("off", False, "false"):  # Hermes' YAML 1.1 reader turns `off` into False
        off = load_settings({**base, "hermes_adapter.cron_channel": value})
        assert (off.cron_collect, off.cron_channel) == (False, None)
    empty = load_settings({**base, "hermes_adapter.cron_channel": " "})
    assert (empty.cron_collect, empty.cron_channel) == (True, None)
    channel = "0192f4a0-7b1c-7000-8000-0000000000aa"
    fixed = load_settings({**base, "hermes_adapter.cron_channel": channel})
    assert (fixed.cron_collect, fixed.cron_channel) == (True, UUID(channel))
    with pytest.raises(ConfigError, match=r"hermes_adapter\.cron_channel: must be a UUID or off"):
        load_settings({**base, "hermes_adapter.cron_channel": "cronjobs"})


async def test_cron_runs_go_to_one_post_per_job_in_the_collect_forum(tmp_path: Path) -> None:
    async with rig(tmp_path) as r:
        project = r.fake.add_forum("project", None)
        collect = r.fake.add_forum("collect", None)
        r.fake.name_channel(collect, COLLECT_NAME)
        first = await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 1"))
        second = await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 2"))
        other = await r.handler.on_report(
            str(project), None, _wrapped("Backup", "done", job_id="b2"), job_id="b2"
        )
        # A delivery into a fixed thread of the job's origin is collected too.
        origin = r.fake.main_thread()
        await r.handler.on_report(
            str(r.fake.world.channel_id), str(origin), _wrapped("Disk check", "run 3")
        )
        posts = r.fake.created_threads
    assert len(posts) == 2
    disk, backup = (r.fake.thread(p) for p in posts)
    assert (disk["channel_id"], disk["title"]) == (str(collect), "Disk check")
    assert (backup["channel_id"], backup["title"]) == (str(collect), "Backup")
    assert first == posts[0]
    assert second is not None
    assert other == posts[1]
    disk_texts = _texts(r, posts[0])
    assert [("run 1" in t, "run 2" in t, "run 3" in t) for t in disk_texts] == [
        (True, False, False),
        (False, True, False),
        (False, False, True),
    ]
    assert _texts(r, origin) == []
    assert not any(m["channel_id"] == str(project) for m in r.fake.world.messages.values()), (
        "nothing lands in the project"
    )


async def test_without_a_collect_channel_all_cron_runs_share_one_post(tmp_path: Path) -> None:
    async with rig(tmp_path) as r:
        project = r.fake.add_forum("project", None)
        await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 1"))
        await r.handler.on_report(str(project), None, _wrapped("Backup", "done", job_id="b2"))
        await r.handler.on_report(str(project), None, "Plain\nreport", job_id="c3")
        posts = r.fake.created_threads
    assert len(posts) == 1
    post = r.fake.thread(posts[0])
    assert (post["channel_id"], post["title"]) == (str(project), COLLECT_NAME)
    assert len(_texts(r, posts[0])) == 3


async def test_the_configured_cron_channel_wins(tmp_path: Path) -> None:
    async with FakeServer(tool_class="scoped") as fake:
        project = fake.add_forum("project", None)
        named = fake.add_forum("named", None)
        fake.name_channel(named, COLLECT_NAME)
        chosen = fake.add_forum("chosen", None)
        async with rig(tmp_path, fake=fake, cron_channel=chosen) as r:
            await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 1"))
        posts = fake.created_threads
        assert [fake.thread(p)["channel_id"] for p in posts] == [str(chosen)]
        listed = [q for q in fake.requests if q.operation_id == "listSpaceChannels"]
        assert listed == []


async def test_a_text_collect_channel_takes_runs_in_its_main_thread(tmp_path: Path) -> None:
    async with rig(tmp_path) as r:
        project = r.fake.add_forum("project", None)
        r.fake.name_channel(r.fake.world.channel_id, "cronjobs")
        await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 1"))
        main = r.fake.main_thread()
    assert r.fake.created_threads == []
    assert len(_texts(r, main)) == 1


async def test_cron_channel_off_keeps_one_post_per_run(tmp_path: Path) -> None:
    async with rig(tmp_path, cron_collect=False) as r:
        project = r.fake.add_forum("project", None)
        await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 1"))
        await r.handler.on_report(str(project), None, _wrapped("Disk check", "run 2"))
        posts = r.fake.created_threads
    assert [r.fake.thread(p)["title"] for p in posts] == ["Cronjob Response: Disk check"] * 2


async def test_other_reports_keep_their_target(tmp_path: Path) -> None:
    async with rig(tmp_path) as r:
        project = r.fake.add_forum("project", None)
        collect = r.fake.add_forum("collect", None)
        r.fake.name_channel(collect, COLLECT_NAME)
        await r.handler.on_report(str(project), None, "Ticket 42\nPrinter is down.")
        posts = r.fake.created_threads
    assert [r.fake.thread(p)["channel_id"] for p in posts] == [str(project)]
    assert r.requests("listSpaceChannels") == []


async def test_the_standalone_sender_collects_wrapped_cron_runs(tmp_path: Path) -> None:
    async with FakeServer(dpop=False) as fake:
        settings = settings_for(fake, tmp_path)
        extra: dict[str, Any] = {
            "hermes_adapter.server_url": fake.base_url,
            "hermes_adapter.instance_id": str(fake.instance_id),
            "hermes_adapter.token_file": str(settings.token_file),
        }
        pconfig = SimpleNamespace(extra=extra)
        project = fake.add_forum("project", None)
        collect = fake.add_forum("collect", None)
        fake.name_channel(collect, COLLECT_NAME)
        for run in ("run 1", "run 2"):
            result = await standalone_send(pconfig, str(project), _wrapped("Disk check", run))
            assert result.get("success") is True, result
        posts = fake.created_threads
        assert [fake.thread(p)["channel_id"] for p in posts] == [str(collect)]
        assert len(_texts(fake, posts[0])) == 2
