# SPDX-License-Identifier: Apache-2.0
"""A person who writes during a turn of the pinned Hermes gets each answer, once and cleaned.

FIX-HERMES-ANSWER-FIRST: whatever Hermes does with a text of the model, the thread has it once, with
secrets masked and without file tags, in every delivery mode.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from bothy_sdk.testing.faults import Fault, HoldGate
from fake_hermes_kit import (
    BoundTurn,
    HermesRig,
    gateway_log,
)
from followup_kit import (
    FINAL,
    FIRST,
    LAST,
    QUESTION,
    REPLY,
    STREAMING,
    TODO,
    WORKS,
    delivered,
    message_call,
    results,
    terminal,
    texts,
    until,
)
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.parametrize("last", [REPLY, ""], ids=["repeated", "empty"])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_the_same_text_as_the_final_answer_is_posted_once(rig: HermesRig, last: str) -> None:
    """The model repeats its answer, or ends without a text and Hermes takes the last one."""
    script = [
        ScriptTurn(tool_calls=(TODO,), hold="first"),
        ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True),
        *[ScriptTurn(text=(last,) if last else (), paced=bool(last))] * 6,
    ]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    await asyncio.to_thread(rig.model.wait_held, "first")
    message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
    await until(rig, lambda: delivered(rig, message), "the steered follow-up")
    rig.model.release("first")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    assert texts(rig) == [REPLY], gateway_log(rig)


STALLED = "The build is at step three. I'll now check the log."
_ENDS = ScriptTurn(text=(REPLY,), hold="final", paced=True)
_SAYS = ScriptTurn(text=(REPLY,), tool_calls=(TODO,), paced=True)
_THINKS = "Step three.\n<think>hm</think>\nNothing failed."
_SLEEP = terminal("sleep 2; echo ok")


def _both(*calls: dict[str, Any]) -> ScriptTurn:
    return ScriptTurn(text=(REPLY,), tool_calls=calls, paced=True)


# A made-up token in the form of a real one, in parts so that no scanner reports this file.
_TOKEN = "gh" + "p_" + "Fak3" * 9
SECRET = f"The build used {_TOKEN} for the upload."
MASKED = "The build used ghp_Fa...Fak3 for the upload."
_STALLS = " I'll now check the log."
TAGGED = "Here is the picture. MEDIA:/tmp/x.png The build passed."
UNTAGGED = "Here is the picture.  The build passed."


def _says(text: str, *calls: dict[str, Any]) -> ScriptTurn:
    """A model reply; without a tool call it is the held last one, unless Hermes goes on."""
    last = not calls and not text.endswith(_STALLS)
    return ScriptTurn(
        text=(text,) if text else (), tool_calls=calls, hold="final" if last else None, paced=True
    )


# What the model writes, and what the person has before the final answer.
RECEIVED: dict[str, tuple[list[ScriptTurn], list[str]]] = {
    "goes-on": (
        [FIRST, ScriptTurn(text=(STALLED,), paced=True), WORKS, LAST],
        [STALLED],
    ),
    "thinking-inside": (
        [FIRST, ScriptTurn(text=(_THINKS,), tool_calls=(TODO,), paced=True), LAST],
        ["Step three.\n\nNothing failed."],
    ),
    "said-before": ([_SAYS, FIRST, _SAYS, LAST], [REPLY]),
    "two-questions": (
        [
            FIRST,
            ScriptTurn(text=(REPLY,), tool_calls=(TODO,), hold="second", paced=True),
            _SAYS,
            LAST,
        ],
        [REPLY, REPLY],
    ),
    "final-said-before": ([_SAYS, FIRST, _ENDS], []),
    "two-questions-final": (
        [
            FIRST,
            ScriptTurn(text=(REPLY,), tool_calls=(TODO,), hold="second", paced=True),
            _ENDS,
        ],
        [REPLY],
    ),
    # The final answers of these cases repeat the reply; the raw text never leaves the adapter.
    "secret-in-reply": ([FIRST, _says(SECRET, TODO), _says(SECRET)], [MASKED]),
    "secret-in-message": (
        [FIRST, _says("", message_call(SECRET)), WORKS, _says(SECRET)],
        [MASKED],
    ),
    "secret-goes-on": (
        [FIRST, _says(f"{SECRET}{_STALLS}"), WORKS, LAST],
        [f"{MASKED}{_STALLS}"],
    ),
    "tag-in-reply": ([FIRST, _says(TAGGED, TODO), _says(TAGGED)], [UNTAGGED]),
    "tag-in-message": (
        [FIRST, _says("", message_call(TAGGED)), WORKS, _says(TAGGED)],
        [UNTAGGED],
    ),
    "tool-last": ([FIRST, _both(_SLEEP, message_call(REPLY)), LAST], [REPLY]),
    "tool-first": ([FIRST, _both(message_call(REPLY), _SLEEP), LAST], [REPLY]),
}


@pytest.mark.parametrize("case", list(RECEIVED))
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_the_person_has_the_answer_whatever_hermes_does_with_the_text(
    rig: HermesRig, case: str
) -> None:
    """Hermes goes on after a text, cuts it, or does not send it a second time (D-HAF-2)."""
    script, received = RECEIVED[case]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    for latch in ("first", "second")[: 1 + case.startswith("two-questions")]:
        await asyncio.to_thread(rig.model.wait_held, latch)
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await until(rig, lambda m=message: delivered(rig, m), "the steered follow-up")
        rig.model.release(latch)
    await asyncio.to_thread(rig.model.wait_held, "final")
    # The run still works: the thread as the person sees it now.
    assert texts(rig) == received, gateway_log(rig)
    assert "has not received an answer" not in results(rig)
    rig.model.release("final")
    await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
    assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
    repeated = script[-1].text[0] in (SECRET, TAGGED)
    final = [] if repeated else [*script[-1].text]
    assert texts(rig) == [*received, *final], gateway_log(rig)
    assert _TOKEN not in json.dumps([q.json for q in rig.requests("createMessage")])
    assert ("MEDIA: tag" in results(rig)) is (case == "tag-in-message")
    assert not rig.requests("updateMessage")


class _Slow(HoldGate):
    """A server that needs ``seconds`` to store each message."""

    def __init__(self, seconds: float) -> None:
        super().__init__()
        self.seconds = seconds

    async def hold(self) -> None:
        await asyncio.sleep(self.seconds)


@pytest.mark.parametrize("delay", [0, 0.3, 1])
@pytest.mark.parametrize("rig", list(STREAMING), indirect=True)
async def test_a_message_at_the_start_of_a_turn_is_answered_once(
    rig: HermesRig, delay: float
) -> None:
    """Hermes queues a text that comes before its agent works, as its next turn (D-HAF-10).

    Without streaming it begins that turn before the post of the first answer has returned
    (D-HAF-11), so the server is slow too; the second answer takes longer than that post.
    """
    rig.fake.inject("createMessage", Fault.hold(_Slow(delay)), times=2)
    # Whether Hermes queues the text or still steers it, the first reply does not know it.
    script = [
        BoundTurn(text=(FINAL,), hold="first", paced=True, without_text=QUESTION),
        BoundTurn(text=(REPLY,), hold="second", paced=True, requires_text=QUESTION),
    ]
    rig.play(script)
    triggered = await rig.fake.trigger("Watch the build.", session_mode="new")
    run = triggered.run_id
    await until(rig, lambda: rig.fake.run_state(run).state == "running", "the start of the run")
    message = await rig.fake.deliver_followup(run, QUESTION)
    await asyncio.to_thread(rig.model.wait_held, "first")
    await until(rig, lambda: delivered(rig, message), "the passed follow-up")
    rig.model.release("first")
    await asyncio.to_thread(rig.model.wait_held, "second")
    await until(rig, lambda: texts(rig) == [FINAL], "the first answer")
    await asyncio.sleep(0.5)  # the adapter has looked at the end of the first turn
    assert rig.fake.run_state(run).state == "running", gateway_log(rig)
    assert rig.fake.followup_state(run, message) == "delivered"
    rig.model.release("second")
    await until(rig, lambda: rig.finished(run), "the end of the run")
    assert rig.fake.run_state(run).state == "completed", gateway_log(rig)
    assert texts(rig) == [FINAL, REPLY], gateway_log(rig)
    assert rig.fake.followup_state(run, message) == "absorbed"
