# SPDX-License-Identifier: Apache-2.0
"""Turns of the pinned Hermes through the adapter: discovery, live box, answer, end (D-L7)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
import yaml
from fake_hermes_kit import (
    ErrorTurn,
    HermesRig,
    HermesWorld,
    Profile,
    _start_gateway,
    gateway_log,
    hermes_rig,
)
from followup_kit import FINAL, FIRST, QUESTION, WORKS, delivered, followup_profile, texts, until
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

ASK = "Please plan the trip to the lake."
ANSWER = "The trip to the lake is planned for Saturday morning."
TODO = {
    "name": "todo_list",
    "arguments": {"todos": [{"content": "Book", "id": "1", "status": "pending"}]},
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _ops(rig: object) -> list[str]:
    return [r.operation_id for r in rig.fake.requests]  # type: ignore[attr-defined]


async def test_failed_discovery_is_retried_by_hermes(world: HermesWorld) -> None:
    from bothy_sdk.testing.faults import Fault

    async with hermes_rig(world, [], start=False) as rig:
        # The SDK loop of the first connect fails; Hermes reconnects the platform only because
        # the adapter reports a retryable fatal error, so the agent comes online in this
        # gateway process (a restart of the gateway would clear its log).
        rig.fake.inject("getDiscovery", Fault.problem("forbidden"))
        await _start_gateway(rig)
        log = gateway_log(rig)
        assert "bothy_adapter_loop_failed" in log, log
        assert "queued for reconnection" in log, log
        await rig.until(
            lambda: any(f.get("op") == "identify" for f in rig.fake.frames), "the reconnect"
        )


async def test_plugin_found_by_real_discovery(world: HermesWorld) -> None:
    async with hermes_rig(world, []) as rig:
        identify = next(f for f in rig.fake.frames if f.get("op") == "identify")
        assert identify["d"]["consumer"] == "default"
        assert (rig.home / "plugins" / "bothy" / "plugin.yaml").exists()
        assert "installed" in rig.installed_output
        beat = rig.fake.heartbeats[-1] if rig.fake.heartbeats else None
        assert beat is None or beat["state"] in ("online", "degraded")


async def test_happy_path_steps_drafts_answer(world: HermesWorld) -> None:
    script = [
        ScriptTurn(tool_calls=(TODO,)),
        ScriptTurn(
            text=("The trip to the lake ", "is planned for ", "Saturday morning."), paced=True
        ),
    ]
    async with hermes_rig(world, script, texts=[ASK, ANSWER]) as rig:
        rig.fake.enable_costs()
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        view = rig.fake.run_state(triggered.run_id)
        assert view.state == "completed", gateway_log(rig)
        ops = _ops(rig)
        assert ops.index("startRun") < ops.index("createMessage") < ops.index("finishRun")
        assert [m["content_md"] for m in rig.fake.messages] == [ANSWER]
        assert rig.fake.messages[0]["run_id"] == str(triggered.run_id)
        doc = rig.fake.run(triggered.run_id)
        steps = [s for s in doc["steps"].values() if s["kind"] == "tool_call"]
        assert steps
        assert all(s["status"] == "completed" for s in steps)
        assert doc.get("last_text_excerpt")
        finish = rig.requests("finishRun")[-1].json
        assert finish["state"] == "completed"
        assert finish["costs"]
        assert all(c["currency"] == "USD" for c in finish["costs"])
        reports = rig.fake.session_reports(triggered.thread_id)
        assert reports
        assert reports[0]["started"] is True
        assert reports[0]["external_session_ref"]


INTERIM = "Now I remove the leftover line, fix the docstring, update the route description."


def _excerpts(rig: Any, run_id: Any) -> list[str]:
    return [
        str(op["value"])
        for q in rig.requests("patchRun")
        if str(run_id) in q.path
        for op in q.json["ops"]
        if op["path"] == "/last_text_excerpt"
    ]


@pytest.mark.parametrize("streaming", [True, False], ids=["streamed", "commentary"])
async def test_interim_text_before_a_tool_call_is_no_message(
    world: HermesWorld, streaming: bool
) -> None:
    """Text before a tool call is progress in the live box, never a message (D-ADAPTER-INTERIM-1).

    Streamed, Hermes finalizes the text in front of a tool boundary with a plain ``send``; not
    streamed, it sends the text as commentary marked ``_interim_send``. Both only show progress.
    """
    script = [
        ScriptTurn(text=(INTERIM,), tool_calls=(TODO,), paced=True),
        ScriptTurn(
            text=("The trip to the lake ", "is planned for ", "Saturday morning."), paced=True
        ),
    ]
    profile = Profile(config={"streaming": {"enabled": streaming}})
    async with hermes_rig(world, script, profile=profile, texts=[ASK, ANSWER]) as rig:
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        assert [m["content_md"] for m in rig.fake.messages] == [ANSWER], gateway_log(rig)
        assert rig.fake.messages[0]["run_id"] == str(triggered.run_id)
        excerpts = _excerpts(rig, triggered.run_id)
        assert any(INTERIM in e for e in excerpts), excerpts


@pytest.mark.parametrize("after_tool", [False, True], ids=["first-request", "after-tool"])
async def test_error_text_of_a_failed_request_is_the_message(
    world: HermesWorld, after_tool: bool
) -> None:
    """The error text the gateway sends when Hermes gives up on a model request is the turn's
    message, never interim (D-ADAPTER-INTERIM-1). Before ``v1.0.5`` such a loop ended without
    ``on_session_end``."""
    refused = ErrorTurn(message="the fake provider refused the request")
    tool = ScriptTurn(text=(INTERIM,), tool_calls=(TODO,), paced=True)
    script = ([tool] if after_tool else []) + [refused] * 5
    async with hermes_rig(world, script, texts=[ASK]) as rig:
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        finals = [
            m["content_md"]
            for m in rig.fake.messages
            if "the fake provider refused the request" in m["content_md"]
            and "retrying won't help" not in m["content_md"]
        ]
        assert len(finals) == 1, gateway_log(rig)
        assert all(INTERIM not in m["content_md"] for m in rig.fake.messages), gateway_log(rig)


async def test_slash_text_never_runs_a_hermes_command(world: HermesWorld) -> None:
    script = [ScriptTurn(text=("Taken ", "as text."), paced=True)]
    async with hermes_rig(world, script, texts=["/new"]) as rig:
        triggered = await rig.fake.trigger("/new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        # The text reached the model as conversation; no confirmation card of /new appeared.
        assert [r for r in rig.model_requests(scripted=True) if "/new" in r["scenario_texts"]]
        assert [m["kind"] for m in rig.fake.messages] == ["text"]


async def test_slash_mute_text_never_silences_the_thread(world: HermesWorld) -> None:
    # Hermes' /mute drops a chat's later messages before a turn, and the adapter's chat_id is the
    # channel, so a mute would silence the whole channel; a person's text is no command
    # (allow_gateway_control off), so the next message of the thread still runs.
    script = [ScriptTurn(text=(f"Answer {n}.",), paced=True) for n in range(2)]
    async with hermes_rig(world, script, texts=["/mute", "Still there?"]) as rig:
        first = await rig.fake.trigger("/mute")
        await rig.until(lambda: rig.finished(first.run_id), "the end of the first run")
        second = await rig.fake.trigger("Still there?", thread_id=first.thread_id)
        try:
            await rig.until(lambda: rig.finished(second.run_id), "the end of the second run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        for run in (first, second):
            assert rig.fake.run_state(run.run_id).state == "completed", gateway_log(rig)
        texts = [r["scenario_texts"] for r in rig.model_requests(scripted=True)]
        assert any("Still there?" in t for t in texts), gateway_log(rig)


async def test_new_session_after_a_restart(world: HermesWorld) -> None:
    from fake_hermes_kit import _start_gateway

    script = [ScriptTurn(text=(f"Answer {n}.",), paced=True) for n in range(2)]
    async with hermes_rig(world, script) as rig:
        first = await rig.fake.trigger("Remember the boat.", session_mode="new")
        await rig.until(lambda: rig.finished(first.run_id), "the first run")
        before = rig.fake.session_reports(first.thread_id)[-1]["external_session_ref"]
        assert rig.gateway is not None
        rig.gateway.stop()
        identifies = sum(1 for f in rig.fake.frames if f.get("op") == "identify")
        await _start_gateway(rig)
        await rig.until(
            lambda: sum(1 for f in rig.fake.frames if f.get("op") == "identify") > identifies,
            "the new identify",
        )
        reset = await rig.fake.trigger("Start over.", thread_id=first.thread_id, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(reset.run_id), "the second run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert rig.fake.run_state(reset.run_id).state == "completed", gateway_log(rig)
        after = rig.fake.session_reports(first.thread_id)[-1]
        assert after["started"] is True
        assert after["external_session_ref"] != before, gateway_log(rig)


async def test_bind_takes_a_session_over_or_fails_open(world: HermesWorld) -> None:
    from fake_hermes_kit import _start_gateway

    script = [ScriptTurn(text=(f"Answer {n}.",), paced=True) for n in range(5)]
    async with hermes_rig(world, script) as rig:
        fake = rig.fake

        async def finish(triggered: Any, what: str) -> None:
            try:
                await rig.until(lambda: rig.finished(triggered.run_id), what)
            except AssertionError:
                raise AssertionError(gateway_log(rig)) from None
            assert fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)

        source = await fake.trigger("Remember the boat.", session_mode="new")
        await finish(source, "the first run")
        taken = fake.session_reports(source.thread_id)[-1]["external_session_ref"]
        # A session that ran in another thread of this gateway process: Hermes v0.22.5 keeps it
        # on that thread's route, and a8b0bc moves it, but the other thread's next /new ends it
        # there, so the adapter fails open instead of binding on every version (09 17.4,
        # D-HERMES-MAIN-4).
        other = await fake.trigger("Hello.", session_mode="new")
        await finish(other, "the second run")
        fake.start_session(other.thread_id, taken, started=True)
        refused = await fake.trigger("Go on.", thread_id=other.thread_id, session_mode="bind")
        await finish(refused, "the bind of a live session")
        report = fake.session_reports(other.thread_id)[-1]
        assert report["bind_failed"] == "session_missing", gateway_log(rig)
        assert report["external_session_ref"] != taken
        # After a restart the session is live nowhere: another thread takes it over (an import
        # or a rebinding).
        assert rig.gateway is not None
        rig.gateway.stop()
        identifies = sum(1 for f in fake.frames if f.get("op") == "identify")
        await _start_gateway(rig)
        await rig.until(
            lambda: sum(1 for f in fake.frames if f.get("op") == "identify") > identifies,
            "the new identify",
        )
        fake.start_session(other.thread_id, taken, started=False)
        bound = await fake.trigger("Go on.", thread_id=other.thread_id, session_mode="bind")
        await finish(bound, "the bound run")
        report = fake.session_reports(other.thread_id)[-1]
        assert report == {"external_session_ref": taken}, gateway_log(rig)
        # A session Hermes does not know: a new session, reported with bind_failed. The server
        # takes bind_failed only for a started row (09 9.5, else 409 session_not_bound), as
        # for an imported session that ran before.
        fake.start_session(other.thread_id, "20260101_000000_deadbeef", started=True)
        missing = await fake.trigger("Again.", thread_id=other.thread_id, session_mode="bind")
        await finish(missing, "the run of a missing session")
        report = fake.session_reports(other.thread_id)[-1]
        assert report["bind_failed"] == "session_missing", gateway_log(rig)
        assert report["external_session_ref"] not in (taken, "20260101_000000_deadbeef")


_SWITCH = """
import asyncio, json, sys, uuid
from types import SimpleNamespace
from gateway.config import Platform, PlatformConfig
import bothy_hermes_adapter.platform as module
# The gateway registers the platform at plugin discovery; this process runs no gateway.
Platform._add_pseudo_member(sys.argv[1])
module._session_known = lambda session_id: True
platform = module.ServerPlatform(PlatformConfig(enabled=True), sys.argv[1])
sent = []
async def control(thread_id, text):
    sent.append(text)
