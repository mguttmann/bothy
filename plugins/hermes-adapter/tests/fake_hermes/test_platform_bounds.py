# SPDX-License-Identifier: Apache-2.0
"""Waits with an end, callbacks without a guessed thread, bounded state, and the Hermes internals.

Each probe runs `ServerPlatform` in the pinned Hermes without a gateway
(AUD-PKG-Q20-hermes-adapter):

* #1306: the wait for Hermes' startup restore ends at ``hermes_adapter.ready_timeout`` (also for
  a runner without the restore flag), and the wait for a turn's completion ends once Hermes runs
  nothing for the thread's session at two looks ``hermes_adapter.turn_check_interval`` apart;
  the platform is connected only once the server's event source is ready.
* #1307: a callback without a thread in its metadata or in Hermes' session variable belongs to
  no thread, also when the process knows exactly one thread of the channel.
* #1308: the thread sources are bounded, a run's context leaves the process after the turn, and
  sessions past the store's retention leave the platform's maps.
* #1165: every Hermes internal the adapter uses exists in the pinned version, and a missing one
  is named; the old module names it imports (``tools.approval``, ``tools.clarify_gateway``,
  ``tools.process_registry``, ``tools.slash_confirm``) give Hermes' own objects.
* HERMES-PIN-064c0c9df2d1: with two approvals of a session pending in Hermes' own gate, a card's
  answer goes to the request the card shows, never to the older one.
"""

from __future__ import annotations

import json
import subprocess

import pytest
from fake_hermes_kit import HermesWorld, _bare_env, collect_coverage

