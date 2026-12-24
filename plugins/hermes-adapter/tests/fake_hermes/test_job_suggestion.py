# SPDX-License-Identifier: Apache-2.0
"""Scheduled jobs the agent creates in a thread, on a Hermes that asks for them (``v1.1.0``).

HERMES-PIN-064c0c9df2d1. Since ``v1.1.0`` a job that only messages the person is saved at once
when Hermes' review recognises the request in the person's words, or with the standing grant
``cron_create``. Any other such job gets one card after the turn. The run has ended then, so no
card can be shown: the adapter refuses the prompt, also as text, and Hermes saves nothing. A job
that can act (a toolset that writes) asks inside the turn, where the card works.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fake_hermes_kit import HermesRig, HermesWorld, Profile, gateway_log, hermes_rig
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

REQUEST = "Please create a cron job that sends me the weather every morning at 8."


def _create(name: str, **extra: Any) -> dict[str, Any]:
    return {
        "name": "cronjob_manage",
        "arguments": {
            "action": "create",
            "schedule": "every 24h",
            "name": name,
            "prompt": "Tell me the weather.",
            **extra,
        },
    }


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _asks_after_the_turn(world: HermesWorld) -> bool:
    """Whether this Hermes asks for a job after the turn (``v1.1.0``)."""
    return (world.install.checkout / "tools" / "cronjob_turn_proposals.py").is_file()


def _jobs(rig: HermesRig) -> list[Any]:
    path = rig.home / "cron" / "jobs.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data["jobs"] if isinstance(data, dict) else data)


async def _ended(rig: HermesRig, run_id: Any) -> None:
    try:
        await rig.until(lambda: rig.finished(run_id), "the end of the run")
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


async def _allow_once(rig: HermesRig, run_id: Any) -> None:
    fake = rig.fake
    await rig.until(lambda: fake.run_state(run_id).state == "waiting_input", "the card")
    card = [m for m in fake.messages if m["kind"] == "card"][-1]
    ids = [c["custom_id"] for c in card["components"]]
    assert await fake.click(run_id, next(i for i in ids if i.endswith(":once"))) is not None


async def test_a_job_asked_for_after_the_turn_is_dropped_and_blocks_no_later_card(
    world: HermesWorld,
) -> None:
    if not _asks_after_the_turn(world):
        pytest.skip("this Hermes asks for no job after a turn")
    command = {"command": "rm -r /tmp/bothy-probe-missing; echo ran-it"}
    script = [
        ScriptTurn(tool_calls=(_create("weather"),)),
        ScriptTurn(text=("I suggested a job.",)),
        ScriptTurn(tool_calls=({"name": "terminal", "arguments": command},)),
        ScriptTurn(text=("Command done.",)),
    ]
    profile = Profile(toolsets=("cronjob", "terminal"))
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        fake = rig.fake
        first = await fake.trigger(REQUEST)
        await _ended(rig, first.run_id)
        await rig.until(
            lambda: "Approval notification was not delivered" in gateway_log(rig),
            "the refused prompt",
        )
        second = await fake.trigger("Clean up.", thread_id=first.thread_id, session_mode="resume")
        await _allow_once(rig, second.run_id)
        await _ended(rig, second.run_id)
        texts = [str(m["content_md"]) for m in fake.messages if m["kind"] == "text"]
        assert _jobs(rig) == [], (texts, gateway_log(rig))
        assert "Command done." in texts, (texts, gateway_log(rig))
        assert not [t for t in texts if "/approve" in t], texts


async def test_the_standing_grant_saves_a_job_and_an_acting_one_asks_in_the_run(
    world: HermesWorld,
) -> None:
    """``command_allowlist: [cron_create]``, the setting the README names."""
    if not _asks_after_the_turn(world):
        pytest.skip("this Hermes asks for no job")
    script = [
        ScriptTurn(tool_calls=(_create("weather"),)),
        ScriptTurn(text=("Saved.",)),
        ScriptTurn(tool_calls=(_create("backup", enabled_toolsets=["terminal"]),)),
        ScriptTurn(text=("Saved too.",)),
    ]
    profile = Profile(
        toolsets=("cronjob", "terminal"), config={"command_allowlist": ["cron_create"]}
    )
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        first = await rig.fake.trigger(REQUEST)
        await _ended(rig, first.run_id)
        assert [j["name"] for j in _jobs(rig)] == ["weather"], gateway_log(rig)
        second = await rig.fake.trigger(
            "And a backup job.", thread_id=first.thread_id, session_mode="resume"
        )
        await _allow_once(rig, second.run_id)
        await _ended(rig, second.run_id)
        assert [j["name"] for j in _jobs(rig)] == ["weather", "backup"], gateway_log(rig)
