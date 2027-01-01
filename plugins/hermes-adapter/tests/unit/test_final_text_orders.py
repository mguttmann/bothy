# SPDX-License-Identifier: Apache-2.0
"""Every order in which Hermes can bring the final text of a turn (D-ADAPTER-INTERIM-3).

The invariant: each question's final text arrives exactly once, whoever posts it; progress never
does; a failed turn posts none of its texts. `cases` is the product of what a turn can consist of,
without the combinations Hermes cannot produce, and `_Hermes` plays one of them against the handler
in Hermes' order of events. That order is read in the source of ``v1.1.1`` and ``v1.1.2``, which do
not differ here, and was seen on the real gateway (``tests/fake_hermes/test_reused_answer.py``):

* ``GatewayStreamConsumer`` runs beside the agent, so its sends come at any time after their reply;
  it drops a text under `_SHORT` characters in front of a tool call
  (``stream_consumer_transport.py``);
* without streaming a text in front of more work is marked as interim, and only the final text is
  sent unmarked, after the loop (``run_turn.py``);
* ``post_llm_call`` comes once, before ``on_session_end`` (``turn_finalizer.py``), and names the
  text beside a housekeeping tool when the last reply is empty or a silence marker
  (``turn_empty_response.py``, ``turn_final_response.py``);
* the gateway waits a few seconds for the consumer, cancels its send, sends the final text itself
  unless it was streamed, then the footer and files, and runs a queued message as the next turn
  (``_run_agent_deliver_first_response``).
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from adapter_kit import FakeRuntime, Rig, rig
from bothy_sdk.testing._patience import eventually
from bothy_sdk.testing.faults import Fault, HoldGate

from bothy_hermes_adapter.runtime import MediaKind, TurnOutcome, TurnRequest

pytestmark = pytest.mark.anyio

_SHORT = 4
_TOGETHER = 2
"""In how many things a case may differ from the plain one: a long text beside a tool call, sent at
once, and only ``NO_REPLY`` after it. With 3 the grid has three times as many cases."""
_AWAY = 10
"""Seconds the server stays away after the turn: the run tries to end long before."""
OK, LONG = "OK", "The build passed."
EARLIER = "It is OK so far. The build passed. I'll now check the log."
OTHER, NEXT, ERROR = "All tests ran.", "The docs are next.", "The provider refused the request."
FOOTER, FAILED_COPY = "model x", "(Response formatting failed, plain text:)"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass(frozen=True)
class Case:
    """One turn of Hermes and what follows it."""

    way: str  # how Hermes delivers: draft, edit, commentary (not streamed)
    # The first post after the text was written: ok, late, refused, pending (all tries fail); away:
    # no post arrives until the run tried to end.
    post: str
    text: str = LONG
    earlier: bool = False  # a plain answer before it that holds its words
    beside: bool = True  # the text stands beside a tool call, else it is the last reply
    last: str = "NO_REPLY"  # the last reply behind a text beside a tool call
    sent: str = "at once"  # when the consumer brings the text beside the tool call
    final: str = "ended"  # when the consumer brings the final text: early, ended, never
    tail: str = ""  # footer, file
    asked: str = ""  # what has it posted by the adapter: followup, tool, tool+followup
    queued: str = ""  # the final text of a queued message's turn
    failed: bool = False  # the last model request fails

    @property
    def named(self) -> str:
        """The text Hermes ends the turn with."""
        return self.text if self.last in ("", "NO_REPLY") or not self.beside else self.last


def cases(way: str, post: str) -> Iterator[Case]:
    """All combinations Hermes can produce."""
    streamed = way != "commentary"
    for text, earlier, beside, last, sent, final, tail, asked, queued, failed in itertools.product(
        (OK, LONG),
        (False, True),
        (True, False),
        ("NO_REPLY", "", "same", OTHER),
        ("at once", "after the last reply", "after the end"),
        ("early", "ended", "never"),
        ("", "footer", "file"),
        ("", "followup", "tool", "tool+followup"),
        ("", NEXT, "same"),
        (False, True),
    ):
        silent = beside and last in ("", "NO_REPLY")
        dropped = streamed and beside and len(text) < _SHORT
        possible = (
            (beside or (last == "same" and sent == "at once" and not failed))
            and (sent == "at once" or not dropped)
            # Not streamed, only the gateway sends the final text.
            and (streamed or final == "ended")
            # The consumer has a final text of its own only when the last reply holds one; else
            # it repeats the streamed one or not. A dropped text comes when nothing was streamed.
            and (final != "early" or not silent)
            and (final != "never" or silent)
            and (not dropped or not silent or (final == "never") is earlier)
            and (not failed or (last == "" and final == ("never" if streamed else "ended")))
            and not (failed and tail)
            # An empty last reply ends a turn as ``NO_REPLY`` does.
            and (last or failed)
        )
        differs = [
            text == OK, earlier, not beside, beside and last in ("same", OTHER), sent != "at once",
            final == "ended", tail, asked, queued, failed, way == "edit",
        ]  # fmt: skip
        small = sum(map(bool, differs)) <= _TOGETHER
        if possible and small:
            yield Case(
                way, post, text, earlier, beside, text if last == "same" else last, sent, final,
                tail, asked, text if queued == "same" else queued, failed,
            )  # fmt: skip


class _Hermes:
    """Plays one case: the hooks and sends of Hermes in its order."""

    def __init__(self, case: Case, r: Rig, turn: TurnRequest, path: Path) -> None:
        self.case, self.r, self.path = case, r, path
        self.events, self.thread = r.handler, turn.thread_id
        self.gate = HoldGate()
        self.streamed: set[str] = set()  # what the consumer counts as delivered
        self.tasks: list[asyncio.Task[Any]] = []

    async def _wait(self, coro: Any, *, consumer: bool) -> Any:
        """Await a send; a held one is cancelled in the consumer, else the server goes on."""
        task = asyncio.ensure_future(coro)
        if self.case.post == "late" and not self.gate.opened.is_set():
            reached = asyncio.ensure_future(self.gate.reached.wait())
            await asyncio.wait({task, reached}, return_when=asyncio.FIRST_COMPLETED)
            reached.cancel()
            if not task.done() and consumer:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
                return None
            if not task.done():
                self.gate.open()
        return await task

    async def _send(self, text: str, *, marked: bool = False, consumer: bool = False) -> bool:
        """``send`` of the platform; the gateway sends a copy of a text that was not taken."""
        if self.events.on_interim(self.thread, text, marked=marked):
            return False
        if await self._wait(self.events.on_answer(self.thread, text, None), consumer=consumer):
            return True
        if not consumer:
            copy = f"{FAILED_COPY}\n\n{text}"
            await self._wait(self.events.on_answer(self.thread, copy, None), consumer=False)
        return False

    async def _stream(self, text: str) -> bool:
        """The consumer closes a text: one send, or a preview and its finalizing edit."""
        if self.case.way == "draft":
            return await self._send(text, consumer=True)
        key = await self.events.on_answer(self.thread, f"{text} \u2589", None, preview=True)
        assert key is not None
        edit = self.events.on_edit(self.thread, key, text, True)
        if done := await self._wait(edit, consumer=True):
            return True
        # Cancelled, the consumer tries its last edit once more.
        return done is None and await self.events.on_edit(self.thread, key, text, True)

    async def _beside(self) -> None:
        if self.case.way == "commentary":
            await self._send(self.case.text, marked=True, consumer=True)
        elif len(self.case.text) >= _SHORT:
            await self._stream(self.case.text)
            self.streamed.add(self.case.text)

    def _faults(self) -> None:
        fault = {
            "late": [Fault.hold(self.gate)],
            "refused": [Fault.problem("validation_failed")],
            "pending": [Fault.proxy_error(503)] * self.r.fake.sdk_settings.retry_max_attempts,
            "away": [Fault.proxy_error(503)] * 1000,
        }
        for one in fault.get(self.case.post, []):
            self.r.fake.inject("createMessage", one)

    async def turn(self) -> None:
        case, events, thread = self.case, self.events, self.thread
        events.on_turn_started(thread)
        if case.earlier:
            events.on_model_reply(thread, 0, EARLIER)
            if case.way == "commentary":
                await self._send(EARLIER, marked=True, consumer=True)
            else:
                await self._stream(EARLIER)
        self._faults()
        if "tool" in case.asked:
            self.tasks.append(asyncio.ensure_future(events.on_message(thread, case.text)))
            await self._settle(self.tasks[-1])
        if "followup" in case.asked:
            events.on_followup_read(thread)
        if case.beside:
            events.on_model_reply(thread, 1, case.text)
            if case.sent == "at once":
                await self._beside()
        if case.failed:
            events.on_turn_ended(thread, failed=True)
            if case.sent != "at once":
                await self._beside()
            await self._send(ERROR)
            return
        events.on_model_reply(thread, 0, case.last)
        if case.sent == "after the last reply":
            await self._beside()
        shown = case.final == "early" and await self._stream(case.named)
        events.on_final_text(thread, case.named)
        events.on_turn_ended(thread)
        if case.sent == "after the end":
            await self._beside()
        if case.way != "commentary" and case.final == "ended":
            shown = await self._stream(case.named)
        # A streamed text counts as delivered also when the adapter refused it.
        shown = shown or case.named in self.streamed or (case.earlier and case.final == "never")
        footer = FOOTER if case.tail == "footer" else ""
        if not shown:
            await self._send(f"{case.named}\n\n{footer}".strip())
        elif footer:
            await self._send(footer)
        if case.tail == "file":
            await self._wait(
                events.on_file(thread, str(self.path), MediaKind.DOCUMENT, None, None),
                consumer=False,
            )

    async def _settle(self, task: asyncio.Task[Any]) -> None:
        """The model goes on when the tool call returned, or while its message is held."""
        reached = asyncio.ensure_future(self.gate.reached.wait())
        await asyncio.wait({task, reached}, return_when=asyncio.FIRST_COMPLETED)
        reached.cancel()

    async def play(self) -> None:
        await self.turn()
        if self.case.queued:
            queued = replace(self.case, way="commentary", post="ok", tail="")
            self.events.on_turn_started(self.thread)
            self.gate.open()  # the held post ends in the next turn
            self.events.on_model_reply(self.thread, 0, queued.queued)
            self.events.on_final_text(self.thread, queued.queued)
            self.events.on_turn_ended(self.thread)
            await self._send(queued.queued)
        self.gate.open()
        await asyncio.gather(*self.tasks)


def _due(case: Case) -> Counter[str]:
    """How often each text is due to the person."""
    due: Counter[str] = Counter()
    if case.earlier and case.way != "commentary":
        due[EARLIER] += 1
    questions = 2 if case.asked == "tool+followup" else 1
    if case.asked or (case.named == case.text and not case.failed):
        due[case.text] += questions
    if case.failed:
        due[ERROR] += 1
    elif case.named != case.text:
        due[case.named] += 1
    if case.queued:
        due[case.queued] += 1
    return due


def _got(messages: list[dict[str, Any]]) -> list[str]:
    """The texts the person has, without what Hermes puts around them."""
    texts = [m["content_md"].replace(FAILED_COPY, "").replace(FOOTER, "").strip() for m in messages]
    return [t for t in texts if t]


@pytest.mark.parametrize("post", ["ok", "late", "refused", "pending", "away"])
@pytest.mark.parametrize("way", ["draft", "edit", "commentary"])
async def test_each_final_text_arrives_once(tmp_path: Path, way: str, post: str) -> None:
    path = tmp_path / "build.txt"
    path.write_bytes(b"made up")
    wrong: list[str] = []
    playing: list[Case] = []
    errors: list[BaseException] = []
    played = asyncio.Event()

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        try:
            await _Hermes(playing[0], r, turn, path).play()
        except Exception as exc:  # shown below; the run must end
            errors.append(exc)
        played.set()
        return TurnOutcome.COMPLETED

    async def until(predicate: Callable[[], bool], what: str) -> None:
        step = 1 if post in ("pending", "away") else 0.05  # the retries wait for seconds
        await eventually(predicate, what, step=lambda: r.fake.pass_time(step))

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        for case in cases(way, post):
            playing[:] = [case]
            r.fake.messages.clear()
            r.fake._faults.clear()
            played.clear()
            triggered = await r.fake.trigger("Hello @Lotse, watch the build")
            if post == "away":
                await until(played.is_set, str(case))
                back = r.fake.clock.monotonic() + _AWAY
                await until(lambda at=back: r.fake.clock.monotonic() >= at, str(case))
                r.fake._faults.clear()
            # The run ends behind its answers, so there is nothing to wait for after it.
            await until(lambda run=triggered.run_id: r.finished(run), str(case))
            due = _due(case)
            got = _got(r.fake.messages)
            lost, extra = due - Counter(got), Counter(got) - due
            # A message the server refuses for good is lost, never a second one.
            if errors or extra or lost.total() > (post == "refused"):
                wrong.append(f"{case}: {got} {errors}")
            elif case.queued and got[-1] != case.queued:
                wrong.append(f"{case}: out of order {got}")
            errors.clear()
    assert not wrong, f"{len(wrong)} wrong:\n" + "\n".join(wrong[:20])