_PROBE = """
import asyncio, json, sys, tempfile, uuid
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from gateway.config import Platform, PlatformConfig
from gateway.run import GatewayRunner
import bothy_hermes_adapter.platform as module
from bothy_hermes_adapter.context_format import MESSAGE_RULE, ComposedUserSide, UserSideContext
from bothy_hermes_adapter.runtime import TurnOutcome, TurnRequest
from bothy_hermes_adapter.store import SESSION_RETENTION_SECONDS, CallbackStore

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://example.invalid/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": "/nonexistent/token",
    "hermes_adapter.ready_timeout": "300ms",
    "hermes_adapter.turn_check_interval": "50ms",
}
C, T = uuid.uuid4(), uuid.uuid4()


class Handler:
    def __init__(self):
        self.calls = []
        self.person = False

    def person_waits(self, thread):
        return self.person

    def on_draft(self, thread, text):
        self.calls.append(["draft", str(thread)])

    def on_status(self, thread, text):
        self.calls.append(["status", str(thread)])

    def on_tool_event(self, thread, *args):
        self.calls.append(["tool", str(thread)])

    async def on_edit(self, thread, message_id, text, finalize):
        self.calls.append(["edit", str(thread)])
        return True

    async def on_file(self, thread, path, kind, caption, name):
        self.calls.append(["file", str(thread)])
        return SimpleNamespace(message_id="m", error=None)

    async def on_card(self, thread, request):
        self.calls.append(["card", str(thread)])
        return True


def turn(thread, user_side=None):
    return TurnRequest(
        run_id=uuid.uuid4(), thread_id=thread, channel_id=C, user_id=uuid.uuid4(),
        user_name="p", message_id=uuid.uuid4(), user_text="hi",
        user_side=user_side or UserSideContext(),
    )


async def main():
    out = {}
    p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
    assert p.settings is not None, p.config_error
    loop = p._loop = asyncio.get_running_loop()

    # 1165: the internals of the pinned version, and a Hermes without them.
    out["missing_pin"] = module.hermes_internals_missing(GatewayRunner, p)
    out["missing_none"] = module.hermes_internals_missing(None, SimpleNamespace())
    # The old module names the adapter imports reach the objects Hermes uses itself (on a Hermes
    # that moved them, through its compat shims): the same functions, the same registry.
    import importlib
    shims = {n: importlib.import_module(n) for n in (
        "tools.approval", "tools.clarify_gateway", "tools.process_registry", "tools.slash_confirm")}
    out["shims"] = {name: shim.__name__ for name, shim in shims.items()}
    out["shims_bound"] = [
        module.resolve_gateway_approval is shims["tools.approval"].resolve_gateway_approval,
        module.resolve_gateway_clarify is shims["tools.clarify_gateway"].resolve_gateway_clarify,
        module.get_clarify_timeout is shims["tools.clarify_gateway"].get_clarify_timeout,
        module.process_registry is shims["tools.process_registry"].process_registry,
        module.slash_confirm is shims["tools.slash_confirm"],
        callable(module.slash_confirm.resolve),
    ]

    # 1306: the restore wait ends; fail closed without the flag; a ready runner passes.
    for name, runner in (
        ("restoring", SimpleNamespace(_startup_restore_in_progress=True)),
        ("no_flag", SimpleNamespace()),
        ("ready", SimpleNamespace(_startup_restore_in_progress=False)),
    ):
        p.gateway_runner = runner
        try:
            await asyncio.wait_for(p._hermes_ready(), 5)
            out[name] = "ready"
        except TimeoutError:
            out[name] = "timeout"

    # 1306: connected only when the event source is ready.
    out["connected_before"] = p.is_connected
    p._source_ready()
    out["connected_after"] = p.is_connected

    # 1306: a turn whose completion never comes while Hermes runs nothing for the session.
    running = {"value": False}
    p.gateway_runner = SimpleNamespace(
        _session_key_for_source=lambda source: "k",
        _is_session_running=lambda key: running["value"],
    )
    p._remember_source(turn(T))

    async def accepted_only(event):
        event._gateway_accepted = True

    p.handle_message = accepted_only
    event = p._event(T, "hi", control=False)
    out["lost_turn"] = str(await asyncio.wait_for(p._dispatch(event), 5))
    running["value"] = True
    try:
        await asyncio.wait_for(p._dispatch(p._event(T, "hi", control=False)), 0.5)
        out["busy_turn"] = "ended"
    except TimeoutError:
        out["busy_turn"] = "waits"

    async def dropped(event):
        return None

    p.handle_message = dropped
    out["dropped_turn"] = str(await asyncio.wait_for(p._dispatch(p._event(T, "x")), 5))

    # 1307: no metadata, no session variable: no thread, though the channel has one thread.
    h = p.handler = Handler()
    out["thread_without"] = p._thread(str(C)) is None
    out["thread_meta"] = str(p._thread(str(C), {"thread_id": str(T)})) == str(T)
    draft = await p.send_draft(str(C), 1, "x")
    edit = await p.edit_message(str(C), "m-1", "x")
    p.set_status_text(str(C), "working")
    p.format_tool_event(SimpleNamespace(chat_id=str(C), preview="ls"))
    doc = await p.send_document(str(C), "/etc/hosts")
    card = await p.send_clarify(str(C), "Which?", ["a"], "c1", "k")
    await asyncio.sleep(0)
    out["unrouted"] = list(h.calls)
    out["results"] = [draft.success, edit.success, doc.success, card.success]
    await p.send_draft(str(C), 1, "x", metadata={"thread_id": str(T)})
    out["routed"] = h.calls

    # 1308: the sources are bounded.
    for _ in range(module._KNOWN_MESSAGES + 5):
        p._remember_source(turn(uuid.uuid4()))
    out["sources"] = len(p._sources)

    # D-HERMES-V1-11: toolsets that cannot be read leave the rule for the message tool out, and
    # the turn goes on.
    def unreadable():
        raise OSError("no config")

    listed = {module.MESSAGE_TOOLSET}
    for name, toolsets in (("listed", lambda: listed), ("unreadable", unreadable)):
        p.loaded_toolsets = toolsets
        out[f"rule_{name}"] = MESSAGE_RULE in p._user_side(turn(T)).instructions

    # 1308: the context leaves the process after the turn, taken or not; the rules stay.
    side = ComposedUserSide("RULES", "MESSAGE TEXT")
    p._user_side = lambda request: side
    taken = {}

    async def takes(event):
        taken["first"] = p._user_side_context(T)
        return TurnOutcome.COMPLETED

    async def skips(event):
        return TurnOutcome.FAILED

    for name, dispatch in (("taken", takes), ("skipped", skips)):
        p._dispatch = dispatch
        await p.start_turn(turn(T))
        kept = p._user_sides[T]
        out[f"side_{name}"] = [kept[0].instructions, kept[0].context, kept[1]]
    out["first_context"] = taken["first"]
    out["later_context"] = p._user_side_context(T)

    # D-HERMES-V1-12: once a person writes into a member's run, its later turns get the rule for
    # the message tool, also those Hermes starts itself.
    p._user_side = lambda request: ComposedUserSide("RULE" if request.person else "NONE", "TEXT")
    p._dispatch = takes
    await p.start_turn(replace(turn(T), person=False))
    out["member_turn"] = [taken["first"], p._user_side_context(T)]
    h.person = True
    out["person_wrote"] = p._user_side_context(T)

    # 1308: a session past the store's retention leaves the maps with its row.
    store = CallbackStore(Path(tempfile.mkdtemp()) / "hermes.sqlite3")
    old = uuid.uuid4()
    await store.put_session(old, "s-old", None, now=1000.0)
    p._sessions[old], p._parents[old] = "s-old", "s-parent"
    p._sessions[T] = "s-new"
    await p._put_session(store, T, "s-new", None)
    out["sessions"] = sorted(str(t) == str(T) for t in p._sessions)
    out["parents"] = len(p._parents)
    await store.close()
    print(json.dumps(out))


asyncio.run(main())
"""


