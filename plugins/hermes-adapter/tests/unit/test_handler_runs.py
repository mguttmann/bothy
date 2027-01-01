# SPDX-License-Identifier: Apache-2.0
"""Runs through HermesHandler and the SDK loop on the FakeServer (Design notes 5 to 16).

The world of the FakeServer: space Support with channel Allgemein, the agent Lotse (this
adapter), Alex and Sam who trigger, Writer with write only, Robin the owner, the agent Texter.
Hermes is the fake runtime of ``adapter_kit``.
"""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from adapter_kit import FakeRuntime, Rig, captured_logs, card_script, noted, rig
from bothy_sdk.auth import Secret
from bothy_sdk.ids import uuid7
from bothy_sdk.inbox import EntryState
from bothy_sdk.sources import Envelope
from bothy_sdk.testing import fingerprint
from bothy_sdk.testing._patience import eventually
from bothy_sdk.testing.doubles import KEEP
from bothy_sdk.testing.fakeserver import ContextFile, ContextMessage, FakeServer
from bothy_sdk.testing.faults import Fault, HoldGate

import bothy_hermes_adapter
from bothy_hermes_adapter import cards
from bothy_hermes_adapter.defaults import NO_SPLIT_LENGTH
from bothy_hermes_adapter.reports import standalone_send
from bothy_hermes_adapter.runtime import (
    CardKind,
    CardRequest,
    MediaKind,
    ResolvedCredential,
    SessionSwitch,
    TurnOutcome,
    TurnRequest,
    Usage,
)
from bothy_hermes_adapter.threads import thread_action

pytestmark = pytest.mark.anyio

PACKAGE = Path(bothy_hermes_adapter.__file__).resolve().parent


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _ops(r: Rig) -> list[str]:
    return [q.operation_id for q in r.fake.requests]


def _patch_paths(r: Rig, run_id: UUID) -> list[tuple[str, str]]:
    out = []
    for req in r.requests("patchRun"):
        if req.path.endswith(str(run_id)):
            out += [(op["op"], op["path"]) for op in req.json["ops"]]
    return out


def _finish(r: Rig, run_id: UUID) -> dict[str, Any]:
    finishes = [q for q in r.requests("finishRun") if str(run_id) in q.path]
    assert finishes, "no finishRun"
    body: dict[str, Any] = finishes[-1].json
    return body


# ---- happy path, live box, answer and finish ------------------------------------------------


async def test_status_draft_answer_and_finish_order(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        ev = rt.events
        ev.on_status(turn.thread_id, "Searching the files")
        ev.on_draft(turn.thread_id, "Partial")
        ev.on_status(turn.thread_id, "Reading notes")
        ev.on_status(turn.thread_id, None)
        ev.on_usage(turn.thread_id, Usage("anthropic", "model-small", 10, 5, 2, 1, 30))
        ev.on_usage(turn.thread_id, Usage("anthropic", "model-small", 0, 0, 0, 3, 40))
        ev.on_usage(turn.thread_id, Usage("anthropic", "model-large", 1, 1))
        long = "x" * 40
        msg = await ev.on_answer(turn.thread_id, long, str(turn.message_id))
        assert msg is not None
        assert await ev.on_edit(turn.thread_id, msg, "edited " + "y" * 40, False)
        assert not await ev.on_edit(turn.thread_id, "foreign", "nope", True)
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt, max_message_bytes=30) as r:
        r.fake.enable_costs()
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    view = r.fake.run_state(triggered.run_id)
    assert view.state == "completed"
    ops = _ops(r)
    # The answer, its one update, then the end.
    assert ops.index("createMessage") < ops.index("updateMessage") < ops.index("finishRun")
    assert len(r.fake.messages) == 1
    assert len(r.fake.messages[0]["content_md"].encode()) == 30
    assert r.fake.message_updates[0]["body"]["content_md"] == ("edited " + "y" * 40)[:30]
    paths = _patch_paths(r, triggered.run_id)
    adds = [p for op, p in paths if op == "add" and p.startswith("/steps/")]
    assert len(adds) == 2
    # Patches are coalesced per throttle window: the status line was set and cleared.
    assert any(p == "/status_line" for _, p in paths)
    assert ("replace", "/last_text_excerpt") in paths
    body = _finish(r, triggered.run_id)
    assert body["state"] == "completed"
    costs = {c["model"]: c for c in body["costs"]}
    assert costs["model-small"]["tokens_in"] == 10
    assert costs["model-small"]["tokens_cache_read"] == 2
    # FIX-HERMES-CACHE-WRITE-1H: the writes with 1 hour have their own count.
    small = costs["model-small"]
    assert (small["tokens_cache_write"], small["tokens_cache_write_1h"]) == (4, 70)
    assert costs["model-large"]["tokens_out"] == 1
    metrics = body["metrics"]
    assert (metrics["tokens_cache_write"], metrics["tokens_cache_write_1h"]) == (4, 70)
    assert {c["currency"] for c in body["costs"]} == {"USD"}
    assert not any("amount_micros" in c for c in body["costs"])
    assert body["metrics"]["tokens_in"] == 11
    doc = r.fake.run(triggered.run_id)
    steps = list(doc["steps"].values())
    assert all(s["kind"] == "tool_call" for s in steps)
    assert all(s["status"] == "completed" for s in steps)
    assert [s["title"] for s in steps] == ["Searching the files", "Reading notes"]


async def test_a_long_answer_is_one_message_with_its_rest_attached(tmp_path: Path) -> None:
    """M4-47: above ``max_message_bytes`` the answer keeps its head and the rest is one file."""
    text = "\n".join(f"Step {i}: checked" for i in range(30))

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        assert await rt.events.on_answer(turn.thread_id, text, None) is not None
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script), max_message_bytes=120) as r:
        r.fake.uploads.part_size = 64
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    assert r.fake.run_state(triggered.run_id).state == "completed"
    assert len(r.fake.messages) == 1, "never split into several messages"
    body = r.fake.messages[0]
    assert len(body["content_md"].encode()) <= 120
    (upload,) = r.fake.uploads.sessions.values()
    assert upload.name == "answer.txt"
    assert body["attachment_file_ids"] == [str(upload.file_id)]
    assert body["content_md"] + upload.content().decode() == text


def test_hermes_never_splits_an_answer() -> None:
    """M4-47: Hermes hands the whole answer to the adapter; the adapter applies the limit."""
    platform = (PACKAGE / "platform.py").read_text(encoding="utf-8")
    entry = (PACKAGE / "entry.py").read_text(encoding="utf-8")
    assert "splits_long_messages = True" in platform
    assert "MAX_MESSAGE_LENGTH = NO_SPLIT_LENGTH" in platform
    assert "self.MAX_MESSAGE_LENGTH =" not in platform
    assert "max_message_length=NO_SPLIT_LENGTH" in entry
    assert NO_SPLIT_LENGTH >= 2**31 - 1


async def test_tool_events_become_steps(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        ev = rt.events
        ev.on_tool_event(turn.thread_id, "read notes.txt", "call-1", False)
        ev.on_tool_event(turn.thread_id, "list files", None, False)
        ev.on_tool_event(turn.thread_id, "", None, True)
        ev.on_tool_event(turn.thread_id, "", "call-1", True)
        ev.on_tool_event(turn.thread_id, "", "unknown", True)
        await ev.on_answer(turn.thread_id, "Read.", None)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    steps = list(r.fake.run(triggered.run_id)["steps"].values())
    assert sorted(s["title"] for s in steps) == ["list files", "read notes.txt"]
    assert all(s["status"] == "completed" and "finished_at" in s for s in steps)
    assert all(set(s["detail"]) == {"preview"} for s in steps)
    assert len(r.fake.messages) == 1


async def test_failed_turn_and_send_without_run(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_status(turn.thread_id, "Working")
        return TurnOutcome.FAILED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
        assert await r.handler.on_answer(triggered.thread_id, "late", None) is None
        assert await r.handler.on_answer(uuid7(), "elsewhere", None) is None
        assert r.handler.active_run(triggered.thread_id) is None
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "runtime_error")
    steps = list(r.fake.run(triggered.run_id)["steps"].values())
    assert [s["status"] for s in steps if s["kind"] == "tool_call"] == ["failed"]
    assert r.fake.messages == []


async def test_a_run_waiting_for_a_busy_session_covers_nothing_of_it(tmp_path: Path) -> None:
    """While the thread's Hermes session is busy the run waits (FIX-hermes-busy-session).

    What the busy turn does meanwhile has no run: its tools are refused, its answer is not the
    run's, its end is not the run's, a follow-up stays queued. Then the run's own turn runs.
    """
    rt = FakeRuntime(session_gate=asyncio.Event())
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        thread = triggered.thread_id
        await r.until(lambda: rt.waited == [thread])
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "running")
        assert r.handler.tool_allowed(thread) is False
        assert r.handler.active_run(thread) is None
        assert await r.handler.on_answer(thread, "of the busy turn", None) is None
        r.handler.on_turn_ended(thread, failed=True)
        r.handler.on_usage(thread, Usage("anthropic", "fake", 999, 77, 0, 0))
        r.handler.on_model_reply(thread, 0, "the busy turn's answer")
        await r.fake.deliver_followup(triggered.run_id, "and this")
        await r.until(lambda: r.source.envelopes("agent.followup"))
        await r.fake.pass_time(0.5)
        assert rt.turns == []
        assert rt.steered == []
        rt.session_gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("completed", None)
    assert len(rt.turns) == 1
    assert [m["content_md"] for m in r.fake.messages] != []
    assert not [m for m in r.fake.messages if "of the busy turn" in m["content_md"]]
    finish = r.requests("finishRun")[-1].json
    assert all(c.get("tokens_in") != 999 for c in finish.get("costs", []))
    assert finish.get("metrics", {}).get("tokens_in", 0) < 999


async def test_a_mode_change_ends_the_wait_for_a_busy_session(tmp_path: Path) -> None:
    """The abort ends the run at once, interrupts no turn and reports no session (no bind ran)."""
    rt = FakeRuntime(session_gate=asyncio.Event())
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger(session_mode="bind")
        await r.until(lambda: rt.waited)
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "running")
        rt.credential = ResolvedCredential("anthropic", "oauth")
        r.loop.heartbeat()
        await r.until(lambda: r.finished(triggered.run_id))
        assert rt.session_gate is not None
        assert not rt.session_gate.is_set()
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "billing_mode_mismatch")
    assert rt.turns == []
    assert rt.interrupted == []
    assert rt.switches == []
    assert r.requests("reportAgentSession") == []


async def test_a_stop_ends_the_wait_for_a_busy_session(tmp_path: Path) -> None:
    rt = FakeRuntime(session_gate=asyncio.Event())
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: rt.waited)
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "running")
        await r.fake.cancel(triggered.run_id)
        await r.until(lambda: r.finished(triggered.run_id))
    assert r.fake.run_state(triggered.run_id).state == "cancelled"
    assert rt.turns == []


