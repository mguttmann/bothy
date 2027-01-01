# SPDX-License-Identifier: Apache-2.0
"""Agents in the cloud in a run of the pinned Hermes (docs/spec/28-cloud-agents.md 19.6, CA-21).

The gateway loads the adapter with ``hermes_adapter.cloud_state_dir`` and the fake of the cloud
service (`bothy_sdk.testing.fake_cloud`). The model calls the five tools: an open order holds its
run and its end starts a turn, one that outlives its run is told to the next run, a follow-up, a
stop, a refusal of the service; and what is not a run of the owner gets nothing.
"""

from __future__ import annotations

import asyncio
import itertools
import json
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import yaml
from aiohttp import web
from bothy_sdk.ids import uuid7
from bothy_sdk.testing.fake_cloud import FakeCloud
from fake_hermes_kit import (
    PLATFORM_KEY,
    BoundTurn,
    ErrorTurn,
    HermesRig,
    HermesWorld,
    Profile,
    _start_gateway,
    gateway_log,
    hermes_rig,
)
from followup_kit import QUESTION, REPLY, STREAMING, TODO, delivered, followup_profile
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
NOTE = "these cloud orders of this thread have ended"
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


async def _start(rig: HermesRig, cloud: FakeCloud, **settings: str) -> None:
    path = rig.home / "config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    extra = config["gateway"]["platforms"][PLATFORM_KEY]["extra"]
    extra["hermes_adapter.cloud_state_dir"] = str(cloud.folder)
    extra.update(settings)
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


def _texts(rig: HermesRig) -> list[str]:
    """The answers in the chat; the messages of a run belong to it."""
    return [str(m["content_md"]) for m in rig.fake.messages if m.get("run_id")]


def _posted(rig: HermesRig) -> list[dict[str, Any]]:
    """Messages in the chat about an ended order: there is never one."""
    texts = [(m, str(m["content_md"])) for m in rig.fake.messages]
    return [m for m, text in texts if "loud order" in text or "# The finding" in text]


def _notes(rig: HermesRig) -> int:
    """How often one request to the model, with its history, holds the note of the adapter."""
    return max((json.dumps(body).count(NOTE) for body in rig.model.raw), default=0)


async def _until(rig: HermesRig, what: str, predicate: Any) -> None:
    try:
        await rig.until(predicate, what)
    except AssertionError:
        raise AssertionError(gateway_log(rig)) from None


