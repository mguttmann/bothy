# SPDX-License-Identifier: Apache-2.0
"""Agents in the cloud in a run of the pinned Hermes (docs/spec/28-cloud-agents.md 19.6, CA-21).

The gateway loads the adapter with ``hermes_adapter.cloud_state_dir`` and the fake of the cloud
service (`bothy_sdk.testing.fake_cloud`). The model calls the five tools: an order that outlives
its run is posted in the chat, a follow-up, a stop, a refusal of the service; and what is not a
run of the owner gets nothing.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import yaml
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.fake_cloud import FakeCloud
from fake_hermes_kit import (
    PLATFORM_KEY,
    BoundTurn,
    HermesRig,
    HermesWorld,
    Profile,
    _start_gateway,
    gateway_log,
    hermes_rig,
)
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

TOOLS = [f"bothy_cloud_{name}" for name in ("start", "send", "status", "result", "stop")]
ORDER = {
    "title": "Review",
    "text": "Review it.",
    "repository": "website",
    "base": "main",
    "want": "report",
}
FIRST = "0" * 15 + "1"
"""The ID that the fake gives its first order."""
OAUTH = "mcp__"
"""Hermes puts this in front of every tool name on the route of a subscription."""
PERSONAL = {"dotenv": {"anthropic_oauth": "oauth"}}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _use(tool: str, **arguments: Any) -> dict[str, Any]:
    return {"name": f"bothy_cloud_{tool}", "arguments": arguments}


def _service(rig: HermesRig) -> FakeCloud:
    """The fake service in a folder that the sandbox of the gateway lets it reach."""

    def thread(run: str) -> str | None:
        """As the server confirms a run: only one that is running."""
        found = rig.fake.world.runs.get(UUID(run))
        return str(found.thread_id) if found is not None and found.state == "running" else None

    return FakeCloud(rig.homes.root / "s", thread).start()


async def _start(rig: HermesRig, cloud: FakeCloud) -> None:
    path = rig.home / "config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    extra = config["gateway"]["platforms"][PLATFORM_KEY]["extra"]
    extra["hermes_adapter.cloud_state_dir"] = str(cloud.folder)
    path.write_text(yaml.safe_dump(config, sort_keys=True), encoding="utf-8")
    await _start_gateway(rig)


def _results(rig: HermesRig) -> str:
    """The tool results the model got (Anthropic's message format), as one text."""
    found = [
        block
        for body in rig.model.raw
        for message in body.get("messages") or []
        if isinstance(message.get("content"), list)
        for block in message["content"]
        if isinstance(block, dict) and block.get("type") == "tool_result"
    ]
    return json.dumps(found)


def _posted(rig: HermesRig) -> list[dict[str, Any]]:
    return [m for m in rig.fake.messages if str(m["content_md"]).startswith("Cloud order")]


async def _until(rig: HermesRig, what: str, predicate: Any) -> None:
    try:
        await rig.until(predicate, what)
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


# CA-T158
async def test_orders_of_a_run_of_the_owner(world: HermesWorld) -> None:
    script = [
        ScriptTurn(tool_calls=(_use("start", **ORDER),)),
        ScriptTurn(text=("The review is ordered.",)),
        # The second run, after the result was posted.
        ScriptTurn(tool_calls=(_use("send", order=FIRST, text="Also the docs."),)),
        ScriptTurn(tool_calls=(_use("status", order=FIRST),)),
        ScriptTurn(tool_calls=(_use("stop", order=FIRST),)),
        ScriptTurn(tool_calls=(_use("result", order=FIRST),)),
        ScriptTurn(tool_calls=(_use("start", **ORDER | {"repository": "private"}),), hold="last"),
        ScriptTurn(text=("The service refused it.",)),
    ]
    async with hermes_rig(
        world,
        script,
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=Profile(**PERSONAL),
    ) as rig:
        cloud = _service(rig)
        try:
            await _start(rig, cloud)
            one = await rig.fake.trigger("Have it reviewed.", session_mode="new")
            await _until(rig, "the end of the first run", lambda: rig.finished(one.run_id))
            assert rig.fake.run_state(one.run_id).state == "completed", gateway_log(rig)
            [first, *_] = [r["tools"] for r in rig.model_requests() if r.get("tools")]
            offered = [name.removeprefix(OAUTH) for name in first]
            assert sorted(n for n in offered if n.startswith("bothy_cloud_")) == sorted(TOOLS)
            assert "## Cloud agents" in json.dumps(rig.model.raw)
            [order] = cloud.orders
            assert (order["run"], order["thread"]) == (str(one.run_id), str(one.thread_id))
            assert _posted(rig) == []

            cloud.end(FIRST, report="# The finding")
            await _until(rig, "the result in the chat", lambda: _posted(rig))
            [message] = _posted(rig)
            assert message.get("run_id") is None
            sent = rig.requests("createMessage")[-1]
            assert sent.path.endswith(f"/threads/{one.thread_id}/messages")
            assert "# The finding" in message["content_md"]

            two = await rig.fake.trigger("Go on.", thread_id=one.thread_id, session_mode="resume")
            await asyncio.to_thread(rig.model.wait_held, "last")
            cloud.refuse = "unknown_repository"
            rig.model.release("last")
            await _until(rig, "the end of the second run", lambda: rig.finished(two.run_id))
            assert rig.fake.run_state(two.run_id).state == "completed", gateway_log(rig)
        finally:
            cloud.stop()
        assert cloud.sent == [(FIRST, "Also the docs.")]
        assert [r["op"] for r in cloud.seen if r["op"] in ("start_agent", "send", "cancel")] == [
            "start_agent",
            "send",
            "cancel",
            "start_agent",
        ]
        results = _results(rig)
        assert "The cloud session works" in results
        assert "Refused (unknown_repository)" in results
        assert len(_posted(rig)) == 1  # the stopped order leaves no second message


# CA-T158
async def test_a_team_run_that_a_member_started_orders_and_hands_on(world: HermesWorld) -> None:
    """The run waits for its order, reads the result and mentions the member only then."""
    script = [
        ScriptTurn(tool_calls=(_use("start", **ORDER),)),
        ScriptTurn(tool_calls=(_use("status", wait=True),), hold="ordered"),
        ScriptTurn(tool_calls=(_use("result", order=FIRST),)),
        ScriptTurn(text=("Reviewed. @dev please merge.",)),
    ]
    async with hermes_rig(
        world,
        script,
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=Profile(**PERSONAL),
    ) as rig:
        cloud = _service(rig)
        try:
            await _start(rig, cloud)
            members = [
                {
                    "member_id": str(uuid7()),
                    "handle": handle,
                    "agent_id": str(agent),
                    "home_channel_id": str(rig.fake.world.channel_id),
                }
                for handle, agent in (
                    ("qa", rig.fake.world.lotse.id),
                    ("dev", rig.fake.world.texter.id),
                )
            ]
            run = await rig.fake.trigger(
                "@qa please review the branch",
                trigger_kind="team",
                author="texter",
                authority="alex",
                team={
                    "channel_id": str(uuid7()),
                    "member_id": members[0]["member_id"],
                    "handle": "qa",
                    "source": "member",
                    "source_handle": "dev",
                    "addressed": True,
                    "members": members,
                },
            )
            await asyncio.to_thread(rig.model.wait_held, "ordered")
            assert [order["run"] for order in cloud.orders] == [str(run.run_id)], _results(rig)
            cloud.end(FIRST, report="# The finding")
            rig.model.release("ordered")
            await _until(rig, "the end of the run", lambda: rig.finished(run.run_id))
            assert rig.fake.run_state(run.run_id).state == "completed", gateway_log(rig)
        finally:
            cloud.stop()
        assert "In a team channel wait until every order" in json.dumps(rig.model.raw)
        assert "# The finding" in _results(rig)
        answers = [
            m["content_md"] for m in rig.fake.messages if "Reviewed." in str(m["content_md"])
        ]
        assert answers == ["Reviewed. @dev please merge."]
        assert _posted(rig) == []  # the run has read it


# CA-T161
@pytest.mark.parametrize("asked", [False, True], ids=["plain", "asked"])
async def test_a_restart_after_a_turn_hermes_started_posts_nothing_again(
    world: HermesWorld, asked: bool
) -> None:
    """The turn for a finished process reads and answers; other work holds the run (09 17.12).

    ``asked``: a person writes during that turn, and its last reply repeats the short answer.
    """

    def command(text: str) -> dict[str, Any]:
        given = {"command": text, "background": True, "notify_on_complete": True}
        return {"name": "terminal", "arguments": given}

    script = [
        ScriptTurn(
            tool_calls=(
                _use("start", **ORDER),
                command("until test -e one-done; do sleep 0.2; done"),
                command("sleep 90"),
            )
        ),
        ScriptTurn(text=("Ordered.",)),
        ScriptTurn(tool_calls=(_use("result", order=FIRST),), hold="read" if asked else None),
        *[ScriptTurn(text=("One broken link.",), tool_calls=(_use("status"),))] * asked,
        ScriptTurn(text=("One broken link.",)),
        *[ScriptTurn(text=("Later.",))] * 4,
    ]
    async with hermes_rig(
        world,
        script,
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=Profile(toolsets=("terminal",), config={"approvals": {"mode": "off"}}, **PERSONAL),
    ) as rig:
        cloud = _service(rig)

        def books() -> list[dict[str, Any]]:
            found = rig.homes.root.rglob(f"{run.thread_id}.json")
            return [json.loads(path.read_text(encoding="utf-8")) for path in found]

        try:
            await _start(rig, cloud)
            run = await rig.fake.trigger("Have it reviewed.", session_mode="new")
            await _until(rig, "the first answer", lambda: rig.fake.messages)
            cloud.end(FIRST, report="# The finding")
            for folder in (rig.homes.home, rig.homes.work):
                (folder / "one-done").touch()
            if asked:
                await asyncio.to_thread(rig.model.wait_held, "read")
                message = await rig.fake.deliver_followup(run.run_id, "And?")
                await _until(
                    rig,
                    "the steered follow-up",
                    lambda: rig.fake.followup_state(run.run_id, message) == "delivered",
                )
                rig.model.release("read")
            await _until(
                rig,
                "the second answer",
                lambda: any("One broken link." in m["content_md"] for m in rig.fake.messages),
            )
            await _until(rig, "the record", lambda: any(b["marks"][FIRST]["done"] for b in books()))
            assert rig.fake.run_state(run.run_id).state == "running"
            await asyncio.to_thread(rig.gateway.stop)
            await _start_gateway(rig)
            await asyncio.sleep(5)
        finally:
            cloud.stop()
        assert _posted(rig) == [], gateway_log(rig)


# CA-T158
async def test_a_subagent_gets_nothing(world: HermesWorld) -> None:
    """A delegated task runs in a session of its own: it is not the run of the owner."""
    delegate = {
        "name": "delegate_task",
        "arguments": {"tasks": [{"goal": "Order a review.", "context": "none"}]},
    }
    script = [
        BoundTurn(tool_calls=(delegate,), requires_tool=f"{OAUTH}delegate_task"),
        BoundTurn(text=("Delegated.",), requires_tool=f"{OAUTH}delegate_task"),
        BoundTurn(tool_calls=(_use("start", **ORDER),), without_tool=f"{OAUTH}delegate_task"),
        BoundTurn(text=("I could not.",), without_tool=f"{OAUTH}delegate_task"),
        BoundTurn(text=("It could not.",), requires_tool=f"{OAUTH}delegate_task"),
    ]
    async with hermes_rig(
        world,
        script,
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=Profile(toolsets=("todo", "delegation"), **PERSONAL),
    ) as rig:
        cloud = _service(rig)
        try:
            await _start(rig, cloud)
            run = await rig.fake.trigger("Delegate it.", session_mode="new")
            await _until(rig, "the end of the run", lambda: rig.finished(run.run_id))
        finally:
            cloud.stop()
        assert cloud.asked("start_agent") == [], gateway_log(rig)
        # Either Hermes does not offer it to a subagent, or the adapter refuses the call.
        results = _results(rig)
        assert "agents in the cloud can only be used" in results or "nknown tool" in results, (
            results
        )


# CA-T158
async def test_a_profile_without_the_setting_is_as_before(world: HermesWorld) -> None:
    script = [ScriptTurn(text=("Hello.",))]
    async with hermes_rig(world, script, start=False) as rig:
        await _start_gateway(rig)
        run = await rig.fake.trigger("Hello?", session_mode="new")
        await _until(rig, "the end of the run", lambda: rig.finished(run.run_id))
        assert rig.fake.run_state(run.run_id).state == "completed", gateway_log(rig)
        bodies = json.dumps(rig.model.raw)
        assert "bothy_cloud" not in bodies
        assert "Cloud agents" not in bodies
        assert not Path(rig.home / PLATFORM_KEY / "cloud").exists()