async def test_title_after_first_completed_new_session(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        first = await r.fake.trigger(session_mode="new")
        rt.titles[first.thread_id] = "Lake trip"
        await r.until(lambda: r.finished(first.run_id))
        second = await r.fake.trigger("again", thread_id=first.thread_id, session_mode="resume")
        await r.until(lambda: r.finished(second.run_id))
        guest = await r.fake.trigger("guest")
        rt.titles[guest.thread_id] = "Guest title"
        await r.until(lambda: r.finished(guest.run_id))
        manual = await r.fake.trigger(session_mode="new")
        rt.titles[manual.thread_id] = "Agent title"
        r.fake.set_manual_title(manual.thread_id, "Mine")
        await r.until(lambda: r.finished(manual.run_id))
    assert r.fake.titles == [{"thread_id": str(first.thread_id), "title": "Lake trip"}]
    puts = r.requests("setThreadTitle")
    assert len(puts) == 1
    assert puts[0].headers["if-match"]
    # A manual title is never touched: the adapter reads the thread and stops.
    assert all(str(manual.thread_id) not in q.path for q in puts)


async def test_agent_title_stays_after_the_owners_answer(tmp_path: Path) -> None:
    # The ticket flow (FIX-auto-title-overwrites-agent-title): the agent's thread action puts the
    # status into the title, the owner answers "ja" in the post, and the run's new session would
    # be titled "ja". The automatic title only fills a thread without a meaningful title, so the
    # status title stays.
    rt = FakeRuntime()
    # The thread action runs as a separate process without DPoP, like test_threads.
    async with FakeServer(dpop=False) as fake, rig(tmp_path, runtime=rt, fake=fake) as r:
        extra = {
            "hermes_adapter.server_url": r.fake.base_url,
            "hermes_adapter.instance_id": str(r.fake.instance_id),
            "hermes_adapter.token_file": str(tmp_path / "token"),
        }
        forum = r.fake.add_forum("tickets", None)
        posted = await standalone_send(SimpleNamespace(extra=extra), str(forum), "Probe\nBody")
        assert "error" not in posted, posted
        thread = UUID(posted["message_id"])
        status = await thread_action(extra, "title", str(thread), "[WAITING FOR APPROVAL] Probe")
        assert status["ok"] is True, status
        answer = await r.fake.trigger(
            "ja", channel_id=forum, thread_id=thread, author="robin", session_mode="new"
        )
        rt.titles[thread] = "ja"
        await r.until(lambda: r.finished(answer.run_id))
    assert r.fake.thread(thread)["title"] == "[WAITING FOR APPROVAL] Probe"
    puts = [q for q in r.requests("setThreadTitle") if q.json.get("auto")]
    assert [q.json["title"] for q in puts] == ["ja"]


# ---- intake, start, restart -----------------------------------------------------------------


async def test_ack_after_inbox_before_context(tmp_path: Path) -> None:
    order: list[str] = []
    async with rig(tmp_path) as r:
        inbox_add = r.loop.inbox.add
        settle = r.source.settle

        async def add(entry: Any) -> None:
            await inbox_add(entry)
            order.append("inbox")

        async def settled(seq: int) -> None:
            order.append("ack")
            await settle(seq)

        r.loop.inbox.add = add  # type: ignore[method-assign] # record the order
        r.source.settle = settled  # type: ignore[method-assign] # record the order
        original = r.handler.prepare

        async def prepare(inv: Any, run: Any) -> Any:
            order.append("prepare")
            return await original(inv, run)

        r.handler.prepare = prepare  # type: ignore[method-assign] # record the order
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))

        async def closed() -> bool:
            entries = await r.loop.inbox.for_run(triggered.run_id)
            return bool(entries) and entries[0].state is EntryState.CLOSED

        # The SDK closes the entry after finishRun answered, which may be after the server ended.
        await r.until(closed, "the inbox entry to close")
    assert order[:3] == ["inbox", "ack", "prepare"]
    ops = _ops(r)
    assert ops.index("getRunContext") < ops.index("startRun")
    assert r.runtime.turns
    assert r.runtime.turns[0].run_id == triggered.run_id


async def test_intake_outcomes(tmp_path: Path) -> None:
    # The forged run's only delivery carries the forged token (AG-08): its genuine delivery never
    # reaches the adapter, so no turn can race the refusal.
    forged: dict[UUID, asyncio.Future[Secret]] = {}

    async def rewrite(env: Envelope) -> Any:
        run_id = getattr(getattr(env.event, "payload", None), "run_id", None)
        if env.type != "agent.invocation" or run_id not in forged:
            return KEEP
        return await forged[run_id]

    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt, tamper=rewrite) as r:
        fake = r.fake
        queued = await fake.trigger()
        await r.until(lambda: r.finished(queued.run_id))
        # A forged token on a start event ends the run with the reason of 09 4.5.
        forged_run = fake.world.trigger("forged")
        forged[forged_run.id] = asyncio.get_running_loop().create_future()
        forged[forged_run.id].set_result(fake.forge_token(forged_run.id, "bad_signature"))
        await r.until(lambda: fake.run_state(forged_run.id).state == "failed")
        assert fake.run_state(forged_run.id).state_reason == "invalid_invocation_token"
        assert fake.run_state(forged_run.id).starts == 0
    assert [t.run_id for t in rt.turns] == [queued.run_id]


@pytest.mark.parametrize("kind", ["command", "interaction"])
async def test_prepare_refuses_command_and_interaction(tmp_path: Path, kind: str) -> None:
    from types import SimpleNamespace

    from bothy_hermes_adapter.handler import PrepareRefused

    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        inv = SimpleNamespace(payload=SimpleNamespace(trigger_kind=kind))
        run = SimpleNamespace(run_id=uuid7())
        with pytest.raises(PrepareRefused):
            await r.handler.prepare(inv, run)  # type: ignore[arg-type] # refused before any use
    assert rt.turns == []


async def test_allowlist_absent_fails_the_run(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        r.fake.inject("getAgentTriggerers", Fault.problem("not_found"))
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "adapter_error")
    assert rt.turns == []


@pytest.mark.parametrize(
    ("credential", "token_mode", "reason"),
    [
        (ResolvedCredential("anthropic", "api_key"), "personal", "billing_mode_mismatch"),
        (ResolvedCredential("anthropic", "oauth"), "organization", "billing_mode_mismatch"),
        (ResolvedCredential(None, "unknown"), "organization", "billing_mode_mismatch"),
        (RuntimeError("resolver"), "organization", "billing_mode_mismatch"),
    ],
    ids=["api-key-vs-personal", "oauth-vs-organization", "unknown", "resolver-error"],
)
async def test_actual_mode_unequal_target_starts_nothing(
    tmp_path: Path, credential: Any, token_mode: str, reason: str
) -> None:
    rt = FakeRuntime(credential=credential)
    async with rig(tmp_path, runtime=rt, billing_mode=token_mode) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", reason)
    assert rt.turns == []
    assert r.requests("startRun") == []


async def test_tool_class_above_token_starts_nothing(tmp_path: Path) -> None:
    rt = FakeRuntime(toolsets=frozenset({"terminal"}))
    async with rig(tmp_path, runtime=rt, tool_class="chat") as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "tool_class_mismatch")
    assert rt.turns == []


async def test_start_carries_mode_class_and_evidence(tmp_path: Path) -> None:
    rt = FakeRuntime(toolsets=frozenset({"todo", "clarify"}))
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    body = r.requests("startRun")[0].json
    assert body["billing_mode_used"] == "organization"
    assert body["tool_class_used"] == "chat"
    assert body["billing_evidence"] == {
        "provider": "anthropic",
        "key_type": "api_key",
        "method": "resolved_credentials",
    }


async def test_redelivery_replaces_token_and_starts_once(tmp_path: Path) -> None:
    gate = asyncio.Event()
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        original = r.handler.prepare

        async def slow_prepare(inv: Any, run: Any) -> Any:
            await gate.wait()
            return await original(inv, run)

        r.handler.prepare = slow_prepare  # type: ignore[method-assign] # hold the start
        # The ack is lost with the connection: the server delivers again with a new token.
        r.fake.inject("ack", Fault.disconnect())
        triggered = await r.fake.trigger()

        async def redelivery_stored() -> bool:
            entries = await r.loop.inbox.for_run(triggered.run_id)
            return bool(entries) and entries[0].deliveries >= 2

        # Received is not yet stored: the start reads the token from the inbox, so it waits until
        # the SDK counted the redelivery and kept its newer token (a start with the older one is
        # answered superseded and starts again: two startRun calls).
        await r.until(redelivery_stored, "the redelivery stored in the inbox")
        gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
    starts = r.requests("startRun")
    assert len(starts) == 1
    assert len(rt.turns) == 1
    delivered = [fingerprint(e.token) for e in r.source.envelopes("agent.invocation")]
    assert len(set(delivered)) >= 2
    assert starts[0].json["invocation_token"] == delivered[-1]


async def test_start_answers_expired_then_renewal(tmp_path: Path) -> None:
    gate = asyncio.Event()
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        original = r.handler.prepare

        async def slow_prepare(inv: Any, run: Any) -> Any:
            await gate.wait()
            return await original(inv, run)

        r.handler.prepare = slow_prepare  # type: ignore[method-assign] # hold the start
        triggered = await r.fake.trigger()
        await r.until(lambda: r.loop._runs.get(triggered.run_id) is not None)
        ttl = r.fake.timings["agent.invocation_token_ttl"] + r.fake.timings["auth.clock_leeway"]
        await r.fake.pass_time(ttl + 1)
        gate.set()
        await r.until(lambda: r.finished(triggered.run_id))
    ops = _ops(r)
    assert ops.index("renewInvocationToken") < ops.index("startRun")
    assert r.fake.run_state(triggered.run_id).state == "completed"
    assert len(rt.turns) == 1


async def test_restart_resumes_inbox(tmp_path: Path) -> None:
    from bothy_sdk.testing.fakeserver import FakeServer

    async with FakeServer() as fake:
        gate = asyncio.Event()
        first = FakeRuntime()
        async with rig(tmp_path, runtime=first, fake=fake) as r:

            async def never(inv: Any, run: Any) -> Any:
                await gate.wait()
                raise AssertionError("not reached")

            r.handler.prepare = never  # type: ignore[method-assign] # the process dies here
            triggered = await fake.trigger()
            await r.until(lambda: r.loop._runs.get(triggered.run_id) is not None)
        ttl = fake.timings["agent.invocation_token_ttl"] + fake.timings["auth.clock_leeway"]
        await fake.pass_time(ttl + 1)
        second = FakeRuntime()
        async with rig(tmp_path, runtime=second, fake=fake) as r2:
            await r2.until(lambda: r2.finished(triggered.run_id))
        assert len(second.turns) == 1
        assert first.turns == []
        renewals = [q for q in fake.requests if q.operation_id == "renewInvocationToken"]
        assert len(renewals) == 1
        assert len([q for q in fake.requests if q.operation_id == "startRun"]) == 1


async def test_jti_store_survives_restart(tmp_path: Path) -> None:
    from bothy_sdk.testing.fakeserver import FakeServer

    async with FakeServer() as fake:
        async with rig(tmp_path, fake=fake) as r:
            triggered = await fake.trigger()
            await r.until(lambda: r.finished(triggered.run_id))
            event = next(
                e
                for e in fake.hub.log
                if e.envelope["payload"].get("run_id") == str(triggered.run_id)
            )
            token = r.source.envelopes("agent.invocation")[0].token
        async with rig(tmp_path, fake=fake) as r2:
            assert token is not None
            replay = await fake.deliver_with_token(UUID(event.envelope["id"]), token)
            await r2.until(lambda: any(e.id == replay for e in r2.source.envelopes()))
            await fake.pass_time(0.5)
            assert await r2.loop.inbox.get(replay) is None
        assert len([q for q in fake.requests if q.operation_id == "startRun"]) == 1