# Hermes' own start (`GatewayRunner._start_aggregate_connect_results`, the path that stamps the
# platform status after ``connect`` returned) against a `ServerPlatform` whose SDK loop still
# waits for the restore: Hermes publishes it ``retrying``, and ``connected`` only after the
# server's event source is ready (AUD-PKG-Q20/1). A disconnect during the restore wait ends it.
_CONNECT_PROBE = """
import asyncio, json, os, sys, tempfile, uuid
from pathlib import Path
from types import SimpleNamespace
from gateway.config import Platform, PlatformConfig
from gateway.run import GatewayRunner
import bothy_hermes_adapter.platform as module

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
token = Path(tempfile.mkdtemp()) / "token"
token.write_text("t" * 40)
os.chmod(token, 0o600)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://127.0.0.1:9/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": str(token),
}


async def stamped(p):
    published = []
    runner = SimpleNamespace(
        _publish_primary_adapter=lambda platform, adapter: None,
        _update_platform_runtime_status=lambda platform, **kw: published.append(
            [kw.get("platform_state"), kw.get("error_message") is not None]
        ),
        _safe_adapter_disconnect=None,
    )
    await GatewayRunner._start_aggregate_connect_results(
        runner, [(Platform(KEY), p, None, "ok", None)], [], []
    )
    return published


async def main():
    out = {}
    p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
    assert p.settings is not None, p.config_error

    async def agent_id(settings, credentials):
        return uuid.uuid4()

    p._agent_id = agent_id
    # A restore that does not end keeps the SDK loop from reaching the server.
    p.gateway_runner = SimpleNamespace(_startup_restore_in_progress=True)
    out["connect"] = await asyncio.wait_for(p.connect(), 20)
    out["waiting"] = [p.is_connected, p.send_path_degraded, await stamped(p)]
    p._source_ready()
    out["ready"] = [p.is_connected, p.send_path_degraded, await stamped(p)]
    await asyncio.wait_for(p.disconnect(), 10)
    out["disconnected"] = [p.is_connected, p.send_path_degraded]
    out["reconnect"] = await asyncio.wait_for(p.connect(is_reconnect=True), 20)
    out["rewaiting"] = [p.is_connected, p.send_path_degraded]
    await asyncio.wait_for(p.disconnect(), 10)
    print(json.dumps(out))


asyncio.run(main())
"""