platform._control_command = control
holder, thread = uuid.uuid4(), uuid.uuid4()
platform._ran_here.update({"elsewhere": holder, "here": thread})
turn = SimpleNamespace(
    thread_id=thread, channel_id=uuid.uuid4(), user_id=uuid.uuid4(), user_name="Alex"
)
other = asyncio.run(platform.switch_session(turn, "bind", "elsewhere"))
own = asyncio.run(platform.switch_session(turn, "bind", "here"))
print(json.dumps({"other": str(other), "own": str(own), "sent": sent}))
"""


async def test_switch_session_fails_open_for_a_session_live_in_another_thread(
    world: HermesWorld,
) -> None:
    """D-HERMES-MAIN-4 on the method itself: ``_ran_here`` naming another thread sends no
    ``/resume`` and gives a new session; the thread's own session still binds."""
    import asyncio
    import json
    import subprocess

    from fake_hermes_kit import PLATFORM_KEY

    async with hermes_rig(world, [], start=False) as rig:
        done = await asyncio.to_thread(
            subprocess.run,
            [str(world.python), "-c", _SWITCH, PLATFORM_KEY],
            env=rig.env,
            cwd=rig.homes.work,
            capture_output=True,
            text=True,
            check=False,
        )
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result == {"other": "new", "own": "bound", "sent": ["/resume here --all"]}