async def test_change_of_actual_mode_during_run_aborts(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_status(turn.thread_id, "Working")
        await rt.stop_event(turn.thread_id).wait()
        rt.events.on_status(turn.thread_id, "After the switch")
        return TurnOutcome.CANCELLED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: rt.turns)
        await r.until(lambda: r.requests("patchRun"))
        patches = len(r.requests("patchRun"))
        rt.credential = ResolvedCredential("anthropic", "oauth")
        # The heartbeat reports the last determination and starts the next one, which finds the
        # change and aborts the turn.
        beat = r.loop.heartbeat().to_dict()
        assert beat["reported_billing_mode"] == "organization"
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.loop.heartbeat().to_dict()["reported_billing_mode"] == "personal"
        assert len(r.requests("patchRun")) == patches
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "billing_mode_mismatch")
    assert rt.interrupted == [triggered.thread_id]


class _ThreadedRuntime(FakeRuntime):
    """Records the thread of every credential resolution; ``gate`` holds it (a slow keychain)."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.resolved_on: list[int] = []
        self.gate: threading.Event | None = None

    def resolved_credential(self) -> ResolvedCredential:
        self.resolved_on.append(threading.get_ident())
        if self.gate is not None:
            self.gate.wait(10)
        return super().resolved_credential()


async def test_mode_is_determined_off_the_event_loop(tmp_path: Path) -> None:
    """#1163: Hermes' credential resolution never runs on the gateway's loop (09 17.8)."""
    rt = _ThreadedRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
        for _ in range(3):
            r.loop.heartbeat()
        await r.until(lambda: len(rt.resolved_on) >= 4)
    assert rt.resolved_on
    assert threading.get_ident() not in rt.resolved_on
    assert r.fake.run_state(triggered.run_id).state == "completed"


async def test_intake_sees_a_credential_changed_since_the_last_heartbeat(tmp_path: Path) -> None:
    """#1163: the determination runs again before intake, so a switch takes effect at once."""
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt, billing_mode="personal") as r:
        rt.credential = ResolvedCredential("anthropic", "oauth")
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    assert r.fake.run_state(triggered.run_id).state == "completed"
    assert r.requests("startRun")[0].json["billing_mode_used"] == "personal"


async def test_a_hanging_determination_fails_closed_after_its_deadline(tmp_path: Path) -> None:
    """#1163: past hermes_adapter.mode_check_timeout the mode is unknown, the loop goes on."""
    rt = _ThreadedRuntime()
    async with rig(tmp_path, runtime=rt, mode_check_timeout=0.2) as r:
        gate = rt.gate = threading.Event()
        try:
            with captured_logs() as logs:
                triggered = await r.fake.trigger()
                await r.until(lambda: r.finished(triggered.run_id))
            beat = r.loop.heartbeat().to_dict()
        finally:
            gate.set()
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("failed", "billing_mode_mismatch")
    assert "mode not determined within hermes_adapter.mode_check_timeout" in logs.text()
    assert beat["state"] == "degraded"
    assert "billing_evidence_unknown" in beat["details"]["degraded_reasons"]
    assert r.requests("startRun") == []


# ---- follow-ups, cards, stop ----------------------------------------------------------------


async def test_followup_steer_queue_and_waiting_input(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        await rt.stop_event(turn.thread_id).wait()
        await rt.events.on_answer(turn.thread_id, "Done.", None)
        return TurnOutcome.COMPLETED

    for mode in ("steer", "queue"):
        rt = FakeRuntime(script=script)
        async with rig(tmp_path / mode, runtime=rt, busy_mode=mode) as r:
            triggered = await r.fake.trigger()
            await r.until(lambda: rt.turns)
            message = await r.fake.deliver_followup(triggered.run_id, "one more thing")
            if mode == "steer":
                await r.until(lambda: rt.steered)
                assert rt.steered == [(triggered.thread_id, noted("one more thing"), message)]
            else:
                await r.until(lambda: r.source.envelopes("agent.followup"))
                await r.fake.pass_time(0.5)
                assert rt.steered == []
            rt.stop_event(triggered.thread_id).set()
            await r.until(lambda: r.finished(triggered.run_id))
            states = [
                op["value"]
                for q in r.requests("patchRun")
                for op in q.json["ops"]
                if op["path"].startswith("/followups/")
            ]
            assert states == (["delivered", "absorbed"] if mode == "steer" else [])
            assert r.handler.capabilities()["followups"] == mode


async def test_followup_answers_a_waiting_card(tmp_path: Path) -> None:
    question = CardRequest(CardKind.CLARIFY, "c1", "Which file?\nPick one.", ("a.txt", "b.txt"))
    for mode in ("steer", "queue"):
        rt = FakeRuntime(script=card_script(question))
        async with rig(tmp_path / mode, runtime=rt, busy_mode=mode) as r:
            triggered = await r.fake.trigger()
            await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
            await r.fake.deliver_followup(triggered.run_id, "b.txt please")
            await r.until(lambda: r.finished(triggered.run_id))
            assert r.fake.run_state(triggered.run_id).state == "completed"
            assert rt.answered == ["b.txt please"]
            assert rt.steered == []
            assert len(r.requests("resumeRun")) == 1
            disabled = list(r.requests("updateComponent"))
            assert len(disabled) == 2
            assert all(q.json == {"state": "disabled"} for q in disabled)


async def test_cards_and_interactions(tmp_path: Path) -> None:
    requests = [
        CardRequest(CardKind.CLARIFY, "c1", "Which one?", ("Red", "Blue")),
        CardRequest(CardKind.APPROVAL, "a1", "Run rm?", ("once", "session", "always", "deny"), "k"),
        CardRequest(CardKind.SLASH_CONFIRM, "f1", "Reload?", (), "k", "/reload"),
    ]
    picks = ["cl:c1:1", "appr:a1:session", "sc:always:f1"]
    for request, pick in zip(requests, picks, strict=True):
        rt = FakeRuntime(script=card_script(request))
        async with rig(tmp_path / request.hermes_id, runtime=rt) as r:
            triggered = await r.fake.trigger()
            await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
            card = r.fake.messages[0]
            assert card["kind"] == "card"
            comps = {c["custom_id"]: c for c in card["components"]}
            assert all(c["single_use"] is True for c in comps.values())
            await r.fake.click(triggered.run_id, pick)
            await r.until(lambda: r.finished(triggered.run_id))
            assert r.fake.run_state(triggered.run_id).state == "completed"
            assert len(rt.resolved) == 1
            responds = r.requests("respondToInteraction")
            assert len(responds) == 1
            assert responds[0].json["state"] == "acknowledged"
            assert r.requests("updateComponent") == []
        if request.kind is CardKind.CLARIFY:
            assert list(comps) == ["cl:c1:0", "cl:c1:1"]
            assert all(c["restricted_to"] == "run_starter" for c in comps.values())
            assert rt.resolved == [("cl:c1:1", "Blue")]
        elif request.kind is CardKind.APPROVAL:
            assert list(comps) == [
                "appr:a1:once",
                "appr:a1:session",
                "appr:a1:always",
                "appr:a1:deny",
            ]
            assert comps["appr:a1:always"]["restricted_to"] == "owner"
            assert comps["appr:a1:deny"].get("required_capability") is None
            assert comps["appr:a1:once"]["required_capability"] == "approve_actions"
        else:
            assert list(comps) == ["sc:once:f1", "sc:always:f1", "sc:cancel:f1"]
            assert comps["sc:always:f1"]["restricted_to"] == "owner"
            assert comps["sc:once:f1"]["restricted_to"] == "run_starter"


@pytest.mark.parametrize("answer", ["click", "text"])
async def test_an_answered_card_ends_the_run_with_usage_costs_and_title(
    tmp_path: Path, answer: str
) -> None:
    """The run of an answered card ends through its own ``execute`` (AUD-HA1/1).

    The SDK ends a resumed run ``completed`` without metrics and costs as soon as the handler of
    the answer returns; it must not return before the run's own end went out.
    """
    question = CardRequest(CardKind.CLARIFY, "c1", "Which file?", ("a.txt", "b.txt"))
    asks = card_script(question)

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_usage(turn.thread_id, Usage("anthropic", "model-small", 11, 7))
        rt.titles[turn.thread_id] = "The chosen file"
        return await asks(turn, rt)

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        r.fake.enable_costs()
        triggered = await r.fake.trigger("Which file do you mean?", session_mode="new")
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        if answer == "click":
            await r.fake.click(triggered.run_id, "cl:c1:1")
        else:
            await r.fake.deliver_followup(triggered.run_id, "b.txt please")
        await r.until(lambda: r.finished(triggered.run_id))
        await r.fake.pass_time(0.5)
    finishes = [q.json for q in r.requests("finishRun") if str(triggered.run_id) in q.path]
    assert [f["state"] for f in finishes] == ["completed"]
    assert finishes[0]["metrics"]["tokens_in"] == 11
    assert [(c["model"], c["tokens_out"]) for c in finishes[0]["costs"]] == [("model-small", 7)]
    assert r.fake.titles == [{"thread_id": str(triggered.thread_id), "title": "The chosen file"}]


async def test_redelivered_interaction_resolves_nothing(tmp_path: Path) -> None:
    request = CardRequest(CardKind.CLARIFY, "c9", "Which one?", ("Red", "Blue"))
    rt = FakeRuntime(script=card_script(request))
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        assert await r.fake.click(triggered.run_id, "cl:c9:0") is not None
        assert await r.fake.click(triggered.run_id, "cl:c9:1", author="sam") is None
        await r.until(lambda: r.finished(triggered.run_id))
        await r.fake.redeliver()
        await r.fake.pass_time(0.5)
    assert rt.resolved == [("cl:c9:0", "Red")]
    assert len(r.requests("resumeRun")) == 1


async def test_drafts_then_the_answer_give_one_message_and_patch_only_their_run(
    tmp_path: Path,
) -> None:
    """D-HERMES-MAIN-5: Hermes streams cumulative drafts, then sends the whole answer once."""
    answer = "The trip to the lake is planned for Saturday morning."

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        # Both runs are Hermes turns (``pre_llm_call``); the quiet one answers silently.
        rt.events.on_turn_started(turn.thread_id)
        if "draft" in turn.user_text:
            rt.events.on_draft(turn.thread_id, answer[:8])
            rt.events.on_draft(turn.thread_id, answer[:30])
            await rt.events.on_answer(turn.thread_id, answer, str(turn.message_id))
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        quiet = await r.fake.trigger("Hello @Lotse, quiet")
        await r.until(lambda: r.finished(quiet.run_id))
        drafted = await r.fake.trigger("Hello @Lotse, draft")
        await r.until(lambda: r.finished(drafted.run_id))
    assert r.fake.run_state(drafted.run_id).state == "completed"
    assert [m["content_md"] for m in r.fake.messages] == [answer]
    assert _ops(r).count("createMessage") == 1
    assert ("replace", "/last_text_excerpt") in _patch_paths(r, drafted.run_id)
    assert not any(p == "/last_text_excerpt" for _, p in _patch_paths(r, quiet.run_id))


async def test_interim_text_is_a_draft_and_only_the_answer_a_message(tmp_path: Path) -> None:
    """D-ADAPTER-INTERIM-1: text while the loop goes on, or marked interim, is no message."""
    interim = "Now I remove the leftover line and run the tests."
    answer = "The tests pass."
    seen: list[tuple[str, bool]] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread = turn.thread_id
        events = rt.events
        events.on_turn_started(thread)
        # Before any model reply a send is no progress: after a request that fails the gateway
        # sends its error text as the answer.
        seen.append(("before a reply", events.on_interim(thread, interim, marked=False)))
        events.on_model_reply(thread, 2, f"{interim}\n")
        seen.append(("after tool calls", events.on_interim(thread, interim, marked=False)))
        # After the tool round the next request failed: its error text is no model reply.
        seen.append(("an error text", events.on_interim(thread, "Request refused.", marked=False)))
        events.on_model_reply(thread, 0, answer)
        # Marked (a heartbeat, a notice) even after the last reply. The patcher is throttled, so
        # only the last draft of the burst is sure to reach the run.
        seen.append(
            ("marked after the last reply", events.on_interim(thread, interim, marked=True))
        )
        seen.append(("the answer", events.on_interim(thread, answer, marked=False)))
        await events.on_answer(thread, answer, str(turn.message_id))
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await r.until(lambda: r.finished(triggered.run_id))
    assert seen == [
        ("before a reply", False),
        ("after tool calls", True),
        ("an error text", False),
        ("marked after the last reply", True),
        ("the answer", False),
    ]
    assert [m["content_md"] for m in r.fake.messages] == [answer]
    excerpts = [
        op["value"]
        for q in r.requests("patchRun")
        if q.path.endswith(str(triggered.run_id))
        for op in q.json["ops"]
        if op["path"] == "/last_text_excerpt"
    ]
    assert interim in excerpts


async def test_a_late_send_of_interim_text_is_no_message(tmp_path: Path) -> None:
    """D-ADAPTER-INTERIM-3: Hermes sends from a queue of its own, so the text in front of a tool
    call may come after the next reply or after the loop ended; the next Hermes turn starts anew."""
    interim = "Now I remove the leftover line and run the tests."
    answer = "Now I remove the leftover line and run the tests. They pass."
    error = "The provider refused the request."
    seen: list[tuple[str, bool]] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread = turn.thread_id
        events = rt.events

        def send(name: str, text: str) -> None:
            seen.append((name, events.on_interim(thread, text, marked=False)))

        events.on_turn_started(thread)
        events.on_model_reply(thread, 1, f"{interim}\n")
        events.on_model_reply(thread, 1, "And now the docs.")
        send("after the next tool call", interim)
        events.on_model_reply(thread, 0, answer)
        send("after the last reply", interim)
        events.on_turn_ended(thread)
        send("the answer after the end", answer)
        events.on_turn_started(thread)
        send("in the next turn", interim)
        events.on_model_reply(thread, 1, interim)
        events.on_turn_ended(thread, failed=True)
        send("after a failed request", interim)
        send("a part after the end", "Now")
        send("the error text", error)
        events.on_turn_started(thread)
        events.on_model_reply(thread, 1, interim)
        events.on_model_reply(thread, 0, "")
        send("after an empty reply while Hermes may go on", interim)
        events.on_turn_ended(thread)
        send("in place of an empty last reply", interim)
        await events.on_answer(thread, answer, str(turn.message_id))
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await r.until(lambda: r.finished(triggered.run_id))
    assert seen == [
        ("after the next tool call", True),
        ("after the last reply", True),
        ("the answer after the end", False),
        ("in the next turn", False),
        ("after a failed request", True),
        ("a part after the end", False),
        ("the error text", False),
        ("after an empty reply while Hermes may go on", True),
        ("in place of an empty last reply", False),
    ]
    assert [m["content_md"] for m in r.fake.messages] == [answer]


async def test_the_text_hermes_ends_its_turn_with_arrives_once(tmp_path: Path) -> None:
    """D-ADAPTER-INTERIM-3: a text taken as progress is posted when Hermes ends the turn with it,
    whether Hermes sends it again, sends it twice, or counts it as delivered."""
    beside, answer = "The build is at step three.", "The build passed."

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        sends = {"never": 0, "again": 1, "twice": 2, "with a footer": 1, "marker": 0}
        way = next(w for w in sends if turn.user_text.endswith(w))
        events.on_turn_started(thread)
        events.on_model_reply(thread, 1, beside)
        assert events.on_interim(thread, beside, marked=False)
        events.on_model_reply(thread, 0, "NO_REPLY")
        assert events.on_interim(thread, beside, marked=False)  # late, the turn's end is open
        events.on_final_text(thread, "" if way == "marker" else beside)
        events.on_turn_ended(thread)
        text = f"{beside}\n\nmodel x" if way == "with a footer" else beside
        for _ in range(sends[way]):
            assert not events.on_interim(thread, text, marked=False)
            # Streamed, Hermes puts an empty line in front of a text after a tool call.
            assert await events.on_answer(thread, f"\n\n{text}", str(turn.message_id))
        if way == "marker":
            await events.on_answer(thread, answer, str(turn.message_id))
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        for way, wanted in {
            "never": beside,
            "again": beside,
            "twice": beside,
            "with a footer": f"{beside}\n\nmodel x",
            "marker": answer,
        }.items():
            r.fake.messages.clear()
            triggered = await r.fake.trigger(f"Hello @Lotse, {way}")
            await r.until(lambda run=triggered.run_id: r.finished(run))
            assert [m["content_md"] for m in r.fake.messages] == [wanted], way


# What the person has when Hermes sends nothing or something else for the final text it named.
_NET = {
    "never": ["The build passed."],
    "sent": ["The build passed."],
    "edited": ["The picture of the build."],
    "before": ["The build passed."],
    "part of an earlier one": ["The build passed. Now the docs.", "The build passed."],
    "to an older question": ["The build passed.", "The build passed."],
    "by the message tool": ["The build passed."],
    "a file": ["The picture of the build."],
    "failed": [],
}


@pytest.mark.parametrize("way", list(_NET))
async def test_a_final_text_hermes_never_sent_is_posted_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, way: str
) -> None:
    """The safety net of D-ADAPTER-INTERIM-3: a run never ends ``completed`` without the text
    Hermes named, and never has it twice. The warning tells of a message, never of an attempt."""
    final, other = "The build passed.", "The picture of the build."
    path = tmp_path / "build.png"
    path.write_bytes(b"made up")

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        events.on_turn_started(thread)
        events.on_model_reply(thread, 0, final)
        if way in ("before", "part of an earlier one", "to an older question"):
            assert await events.on_answer(thread, _NET[way][0], None)
        if way == "to an older question":
            events.on_followup_read(thread)
            events.on_model_reply(thread, 1, "")
        if way == "by the message tool":
            await events.on_message(thread, final)
        events.on_final_text(thread, final)
        events.on_turn_ended(thread)
        if way in ("sent", "edited"):  # Hermes may change the text, or take a picture out of it
            assert await events.on_answer(thread, final if way == "sent" else other, None)
        if way == "a file":
            sent = await events.on_file(thread, str(path), MediaKind.IMAGE, other, None)
            assert sent.message_id is not None
        return TurnOutcome.FAILED if way == "failed" else TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    assert [m["content_md"] for m in r.fake.messages] == _NET[way]
    posted = way in ("never", "part of an earlier one", "to an older question")
    assert ("code=final_not_sent" in caplog.text) is posted