# Two agent threads wait in Hermes' own approval gate for the same session; Hermes shows each
# prompt through ``send_exec_approval`` with the ID of its request.
_APPROVAL_PROBE = """
import asyncio, json, sys, threading, uuid
from types import SimpleNamespace
from approval import gate
from gateway.config import Platform, PlatformConfig
import bothy_hermes_adapter.platform as module
from bothy_hermes_adapter.runtime import OpenCard

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://example.invalid/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": "/nonexistent/token",
}
SESSION, T = "agent:main:thread", uuid.uuid4()


class Handler:
    def __init__(self):
        self.requests = []

    async def on_card(self, thread, request):
        self.requests.append(request)
        return True


def commands():
    return sorted(str(d["command"]) for d in gate.list_gateway_approvals(SESSION))


async def main():
    out = {}
    p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
    h = p.handler = Handler()
    asked = asyncio.Queue()
    loop = asyncio.get_running_loop()
    results = {}

    def ask(name):
        data = {"command": name, "description": name, "pattern_key": name, "pattern_keys": [name]}
        notify = lambda d: loop.call_soon_threadsafe(asked.put_nowait, dict(d))
        results[name] = gate._await_gateway_decision(SESSION, notify, data)

    waiting = {}
    for name in ("first", "second", "third"):
        waiting[name] = threading.Thread(target=ask, args=(name,), daemon=True)
        waiting[name].start()
        data = await asyncio.wait_for(asked.get(), 10)
        sent = await p.send_exec_approval(
            str(uuid.uuid4()), name, SESSION, name,
            metadata={"thread_id": str(T)}, request_id=data["request_id"],
        )
        assert sent.success, sent.error
    shown = {r.question.count(n) and n: r for r in h.requests for n in waiting if n in r.question}
    card = {n: OpenCard(uuid.uuid4(), r, uuid.uuid4(), {}) for n, r in shown.items()}
    click = f"appr:{shown['second'].hermes_id}:once"
    out["pending"] = commands()
    out["click"] = await p.resolve_callback(card["second"], click, {})
    out["after_click"] = commands()
    out["typed"] = await p.answer_card(card["third"], "no")
    out["after_typed"] = commands()
    # The request is settled: a second answer reaches no other one.
    out["again"] = await p.resolve_callback(card["second"], click, {})
    out["after_again"] = commands()
    for name in ("second", "third"):
        await asyncio.to_thread(waiting[name].join, 10)
    out["results"] = {n: r.get("choice") for n, r in results.items()}
    print(json.dumps(out))


asyncio.run(main())
"""


def test_an_answer_goes_to_the_approval_its_card_shows(world: HermesWorld) -> None:
    out = _probe(world, _APPROVAL_PROBE)
    assert out["pending"] == ["first", "second", "third"]
    assert (out["click"], out["after_click"]) == ("once", ["first", "third"])
    assert (out["typed"], out["after_typed"]) == ("deny", ["first"])
    assert (out["again"], out["after_again"]) == (None, ["first"])
    assert out["results"] == {"second": "once", "third": "deny"}


def test_hermes_shows_the_platform_connected_only_when_the_source_is_ready(
    world: HermesWorld,
) -> None:
    out = _probe(world, _CONNECT_PROBE)
    assert out["connect"] is True
    assert out["waiting"] == [False, True, [["retrying", True]]]
    assert out["ready"] == [True, False, [["connected", False]]]
    assert out["disconnected"] == [False, False]
    assert out["reconnect"] is True
    assert out["rewaiting"] == [False, True]


def _probe(world: HermesWorld, script: str = _PROBE) -> dict[str, object]:
    out = subprocess.run(
        [str(world.python), "-c", script, "probe"],
        capture_output=True,
        text=True,
        check=False,
        env={**_bare_env(), "HOME": str(world.root / "probe-home")},
        timeout=120,
    )
    assert out.returncode == 0, out.stderr[-3000:]
    found: dict[str, object] = json.loads(out.stdout.strip().splitlines()[-1])
    return found