# CA-T158, CA-T164
async def test_orders_of_a_run_of_the_owner(world: HermesWorld) -> None:
    script = [
        ScriptTurn(tool_calls=(_use("start", **ORDER),)),
        ScriptTurn(text=("The review is ordered.",)),
        # The turn that the end of the order starts, in the same run.
        ScriptTurn(tool_calls=(_use("result", order=FIRST),)),
        ScriptTurn(text=("The review has one finding.",)),
        # The second run.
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
            await _until(rig, "the first answer", lambda: _texts(rig))
            await asyncio.sleep(5)  # the turn is over, and only the order holds the run
            assert rig.fake.run_state(one.run_id).state == "running", gateway_log(rig)
            [first, *_] = [r["tools"] for r in rig.model_requests() if r.get("tools")]
            offered = [name.removeprefix(OAUTH) for name in first]
            assert sorted(n for n in offered if n.startswith("bothy_cloud_")) == sorted(TOOLS)
            assert "## Cloud agents" in json.dumps(rig.model.raw)
            [order] = cloud.orders
            assert (order["run"], order["thread"]) == (str(one.run_id), str(one.thread_id))
            assert _notes(rig) == 0

            cloud.end(FIRST, report="# The finding")
            await _until(rig, "the end of the first run", lambda: rig.finished(one.run_id))
            assert rig.fake.run_state(one.run_id).state == "completed", gateway_log(rig)
            assert _texts(rig) == ["The review is ordered.", "The review has one finding."]
            assert _notes(rig) == 1
            assert "# The finding" in _results(rig)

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
        assert _notes(rig) == 1  # in the history of the session; the stopped order adds none
        assert _posted(rig) == []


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
        assert "In a team channel every turn you end posts its reply there" in json.dumps(
            rig.model.raw
        )
        assert "# The finding" in _results(rig)
        answers = [
            m["content_md"] for m in rig.fake.messages if "Reviewed." in str(m["content_md"])
        ]
        assert answers == ["Reviewed. @dev please merge."]
        assert _posted(rig) == []  # the run has read it


# CA-T161
@pytest.mark.parametrize("asked", [False, True], ids=["plain", "asked"])
async def test_an_end_that_a_turn_of_hermes_read_is_told_to_nobody_again(
    world: HermesWorld, asked: bool
) -> None:
    """The turn for a finished process reads and answers; other work holds the run (09 17.12).

    The end that this turn read starts no turn of its own, and no run is told of it again.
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
        ScriptTurn(tool_calls=(_use("result", order=FIRST),), hold="read"),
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
            for folder in (rig.homes.home, rig.homes.work):
                (folder / "one-done").touch()
            await asyncio.to_thread(rig.model.wait_held, "read")
            cloud.end(FIRST, report="# The finding")
            if asked:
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
        assert _notes(rig) == 0, gateway_log(rig)
        assert _posted(rig) == []


# CA-T163
async def test_an_end_after_a_restart_is_told_to_the_next_run(world: HermesWorld) -> None:
    """The run is gone with the gateway while its order is open; the chat stays quiet."""
    script = [
        ScriptTurn(tool_calls=(_use("start", **ORDER),)),
        ScriptTurn(text=("The review is ordered.",)),
        ScriptTurn(tool_calls=(_use("result", order=FIRST),)),
        ScriptTurn(text=("The review has one finding.",)),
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
            await _until(rig, "the first answer", lambda: _texts(rig))
            await asyncio.to_thread(rig.gateway.stop)
            rig.fake.set_run_state(one.run_id, "failed", "interrupted")
            cloud.end(FIRST, report="# The finding")
            await _start_gateway(rig)
            await asyncio.sleep(5)
            assert _texts(rig) == ["The review is ordered."]
            two = await rig.fake.trigger("Go on.", thread_id=one.thread_id, session_mode="resume")
            await _until(rig, "the end of the second run", lambda: rig.finished(two.run_id))
            assert rig.fake.run_state(two.run_id).state == "completed", gateway_log(rig)
        finally:
            cloud.stop()
        assert _notes(rig) == 1
        assert "# The finding" in _results(rig)
        assert _texts(rig)[-1] == "The review has one finding."
        assert _posted(rig) == []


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


# CA-T165
@pytest.mark.parametrize(("place", "status"), [("held", 429), ("next", 400)])
async def test_a_note_that_the_model_never_answered_comes_to_the_next_run(
    world: HermesWorld, place: str, status: int
) -> None:
    """The model refuses the turn with the note for good, in the held run or at the next start."""
    good = [ScriptTurn(tool_calls=(_use("start", **ORDER),)), ScriptTurn(text=("Ordered.",))]
    refused = ErrorTurn(status=status, message="the fake provider refused the request")
    async with hermes_rig(
        world,
        good,
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=Profile(**PERSONAL),
    ) as rig:
        cloud = _service(rig)

        async def finished(run: Any) -> str:
            await _until(rig, "the end of the run", lambda: rig.finished(run.run_id))
            return str(rig.fake.run_state(run.run_id).state)

        async def again() -> Any:
            return await rig.fake.trigger("Go on.", thread_id=one.thread_id, session_mode="new")

        try:
            await _start(rig, cloud)
            one = await rig.fake.trigger("Have it reviewed.", session_mode="new")
            await _until(rig, "the first answer", lambda: _texts(rig))
            rig.model.play([refused] * 40)
            if place == "next":  # the run is gone while its order is open
                await asyncio.to_thread(rig.gateway.stop)
                rig.fake.set_run_state(one.run_id, "failed", "interrupted")
                await _start_gateway(rig)
            cloud.end(FIRST, report="# The finding")
            failed = await again() if place == "next" else one
            assert await finished(failed) == "completed", gateway_log(rig)
            # What the person sees: the error text of Hermes, once.
            told = [text for text in _texts(rig) if text != "Ordered."]
            assert len(told) == 1, told
            assert _notes(rig) == 1

            if status == 429:  # Hermes asks the model nothing with this login for a minute
                await asyncio.sleep(65)
            for left in (1, 0):  # told once more, then settled
                rig.model.raw.clear()
                rig.model.play([ScriptTurn(text=(f"Read, {left}.",))])
                assert await finished(await again()) == "completed", gateway_log(rig)
                assert _notes(rig) == left
        finally:
            cloud.stop()
        assert _posted(rig) == []


def _last(text: str, *calls: dict[str, Any]) -> ScriptTurn:
    return ScriptTurn(text=(text,), tool_calls=calls, paced=True)


EARLIER = "The build is OK so far. I'll now check the log."
ASKED = BoundTurn(tool_calls=(TODO,), hold="asked", without_text=QUESTION)


def _read(*replies: ScriptTurn) -> list[ScriptTurn]:
    """The replies once Hermes has read the question; a turn that ends before it is silent."""
    silent = BoundTurn(text=("NO_REPLY",), paced=True, without_text=QUESTION)
    return [silent, *(BoundTurn(**vars(reply), requires_text=QUESTION) for reply in replies)]


NOTICE = "\u26a0\ufe0f The model returned only a silence marker"
"""How Hermes' notice begins that replaces the silence on a message of a person."""
# The replies of the turn with the note, and the messages that the person gets from it. Hermes
# makes a text beside its task list the answer of the turn, but not one beside a cloud tool.
QUIET: dict[str, tuple[list[ScriptTurn], list[str]]] = {
    "no-reply": ([_last("NO_REPLY")], []),
    "silent": ([_last("[SILENT]")], []),
    "short": ([_last(EARLIER), _last("OK", TODO), _last("NO_REPLY")], [EARLIER, "OK"]),
    "long": ([_last(REPLY, TODO), _last("NO_REPLY")], [REPLY]),
    "answered": ([ASKED, *_read(_last(REPLY, _use("status")), _last("NO_REPLY"))], [REPLY]),
    "unanswered": ([ASKED, *_read(_last("NO_REPLY"))], [NOTICE]),
}


# CA-T167
@pytest.mark.parametrize("case", list(QUIET))
@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_turn_with_the_note_that_ends_with_a_marker(
    world: HermesWorld, way: str, case: str
) -> None:
    """Every answer arrives once, the silence never, and the end is told for good.

    ``answered`` and ``unanswered``: a person writes into that turn. Only a person who got no
    answer sees the notice of Hermes. Hermes reads that message in the turn itself or, when it came
    before Hermes had put the turn's agent into its session, as its next turn (D-HAF-10).
    """
    replies, expected = QUIET[case]
    if case == "short" and way == "commentary":
        expected = ["OK"]  # not streamed, Hermes marks the announcement as interim
    order = [ScriptTurn(tool_calls=(_use("start", **ORDER),)), ScriptTurn(text=("Ordered.",))]
    async with hermes_rig(
        world,
        [*order, *replies],
        start=False,
        texts=[QUESTION],
        tool_class="host",
        billing_mode="personal",
        profile=replace(followup_profile(way), **PERSONAL),
    ) as rig:
        cloud = _service(rig)
        try:
            await _start(rig, cloud)
            one = await rig.fake.trigger("Have it reviewed.", session_mode="new")
            await _until(rig, "the first answer", lambda: _texts(rig))
            cloud.end(FIRST, report="# The finding")
            if ASKED in replies:
                await asyncio.to_thread(rig.model.wait_held, "asked")
                message = await rig.fake.deliver_followup(one.run_id, QUESTION)
                await _until(rig, "the steered follow-up", lambda: delivered(rig, message))
                rig.model.release("asked")
            await _until(rig, "the end of the run", lambda: rig.finished(one.run_id))
            assert rig.fake.run_state(one.run_id).state == "completed", gateway_log(rig)
            assert _notes(rig) == 1
            got = [NOTICE if text.startswith(NOTICE) else text for text in _texts(rig)]
            assert got == ["Ordered.", *expected], gateway_log(rig)
            rig.model.play([_last("Later.")])
            two = await rig.fake.trigger("Go on.", thread_id=one.thread_id, session_mode="new")
            await _until(rig, "the end of the next run", lambda: rig.finished(two.run_id))
        finally:
            cloud.stop()
        assert _notes(rig) == 0
        assert _texts(rig)[-1] == "Later."
        assert _posted(rig) == []


FASTER = 10
"""The waits of the adapter and the time the server is away are this many times shorter."""
WAITS = {
    "sdk.retry_backoff_base": 0.5,
    "sdk.retry_backoff_cap": 30,
    "hermes_adapter.background_poll_interval": 2,
    "hermes_adapter.background_settle": 2,
}
"""The defaults in seconds; the last one is shorter, so the run tries to end during each outage."""


async def _away(rig: HermesRig, seconds: float) -> None:
    """The server is gone: no listener and no connection, then it is back at the same address."""
    runner, port = rig.fake._runner, int(rig.fake.origin.rsplit(":", 1)[1])
    assert runner is not None
    assert runner.server is not None
    for site in list(runner.sites):
        await site.stop()
    await rig.fake.gateway.close_all(1001, "going_away")
    for connection in runner.server.connections:
        connection.force_close()
    await asyncio.sleep(seconds)
    await web.TCPSite(runner, "127.0.0.1", port).start()


# CA-T158, CA-T167
@pytest.mark.parametrize("way", list(STREAMING))
async def test_an_answer_written_while_the_server_is_away_arrives_once(
    world: HermesWorld, way: str
) -> None:
    """The server goes at the last reply, of an ordinary turn and of the one with the note."""
    final = ScriptTurn(text=(REPLY,), hold="last", paced=True)
    order = [ScriptTurn(tool_calls=(_use("start", **ORDER),)), ScriptTurn(text=("Ordered.",))]
    async with hermes_rig(
        world,
        [],
        start=False,
        tool_class="host",
        billing_mode="personal",
        profile=replace(followup_profile(way), **PERSONAL),
    ) as rig:
        cloud = _service(rig)
        try:
            await _start(rig, cloud, **{k: f"{int(v * 1000 / FASTER)}ms" for k, v in WAITS.items()})
            for turn, seconds in itertools.product(("ordinary", "note"), (12, 30)):
                case = f"{turn}, away for {seconds} s"
                rig.play([*order * (turn == "note"), final, _last("Later.")])
                one = await rig.fake.trigger("Have it reviewed.", session_mode="new")
                if turn == "note":
                    await _until(rig, f"the first answer: {case}", lambda: _texts(rig))
                    cloud.end(str(cloud.orders[-1]["order"]), report="# The finding")
                await asyncio.to_thread(rig.model.wait_held, "last")
                rig.model.release("last")
                await _away(rig, seconds / FASTER)
                await _until(rig, f"the end: {case}", lambda run=one: rig.finished(run.run_id))
                state = rig.fake.run_state(one.run_id).state
                expected = [*["Ordered."] * (turn == "note"), REPLY]
                assert (state, _texts(rig)) == ("completed", expected), (case, gateway_log(rig))
                assert _notes(rig) == (turn == "note"), case
                rig.model.raw.clear()
                two = await rig.fake.trigger("Go on.", thread_id=one.thread_id, session_mode="new")
                await _until(rig, f"the next run: {case}", lambda run=two: rig.finished(run.run_id))
                assert _texts(rig) == [*expected, "Later."], (case, gateway_log(rig))
                assert _notes(rig) == 0, case
                assert _posted(rig) == [], case
        finally:
            cloud.stop()