async def test_a_notice_of_the_gateway_answers_no_followup(tmp_path: Path) -> None:
    """Only the reply to a person who waits lets the tools run again (D-HAF-6)."""
    due: list[bool] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        events.on_turn_started(thread)
        events.on_followup_read(thread)
        events.on_model_reply(thread, 1, "")
        assert await events.on_answer(thread, "The session was compacted.", None)
        due.append(events.answer_due(thread))
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    assert due == [True]


async def test_an_answer_sent_again_waits_for_the_first_post(tmp_path: Path) -> None:
    """The server refuses the first one later, so the person does not have it."""
    gate = HoldGate()

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        answers = [rt.events.on_answer(turn.thread_id, t, None) for t in ("One.", "Two.", "Two.")]
        sends = asyncio.gather(*answers)
        await gate.reached.wait()
        gate.open()
        await sends
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        r.fake.inject("createMessage", Fault.hold(gate))
        r.fake.inject("createMessage", Fault.problem("validation_failed"))
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    assert [m["content_md"] for m in r.fake.messages if m["run_id"]] == ["One.", "Two."]


async def test_an_answer_behind_a_slow_one_is_not_sent_after_a_cancel(tmp_path: Path) -> None:
    gate, keys = HoldGate(), list[str | None]()

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        answers = [rt.events.on_answer(turn.thread_id, t, None) for t in ("One.", "Two.")]
        both = asyncio.gather(*answers)
        await rt.stop_event(turn.thread_id).wait()
        gate.open()
        keys.extend(await both)
        return TurnOutcome.CANCELLED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        r.fake.inject("createMessage", Fault.hold(gate))
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(gate.reached.is_set)
        await r.fake.cancel(triggered.run_id)
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: len(keys) == 2, "both sends")
    assert keys[1] is None
    assert len(r.requests("createMessage")) == 1


async def _away(r: Rig, *, sent: int = 0) -> None:
    """The server takes no message until the client gave up on one three times."""
    r.fake.inject("createMessage", Fault.proxy_error(503), times=10_000)
    tries = sent + 3 * r.fake.sdk_settings.retry_max_attempts

    def gave_up() -> bool:
        ended = any(run.state == "completed" for run in r.fake.world.runs.values())
        return ended or len(r.requests("createMessage")) >= tries

    await r.until(gave_up, "the tries of the run")


