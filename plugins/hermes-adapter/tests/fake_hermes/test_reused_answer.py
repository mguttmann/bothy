# SPDX-License-Identifier: Apache-2.0
"""An earlier text that the pinned Hermes makes the answer of its turn arrives, exactly once.

The model writes its answer beside a tool call and adds nothing, or the same words, after it. Hermes
then ends the turn with the earlier text, and counts it as delivered when it was streamed
(D-ADAPTER-INTERIM-3).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import pytest
from fake_hermes_kit import HermesRig, HermesWorld, gateway_log, hermes_rig
from followup_kit import REPLY, STREAMING, TODO, followup_profile, texts, until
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