def test_platform_waits_callbacks_state_and_internals(world: HermesWorld) -> None:
    out = _probe(world)
    # 1165
    assert out["missing_pin"] == []
    assert out["shims_bound"] == [True] * 6, out["shims"]
    assert out["missing_none"] == [
        "GatewayRunner._startup_restore_in_progress",
        "GatewayRunner._session_key_for_source",
        "GatewayRunner._is_session_running",
        "GatewayRunner._enrich_message_with_transcription",
        "BasePlatformAdapter._session_tasks",
    ]
    # 1306
    assert (out["restoring"], out["no_flag"], out["ready"]) == ("timeout", "timeout", "ready")
    assert (out["connected_before"], out["connected_after"]) == (False, True)
    assert out["lost_turn"] == "failed"
    assert out["busy_turn"] == "waits"
    assert out["dropped_turn"] == "failed"
    # 1307
    assert out["thread_without"] is True
    assert out["thread_meta"] is True
    assert out["unrouted"] == []
    assert out["results"] == [True, False, False, False]
    assert [c[0] for c in out["routed"]] == ["draft"]  # type: ignore[union-attr]
    assert (out["rule_listed"], out["rule_unreadable"]) == (True, False)
    # 1308
    assert out["sources"] == 4096
    assert out["side_taken"] == ["RULES", "", True]
    assert out["side_skipped"] == ["RULES", "", True]
    assert out["first_context"] == {"context": "RULES\n\nMESSAGE TEXT"}
    assert out["later_context"] == {"context": "RULES"}
    assert out["member_turn"] == [{"context": "NONE\n\nTEXT"}, {"context": "NONE"}]
    assert out["person_wrote"] == {"context": "RULE"}
    assert out["sessions"] == [True]
    assert out["parents"] == 0


_MULTIPLEX_PROBE = """
import json, sys, threading, uuid
from gateway.config import Platform, PlatformConfig
from agent.secret_scope import current_secret_scope, set_multiplex_active
import bothy_hermes_adapter.platform as module

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://example.invalid/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": "/nonexistent/token",
}
p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
# A multiplexing gateway (gateway.multiplex_profiles): a secret read without a profile scope
# fails closed. The adapter's heartbeat reads the credential kind, the toolsets and speech to text,
# and its connect the busy input mode, from its own loop, outside every turn, so it must bind its
# profile's scope itself. The speech to text client is a stub: nothing leaves the host.
import asyncio, io, wave
from types import SimpleNamespace
import speech.transcription.cloud as cloud
from gateway.run import GatewayRunner

stt_keys = []


def stub_client(api_key, base_url, file_path, label, run):
    stt_keys.append(bool(api_key))
    return {"success": True, "transcript": "probe transcript", "provider": "groq"}


cloud._with_openai_client = stub_client
runner = GatewayRunner.__new__(GatewayRunner)
runner.config = SimpleNamespace(stt_enabled=True)
p.gateway_runner = runner
buf = io.BytesIO()
with wave.open(buf, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    w.writeframes(bytes(3200))
AUDIO = buf.getvalue()
set_multiplex_active(True)
out = {}


def read():
    reads = (
        ("credential", p.resolved_credential),
        ("toolsets", p.loaded_toolsets),
        ("voice", p.voice_input),
        ("busy", p.busy_input_mode),
        ("media_limit", p.media_limit),
        ("transcript", lambda: asyncio.run(p.transcribe(AUDIO, "a.wav", "audio/wav")).transcript),
    )
    for name, call in reads:
        try:
            value = call()
            if name == "credential":
                value = value.key_type
            out[name] = sorted(value) if name == "toolsets" else value
        except Exception as exc:
            out[name] = type(exc).__name__
    out["stt_keys"] = stt_keys
    # Inside a bound scope (a turn) the adapter binds nothing of its own.
    from agent.secret_scope import reset_secret_scope, set_secret_scope

    token = set_secret_scope({"PROBE": "turn"})
    try:
        p.loaded_toolsets()
        out["nested"] = dict(current_secret_scope() or {})
    finally:
        reset_secret_scope(token)
    # A Hermes without owner_secret_scope: the profile's own files, stamped with its home.
    module.hermes_config._owner_scope = None
    try:
        out["fallback"] = p.resolved_credential().key_type
    except Exception as exc:
        out["fallback"] = type(exc).__name__
    out["scope_after"] = current_secret_scope() is None


worker = threading.Thread(target=read)
worker.start()
worker.join()
print(json.dumps(out))
"""