async def _done(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
    """A Hermes turn with an answer."""
    rt.events.on_turn_started(turn.thread_id)
    rt.events.on_model_reply(turn.thread_id, 0, "Done.")
    assert await rt.events.on_answer(turn.thread_id, "Done.", None)
    rt.events.on_turn_ended(turn.thread_id)
    return TurnOutcome.COMPLETED


@pytest.mark.parametrize("queued", [False, True], ids=["alone", "silent-next-turn"])
async def test_the_run_waits_until_the_server_takes_its_answer(
    tmp_path: Path, queued: bool
) -> None:
    """The server refuses a message of an ended run, also one of an earlier Hermes turn."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        await _done(turn, rt)
        if queued:
            rt.events.on_turn_started(turn.thread_id)
            rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await _away(r)
        follow = await r.fake.deliver_followup(triggered.run_id, "How far?")
        r.fake._faults.clear()
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        assert [m["content_md"] for m in r.fake.messages if m.get("run_id")] == ["Done."]
        # No turn takes a text any more: it stays queued for the follow-on run.
        assert not r.runtime.steered
        ops = [op for q in r.requests("patchRun") for op in q.json["ops"]]
        assert not any(str(follow) in op["path"] for op in ops)


@pytest.mark.parametrize("who", ["person", "person-after-a-card", "gateway"])
async def test_a_run_that_waits_for_its_answer_can_be_stopped(
    tmp_path: Path, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks = card_script(CardRequest(CardKind.CLARIFY, "c1", "Which file?", choices=("a.txt",)))

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        if who != "person-after-a-card" or len(rt.turns) > 1:
            return await _done(turn, rt)
        rt.events.on_turn_started(turn.thread_id)
        return await asks(turn, rt)

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        sent = 0
        if who == "person-after-a-card":  # now another task of the SDK holds the run
            await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
            sent = len(r.requests("createMessage"))
            r.fake.inject("createMessage", Fault.proxy_error(503), times=10_000)
            await r.fake.click(triggered.run_id, "cl:c1:0")
        await _away(r, sent=sent)
        assert r.fake.run_state(triggered.run_id).state == "running"
        if who != "gateway":

            async def slow(_: UUID) -> None:
                await r.fake.clock.sleep(5)  # longer than the run waits between two tries

            monkeypatch.setattr(r.runtime, "interrupt", slow)
            await r.fake.cancel(triggered.run_id)
            await r.until(lambda: r.finished(triggered.run_id))
            assert r.fake.run_state(triggered.run_id).state == "cancelled"
            r.fake._faults.clear()
            again = await r.fake.trigger("Go on.", thread_id=triggered.thread_id)
            await r.until(lambda: r.finished(again.run_id))
            got = [m["run_id"] for m in r.fake.messages if m["content_md"] == "Done."]
            assert got == [str(again.run_id)]
        else:
            before = r.fake.clock.monotonic()
            with captured_logs() as logs:
                await r.loop.stop()
                await r.until(lambda: not r.handler.open_runs(), "the end of the work")
            assert r.fake.clock.monotonic() - before < 2
            # The outbox still has the answer, so it is not given up.
            assert "did not get an answer" not in logs.text()


async def test_an_answer_the_server_refuses_in_the_end_makes_the_run_fail(tmp_path: Path) -> None:
    """The person has nothing of it, so the run does not say that all is well."""
    async with rig(tmp_path, runtime=FakeRuntime(script=_done)) as r:
        with captured_logs() as logs:
            triggered = await r.fake.trigger("Hello @Lotse, fix it")
            await _away(r)
            r.fake._faults.clear()
            r.fake.inject("createMessage", Fault.problem("validation_failed"))
            await r.until(lambda: r.finished(triggered.run_id))
            await r.until(lambda: not r.handler.open_runs())
        assert r.fake.run_state(triggered.run_id).state == "failed"
        assert not [m for m in r.fake.messages if m.get("run_id")]
    assert _warned(logs) == [
        f"run {triggered.run_id}: the person did not get an answer code=validation_failed"
    ]


def _warned(logs: Any) -> list[str]:
    return [line for line in logs.text().splitlines() if "did not get an answer" in line]


@pytest.mark.parametrize("answers", [1, 2])
@pytest.mark.parametrize("code", ["forbidden", "feature_disabled"])
async def test_a_server_that_says_no_ends_the_run_at_once(
    tmp_path: Path, code: str, answers: int
) -> None:
    """The outbox keeps the entry after a 403, but nobody waits for the server to change that."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        for n in range(answers):
            rt.events.on_turn_started(turn.thread_id)
            rt.events.on_model_reply(turn.thread_id, 0, f"Answer {n}.")
            await rt.events.on_answer(turn.thread_id, f"Answer {n}.", None)
            rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        r.fake.inject("createMessage", Fault.problem(code), times=10_000)
        with captured_logs() as logs:
            before = r.fake.clock.monotonic()
            triggered = await r.fake.trigger("Hello @Lotse, fix it")
            await r.until(lambda: r.finished(triggered.run_id))
            assert r.fake.clock.monotonic() - before < 5
            await r.until(lambda: not r.handler.open_runs())
        assert r.fake.run_state(triggered.run_id).state == "failed"
    assert _warned(logs) == [
        f"run {triggered.run_id}: the person did not get an answer code={code}"
    ]


@pytest.mark.parametrize("first", ["unauthenticated", "disconnect", "forbidden"])
async def test_the_run_waits_for_a_server_that_did_not_say_no(tmp_path: Path, first: str) -> None:
    """Also when the server is away now and said no only before that."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        if first != "forbidden":
            return await _done(turn, rt)
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_model_reply(turn.thread_id, 1, "")
        await rt.events.on_message(turn.thread_id, "Done.")
        rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    no_login = first == "unauthenticated"
    away = Fault.problem(first) if no_login else Fault.disconnect()
    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        if first == "forbidden":
            r.fake.inject("createMessage", Fault.problem("forbidden"))
        r.fake.inject("createMessage", away, times=10_000)
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await r.until(lambda: r.requests("createMessage"))
        back = r.fake.clock.monotonic() + 20
        await r.until(lambda: r.fake.clock.monotonic() >= back)
        assert r.fake.run_state(triggered.run_id).state == "running"
        r.fake._faults.clear()
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        assert [m["content_md"] for m in r.fake.messages if m.get("run_id")] == ["Done."]


@pytest.mark.parametrize("end", ["back", "gateway", "person"])
async def test_the_tries_get_rarer_while_the_server_is_away(tmp_path: Path, end: str) -> None:
    """Up to one in about 30 s; a stop does not wait for the next one."""
    async with rig(tmp_path, runtime=FakeRuntime(script=_done)) as r:
        now, attempts = r.fake.clock.monotonic, r.fake.sdk_settings.retry_max_attempts
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await _away(r)
        # The wait in a task that no stop cancels, as after a card: it has to end by itself.
        turn = r.handler._turns[triggered.thread_id]
        wait = asyncio.ensure_future(r.handler._said_out(turn, last=True))

        async def tries(seconds: float) -> float:
            sent, until = len(r.requests("createMessage")), now() + seconds
            await eventually(lambda: now() >= until, "time", step=lambda: r.fake.pass_time(0.5))
            return (len(r.requests("createMessage")) - sent) / attempts

        assert await tries(10) >= 2  # soon after a short outage
        await tries(60)
        assert 3 <= await tries(150) <= 15  # of both waits and the outbox itself
        before = now()
        if end == "back":
            r.fake._faults.clear()
            await r.until(lambda: r.finished(triggered.run_id))
            assert now() - before < 32
            assert r.fake.run_state(triggered.run_id).state == "completed"
        elif end == "person":
            await r.fake.cancel(triggered.run_id)
            await r.until(lambda: r.finished(triggered.run_id))
            await r.until(wait.done, "the end of the wait")
            assert now() - before < 4
            assert not wait.result()
        else:
            await r.loop.stop()
            await r.until(lambda: not r.handler.open_runs(), "the end of the work")
            assert now() - before < 2
        wait.cancel()


@pytest.mark.parametrize("when", ["at once", "in the wait"])
async def test_a_refused_message_of_the_tool_is_no_missing_answer(
    tmp_path: Path, when: str
) -> None:
    """The model heard of it and answered; the final answer arrived."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_model_reply(turn.thread_id, 1, "")
        await rt.events.on_message(turn.thread_id, "I look into it.")
        rt.events.on_model_reply(turn.thread_id, 0, "Done.")
        await rt.events.on_answer(turn.thread_id, "Done.", None)
        rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        with captured_logs() as logs:
            if when == "at once":
                r.fake.inject("createMessage", Fault.problem("validation_failed"))
            triggered = await r.fake.trigger("Hello @Lotse, fix it")
            if when == "in the wait":
                await _away(r)
                r.fake._faults.clear()
                r.fake.inject("createMessage", Fault.problem("validation_failed"))
            await r.until(lambda: r.finished(triggered.run_id))
            await r.until(lambda: not r.handler.open_runs())
        assert r.fake.run_state(triggered.run_id).state == "completed"
        assert [m["content_md"] for m in r.fake.messages if m.get("run_id")] == ["Done."]
    assert not _warned(logs)


@pytest.mark.parametrize("queued", [False, True], ids=["alone", "silent-next-turn"])
@pytest.mark.parametrize("again", [False, True], ids=["refused", "sent-again"])
async def test_the_warning_of_a_refused_answer(tmp_path: Path, again: bool, queued: bool) -> None:
    """It survives a silent Hermes turn, and does not come when the same text arrived later."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_turn_started(turn.thread_id)
        rt.events.on_model_reply(turn.thread_id, 0, "Done.")
        assert await rt.events.on_answer(turn.thread_id, "Done.", None) is None
        if again:
            assert await rt.events.on_answer(turn.thread_id, "Done.", None)
        rt.events.on_turn_ended(turn.thread_id)
        if queued:
            rt.events.on_turn_started(turn.thread_id)
            rt.events.on_turn_ended(turn.thread_id)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        r.fake.inject("createMessage", Fault.problem("validation_failed"))
        with captured_logs() as logs:
            triggered = await r.fake.trigger("Hello @Lotse, fix it")
            await r.until(lambda: r.finished(triggered.run_id))
            await r.until(lambda: not r.handler.open_runs())
    assert len(_warned(logs)) == (not again)


async def test_a_withheld_final_text_is_posted_before_the_next_hermes_turn(tmp_path: Path) -> None:
    """Hermes runs a queued message in the same processing: the first turn's text is not lost, and
    the same words of the next turn are an answer of their own (D-ADAPTER-INTERIM-3)."""

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        for _ in range(2):
            events.on_turn_started(thread)
            events.on_model_reply(thread, 1, "Done.")
            assert events.on_interim(thread, "Done.", marked=False)
            events.on_model_reply(thread, 0, "")
            events.on_final_text(thread, "Done.")
            events.on_turn_ended(thread)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, fix it")
        await r.until(lambda: r.finished(triggered.run_id))
    assert [m["content_md"] for m in r.fake.messages] == ["Done.", "Done."]


async def test_a_short_final_text_survives_an_earlier_answer_and_a_file(tmp_path: Path) -> None:
    """Hermes counts the streamed text as delivered and sends only its file: the words inside an
    answer from before the text was named are not that text (D-ADAPTER-INTERIM-3)."""
    path = tmp_path / "build.png"
    path.write_bytes(b"made up")

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        events.on_turn_started(thread)
        events.on_model_reply(thread, 0, "The build is OK so far.")
        assert await events.on_answer(thread, "The build is OK so far.", None)
        events.on_model_reply(thread, 1, "OK")
        assert events.on_interim(thread, "OK", marked=False)
        events.on_model_reply(thread, 0, "NO_REPLY")
        events.on_final_text(thread, "OK")
        events.on_turn_ended(thread)
        assert (await events.on_file(thread, str(path), MediaKind.IMAGE, None, None)).message_id
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    assert [m["content_md"] for m in r.fake.messages] == ["The build is OK so far.", "", "OK"]


@pytest.mark.parametrize("before", ["sent", "withheld", "failed"])
async def test_a_hermes_turn_starts_without_the_texts_of_the_one_before(
    tmp_path: Path, before: str
) -> None:
    """D-ADAPTER-INTERIM-3: what the last turn sent or withheld decides nothing in the next one,
    and a failed turn ends with none of its texts, whatever its last reply was."""
    text, other = "The build passed.", "See the picture."

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        thread, events = turn.thread_id, rt.events
        events.on_turn_started(thread)
        if before == "sent":
            events.on_model_reply(thread, 0, text)
            events.on_final_text(thread, text)
            events.on_turn_ended(thread)
            assert await events.on_answer(thread, text, None)
        else:
            events.on_model_reply(thread, 1, text)
            assert events.on_interim(thread, text, marked=False)
            events.on_model_reply(thread, 0, "")
            events.on_turn_ended(thread, failed=before == "failed")
        if before == "failed":
            assert events.on_interim(thread, text, marked=False)  # late, in front of the error
            assert await events.on_answer(thread, other, None)
            return TurnOutcome.COMPLETED
        events.on_turn_started(thread)
        if before == "sent":
            events.on_model_reply(thread, 1, text)
            assert events.on_interim(thread, text, marked=False)
            events.on_model_reply(thread, 0, "")
        else:
            events.on_model_reply(thread, 0, text)
        events.on_final_text(thread, text)
        events.on_turn_ended(thread)
        if before == "withheld":  # Hermes changed the answer
            assert await events.on_answer(thread, other, None)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger("Hello @Lotse, watch the build")
        await r.until(lambda: r.finished(triggered.run_id))
    wanted = [text, text] if before == "sent" else [other]
    assert [m["content_md"] for m in r.fake.messages] == wanted


async def test_interim_text_without_a_run_is_not_shown(tmp_path: Path) -> None:
    """Marked interim text of a thread without a run is still no answer; unmarked text is not
    interim there (it stays a report, 09 14)."""
    async with rig(tmp_path) as r:
        thread = uuid4()
        assert r.handler.on_interim(thread, "Working", marked=True) is True
        assert r.handler.on_interim(thread, "A report.", marked=False) is False
    assert not r.requests("patchRun")


async def test_cancel_interrupts_and_drops_later_callbacks(tmp_path: Path) -> None:
    late: list[Any] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_status(turn.thread_id, "Working")
        await rt.stop_event(turn.thread_id).wait()
        rt.events.on_status(turn.thread_id, "late status")
        rt.events.on_draft(turn.thread_id, "late draft")
        late.append(await rt.events.on_answer(turn.thread_id, "late answer", None))
        return TurnOutcome.CANCELLED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: rt.turns)
        await r.until(lambda: r.requests("patchRun"))
        patches = len(r.requests("patchRun"))
        await r.fake.cancel(triggered.run_id)
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: late)
        await r.fake.pass_time(1)
        assert len(r.requests("patchRun")) == patches
        # A cancel of a run still in the inbox: no turn starts.
        gate = asyncio.Event()
        original = r.handler.prepare

        async def slow(inv: Any, run: Any) -> Any:
            await gate.wait()
            return await original(inv, run)

        r.handler.prepare = slow  # type: ignore[method-assign] # keep the run in the inbox
        queued = await r.fake.trigger("second")
        await r.until(lambda: r.loop._runs.get(queued.run_id) is not None)
        await r.fake.cancel(queued.run_id)
        gate.set()
        await r.fake.pass_time(0.5)
    view = r.fake.run_state(triggered.run_id)
    assert (view.state, view.state_reason) == ("cancelled", "user_cancelled")
    assert rt.interrupted == [triggered.thread_id]
    assert late == [None]
    assert r.fake.messages == []
    assert len(rt.turns) == 1
    assert r.fake.run_state(queued.run_id).state == "cancelled"


# ---- sessions ---------------------------------------------------------------------------------


async def test_session_modes(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        fake = r.fake
        # new without agent_session: the turn creates the session, one report with started.
        first = await fake.trigger(session_mode="new")
        await r.until(lambda: r.finished(first.run_id))
        reports = fake.session_reports(first.thread_id)
        assert reports == [{"external_session_ref": "sess-1", "started": True}]
        report_requests = list(r.requests("reportAgentSession"))
        assert "if-match" not in report_requests[-1].headers
        # new with agent_session (a reset): Hermes switches, report with If-Match.
        fake.start_session(first.thread_id, "sess-old", started=False)
        reset = await fake.trigger("reset", thread_id=first.thread_id, session_mode="new")
        await r.until(lambda: r.finished(reset.run_id))
        assert rt.switches[-1] == (first.thread_id, "new", None)
        assert "if-match" in r.requests("reportAgentSession")[-1].headers
        # resume with a different Hermes session: bind to the server's reference.
        rt.known.add("sess-server")
        fake.start_session(first.thread_id, "sess-server")
        resumed = await fake.trigger("go on", thread_id=first.thread_id, session_mode="resume")
        await r.until(lambda: r.finished(resumed.run_id))
        assert rt.switches[-1] == (first.thread_id, "bind", "sess-server")
        # bind with a known session: one report, no bind_failed.
        other = await fake.trigger("import", session_mode="new")
        await r.until(lambda: r.finished(other.run_id))
        rt.known.add("sess-import")
        fake.start_session(other.thread_id, "sess-import", started=False)
        bound = await fake.trigger("bound", thread_id=other.thread_id, session_mode="bind")
        await r.until(lambda: r.finished(bound.run_id))
        last = fake.session_reports(other.thread_id)[-1]
        assert last == {"external_session_ref": "sess-import"}
        # bind with a missing session: fail open with bind_failed.
        third = await fake.trigger("missing", session_mode="new")
        await r.until(lambda: r.finished(third.run_id))
        fake.start_session(third.thread_id, "sess-gone", started=True)
        missing = await fake.trigger("again", thread_id=third.thread_id, session_mode="bind")
        await r.until(lambda: r.finished(missing.run_id))
        last = fake.session_reports(third.thread_id)[-1]
        assert last["bind_failed"] == "session_missing"
        assert last["started"] is True
        # a resume turn that compresses reports the new reference.
        fake.start_session(third.thread_id, rt.sessions[third.thread_id])

        async def compress(turn: TurnRequest, rt_: FakeRuntime) -> TurnOutcome:
            rt_.parents[turn.thread_id] = rt_.sessions[turn.thread_id]
            rt_.sessions[turn.thread_id] = "sess-compressed"
            await rt_.events.on_answer(turn.thread_id, "Short.", None)
            return TurnOutcome.COMPLETED

        rt.script = compress
        compressed = await fake.trigger("long", thread_id=third.thread_id, session_mode="resume")
        await r.until(lambda: r.finished(compressed.run_id))
        assert fake.session_reports(third.thread_id)[-1] == {
            "external_session_ref": "sess-compressed"
        }
        # guest: a fresh session and no report.
        rt.script = FakeRuntime().script
        guest = await fake.trigger("guest")
        rt.sessions[guest.thread_id] = "sess-guest-old"
        before = len(r.requests("reportAgentSession"))
        guest2 = await fake.trigger("guest again", thread_id=guest.thread_id)
        await r.until(lambda: r.finished(guest2.run_id))
        assert len(r.requests("reportAgentSession")) == before
        assert rt.switches[-1] == (guest.thread_id, "new", None)


async def test_new_session_flag_follows_the_switch(tmp_path: Path) -> None:
    """A bind Hermes refuses falls back to a new session, which loads the bound skills."""
    rt = FakeRuntime()
    refused: list[str] = []

    async def switch(turn: TurnRequest, mode: str, ref: str | None) -> SessionSwitch:
        refused.append(mode)
        rt.sessions[turn.thread_id] = "sess-fallback"
        return SessionSwitch.NEW

    async with rig(tmp_path, runtime=rt) as r:
        fake = r.fake
        first = await fake.trigger(session_mode="new")
        await r.until(lambda: r.finished(first.run_id))
        assert rt.turns[-1].new_session is True
        fake.start_session(first.thread_id, rt.sessions[first.thread_id])
        resumed = await fake.trigger("go on", thread_id=first.thread_id, session_mode="resume")
        await r.until(lambda: r.finished(resumed.run_id))
        assert rt.turns[-1].new_session is False
        rt.switch_session = switch  # type: ignore[method-assign]
        fake.start_session(first.thread_id, "sess-elsewhere", started=False)
        bound = await fake.trigger("bind", thread_id=first.thread_id, session_mode="bind")
        await r.until(lambda: r.finished(bound.run_id))
        assert refused == ["bind"]
        assert rt.turns[-1].new_session is True


# ---- heartbeat, SR9 header, logs ---------------------------------------------------------------


async def test_heartbeat_content(tmp_path: Path) -> None:
    from bothy_sdk.heartbeat import CODE_FORM, NAME_FORM, VERSION_FORM

    cases = [
        ("steer", ResolvedCredential("anthropic", "api_key"), []),
        ("steer", ResolvedCredential(None, "unknown"), ["billing_evidence_unknown"]),
        ("interrupt", ResolvedCredential("anthropic", "oauth"), ["busy_mode_invalid"]),
    ]
    for mode, credential, reasons in cases:
        rt = FakeRuntime(credential=credential)
        async with rig(
            tmp_path / f"{mode}{len(reasons)}{credential.key_type}", runtime=rt, busy_mode=mode
        ) as r:
            beat = r.loop.heartbeat().to_dict()
        details = beat["details"]
        assert beat["state"] == ("degraded" if reasons else "online")
        assert details.get("degraded_reasons", []) == reasons
        assert details["adapter"] == {"name": "hermes-adapter", "version": "0.0.0"}
        assert details["runtime"] == {"name": "hermes-agent"}
        assert beat["runtime_version"] == "0.21.5"
        assert beat["reported_tool_class"] == "chat"
        assert details["capabilities"]["components"] is True
        assert details["capabilities"]["title"] is True
        assert ("followups" in details["capabilities"]) == (mode != "interrupt")
        assert "rate_limit" not in beat
        assert "project_readiness" not in beat
        if credential.key_type == "unknown":
            assert "reported_billing_mode" not in beat
            assert "billing_modes_supported" not in beat
            assert beat["billing_evidence"]["key_type"] == "unknown"
        else:
            mode_value = "organization" if credential.key_type == "api_key" else "personal"
            assert beat["reported_billing_mode"] == mode_value
            assert beat["billing_modes_supported"] == [mode_value]
        assert "null" not in str(beat).lower().replace("'", "")
        import re

        assert re.fullmatch(NAME_FORM[1:-1], details["adapter"]["name"])
        assert re.fullmatch(VERSION_FORM[1:-1], beat["runtime_version"])
        assert re.fullmatch(CODE_FORM[1:-1], beat["billing_evidence"]["method"])


async def test_invocation_token_header_inside_runs_only(tmp_path: Path) -> None:
    rt = FakeRuntime()
    files = (ContextFile(uuid7(), "notes.txt", "text/plain", b"hello"),)
    async with rig(tmp_path, runtime=rt) as r:
        r.fake.set_channel("Be brief.")
        first = await r.fake.trigger(session_mode="new", files=files)
        rt.titles[first.thread_id] = "A title"
        await r.until(lambda: r.finished(first.run_id))
        await r.loop.outbox.flush()
    inside = {
        "getRunContext",
        "downloadFile",
        "patchRun",
        "createMessage",
        "reportAgentSession",
        "getThread",
        "setThreadTitle",
        "getServedChannelConfig",
        "finishRun",
    }
    outside = {"getAgentTriggerers", "getJwks", "getDiscovery", "sendHeartbeat"}
    seen = {q.operation_id for q in r.fake.requests}
    assert inside <= seen
    for q in r.fake.requests:
        if q.operation_id in inside:
            assert "invocation-token" in q.headers, q.operation_id
        if q.operation_id in outside:
            assert "invocation-token" not in q.headers, q.operation_id
    for q in r.requests("startRun"):
        assert "invocation-token" not in q.headers


async def test_logs_carry_no_content(tmp_path: Path) -> None:
    canaries = {
        "content": "canary-content-" + "c" * 12,
        "name": "Canaryname",
        "file": "canary-file-name.txt",
        "transcript": "canary-transcript-" + "t" * 8,
        "answer": "canary-answer-" + "a" * 10,
    }

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        rt.events.on_status(turn.thread_id, "canary-status-" + "s" * 8)
        await rt.events.on_answer(turn.thread_id, canaries["answer"], None)
        return TurnOutcome.COMPLETED

    files = (
        ContextFile(uuid7(), canaries["file"], "text/plain", canaries["content"].encode()),
        ContextFile(uuid7(), "v.m4a", "audio/mp4", b"\x00", transcript=canaries["transcript"]),
    )
    rt = FakeRuntime(script=script)
    with captured_logs() as logs:
        async with rig(tmp_path, runtime=rt) as r:
            r.fake.world.sam.display_name = canaries["name"]
            first = await r.fake.trigger(
                canaries["content"],
                history=(ContextMessage("sam", canaries["content"], trust="authorized"),),
                files=files,
            )
            await r.until(lambda: r.finished(first.run_id))
    text = logs.text()
    assert logs.records
    for canary in (*canaries.values(), "canary-status"):
        assert canary not in text


def _two_cards(first: CardKind = CardKind.APPROVAL) -> Any:
    """A turn with two prompts open at once (two delegated tasks); it ends with both answers."""
    requests = [
        CardRequest(first, "a", "First?", ("once", "deny"), "k", request_id="ra"),
        CardRequest(CardKind.APPROVAL, "b", "Second?", ("once", "deny"), "k", request_id="rb"),
    ]

    async def script(turn: TurnRequest, runtime: FakeRuntime) -> TurnOutcome:
        for request in requests:
            assert await runtime.events.on_card(turn.thread_id, request)
        for request in requests:
            if request.hermes_id not in runtime.gone:
                await runtime.answers.get()
        await runtime.events.on_answer(turn.thread_id, "Done.", None)
        return TurnOutcome.COMPLETED

    return script


def _open_cards(r: Rig, run_id: UUID) -> bool:
    shown = [m for m in r.fake.messages if m["kind"] == "card"]
    waits = [q.json["status_line"] for q in r.requests("awaitRunInput")]
    waiting = r.fake.run_state(run_id).state == "waiting_input"
    return len(shown) == 2 and "Second?" in waits and waiting


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
async def test_each_of_two_open_cards_gets_its_own_answer(
    tmp_path: Path, order: tuple[str, str]
) -> None:
    """The run keeps waiting for the other card (D-HERMES-PIN-064c0c9df2d1-5)."""
    rt = FakeRuntime(script=_two_cards())
    async with rig(tmp_path, runtime=rt) as r:
        run_id = (await r.fake.trigger()).run_id
        await r.until(lambda: _open_cards(r, run_id))
        await r.fake.click(run_id, f"appr:{order[0]}:once")
        await r.until(lambda: len(r.requests("respondToInteraction")) == 1)
        await r.until(lambda: r.fake.run_state(run_id).state == "waiting_input")
        assert not r.finished(run_id)
        await r.fake.click(run_id, f"appr:{order[1]}:deny")
        await r.until(lambda: r.finished(run_id))
        states = [q.json["state"] for q in r.requests("respondToInteraction")]
        assert r.fake.run_state(run_id).state == "completed"
    assert rt.resolved == [(f"appr:{order[0]}:once", "once"), (f"appr:{order[1]}:deny", "deny")]
    assert states == ["acknowledged", "acknowledged"]


async def test_the_run_does_not_wait_again_for_a_prompt_hermes_gave_up(tmp_path: Path) -> None:
    rt = FakeRuntime(script=_two_cards(), gone={"a"})
    async with rig(tmp_path, runtime=rt) as r:
        run_id = (await r.fake.trigger()).run_id
        await r.until(lambda: _open_cards(r, run_id))
        waits = len(r.requests("awaitRunInput"))
        await r.fake.click(run_id, "appr:b:once")
        await r.until(lambda: r.finished(run_id))
        assert len(r.requests("awaitRunInput")) == waits
        assert r.fake.run_state(run_id).state == "completed"


async def test_a_typed_answer_refuses_every_open_approval(tmp_path: Path) -> None:
    """The server disables all cards of the run with the follow-up (09 11.6)."""
    rt = FakeRuntime(script=_two_cards())
    async with rig(tmp_path, runtime=rt) as r:
        run_id = (await r.fake.trigger()).run_id
        await r.until(lambda: _open_cards(r, run_id))
        await r.fake.deliver_followup(run_id, "Wait, not yet.")
        await r.until(lambda: r.finished(run_id))
        assert r.fake.run_state(run_id).state == "completed"
    assert rt.answered == ["deny", "deny"]


async def test_a_typed_answer_reaches_the_question_under_an_approval(tmp_path: Path) -> None:
    rt = FakeRuntime(script=_two_cards(CardKind.CLARIFY))
    async with rig(tmp_path, runtime=rt) as r:
        run_id = (await r.fake.trigger()).run_id
        await r.until(lambda: _open_cards(r, run_id))
        await r.fake.deliver_followup(run_id, "The blue one.")
        await r.until(lambda: r.finished(run_id))
    assert rt.answered == ["The blue one.", "deny"]


async def test_same_callback_id_after_a_restart_resolves_again(tmp_path: Path) -> None:
    """A new process may reuse Hermes' callback IDs; the claim of an earlier run must not block."""
    from bothy_sdk.testing.fakeserver import FakeServer

    request = CardRequest(CardKind.APPROVAL, "a1", "Run it?", ("once", "deny"), "k")
    async with FakeServer() as fake:
        for _ in range(2):  # the second round is the restarted adapter on the same state
            rt = FakeRuntime(script=card_script(request))
            async with rig(tmp_path, runtime=rt, fake=fake) as r:
                triggered = await fake.trigger()
                await r.until(lambda: fake.run_state(triggered.run_id).state == "waiting_input")
                await fake.click(triggered.run_id, "appr:a1:once")
                await r.until(lambda: r.finished(triggered.run_id))
            assert rt.resolved == [("appr:a1:once", "once")]
            assert fake.run_state(triggered.run_id).state == "completed"


@pytest.mark.parametrize("busy", ["steer", "queue"])
async def test_followup_answers_each_card_kind(tmp_path: Path, busy: str) -> None:
    """A typed answer resolves a clarify with its text; approval and confirmation are refused.

    Only at ``steer`` the text also reaches the running turn; at ``queue`` Hermes would run it as a
    new turn without a run, so it is not passed. A text Hermes took is acknowledged, so the
    server starts no follow-on run with the same text (AUD-HA1/2); one that was not
    passed on stays ``queued`` for that run (09 7).
    """
    expected = {
        CardKind.CLARIFY: "b.txt please",
        CardKind.APPROVAL: "deny",
        CardKind.SLASH_CONFIRM: "cancel",
    }
    for kind, answer in expected.items():
        request = CardRequest(
            kind, "c1", "Which?", ("a.txt", "b.txt") if kind is CardKind.CLARIFY else (), "k"
        )
        rt = FakeRuntime(script=card_script(request))
        async with rig(tmp_path / kind.value, runtime=rt, busy_mode=busy) as r:
            triggered = await r.fake.trigger()
            await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
            typed = await r.fake.deliver_followup(triggered.run_id, "b.txt please")
            await r.until(lambda: r.finished(triggered.run_id))
            state = r.fake.followup_state(triggered.run_id, typed)
        assert rt.answered == [answer]
        steered = [text for _, text, _ in rt.steered]
        taken = busy == "steer" or kind is CardKind.CLARIFY
        assert steered == (
            [noted("b.txt please")] if busy == "steer" and kind is not CardKind.CLARIFY else []
        )
        assert state == ("absorbed" if taken else "queued"), kind


@pytest.mark.parametrize("kind", [CardKind.CLARIFY, CardKind.APPROVAL])
async def test_card_answer_with_a_file_is_left_to_the_follow_on_run(
    tmp_path: Path, kind: CardKind
) -> None:
    """A voice message typed at an open card releases the card and stays ``queued``.

    Its audio cannot be handed into the turn, so nothing of it is steered and it is never
    acknowledged: the server's follow-on run takes it as its triggering message, where the audio
    is transcribed (AUD-HA1/3; 09 17.6).
    """
    request = CardRequest(
        kind, "c1", "Which?", ("a.txt", "b.txt") if kind is CardKind.CLARIFY else (), "k"
    )
    rt = FakeRuntime(script=card_script(request))
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        audio = r.fake.add_file(b"\x00\x00\x00\x1cftypM4A ", name="note.m4a", mime="audio/mp4")
        voice = await r.fake.deliver_followup(triggered.run_id, "", files=[audio])
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.run_state(triggered.run_id).state == "completed"
        assert r.fake.followup_state(triggered.run_id, voice) == "queued"
    assert rt.answered == ["" if kind is CardKind.CLARIFY else "deny"]
    assert rt.steered == []


async def test_image_answer_to_a_clarify_reaches_it_with_its_path(tmp_path: Path) -> None:
    """A screenshot typed at an open question answers it with the file's path (D-FMS-8).

    The clarify gets the person's text with the cached path, and the answer is acknowledged,
    so no follow-on run brings it again.
    """
    request = CardRequest(CardKind.CLARIFY, "c1", "Which tent?", ("a", "b"), "k")
    rt = FakeRuntime(script=card_script(request))
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        shot = r.fake.add_file(b"\xff\xd8\xff\xe0 tent", name="tent.jpg", mime="image/jpeg")
        answer = await r.fake.deliver_followup(triggered.run_id, "this one", files=[shot])
        await r.until(lambda: r.finished(triggered.run_id))
        assert r.fake.followup_state(triggered.run_id, answer) == "absorbed"
    (given,) = rt.answered
    assert given.endswith("this one")
    assert "It is saved at:" in given
    assert "'tent.jpg' (image/jpeg)" in given


async def test_stop_while_an_image_answer_waits_for_its_check_stops_hermes(
    tmp_path: Path,
) -> None:
    """A stop during the file wait of a card answer interrupts Hermes' turn (D-FMS-8, 09 8).

    The SDK cancels the answer's task, which runs before the wait for the run's end, so the
    handler interrupts the turn itself before the cancellation goes on.
    """
    request = CardRequest(CardKind.CLARIFY, "c1", "Which tent?", ("a", "b"), "k")
    rt = FakeRuntime(script=card_script(request))
    async with rig(
        tmp_path,
        runtime=rt,
        busy_mode="steer",
        background_poll_interval=0.05,
        followup_file_wait=30,
    ) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        shot = r.fake.add_file(
            b"\xff\xd8\xff\xe0 tent", name="t.jpg", mime="image/jpeg", status="pending"
        )
        with captured_logs() as logs:
            answer = await r.fake.deliver_followup(triggered.run_id, "this one", files=[shot])
            await r.until(lambda: len(r.requests("getMessage")) >= 3, "a few reads")
            await r.fake.cancel(triggered.run_id)
            await r.until(lambda: rt.interrupted, "the interrupt")
        assert f"follow-up {answer} not steered code=stopped" in logs.text()
    assert rt.interrupted == [triggered.thread_id]
    assert rt.answered == []


async def test_followups_not_steered_are_logged(tmp_path: Path) -> None:
    """A voice answer to a card left for the follow-on run gets its log line (D-FMS-6)."""
    request = CardRequest(CardKind.CLARIFY, "c1", "Which?", ("a", "b"), "k")
    rt = FakeRuntime(script=card_script(request))
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        audio = r.fake.add_file(b"\x00\x00\x00\x1cftypM4A ", name="n.m4a", mime="audio/mp4")
        with captured_logs() as logs:
            voice = await r.fake.deliver_followup(triggered.run_id, "", files=[audio])
            await r.until(lambda: r.finished(triggered.run_id))
        assert f"follow-up {voice} not steered code=audio" in logs.text()


async def test_no_answer_after_a_mode_abort(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        await rt.stop_event(turn.thread_id).wait()
        rt.late = ("answered", await rt.events.on_answer(turn.thread_id, "after the switch", None))
        return TurnOutcome.CANCELLED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: rt.turns)
        rt.credential = ResolvedCredential("anthropic", "oauth")
        r.loop.heartbeat()
        await r.until(lambda: r.finished(triggered.run_id))
        await r.until(lambda: rt.late is not None)
    assert rt.late == ("answered", None)
    assert r.fake.messages == []


async def test_discovery_instance_mismatch_stops(tmp_path: Path) -> None:
    from adapter_kit import settings_for
    from bothy_sdk.adapter import AdapterConfig
    from bothy_sdk.testing.fakeserver import FakeServer

    from bothy_hermes_adapter.handler import HermesHandler
    from bothy_hermes_adapter.heartbeat import HermesAdapterLoop
    from bothy_hermes_adapter.store import CallbackStore

    async with FakeServer() as fake:
        await fake.trigger()
        store = CallbackStore(tmp_path / "hermes.sqlite3")
        handler = HermesHandler(
            FakeRuntime(), settings_for(fake, tmp_path), store, busy_mode="steer"
        )
        config = AdapterConfig(
            base_url=fake.base_url,
            instance_id=uuid7(),  # another instance than the server's
            agent_id=fake.agent_id,
            credentials=fake.credentials,
            consumer="mismatch",
            allowlist=True,
            settings=fake.sdk_settings,
        )
        reason = await HermesAdapterLoop(config, handler, clock=fake.clock).run()
        await store.close()
    assert reason.reason == "instance_mismatch"
    assert not [f for f in fake.frames if f.get("op") in ("identify", "ack")]
    assert [r.operation_id for r in fake.requests] == ["getDiscovery"]


async def test_ready_source_reports_connected_and_missing_internals_degrade(
    tmp_path: Path,
) -> None:
    """#1306: connected follows the event source's ready; #1165: a missing internal degrades."""
    from adapter_kit import settings_for
    from bothy_sdk.adapter import AdapterConfig
    from bothy_sdk.testing._patience import eventually
    from bothy_sdk.testing.fakeserver import FakeServer

    from bothy_hermes_adapter.handler import HermesHandler
    from bothy_hermes_adapter.heartbeat import HermesAdapterLoop
    from bothy_hermes_adapter.store import CallbackStore

    ready: list[bool] = []
    async with FakeServer() as fake:
        store = CallbackStore(tmp_path / "hermes.sqlite3")
        handler = HermesHandler(
            FakeRuntime(),
            settings_for(fake, tmp_path),
            store,
            busy_mode="steer",
            on_ready=lambda: ready.append(True),
        )
        await handler.refresh_detection()
        config = AdapterConfig(
            base_url=fake.base_url,
            instance_id=fake.instance_id,
            agent_id=fake.agent_id,
            credentials=fake.credentials,
            consumer="default",
            state_dir=tmp_path / "state",
            allowlist=True,
            settings=fake.sdk_settings,
        )
        tmp_path.chmod(0o700)
        (tmp_path / "state").mkdir(mode=0o700)
        loop = HermesAdapterLoop(config, handler, clock=fake.clock, runtime_untested=True)
        assert ready == []
        task = asyncio.ensure_future(loop.run())
        try:
            await eventually(lambda: ready, "the ready source", step=lambda: fake.pass_time(0.05))
            beat = loop.heartbeat().to_dict()
        finally:
            await loop.stop()
            await asyncio.wait_for(task, 10)
            await store.close()
    assert ready == [True]
    assert beat["state"] == "degraded"
    assert beat["details"]["degraded_reasons"] == ["runtime_version_untested"]


@pytest.mark.parametrize("answer", [True, False])
async def test_followup_after_the_final_reply_is_not_steered(tmp_path: Path, answer: bool) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        # A model reply without tool calls: Hermes drains its last steer after it, sent or not.
        rt.events.on_model_reply(turn.thread_id, 0)
        if answer:
            await rt.events.on_answer(turn.thread_id, "Done.", None)
        replied.set()
        await rt.stop_event(turn.thread_id).wait()
        return TurnOutcome.COMPLETED

    replied = asyncio.Event()
    handled = asyncio.Event()
    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        original = r.handler.on_followup

        async def on_followup(inv: Any, run: Any) -> None:
            await original(inv, run)
            handled.set()

        r.handler.on_followup = on_followup  # type: ignore[method-assign] # wait for its end
        triggered = await r.fake.trigger()
        await r.until(replied.is_set, "the final reply")
        await r.fake.deliver_followup(triggered.run_id, "one more thing")
        # The turn still runs (the script waits for the stop), so only the gate refuses.
        await r.until(handled.is_set, "the follow-up to be handled")
        rt.stop_event(triggered.thread_id).set()
        await r.until(lambda: r.finished(triggered.run_id))
    assert rt.steered == []
    states = [
        op["path"]
        for q in r.requests("patchRun")
        for op in q.json["ops"]
        if op["path"].startswith("/followups/")
    ]
    assert states == []


async def test_followup_after_interim_commentary_is_steered(tmp_path: Path) -> None:
    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        # Hermes sends the text of a reply with a tool call the same way as its answer.
        rt.events.on_model_reply(turn.thread_id, 1)
        await rt.events.on_answer(turn.thread_id, "Let me check.", None)
        await rt.stop_event(turn.thread_id).wait()
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    async with rig(tmp_path, runtime=rt, busy_mode="steer") as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.messages)
        await r.fake.deliver_followup(triggered.run_id, "one more thing")
        await r.until(lambda: rt.steered, "the follow-up to be steered")
        rt.stop_event(triggered.thread_id).set()
        await r.until(lambda: r.finished(triggered.run_id))
    assert [text for _, text, _ in rt.steered] == [noted("one more thing")]