_WRITE_SESSIONS = """
import warnings
warnings.simplefilter("ignore")
from hermes_state import SessionDB
with SessionDB() as db:
    db.create_session("20261118_000000_titled", "cli")
    db.set_session_title("20261118_000000_titled", "Trip to Rome")
    db.create_session("20261118_000000_untitled", "cli")
"""

_READ_SESSIONS = """
import importlib.util, json, sys, uuid
from gateway.config import Platform, PlatformConfig
import bothy_hermes_adapter.platform as module
Platform._add_pseudo_member(sys.argv[1])
platform = module.ServerPlatform(PlatformConfig(enabled=True), sys.argv[1])
ids = {"titled": "20261118_000000_titled", "untitled": "20261118_000000_untitled",
       "missing": "20261118_000000_missing"}
threads = {name: uuid.uuid4() for name in ids}
platform._sessions.update({threads[name]: sid for name, sid in ids.items()})
print(json.dumps({
    "titles": {name: platform.session_title(threads[name]) for name in ids},
    "known": {name: module._session_known(sid) for name, sid in ids.items()},
    "storage_interface": importlib.util.find_spec("persistence_assembly") is not None,
    "hermes_state_loaded": "hermes_state" in sys.modules,
}))
"""


async def test_session_title_and_bind_check_read_the_pinned_store(world: HermesWorld) -> None:
    """D-HAM-1: the automatic title and the bind check read Hermes' session store, through its
    storage interface where Hermes has one (never the deprecated ``hermes_state``)."""
    import asyncio
    import json
    import subprocess

    from fake_hermes_kit import PLATFORM_KEY

    async with hermes_rig(world, [], start=False) as rig:
        runs = []
        for script in (_WRITE_SESSIONS, _READ_SESSIONS):
            runs.append(
                await asyncio.to_thread(
                    subprocess.run,
                    [str(world.python), "-c", script, PLATFORM_KEY],
                    env=rig.env,
                    cwd=rig.homes.work,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            )
    for done in runs:
        assert done.returncode == 0, done.stderr
    result = json.loads(runs[1].stdout.strip().splitlines()[-1])
    assert result["titles"] == {"titled": "Trip to Rome", "untitled": None, "missing": None}
    assert result["known"] == {"titled": True, "untitled": True, "missing": False}
    # The pinned Hermes has the storage interface: the fallback to ``hermes_state`` (a stand-in
    # with a deprecation warning since v1.0.0) must never be taken against it.
    assert result["storage_interface"] is True
    assert result["hermes_state_loaded"] is False


_OLD_MODULE_NAMES = """
import json, sys, types

# A Hermes before the module moves of main 68a579f098e5 and 2a99d9c5d743: the new modules are
# missing, the old ones carry the names. The process registry of the pinned Hermes imports the
# new delegation module itself, so it is loaded first; a None entry in sys.modules then fails
# the import.
import tools.process_registry
for name in (
    "agent.subagents.background",
    "speech.transcription.transcriber",
    "agent.hook_output_spill",
):
    sys.modules[name] = None
delegation = types.ModuleType("tools.async_delegation")
transcription = types.ModuleType("tools.transcription_tools")
spill = types.ModuleType("tools.hook_output_spill")
spill.get_spill_config = lambda: {}
for name in ("get_durable_delegation", "interrupt_for_session", "list_async_delegations"):
    setattr(delegation, name, lambda *args, _name=name, **kwargs: _name)
for name in ("_get_provider", "_load_stt_config", "is_stt_enabled"):
    setattr(transcription, name, lambda *args, _name=name, **kwargs: _name)
sys.modules["tools.async_delegation"] = delegation
sys.modules["tools.transcription_tools"] = transcription
sys.modules["tools.hook_output_spill"] = spill
import bothy_hermes_adapter.platform as module
print(json.dumps({
    "delegation": module.list_async_delegations is delegation.list_async_delegations
    and module.get_durable_delegation is delegation.get_durable_delegation
    and module.interrupt_for_session is delegation.interrupt_for_session,
    "transcription": module.is_stt_enabled is transcription.is_stt_enabled
    and module._get_provider is transcription._get_provider
    and module._load_stt_config is transcription._load_stt_config,
    "spill": module.hermes_config.get_spill_config is spill.get_spill_config,
}))
"""


async def test_platform_binds_the_old_module_names_of_an_older_hermes(world: HermesWorld) -> None:
    """The platform imports the delegation units, speech-to-text and the hook spill limit under
    their old names (``tools.async_delegation``, ``tools.transcription_tools``,
    ``tools.hook_output_spill``) on a Hermes before the module moves of main 68a579f098e5 and
    2a99d9c5d743, which has no ``agent.subagents.background``, no
    ``speech.transcription.transcriber`` and no ``agent.hook_output_spill``."""
    import asyncio
    import json
    import subprocess

    async with hermes_rig(world, [], start=False) as rig:
        done = await asyncio.to_thread(
            subprocess.run,
            [str(world.python), "-c", _OLD_MODULE_NAMES],
            env=rig.env,
            cwd=rig.homes.work,
            capture_output=True,
            text=True,
            check=False,
        )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1]) == {
        "delegation": True,
        "transcription": True,
        "spill": True,
    }


