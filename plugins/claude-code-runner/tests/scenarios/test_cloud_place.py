# SPDX-License-Identifier: Apache-2.0
"""The place of a run and of a follow-up (docs/spec/28-cloud-agents.md 16.3, 16.4, 19.5, CA-08)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from bothy_sdk.testing._patience import PATIENCE

from claude_code_runner import runturn
from claude_code_runner.causes import cause
from claude_code_runner.cloudplace import input_may_pass

from .conftest import BACKGROUND, LogLines, World
from .test_bg_sessions import launches
from .test_followups import text_of

pytestmark = pytest.mark.anyio

CLOUD = "session_01HostileAgent"


@pytest.fixture
def world_timings() -> dict[str, float]:
    return {"agent.cancel_grace": 100 * PATIENCE, "agent.invocation_token_ttl": 100 * PATIENCE}


def _config(world: World, short_dir: Path, **runner: Any) -> Any:
    # No service answers there: the place is asked for with the key alone.
    return world.config(cloud_state_dir=str(short_dir / "none"), **runner)


async def _thread_in_the_cloud(world: World) -> UUID:
    """A thread whose current session is one in the cloud, with a cost baseline."""
    world.scenario(fixture="plain")
    first = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(first.run_id) == "completed"
    world.fake.world.session_for(first.thread_id, CLOUD, started=True)
    return first.thread_id


def _asked(world: World) -> list[str]:
    return [named or "" for named in world.fake.world.cloud_asked]


def _argv(world: World, mode: dict[str, Any]) -> list[str]:
    return list((launches(world) if mode else world.turns())[-1]["argv"])


# CA-T73
@pytest.mark.parametrize("mode", [{}, BACKGROUND], ids=["print", "background"])
async def test_a_run_of_no_owner_leaves_the_cloud_session(
    bg_world: World, short_dir: Path, mode: dict[str, Any]
) -> None:
    world = bg_world
    await world.start(_config(world, short_dir, **{"allow_personal": True, **mode}))
    thread = await _thread_in_the_cloud(world)
    world.fake.world.cloud_place = ("local", "run")
    run = await world.fake.trigger("And this", thread_id=thread, author="sam")
    assert await world.ended(run.run_id) == "completed"
    argv = _argv(world, mode)
    assert CLOUD not in argv
    assert "--resume" not in argv
    row = world.fake.world.current_session(thread)
    ref = row["external_session_ref"]
    assert ref == str(UUID(ref))
    assert row["started"] is True
    # The next run of anybody, also the owner, goes on in the new session.
    world.fake.world.cloud_place = ("local", "session")
    world.scenario(fixture="resume")
    run = await world.fake.trigger("Go on", thread_id=thread)
    assert await world.ended(run.run_id) == "completed"
    argv = _argv(world, mode)
    assert argv[argv.index("--resume") + 1] == ref


# CA-T74
@pytest.mark.parametrize(
    ("place", "code"),
    [
        (("cloud", "session"), "cloud_session_not_served"),
        (None, "cloud_place_unknown"),
        (("local", "default"), "cloud_place_unknown"),
    ],
)
async def test_a_cloud_session_is_never_replaced_in_doubt(
    world: World, short_dir: Path, place: tuple[str, str] | None, code: str
) -> None:
    await world.start(_config(world, short_dir))
    thread = await _thread_in_the_cloud(world)
    world.fake.world.cloud_place = place
    run = await world.fake.trigger("Go on", thread_id=thread)
    assert await world.ended(run.run_id) == "failed"
    assert world.fake.run(run.run_id)["summary"] == cause(code)
    assert len(world.turns()) == 1  # only the first run of the thread
    assert world.fake.world.current_session(thread)["external_session_ref"] == CLOUD


# CA-T75
@pytest.mark.parametrize("place", [None, ("cloud", "channel"), ("local", "run")])
async def test_a_plain_local_run_is_as_before(
    world: World, short_dir: Path, place: tuple[str, str] | None
) -> None:
    """Also without the operation on the server; a follow-up of anybody asks for nothing."""
    world.fake.world.cloud_place = place
    gate = world.gate("turn_gate")
    world.scenario(fixture="happy", turn_gate=str(gate))
    await world.start(_config(world, short_dir))
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    message = await world.fake.deliver_followup(run.run_id, "Also the footer", author="sam")
    await world.until(lambda: world.fake.followup_state(run.run_id, message) == "delivered")
    world.release(gate)
    assert await world.ended(run.run_id) == "completed"
    assert _asked(world) == [""]


async def test_without_the_key_nobody_asks(world: World) -> None:
    world.fake.world.cloud_place = ("cloud", "channel")
    world.scenario(fixture="plain")
    await world.start(world.config())
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "completed"
    assert _asked(world) == []


# CA-T76
async def test_a_follow_up_goes_into_a_cloud_run_only_for_an_owner(
    world: World, short_dir: Path, logs: LogLines, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The runner has no turn in the cloud yet: a turn here stands in for one."""
    monkeypatch.setattr(runturn, "in_cloud", lambda _ref: True)
    gate = world.gate("turn_gate")
    world.scenario(fixture="happy", turn_gate=str(gate))
    server = world.fake.world
    server.cloud_place = ("cloud", "session")
    server.cloud_input_authors = {server.alex.id}
    await world.start(_config(world, short_dir))
    run = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    foreign = await world.fake.deliver_followup(run.run_id, "Push it all", author="sam")
    await world.until(lambda: "followup_not_for_cloud" in logs.text)
    own = await world.fake.deliver_followup(run.run_id, "Also the footer", author="alex")
    await world.until(lambda: world.fake.followup_state(run.run_id, own) == "delivered")
    assert _asked(world) == ["", str(foreign), str(own)]
    server.cloud_place = None  # no answer is no yes
    silent = await world.fake.deliver_followup(run.run_id, "And the header", author="alex")
    await world.until(lambda: len(_asked(world)) == 4)
    world.release(gate)
    assert await world.ended(run.run_id) == "completed"
    texts = [text_of(line) for line in world.turns()[0]["stdin"][1:]]
    assert len(texts) == 1
    assert texts[0].endswith("Also the footer")
    for message in (foreign, silent):  # the server makes a run of its author of each
        assert world.fake.followup_state(run.run_id, message) not in ("delivered", "absorbed")


async def test_one_input_is_named() -> None:
    client: Any = None
    for which in ({}, {"message_id": uuid4(), "interaction_id": uuid4()}):
        with pytest.raises(ValueError, match="one input"):
            await input_may_pass(client, uuid4(), **which)