def _expired_clarify_script(request: CardRequest, seen: list[Rig], notice: str) -> Any:
    """A turn whose clarify card Hermes no longer waits for: it goes on and answers alone.

    It answers once the run posted ``notice``, so the run is still open for the notice.
    """

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        assert await rt.events.on_card(turn.thread_id, request)
        while not any(m["content_md"] == notice for m in seen[0].fake.messages):
            await asyncio.sleep(0.01)
        await rt.events.on_answer(turn.thread_id, "I went on with red.", None)
        return TurnOutcome.COMPLETED

    return script


async def test_choice_on_an_expired_clarify_card_tells_the_person(tmp_path: Path) -> None:
    """D-HAM-2: Hermes' clarify expired, so the choice is rejected and the run says why."""
    request = CardRequest(CardKind.CLARIFY, "c1", "Which colour?", ("Red", "Blue"), "k")
    seen: list[Rig] = []
    rt = FakeRuntime(
        script=_expired_clarify_script(request, seen, cards.CLARIFY_EXPIRED), expired=True
    )
    async with rig(tmp_path, runtime=rt) as r:
        seen.append(r)
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        await r.fake.click(triggered.run_id, "cl:c1:1")
        await r.until(lambda: r.finished(triggered.run_id))
        interactions = list(r.fake.world.interactions.values())
        texts = [m["content_md"] for m in r.fake.messages if m["kind"] == "text"]
    assert rt.resolved == [("cl:c1:1", "Blue")]
    assert [i["state"] for i in interactions] == ["rejected"]
    assert texts == [cards.CLARIFY_EXPIRED, "I went on with red."]