# Hermes' stream consumer sends the text in front of a tool call from a queue of its own, which the
# gateway's loop drains when it comes to it. This plugin holds that send until Hermes' agent loop
# reported its end, as a loaded machine does.
_LATE_SEND = """
import asyncio
import bothy_hermes_adapter.platform as module

send = module.ServerPlatform.send


async def late(self, chat_id, content, reply_to=None, metadata=None):
    if content.strip() == {interim!r}:
        async with asyncio.timeout(30):
            while any(turn.hermes_open for turn in self.handler._turns.values()):
                await asyncio.sleep(0.01)
        print("the interim text was held", flush=True)
    return await send(self, chat_id, content, reply_to, metadata)


def register(ctx):
    module.ServerPlatform.send = late
"""


# A loaded loop comes to Hermes' stream consumer only when the whole reply is in its queue: the
# adapter's hook for the reply then waits behind the consumer's send.
_BUSY_LOOP = """
import time
from gateway.stream_consumer import GatewayStreamConsumer

drain = GatewayStreamConsumer._drain_queue


def busy(self):
    time.sleep(0.3)
    return drain(self)


def register(ctx):
    GatewayStreamConsumer._drain_queue = busy
"""


def _load_plugin(rig: HermesRig, code: str) -> None:
    plugin = rig.home / "plugins" / "late_send"
    plugin.mkdir()
    (plugin / "plugin.yaml").write_text("name: late_send\nversion: 0.0.1\n", encoding="utf-8")
    (plugin / "__init__.py").write_text(code, encoding="utf-8")
    path = rig.home / "config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    config["plugins"]["enabled"].append("late_send")
    path.write_text(yaml.safe_dump(config), encoding="utf-8")


