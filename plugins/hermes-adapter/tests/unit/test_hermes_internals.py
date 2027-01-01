# SPDX-License-Identifier: Apache-2.0
"""The one place for Hermes internals (D-HERMES-FAST-UPDATE-2 to 4).

Without Hermes: fallbacks, the loud reporting, `missing` with its alternatives, the public plugin
API classification, the tested versions, and the static rule that every Hermes symbol the
adapter names for the type checker is declared in `INTERNALS` and that no module imports Hermes
at run time. Against the pinned Hermes: tests/fake_hermes/test_hermes_compat.py.
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import sys
import types
from pathlib import Path

import pytest
from hermes_harness.pin import PIN_FILE, load_pin
from hermes_modules import HERMES_TOP_LEVEL

import bothy_hermes_adapter
from bothy_hermes_adapter import hermes_internals as hi

PACKAGE = Path(bothy_hermes_adapter.__file__).resolve().parent
TYPINGS = Path(__file__).resolve().parents[2] / "typings"


@pytest.fixture(autouse=True)
def _fresh_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hi, "_FALLBACKS", {})


def _module(monkeypatch: pytest.MonkeyPatch, name: str, **attrs: object) -> types.ModuleType:
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    monkeypatch.setitem(sys.modules, name, module)
    return module


def _key(item: dict[str, object]) -> str:
    return f"{item['module']}:{item['name']}" if item["name"] else str(item["module"])


def test_resolve_takes_the_current_name_without_a_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def current() -> None: ...

    _module(monkeypatch, "hermes_cli.profile_env", is_process_home=current)
    with caplog.at_level(logging.WARNING):
        assert hi.resolve_optional("hermes_cli.profile_env:is_process_home") is current
    assert hi.fallbacks_used() == {}
    assert caplog.records == []


def test_resolve_falls_back_to_the_older_name_and_says_so(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def older() -> None: ...

    _module(monkeypatch, "hermes_cli.profile_env")
    _module(monkeypatch, "agent.secret_scope", _is_process_home=older)
    with caplog.at_level(logging.WARNING):
        assert hi.resolve_optional("hermes_cli.profile_env:is_process_home") is older
    assert hi.fallbacks_used() == {
        "hermes_cli.profile_env:is_process_home": "agent.secret_scope:_is_process_home"
    }
    assert [r.getMessage() for r in caplog.records] == [
        "Hermes internal hermes_cli.profile_env:is_process_home found under its older name "
        "agent.secret_scope:_is_process_home"
    ]


def test_resolve_of_a_missing_required_internal_raises_import_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _module(monkeypatch, "agent.hook_output_spill")
    _module(monkeypatch, "tools.hook_output_spill")
    with pytest.raises(ImportError, match=r"Hermes internal missing: agent\.hook_output_spill"):
        hi.resolve("agent.hook_output_spill:get_spill_config")
    assert hi.resolve_optional("agent.hook_output_spill:get_spill_config") is None


def test_resolve_refuses_an_undeclared_name() -> None:
    with pytest.raises(KeyError, match="not a declared Hermes internal"):
        hi.resolve("gateway.run:GatewayRunner")


def test_resolve_follows_attribute_paths_and_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    runner = type("GatewayRunner", (), {"_is_session_running": lambda self: True})
    _module(monkeypatch, "gateway.run", GatewayRunner=runner)
    assert hi.resolve("gateway.run:GatewayRunner._is_session_running") is not None
    confirm = _module(monkeypatch, "tools.slash_confirm")
    assert hi.resolve("tools.slash_confirm") is confirm


def test_missing_names_every_internal_without_hermes() -> None:
    # The unit tests run without Hermes: every declared internal is missing, each pair of
    # alternatives once from each side.
    found = hi.missing()
    names = {_key(m) for m in found}
    assert names == {i.name for i in hi.INTERNALS}
    assert all(m["public"] is None for m in found)
    kinds = {_key(m): m["reason"].split(";")[0] for m in found}
    assert kinds["gateway.config:Platform"] == "required"
    assert kinds["agent.secret_scope:set_secret_scope"] == "optional (degraded path)"


def test_missing_counts_an_internal_with_its_alternative_present_as_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _module(monkeypatch, "hermes_state", SessionDB=object)
    names = {_key(m) for m in hi.missing()}
    assert "persistence_assembly:open_persistence" not in names
    assert "persistence_assembly:profile_scope" not in names
    assert "hermes_state:SessionDB" not in names


def test_missing_marks_public_and_private_by_hermes_list(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data = tmp_path / "hermes_cli" / "data"
    data.mkdir(parents=True)
    (tmp_path / "hermes_cli" / "__init__.py").write_text("", encoding="utf-8")
    entries = ["gateway.config", "hermes_cli.config:load_config"]
    (data / "plugin_api.json").write_text(
        json.dumps({"groups": [{"entries": entries}]}), encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "hermes_cli", raising=False)
    found = {_key(m): m["public"] for m in hi.missing()}
    assert found["gateway.config:Platform"] is True
    assert found["hermes_cli.config:load_config"] is True
    assert found["hermes_cli.config:save_config"] is False
    assert found["gateway.run:GatewayRunner._is_session_running"] is False


@pytest.mark.parametrize(
    ("name", "public"),
    [
        ("gateway.config:Platform", True),
        ("gateway.platforms._shared:platform_gate_env", True),
        ("agent.secret_scope:set_secret_scope", True),
        ("agent.secret_scope:_is_process_home", False),
        ("hermes_cli.config:load_config", True),
        ("hermes_cli.config:save_config", False),
        ("gateway.platforms.event:MessageEvent._gateway_accepted", False),
        ("tools.slash_confirm", False),
        ("tools.approval", True),
    ],
)
def test_is_public_follows_hermes_rules(name: str, *, public: bool) -> None:
    entries = frozenset(
        {
            "gateway.config",
            "gateway.platforms._shared",
            "gateway.platforms.event",
            "agent.secret_scope",
            "hermes_cli.config:load_config",
            "tools:approval",
        }
    )
    assert hi.is_public(name, entries) is public


def test_an_instance_attribute_is_found_in_the_init_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class WithTasks:
        def __init__(self) -> None:
            self._session_tasks: dict[str, object] = {}

    class WithoutTasks:
        def __init__(self) -> None:
            self._session_tasks_lock = 1
            self.other = self._session_tasks_lock == 1

    name = "gateway.platforms.base:BasePlatformAdapter._session_tasks"
    _module(monkeypatch, "gateway.platforms.base", BasePlatformAdapter=WithTasks)
    assert hi.resolve_optional(name) is True
    _module(monkeypatch, "gateway.platforms.base", BasePlatformAdapter=WithoutTasks)
    assert hi.resolve_optional(name) is None


def test_the_accessors_behave_as_the_former_access_and_name_a_missing_symbol() -> None:
    bare = types.SimpleNamespace()
    assert hi.restore_in_progress(bare) is True  # not ready without the flag
    assert (
        hi.restore_in_progress(types.SimpleNamespace(_startup_restore_in_progress=False)) is False
    )
    assert hi.gateway_accepted(bare) is False  # dropped, fail closed
    assert hi.gateway_accepted(types.SimpleNamespace(_gateway_accepted=True)) is True
    with pytest.raises(
        hi.HermesInternalMissingError, match=r"GatewayRunner\._session_key_for_source"
    ):
        hi.session_running(bare, "source")
    with pytest.raises(
        hi.HermesInternalMissingError, match=r"GatewayRunner\._take_steer_before_eviction"
    ):
        hi.drop_steer(types.SimpleNamespace(_session_key_for_source=str), "source")
    with pytest.raises(hi.HermesInternalMissingError, match=r"BasePlatformAdapter\._session_tasks"):
        hi.session_tasks(bare)
    with pytest.raises(
        hi.HermesInternalMissingError, match=r"GatewayRunner\._enrich_message_with_transcription"
    ):
        asyncio.run(hi.transcribe(bare, ["a.ogg"]))

    async def enrich(text: str, paths: list[str]) -> tuple[str, list[str]]:
        return text, [f"heard {paths[0]}"]

    taken: list[tuple[str, str]] = []
    runner = types.SimpleNamespace(
        _session_key_for_source=lambda source: f"key-{source}",
        _take_steer_before_eviction=lambda key, source: taken.append((key, source)),
        _is_session_running=lambda key: key == "key-a",
        _enrich_message_with_transcription=enrich,
    )
    hi.drop_steer(runner, "a")
    assert taken == [("key-a", "a")]
    assert hi.session_running(runner, "a") is True
    assert hi.session_running(runner, "b") is False
    assert asyncio.run(hi.transcribe(runner, ["a.ogg"])) == ("", ["heard a.ogg"])
    with pytest.raises(
        hi.HermesInternalMissingError, match=r"BasePlatformAdapter\._set_fatal_error"
    ):
        hi.base_method(bare, "_set_fatal_error")
    assert hi.base_method(runner, "_is_session_running")("key-a") is True
    tasks: dict[str, object] = {}
    assert hi.session_tasks(types.SimpleNamespace(_session_tasks=tasks)) is tasks


@pytest.mark.parametrize("fault", [None, "gone", "raises", "gave-up"])
def test_a_text_leaves_only_as_hermes_cleans_it(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, fault: str | None
) -> None:
    def redact(text: str) -> str:
        if fault == "raises":
            raise ValueError(text)
        return "[gone]" if fault == "gave-up" else text.replace("secret", "***")

    class Consumer:
        @staticmethod
        def _clean_for_display(text: str) -> str:
            return text.replace("MEDIA:/tmp/x.png", "")

    _module(monkeypatch, "gateway.stream_consumer", GatewayStreamConsumer=Consumer)
    _module(monkeypatch, "agent.redact", REDACTION_UNAVAILABLE="[gone]")
    names = {} if fault == "gone" else {"redact_for_chat_egress": redact}
    _module(monkeypatch, "agent.redact_phone_policy", **names)
    shown = hi.visible_text("A secret MEDIA:/tmp/x.png")
    assert shown == ("A *** " if fault is None else None)
    logged = [r.getMessage() for r in caplog.records]
    assert len(logged) == (fault is not None)
    assert not any("secret" in line for line in logged)


def test_a_turn_hermes_mutes_is_known(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not hi.reply_muted("s1")
    _module(
        monkeypatch,
        "agent.notification_presentation",
        event_presentation_muted=lambda event, session: (
            (event, session) == ("message.complete", "s1")
        ),
    )
    assert hi.reply_muted("s1")
    assert not hi.reply_muted("s2")


def test_connect_missing_names_every_runtime_internal_without_hermes() -> None:
    assert hi.connect_missing(None, types.SimpleNamespace()) == [
        "GatewayRunner._startup_restore_in_progress",
        "GatewayRunner._session_key_for_source",
        "GatewayRunner._is_session_running",
        "GatewayRunner._enrich_message_with_transcription",
        "MessageEvent._gateway_accepted",
        "BasePlatformAdapter._session_tasks",
        "agent.skill_commands._load_skill_payload",
        "agent.skill_commands._build_skill_message",
        "gateway.stream_consumer.GatewayStreamConsumer._clean_for_display",
        "agent.redact_phone_policy.redact_for_chat_egress",
        "agent.redact.REDACTION_UNAVAILABLE",
    ]


def test_tested_versions_hold_the_pin_and_the_oldest_kept_release() -> None:
    pin = load_pin(PIN_FILE)
    assert pin.tag in hi.TESTED_HERMES_VERSIONS
    assert "v1.0.0" in hi.TESTED_HERMES_VERSIONS  # the fallbacks of D-HERMES-V1-8


def test_the_adapter_passes_no_parameter_an_older_hermes_lacks() -> None:
    """`NEWER_PARAMETERS` is no break only while no call of the adapter passes one."""
    stubs = {path: ast.parse(path.read_text("utf-8")) for path in TYPINGS.rglob("*.pyi")}
    newer: dict[str, tuple[frozenset[str], int]] = {}
    for key, names in hi.NEWER_PARAMETERS.items():
        module, qual = key.split(":")
        owner, _, function = qual.rpartition(".")
        tree: ast.AST = stubs[TYPINGS / f"{module.replace('.', '/')}.pyi"]
        if owner:
            tree = next(
                n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == owner
            )
        args = next(
            n.args for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == function
        )
        positional = [a.arg for a in args.args if a.arg != "self"]
        assert names <= {*positional, *(a.arg for a in args.kwonlyargs)}, key
        first = min(
            (positional.index(n) for n in names if n in positional), default=len(positional)
        )
        newer[owner or function] = (names, first)
    for path in sorted(PACKAGE.rglob("*.py")):
        for call in ast.walk(ast.parse(path.read_text("utf-8"))):
            if not isinstance(call, ast.Call):
                continue
            called = getattr(call.func, "id", getattr(call.func, "attr", ""))
            if called not in newer:
                continue
            names, first = newer[called]
            where = f"{path.name}:{call.lineno} {called}"
            assert not {k.arg for k in call.keywords} & {*names, None}, where
            assert len(call.args) <= first, where
            assert not any(isinstance(a, ast.Starred) for a in call.args), where


def _hermes_imports(tree: ast.AST) -> tuple[set[str], set[str]]:
    """Hermes names imported for the type checker, and Hermes modules imported at run time."""
    typed: set[str] = set()
    runtime: set[str] = set()
    checked: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and getattr(node.test, "id", None) == "TYPE_CHECKING":
            for inner in node.body:
                for sub in ast.walk(inner):
                    checked.add(id(sub))
                    hermes = isinstance(sub, ast.ImportFrom) and bool(sub.module)
                    if hermes and sub.module.split(".")[0] in HERMES_TOP_LEVEL:
                        typed.update(f"{sub.module}:{a.name}" for a in sub.names)
    for node in ast.walk(tree):
        if id(node) in checked:
            continue
        if isinstance(node, ast.Import):
            runtime.update(a.name for a in node.names if a.name.split(".")[0] in HERMES_TOP_LEVEL)
        elif (
            isinstance(node, ast.ImportFrom)
            and node.level == 0
            and node.module
            and node.module.split(".")[0] in HERMES_TOP_LEVEL
        ):
            runtime.add(node.module)
    return typed, runtime


def test_hermes_is_imported_only_for_the_type_checker_and_declared() -> None:
    declared = {i.name for i in hi.INTERNALS}
    declared |= {f.split(":")[0] + ":" + f.split(":")[1] for i in hi.INTERNALS for f in i.fallbacks}
    for path in sorted(PACKAGE.glob("*.py")):
        typed, runtime = _hermes_imports(ast.parse(path.read_text(encoding="utf-8")))
        assert runtime == set(), path.name
        # `from tools import slash_confirm` names the module tools.slash_confirm.
        normal = {"tools.slash_confirm" if t == "tools:slash_confirm" else t for t in typed}
        assert normal <= declared, (path.name, sorted(normal - declared))


def test_only_the_notice_of_hermes_is_its_notice_about_a_silence_marker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its own text in the language of the profile, also with the runtime footer behind it."""
    notice = "Only a silence marker came back."
    _module(monkeypatch, "gateway")
    run_turn = _module(monkeypatch, "gateway.run_turn", _unexpected_silence_reply=lambda: notice)
    assert hi.is_silence_notice(notice)
    assert hi.is_silence_notice(f"{notice}\n\nmodel-1 | 12%")
    for other in ("HTTP 429", "NO_REPLY", f"Hermes says: {notice}", ""):
        assert not hi.is_silence_notice(other)
    run_turn._unexpected_silence_reply = lambda: ""  # type: ignore[attr-defined]
    assert not hi.is_silence_notice("An answer.")
    del run_turn._unexpected_silence_reply  # type: ignore[attr-defined]
    assert not hi.is_silence_notice(notice)