async def test_choice_on_an_expired_approval_card_tells_the_person(tmp_path: Path) -> None:
    """D-FWW-3: Hermes' approval expired, so the choice is rejected and the run says why."""
    request = CardRequest(CardKind.APPROVAL, "a1", "Run it?", ("once", "deny"), "k")
    seen: list[Rig] = []
    rt = FakeRuntime(
        script=_expired_clarify_script(request, seen, cards.APPROVAL_EXPIRED), expired=True
    )
    async with rig(tmp_path, runtime=rt) as r:
        seen.append(r)
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        [card] = [m for m in r.fake.messages if m["kind"] == "card"]
        await r.fake.click(triggered.run_id, card["components"][0]["custom_id"])
        await r.until(lambda: r.finished(triggered.run_id))
        interactions = list(r.fake.world.interactions.values())
        texts = [m["content_md"] for m in r.fake.messages if m["kind"] == "text"]
    assert len(rt.resolved) == 1
    assert [i["state"] for i in interactions] == ["rejected"]
    assert texts == [cards.APPROVAL_EXPIRED, "I went on with red."]


async def test_typed_answer_to_an_expired_clarify_card_tells_the_person(tmp_path: Path) -> None:
    """D-HAM-2: a typed answer Hermes' expired clarify did not take stays ``queued`` for the
    follow-on run, and the run says so."""
    request = CardRequest(CardKind.CLARIFY, "c1", "Which colour?", ("Red", "Blue"), "k")
    seen: list[Rig] = []
    rt = FakeRuntime(
        script=_expired_clarify_script(request, seen, cards.CLARIFY_EXPIRED_TYPED), expired=True
    )
    async with rig(tmp_path, runtime=rt) as r:
        seen.append(r)
        triggered = await r.fake.trigger()
        await r.until(lambda: r.fake.run_state(triggered.run_id).state == "waiting_input")
        typed = await r.fake.deliver_followup(triggered.run_id, "Blue, please")
        await r.until(lambda: r.finished(triggered.run_id))
        state = r.fake.followup_state(triggered.run_id, typed)
        texts = [m["content_md"] for m in r.fake.messages if m["kind"] == "text"]
    assert rt.answered == ["Blue, please"]
    assert state == "queued"
    assert texts == [cards.CLARIFY_EXPIRED_TYPED, "I went on with red."]


