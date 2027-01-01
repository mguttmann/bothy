# SPDX-License-Identifier: Apache-2.0
"""An earlier text that the pinned Hermes makes the answer of its turn arrives, exactly once.

The model writes its answer beside a tool call and adds nothing, or the same words, after it. Hermes
then ends the turn with the earlier text, and counts it as delivered when it was streamed
(D-ADAPTER-INTERIM-3).
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import replace

import pytest
from bothy_sdk.testing.faults import Fault
from fake_hermes_kit import HermesRig, HermesWorld, Profile, gateway_log, hermes_rig
from followup_kit import (
    FINAL,
    FIRST,
    QUESTION,
    REPLY,
    STREAMING,
    TODO,
    delivered,
    followup_profile,
    message_call,
    texts,
    until,
)
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

ASK = "Watch the build."
_BESIDE = ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True)
_AT_ONCE = ScriptTurn(text=(REPLY,), tool_calls=(TODO,))


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def _last(text: str) -> ScriptTurn:
    return ScriptTurn(text=(text,), paced=True)


LAST: dict[str, Sequence[ScriptTurn]] = {
    "no-reply": [_last("NO_REPLY")],
    "silent": [_last("[SILENT]")],
    "empty": [ScriptTurn()] * 6,
    "same-words": [_last(REPLY)],
    "marker-behind": [_last(f"{REPLY}\n\nNO_REPLY")],
    "two-rounds": [_AT_ONCE, _last("NO_REPLY")],
    "two-rounds-at-once": [_AT_ONCE, ScriptTurn(text=("NO_REPLY",))],
}
SHORT = "Done."
"""A text Hermes never streams on its own: it holds back a few words in front of a tool call."""


async def _answered_once(rig: HermesRig, answer: str = REPLY) -> None:
    triggered = await rig.fake.trigger(ASK, session_mode="new")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [answer], gateway_log(rig)
    assert not rig.requests("updateMessage")


@pytest.mark.parametrize("last", list(LAST))
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_an_answer_beside_a_tool_call_arrives_once(rig: HermesRig, last: str) -> None:
    rig.play([_BESIDE, *LAST[last]])
    await _answered_once(rig)


@pytest.mark.parametrize("last", [SHORT, "NO_REPLY", ""], ids=["same-words", "no-reply", "empty"])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_short_answer_beside_a_tool_call_arrives_once(rig: HermesRig, last: str) -> None:
    beside = ScriptTurn(text=(SHORT,), tool_calls=(TODO,), paced=True)
    rig.play([beside, *([_last(last)] if last else LAST["empty"])])
    await _answered_once(rig, SHORT)


@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_summary_at_the_iteration_limit_arrives_once(world: HermesWorld, way: str) -> None:
    """Hermes asks for the summary without telling a plugin; it repeats an earlier text."""
    profile = followup_profile(way)
    profile = replace(profile, config={**profile.config, "agent": {"max_turns": 2}})
    script = [_BESIDE, ScriptTurn(tool_calls=(TODO,)), _last(REPLY)]
    async with hermes_rig(world, script, profile=profile, texts=[ASK], tool_class="host") as rig:
        await _answered_once(rig)


def _held(text: str) -> ScriptTurn:
    return ScriptTurn(text=(text,), hold="last", paced=True)


# The person has the text from the adapter itself, before Hermes names it as the turn's end.
HAS_IT: dict[str, list[ScriptTurn]] = {
    "followup-no-reply": [FIRST, _BESIDE, _held("NO_REPLY")],
    "followup-same-words": [FIRST, _BESIDE, _held(REPLY)],
    "message-tool": [ScriptTurn(tool_calls=(message_call(REPLY),)), _BESIDE, _held("NO_REPLY")],
}


@pytest.mark.parametrize("case", list(HAS_IT))
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_an_answer_the_person_has_is_not_repeated_before_a_queued_turn(
    rig: HermesRig, case: str
) -> None:
    """The person writes while the last reply is written: Hermes runs that text as a next turn in
    the same processing, and the turn before ends with a text the adapter posted already."""
    rig.play([*HAS_IT[case], _last(FINAL)])
    triggered = await rig.fake.trigger(ASK, session_mode="new")
    for latch in ("first", "last")[case == "message-tool" :]:
        await asyncio.to_thread(rig.model.wait_held, latch)
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await until(rig, lambda m=message: delivered(rig, m), "the steered follow-up")
        rig.model.release(latch)
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [REPLY, FINAL], gateway_log(rig)


EARLIER = "The build is OK so far, nothing Done. yet. I'll now check the log."


@pytest.mark.parametrize("answer", ["OK", SHORT], ids=["ok", "done"])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_short_answer_that_is_part_of_an_earlier_one_arrives(
    rig: HermesRig, answer: str, request: pytest.FixtureRequest
) -> None:
    """Hermes streams a text that only announces work and lets the model go on. Not streamed, it
    marks the text as interim, so that one is no message."""
    beside = ScriptTurn(text=(answer,), tool_calls=(TODO,), paced=True)
    rig.play([_last(EARLIER), beside, _last("NO_REPLY")])
    triggered = await rig.fake.trigger(ASK, session_mode="new")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    streamed = request.node.callspec.params["rig"] != "commentary"
    assert texts(rig) == [*[EARLIER] * streamed, answer], gateway_log(rig)


def _with_footer(profile: Profile) -> Profile:
    footer = {"runtime_footer": {"enabled": True, "fields": ["model"]}}
    return replace(profile, config={**profile.config, "display": footer})


@pytest.mark.parametrize("case", ["queued", "file", "queued-file", "footer"])
@pytest.mark.parametrize("way", list(STREAMING))
async def test_a_text_hermes_drops_arrives_whatever_follows(
    world: HermesWorld, way: str, case: str
) -> None:
    """Streamed, Hermes drops a very short text in front of a tool call without any send, and what
    comes behind it is not that text: a queued message, a file, the footer of the turn."""
    profile = followup_profile(way)
    if case == "footer":
        profile = _with_footer(profile)
    async with hermes_rig(world, [], profile=profile, texts=[ASK], tool_class="host") as rig:
        path = rig.homes.home / "build.txt"
        path.write_text("The build log.", encoding="utf-8")
        answer = f"OK\nMEDIA:{path}" if "file" in case else "OK"
        beside = ScriptTurn(text=(answer,), tool_calls=(TODO,), paced=True)
        rig.play([_last(EARLIER), beside, _held("NO_REPLY"), _last(FINAL)])
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "last")
        if "queued" in case:
            message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
            await until(rig, lambda: delivered(rig, message), "the steered follow-up")
        rig.model.release("last")
        await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        got = texts(rig)
        assert [t for t in got if t in (EARLIER, "OK", FINAL)] == [
            *[EARLIER] * (way != "commentary"),
            *["OK"] * (case != "footer" or way != "commentary"),
            *[FINAL] * ("queued" in case),
        ], (got, gateway_log(rig))
        assert sum(t.startswith("OK") for t in got) == 1, got


@pytest.mark.parametrize("case", ["queued", "alone", "footer"])
@pytest.mark.parametrize("way", list(STREAMING))
async def test_an_answer_on_its_way_is_not_posted_again(
    world: HermesWorld, way: str, case: str
) -> None:
    """Hermes waits a few seconds for its stream, then cancels the send. It sends a plain answer
    again itself, with the footer behind it, or runs the next turn."""
    profile = _with_footer(followup_profile(way)) if case == "footer" else followup_profile(way)
    script = [_BESIDE, _held("NO_REPLY"), _last(FINAL)] if case == "queued" else [_held(REPLY)]
    async with hermes_rig(world, script, profile=profile, texts=[ASK], tool_class="host") as rig:
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "last")
        if case == "queued":
            message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
            await until(rig, lambda: delivered(rig, message), "the steered follow-up")
        rig.fake.inject("createMessage", Fault.rate_limited(8))
        rig.model.release("last")
        await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        got = "\n\n".join(texts(rig)).split("\n\n")
        behind = {"queued": [FINAL], "alone": [], "footer": ["fake-model"]}[case]
        assert got == [REPLY, *behind], gateway_log(rig)


@pytest.mark.parametrize("rig", ["draft", "commentary"], indirect=True)
async def test_an_answer_the_server_did_not_take_arrives_once(rig: HermesRig) -> None:
    """All attempts of the first post fail: the outbox brings it before the run ends, and Hermes
    does not send a copy of it."""
    rig.play([_held(REPLY)])
    triggered = await rig.fake.trigger(ASK, session_mode="new")
    await asyncio.to_thread(rig.model.wait_held, "last")
    attempts = rig.fake.sdk_settings.retry_max_attempts
    rig.fake.inject("createMessage", Fault.proxy_error(503), times=attempts)
    rig.model.release("last")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [REPLY], gateway_log(rig)