@pytest.mark.parametrize("key_in", ["dotenv", "environ"])
def test_heartbeat_reads_work_on_a_multiplexing_gateway(world: HermesWorld, key_in: str) -> None:
    """Live 2026-12-08: every heartbeat on v1.0.0 with multiplexing logged UnscopedSecretError,
    the mode became unknown and every run was refused (billing_mode_mismatch).

    The key lives only in the profile's ``.env`` or only in the process environment (an env-only
    key of the launch profile, as with ``op run`` or a service manager): an ``api_key`` answer
    proves the bound scope is the one Hermes binds for a turn of that profile.
    """
    home = world.root / f"multiplex-home-{key_in}"
    home.mkdir(parents=True, exist_ok=True)
    key, stt = "sk-ant-api03-probe", "probe-not-a-key"
    keys = f"ANTHROPIC_API_KEY={key}\nGROQ_API_KEY={stt}\n"
    (home / ".env").write_text(keys if key_in == "dotenv" else "", encoding="utf-8")
    (home / "config.yaml").write_text(
        "model:\n  provider: anthropic\n  default: claude-probe\n"
        "stt:\n  enabled: true\n  provider: groq\n"
        "display:\n  busy_input_mode: queue\n",
        encoding="utf-8",
    )
    # An empty managed scope: the machine's /etc/hermes must not reach the probe.
    managed = world.root / f"multiplex-managed-{key_in}"
    managed.mkdir(exist_ok=True)
    env = {
        **_bare_env(),
        "HOME": str(world.root / "probe-home"),
        "HERMES_HOME": str(home),
        "HERMES_MANAGED_DIR": str(managed),
        "COVERAGE_PROCESS_START": str(world.coverage_rc),
    }
    if key_in == "environ":
        env.update(ANTHROPIC_API_KEY=key, GROQ_API_KEY=stt)
    out = subprocess.run(
        [str(world.python), "-c", _MULTIPLEX_PROBE, "probe"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=120,
    )
    assert out.returncode == 0, out.stderr[-3000:]
    found = json.loads(out.stdout.strip().splitlines()[-1])
    expected = {
        "credential": "api_key",
        "voice": True,
        "busy": "queue",
        "transcript": "probe transcript",
        "stt_keys": [True],
        "nested": {"PROBE": "turn"},
        # The fallback reads the profile's files only: an env-only key is not among them.
        "fallback": "api_key" if key_in == "dotenv" else "AuthError",
        "scope_after": True,
    }
    varying = ("toolsets", "media_limit")
    assert {k: v for k, v in found.items() if k not in varying} == expected, found
    assert isinstance(found["toolsets"], list), found
    assert isinstance(found["media_limit"], int), found


_OWNER_SCOPE_PROBE = """
import json, sys, uuid
from gateway.config import Platform, PlatformConfig
from gateway.run import GatewayRunner
import hermes_cli.profile_env as profile_env
from tui_gateway.launch_profile_policy import owner_secret_scope
import bothy_hermes_adapter.platform as module

KEY = sys.argv[1]
Platform._add_pseudo_member(KEY)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://example.invalid/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": "/nonexistent/token",
}
p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
config = module.hermes_config
out = {
    "owner_scope": config._owner_scope is owner_secret_scope,
    "process_home": getattr(config, "_is_process_home", None) is profile_env.is_process_home,
    "missing": module.hermes_internals_missing(GatewayRunner, p),
}
# The silent fallback of 2026-12-17 (the import of the binding failed): it must be named.
config._owner_scope = None
out["missing_without"] = module.hermes_internals_missing(GatewayRunner, p)
print(json.dumps(out))
"""


def test_owner_scope_binding_is_bound_against_the_pin(world: HermesWorld) -> None:
    """D-HERMES-V1-7: the adapter binds Hermes' own owner scope, never the files-only fallback.

    Against ``v1.0.6`` the import of ``agent.secret_scope._is_process_home`` failed (the function
    moved to ``hermes_cli.profile_env.is_process_home`` in ``v1.0.1``), so the adapter silently
    bound the profile's files only: an env-only key of the launch profile read as missing, as in
    the billing mode outage of 2026-12-08. A Hermes with secret scopes but without the binding is
    named as a missing internal (a warning and ``runtime_version_untested`` in every heartbeat).
    """
    out = _probe(world, _OWNER_SCOPE_PROBE)
    assert (out["owner_scope"], out["process_home"]) == (True, True), out
    assert out["missing"] == [], out
    assert out["missing_without"] == ["tui_gateway.launch_profile_policy.owner_secret_scope"], out


_LAYOUT_PROBE = """
import json, sys, uuid
import hermes_cli.profile_env as profile_env
import agent.secret_scope as secret_scope
from tui_gateway.launch_profile_policy import owner_secret_scope
from gateway.config import Platform, PlatformConfig
from gateway.run import GatewayRunner

LAYOUT, KEY = sys.argv[1], sys.argv[2]
is_process_home = profile_env.is_process_home
# Hermes' own modules keep the pin's bindings; only what the adapter imports is laid out older.
del profile_env.is_process_home
if LAYOUT == "v1.0.0":  # the function still lived in agent.secret_scope
    secret_scope._is_process_home = is_process_home
import bothy_hermes_adapter.platform as module
profile_env.is_process_home = is_process_home

Platform._add_pseudo_member(KEY)
EXTRA = {
    "hermes_adapter.platform_key": KEY,
    "hermes_adapter.server_url": "https://example.invalid/api/v1",
    "hermes_adapter.instance_id": str(uuid.uuid4()),
    "hermes_adapter.token_file": "/nonexistent/token",
}
p = module.ServerPlatform(PlatformConfig(enabled=True, extra=dict(EXTRA)), KEY)
config = module.hermes_config
print(json.dumps({
    "owner_scope": config._owner_scope is owner_secret_scope,
    "process_home": getattr(config, "_is_process_home", None) is is_process_home,
    "scope_missing": config.owner_scope_missing(),
    "missing": module.hermes_internals_missing(GatewayRunner, p),
}))
"""


@pytest.mark.parametrize(
    ("layout", "expected"),
    [
        (
            "v1.0.0",
            {"owner_scope": True, "process_home": True, "scope_missing": False, "missing": []},
        ),
        (
            "neither",
            {
                "owner_scope": False,
                "process_home": False,
                "scope_missing": True,
                "missing": ["tui_gateway.launch_profile_policy.owner_secret_scope"],
            },
        ),
    ],
)
def test_owner_scope_binding_follows_the_hermes_layout(
    world: HermesWorld, layout: str, expected: dict[str, object]
) -> None:
    """D-HERMES-V1-8: the adapter finds ``_is_process_home`` where the running Hermes keeps it.

    ``v1.0.0`` has it as ``agent.secret_scope._is_process_home`` (before the move to
    ``hermes_cli.profile_env.is_process_home`` in ``v1.0.1``): the adapter binds Hermes' owner
    scope from there. A Hermes with secret scopes but the function in neither place leaves the
    adapter without the binding, and the platform names it as a missing internal at connect.
    """
    out = subprocess.run(
        [str(world.python), "-c", _LAYOUT_PROBE, layout, f"layout_{layout.replace('.', '_')}"],
        capture_output=True,
        text=True,
        check=False,
        env={
            **_bare_env(),
            "HOME": str(world.root / "probe-home"),
            "COVERAGE_PROCESS_START": str(world.coverage_rc),
        },
        timeout=120,
    )
    collect_coverage(world)
    assert out.returncode == 0, out.stderr[-3000:]
    assert json.loads(out.stdout.strip().splitlines()[-1]) == expected, out.stdout