async def test_turn_goes_on_after_an_unanswered_approval_and_the_run_completes(
    tmp_path: Path,
) -> None:
    """D-FWW-1: nobody answers the approval, Hermes stops waiting and its turn goes on; the run
    still waits for input on the server and ends ``completed`` with its usage."""
    request = CardRequest(CardKind.APPROVAL, "a1", "Write CLAUDE.md?", ("once", "deny"), "k")

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        assert await rt.events.on_card(turn.thread_id, request)
        rt.events.on_usage(turn.thread_id, Usage("anthropic", "model-small", 5, 7))
        await rt.events.on_answer(turn.thread_id, "Not written: nobody allowed it.", None)
        return TurnOutcome.COMPLETED

    async with rig(tmp_path, runtime=FakeRuntime(script=script)) as r:
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
        state = r.fake.run_state(triggered.run_id).state
        metrics = r.fake.run(triggered.run_id)["metrics"]
        texts = [m["content_md"] for m in r.fake.messages if m["kind"] == "text"]
    assert state == "completed"
    assert metrics["tokens_in"] == 5
    assert texts == ["Not written: nobody allowed it."]


# ---- error paths at the end of a run and runs that never start ------------------------------


async def test_session_report_transport_failure_keeps_a_completed_run(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        r.fake.inject("reportAgentSession", Fault.disconnect(), times=10)
        triggered = await r.fake.trigger(session_mode="new")
        await r.until(lambda: r.finished(triggered.run_id))
    assert r.fake.run_state(triggered.run_id).state == "completed"


async def test_an_unexpected_failure_of_the_turn_stops_its_work(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        cancelled: list[UUID] = []

        async def broken(inv: Any, turn: Any) -> None:
            raise RuntimeError("boom")

        async def cancel_work(turn: Any) -> None:
            cancelled.append(turn.run_id)

        r.handler._run_turn = broken  # type: ignore[method-assign] # a defect inside the turn
        r.handler._cancel_work = cancel_work  # type: ignore[method-assign]
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id))
    assert cancelled == [triggered.run_id]
    assert rt.interrupted == [triggered.thread_id]
    assert r.fake.run_state(triggered.run_id).state == "failed"


async def test_a_refused_start_forgets_what_prepare_kept(tmp_path: Path) -> None:
    rt = FakeRuntime()
    async with rig(tmp_path, runtime=rt) as r:
        r.fake.inject("startRun", Fault.problem("forbidden"))
        triggered = await r.fake.trigger()
        await r.until(lambda: r.requests("startRun"), "the refused start")
        await r.fake.pass_time(0.2)
        assert rt.turns == []
        assert triggered.run_id not in r.handler._prepared
        assert triggered.run_id not in r.handler._anchors
        assert triggered.run_id not in r.handler._inbound


async def test_a_failed_handler_task_logs_its_stack_without_the_text(tmp_path: Path) -> None:
    async def fails_deep_inside() -> None:
        content = " ".join(["text", "of", "a", "person"])  # only at run time, not in the source
        raise KeyError(content)

    async with rig(tmp_path) as r:
        with captured_logs() as logs:
            r.handler._spawn(fails_deep_inside())
            await r.fake.pass_time(0.1)
    text = logs.text()
    assert "handler task failed: KeyError" in text
    assert "fails_deep_inside" in text  # the stack names the function and its line
    assert "text of a person" not in text