@pytest.mark.parametrize("fails", [True, False], ids=["failed-request", "answer"])
async def test_interim_text_sent_after_the_loop_ended_is_no_message(
    world: HermesWorld, fails: bool
) -> None:
    """The text in front of a tool call stays progress when Hermes sends it only after the next
    request failed or the last reply came (D-ADAPTER-INTERIM-3)."""
    after = [ErrorTurn(message="the fake provider refused the request")] * 5
    script = [ScriptTurn(text=(INTERIM,), tool_calls=(TODO,), paced=True)]
    script += after if fails else [ScriptTurn(text=(ANSWER,), paced=True)]
    async with hermes_rig(world, script, texts=[ASK, ANSWER], start=False) as rig:
        _load_plugin(rig, _LATE_SEND.format(interim=INTERIM))
        await _start_gateway(rig)
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert "the interim text was held" in gateway_log(rig), gateway_log(rig)
        sent = texts(rig)
        assert all(INTERIM not in text for text in sent), gateway_log(rig)
        wanted = "the fake provider refused the request" if fails else ANSWER
        assert wanted in sent[-1], gateway_log(rig)
        assert any(INTERIM in e for e in _excerpts(rig, triggered.run_id)), gateway_log(rig)


async def test_interim_text_sent_before_the_adapter_heard_of_the_reply_is_no_message(
    world: HermesWorld,
) -> None:
    """The send waits for what Hermes reported before it (D-ADAPTER-INTERIM-3)."""
    script = [
        ScriptTurn(text=(INTERIM,), tool_calls=(TODO,)),
        ScriptTurn(text=(ANSWER,), paced=True),
    ]
    async with hermes_rig(world, script, texts=[ASK, ANSWER], start=False) as rig:
        _load_plugin(rig, _BUSY_LOOP)
        await _start_gateway(rig)
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert [m["content_md"] for m in rig.fake.messages] == [ANSWER], gateway_log(rig)


async def test_an_answer_to_a_followup_arrives_once_on_a_busy_loop(world: HermesWorld) -> None:
    """Hermes sends a text without a tool call and goes on: the adapter, which posts it as the
    answer to the follow-up, knows of the reply before the send (D-ADAPTER-INTERIM-3)."""
    stalled = "The build is at step three. I'll now check the log."
    script = [FIRST, ScriptTurn(text=(stalled,), hold="second"), WORKS, ScriptTurn(text=(FINAL,))]
    profile = followup_profile("draft")
    async with hermes_rig(
        world, script, profile=profile, texts=[ASK, QUESTION], tool_class="host", start=False
    ) as rig:
        _load_plugin(rig, _BUSY_LOOP)
        await _start_gateway(rig)
        triggered = await rig.fake.trigger(ASK, session_mode="new")
        await asyncio.to_thread(rig.model.wait_held, "first")
        message = await rig.fake.deliver_followup(triggered.run_id, QUESTION)
        await until(rig, lambda: delivered(rig, message), "the steered follow-up")
        rig.model.release("first")
        await asyncio.to_thread(rig.model.wait_held, "second")
        await asyncio.sleep(1.0)  # the consumer has drained the round before
        rig.model.release("second")
        await until(rig, lambda: rig.finished(triggered.run_id), "the end of the run")
        assert texts(rig) == [stalled, FINAL], gateway_log(rig)
