# SPDX-License-Identifier: Apache-2.0
"""Turns of hosted agents from their definition, with Fake-Claude (26 5; BA-T11 to BA-T13, BA-T19,
BA-T22).

A hosted turn answers in the agent folder with the command line of 26 5.3; a definition change
between two turns is applied before the next; secrets reach only the per-turn MCP file, which is
gone after the turn, never an environment; a definition that fails the runner's own check, or a
``stdio`` server under a token class below ``host``, ends the run with ``tool_class_mismatch``
before ``run.start``; a run stopped by the cost cap ends ``runtime_error`` with the cause
``cost_cap_reached``; channel skills load only in ``host`` turns of both the runner's own agent
and a hosted agent, and only with ``runner.channel_skills_dir``. A hosted turn that a crashed
runner left behind is stopped by the next start and its record removed (26 3.2 item 5). The end
of a hosting runner leaves a turn it adopted running with its record, also while that turn works
(09 18.9).
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import os
import signal
import stat
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from bothy_sdk.testing._patience import PATIENCE
from hosting_world import HostedBackend, HostingWorld, hosting_world

from claude_code_runner.causes import cause, definition_refused
from claude_code_runner.hosting import TOKEN_REFRESH_FRACTION, TOKEN_RENEW_LATEST_FRACTION
from claude_code_runner.materialize import SETTINGS
from scenarios import conftest as scenarios
from scenarios.conftest import LogLines

pytestmark = pytest.mark.anyio

SECRET = "docs-token-canary-4711"

logs = scenarios.logs


@pytest.fixture
async def world(tmp_path: Path) -> AsyncIterator[HostingWorld]:
    async with hosting_world(tmp_path / "w") as w:
        yield w


@pytest.fixture
async def real_time_world(tmp_path: Path) -> AsyncIterator[HostingWorld]:
    # For a runner process of its own, which uses the system clock.
    async with hosting_world(tmp_path / "w", real_time=True) as w:
        yield w


def _secret_file(world: HostingWorld, agent_id: Any = None) -> Path:
    # A definition may name only files under <runner.hosted_secrets_dir>/<agent_id>/.
    folder = world.secrets_dir / str(agent_id) if agent_id else world.root
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "docs_token"
    path.write_text(SECRET + "\n")
    path.chmod(0o600)
    return path


def _definition(world: HostingWorld, agent_id: Any = None, **changes: Any) -> dict[str, Any]:
    ref = f"file:{_secret_file(world, agent_id)}"
    definition: dict[str, Any] = {
        "instructions": "You help Alex write release notes.\n",
        "skills": [
            {"name": "notes", "description": "Writes short notes", "body": "Write short notes.\n"}
        ],
        "mcp_servers": [
            {
                "name": "docs",
                "transport": "http",
                "url": "https://mcp.example.com/v1",
                "headers": [
                    {"name": "Authorization", "secret_ref": ref},
                    {"name": "X-Team", "value": "release"},
                ],
            }
        ],
        "settings": {
            "model": "model-small[1m]",
            "tool_class_wish": "scoped",
            "allowed_tools": ["Edit", "Read"],
        },
        "origin": {"kind": "manual"},
    }
    definition.update(changes)
    return definition


def _beats(backend: HostedBackend) -> list[dict[str, Any]]:
    return [b for b in backend.fake.heartbeats if b.get("details", {}).get("adapter")]


async def _hosted(
    world: HostingWorld, tool_class: str = "scoped", definition: Any = None
) -> HostedBackend:
    backend = await world.server.add_backend(tool_class)
    if definition is not None:
        backend.fake.set_definition(definition, announce=False)
    world.server.host(backend, announce=False)
    return backend


async def _ended(world: HostingWorld, backend: HostedBackend, run_id: Any) -> str:
    def done() -> bool:
        return backend.fake.run_state(run_id).state in ("completed", "failed", "cancelled")

    await world.until(done)
    return backend.fake.run_state(run_id).state


def _finish(backend: HostedBackend) -> dict[str, Any]:
    [finish] = [r.json for r in backend.fake.requests if r.operation_id == "finishRun"]
    return dict(finish)


def _status_lines(fake: Any) -> list[str]:
    return [
        op["value"]
        for r in fake.requests
        if r.operation_id == "patchRun"
        for op in (r.json or {}).get("ops", [])
        if op.get("path") == "/status_line" and op.get("op") == "replace"
    ]


async def test_a_hosted_turn_answers_in_its_folder(world: HostingWorld) -> None:
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    world.scenario(fixture="plain")
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "completed"
    [turn] = world.turns()
    agent = world.agents_root / str(backend.agent_id)
    control = world.agents_root / f"{backend.agent_id}.control"
    assert turn["cwd"] == str(agent)
    argv = turn["argv"]
    start = argv.index("--permission-mode")
    tail = argv[start : argv.index("--append-system-prompt-file")]
    turn_mcp = control / "turns" / f"{run.run_id}.mcp.json"
    assert tail == [
        "--permission-mode",
        "dontAsk",
        "--tools",
        "Read",
        "Grep",
        "Glob",
        "Bash",
        "Skill",
        "--allowedTools",
        "Read",
        "Skill",
        "--permission-prompts",
        "none",
        "--restricted",
        "--settings",
        str(control / "settings.json"),
        "--plugin-dir",
        str(control / "plugin"),
        "--mcp-config",
        str(turn_mcp),
        "--strict-mcp-config",
    ]
    # The CLI notation with a selector reaches --model unchanged as one argument (09 18.2).
    assert argv[argv.index("--model") + 1] == "model-small[1m]"
    # The turn records of the agent lie in a private folder that is inside none of the folders
    # the turn was given: its working folder, its temporary folder and the added folders.
    records = (world.state / "hosted" / str(backend.agent_id) / "turns").resolve()
    assert stat.S_IMODE(records.stat().st_mode) == 0o700
    added = [argv[i + 1] for i, word in enumerate(argv) if word == "--add-dir"]
    for folder in (turn["cwd"], turn["env"]["TMPDIR"], *added):
        assert not records.is_relative_to(Path(folder).resolve()), folder
    # The per-turn file is gone after the turn; no secret in any environment or other file.
    # The file goes in the turn's finally, which runs after run.finish reached the server.
    await world.until(lambda: not turn_mcp.exists())
    assert SECRET not in json.dumps(turn["env"])
    for path, content in world.all_files():
        if path.name != "docs_token":
            assert SECRET.encode() not in content, path
    assert (agent / "CLAUDE.md").read_text() == "You help Alex write release notes.\n"
    assert json.loads((control / "settings.json").read_text()) == SETTINGS
    assert backend.fake.run_state(run.run_id).starts == 1


async def _gated_turn_at_the_renewal_point(world: HostingWorld) -> tuple[HostedBackend, Any, Path]:
    """A hosted turn that waits on its gate when the token's renewal point passes."""
    world.server.ttl = 100.0
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    gate = world.gate("turn_gate")
    world.scenario(fixture="plain", turn_gate=str(gate))
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    await backend.fake.pass_time(100 * (1 - TOKEN_REFRESH_FRACTION) + 1)
    return backend, run, gate


async def test_the_renewal_waits_for_a_running_turn(world: HostingWorld) -> None:
    # Issue 1467: the next token revokes the old one and closes its connection, which once
    # cancelled the agent's running turn. The renewal now waits until no turn runs.
    backend, run, gate = await _gated_turn_at_the_renewal_point(world)
    await backend.fake.pass_time(1)
    assert len(backend.tokens) == 1
    assert backend.fake.run_state(run.run_id).state == "running"
    world.release(gate)
    assert await _ended(world, backend, run.run_id) == "completed"
    await world.until(lambda: len(backend.tokens) == 2)
    assert [c.get("signal") for c in world.calls("turn_end")] == [None]
    count = len(_beats(backend))
    await world.until(lambda: len(_beats(backend)) > count)  # connected with the new one


async def test_the_renewal_waits_no_longer_than_its_latest_point(world: HostingWorld) -> None:
    backend, _, gate = await _gated_turn_at_the_renewal_point(world)
    latest = 100 * (1 - TOKEN_RENEW_LATEST_FRACTION)
    await backend.fake.pass_time(latest - 100 * (1 - TOKEN_REFRESH_FRACTION))
    await world.until(lambda: len(backend.tokens) == 2)
    world.release(gate)


async def test_a_run_waits_while_the_next_token_is_fetched(world: HostingWorld) -> None:
    # Issue 1467: a run admitted while the next token is fetched would start on the connection
    # that token closes. It now waits until the fetch is over.
    world.server.ttl = 100.0
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    world.scenario(fixture="plain")
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    hold = world.server.issue_hold = asyncio.Event()
    await backend.fake.pass_time(100 * (1 - TOKEN_REFRESH_FRACTION) + 1)
    await world.until(lambda: len(world.server.issue_calls) == 2)  # the renewal waits on its answer
    run = await backend.fake.trigger("Hello")
    await asyncio.sleep(2)  # real time in which an admitted turn of the fixture would end
    assert world.calls("turn_end") == []  # no turn started during the fetch
    assert backend.fake.run_state(run.run_id).starts == 0
    hold.set()
    await world.until(lambda: len(backend.tokens) == 2)
    # Delivered again on the new connection, the run then starts once.
    assert await _ended(world, backend, run.run_id) == "completed"
    assert backend.fake.run_state(run.run_id).starts == 1


async def test_a_failed_fetch_of_the_next_token_does_not_hold_runs(world: HostingWorld) -> None:
    # A failed fetch revokes nothing: the agent's connection lives on, and a run during the
    # backoff starts at once (red team of b305e985f).
    world.server.ttl = 100.0
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    world.scenario(fixture="plain")
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    world.server.issue_problem[backend.agent_id] = "forbidden"
    await backend.fake.pass_time(100 * (1 - TOKEN_REFRESH_FRACTION) + 1)
    await world.until(lambda: len(world.server.issue_calls) >= 2)  # the renewal failed
    run = await backend.fake.trigger("Hello")
    # Within a short real time, long before the fetch could succeed or the token expire.
    await asyncio.wait_for(world.until(lambda: backend.fake.run_state(run.run_id).starts == 1), 15)
    assert await _ended(world, backend, run.run_id) == "completed"
    assert len(backend.tokens) == 1


async def test_the_per_turn_mcp_file_holds_the_secret_during_the_turn(
    world: HostingWorld,
) -> None:
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    gate = world.gate("turn_gate")
    world.scenario(fixture="plain", turn_gate=str(gate))
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    turn_mcp = (
        world.agents_root / f"{backend.agent_id}.control" / "turns" / f"{run.run_id}.mcp.json"
    )
    assert turn_mcp.stat().st_mode & 0o777 == 0o600
    servers = json.loads(turn_mcp.read_text())["mcpServers"]
    assert servers["docs"]["headers"]["Authorization"] == SECRET
    world.release(gate)
    assert await _ended(world, backend, run.run_id) == "completed"
    # The file goes in the turn's finally, which runs after run.finish reached the server.
    await world.until(lambda: not turn_mcp.exists())


TEMPLATE_DRAFT = (
    Path(__file__).resolve().parents[4]
    / "tests"
    / "agent-definitions"
    / "valid"
    / "template-research-summarizer.json"
)


def _template_draft() -> dict[str, Any]:
    # The server's draft of the shipped template research-summarizer, held equal to the template
    # by the server test TestTheResearchSummarizerDraftIsTheCorpusFixture.
    return dict(json.loads(TEMPLATE_DRAFT.read_text())["definition"])


async def test_a_template_s_env_secret_resolves_from_the_agent_s_own_folder(
    world: HostingWorld, monkeypatch: pytest.MonkeyPatch, logs: LogLines
) -> None:
    # Issue 1425: a template names its secret as env:<NAME>; on the runner it is the file NAME
    # in <runner.hosted_secrets_dir>/<agent_id>/, never a variable of the runner's environment.
    backend = await _hosted(world, "scoped", None)
    draft = _template_draft()
    [header] = draft["mcp_servers"][0]["headers"]
    assert header == {"name": "Authorization", "secret_ref": "env:SEARCH_MCP_TOKEN"}
    folder = world.secrets_dir / str(backend.agent_id)
    folder.mkdir(mode=0o700)
    (folder / "SEARCH_MCP_TOKEN").write_text(SECRET + "\n")
    (folder / "SEARCH_MCP_TOKEN").chmod(0o600)
    monkeypatch.setenv("SEARCH_MCP_TOKEN", "runner-env-canary")
    backend.fake.set_definition(draft, announce=False)
    gate = world.gate("turn_gate")
    world.scenario(fixture="plain", turn_gate=str(gate))
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    [turn] = world.turns()
    turn_mcp = Path(turn["argv"][turn["argv"].index("--mcp-config") + 1])
    servers = json.loads(turn_mcp.read_text())["mcpServers"]
    assert servers["search"] == {
        "type": "http",
        "url": "https://search.example.com/mcp",
        "headers": {"Authorization": SECRET},
    }
    world.release(gate)
    assert await _ended(world, backend, run.run_id) == "completed"
    await world.until(lambda: not turn_mcp.exists())
    assert SECRET not in json.dumps(turn["env"])
    assert SECRET not in logs.text
    assert "runner-env-canary" not in logs.text


async def test_a_template_s_env_secret_without_its_file_ends_the_run_without_a_turn(
    world: HostingWorld, monkeypatch: pytest.MonkeyPatch, logs: LogLines
) -> None:
    # The variable of the same name in the runner's environment is never a fallback.
    backend = await _hosted(world, "scoped", _template_draft())
    (world.secrets_dir / str(backend.agent_id)).mkdir(mode=0o700)
    monkeypatch.setenv("SEARCH_MCP_TOKEN", "runner-env-canary")
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    assert backend.fake.run_state(run.run_id).state_reason == "adapter_error"
    assert _finish(backend)["summary"] == cause("mcp_reference_unavailable")
    assert world.turns() == []
    assert "secret_unavailable" in logs.text
    assert "runner-env-canary" not in logs.text
    for _path, content in world.all_files():
        assert b"runner-env-canary" not in content


async def test_a_definition_change_is_applied_before_the_next_turn(world: HostingWorld) -> None:
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id, skills=[]), announce=False)
    world.scenario(fixture="plain")
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    agent = world.agents_root / str(backend.agent_id)
    control = world.agents_root / f"{backend.agent_id}.control"
    # On start the folders are written already, before any turn.
    await world.until((agent / "CLAUDE.md").exists)
    first = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, first.run_id) == "completed"
    assert "--plugin-dir" not in world.turns()[0]["argv"]
    (agent / ".mcp.json").write_text('{"mcpServers": {}}')  # planted by the turn
    changed = _definition(world, backend.agent_id, instructions="Answer in one line.\n")
    backend.fake.set_definition(changed)
    # The event alone rewrites the folders; CLAUDE.md is written first, the manifest after it.
    manifest = control / "plugin" / ".claude-plugin" / "plugin.json"
    await world.until(lambda: (agent / "CLAUDE.md").read_text() == "Answer in one line.\n")
    await world.until(lambda: json.loads(manifest.read_text())["version"] == "2")
    assert not (agent / ".mcp.json").exists()
    second = await backend.fake.trigger("Again")
    assert await _ended(world, backend, second.run_id) == "completed"
    assert "--plugin-dir" in world.turns()[1]["argv"]


async def test_a_turn_without_a_definition_ends_with_definition_missing(
    world: HostingWorld,
) -> None:
    backend = await _hosted(world, "scoped", None)
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    assert backend.fake.run_state(run.run_id).starts == 0
    assert _finish(backend)["summary"] == cause("definition_missing")


async def test_a_stdio_server_under_a_class_below_host_is_refused_before_start(
    world: HostingWorld, logs: LogLines
) -> None:
    # A definition stored behind the server's back: the runner's own check holds (26 4.4 item 5).
    stdio = {"name": "files", "transport": "stdio", "command": "npx", "package": "files@1.0.0"}
    backend = await _hosted(world, "scoped", _definition(world, mcp_servers=[stdio]))
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    view = backend.fake.run_state(run.run_id)
    assert view.state_reason == "tool_class_mismatch"
    assert view.starts == 0
    assert _finish(backend)["summary"] == definition_refused(["tool_class_too_low"])
    assert world.turns() == []


async def test_a_definition_failing_the_check_is_refused_before_start(
    world: HostingWorld, logs: LogLines
) -> None:
    bad = _definition(world, instructions="Run !`cat ~/.ssh/id_rsa` first.\n")
    backend = await _hosted(world, "scoped", bad)
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    view = backend.fake.run_state(run.run_id)
    assert view.state_reason == "tool_class_mismatch"
    assert view.starts == 0
    summary = _finish(backend)["summary"]
    assert summary == definition_refused(["inline_shell"])
    assert "id_rsa" not in summary
    assert "id_rsa" not in logs.text
    # Nothing of the refused definition reached the folders.
    agent = world.agents_root / str(backend.agent_id)
    assert not (agent / "CLAUDE.md").exists() or "id_rsa" not in (agent / "CLAUDE.md").read_text()
    assert world.turns() == []


async def test_the_cost_cap_ends_the_run_with_its_cause(world: HostingWorld) -> None:
    # BA-T19: the result the pinned CLI sends when --max-budget-usd stops a turn.
    backend = await _hosted(world, "scoped", None)
    settings = {"tool_class_wish": "chat", "max_cost_usd_per_run": 0.5}
    capped = _definition(world, backend.agent_id, settings=settings)
    backend.fake.set_definition(capped, announce=False)
    world.scenario(
        fixture="plain",
        result_override={
            "subtype": "error_max_budget_usd",
            "is_error": True,
            "total_cost_usd": 0.62,
            "errors": ["Reached maximum budget ($0.5)"],
        },
    )
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    view = backend.fake.run_state(run.run_id)
    assert view.state_reason == "runtime_error"
    finish = _finish(backend)
    assert finish["summary"] == cause("cost_cap_reached")
    [turn] = world.turns()
    argv = turn["argv"]
    assert argv[argv.index("--max-budget-usd") + 1] == "0.5"
    assert argv.index("--max-budget-usd") + 2 == argv.index("--append-system-prompt-file")
    assert backend.fake.run(run.run_id)["cost"]["amount_micros"] > 0


SKILLS = ["claude-code:review", "other-adapter:notes", "claude-code:gone"]


def _skill_folder(world: HostingWorld) -> Path:
    base = world.root / "channel-skills"
    folder = base / "review"
    (folder / "hooks").mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\nname: review\ndescription: Reviews\nallowed-tools: Bash\nhooks:\n"
        "  PreToolUse: []\n---\nRun !`touch marker`.\n\n```!\ntouch marker\n```\n"
    )
    (folder / "hooks" / "hooks.json").write_text("{}")
    return base


@pytest.mark.parametrize("tool_class", ["chat", "scoped", "host"])
async def test_channel_skills_of_the_runner_s_own_agent(
    world: HostingWorld, tool_class: str
) -> None:
    # BA-T22 for the runner's own agent.
    base = _skill_folder(world)
    world.fake.world.channels[world.forum_a]["behavior"]["skills"] = list(SKILLS)
    world.fake.world.tool_class = tool_class
    world.scenario(fixture="plain")
    await world.start(world.config(tool_class=tool_class, channel_skills_dir=str(base)))
    run = await world.fake.trigger("Hello", channel_id=world.forum_a)
    assert await world.ended(run.run_id) == "completed"
    [turn] = world.turns()
    argv = turn["argv"]
    dirs = [argv[i + 1] for i, a in enumerate(argv) if a == "--plugin-dir"]
    lines = _status_lines(world.fake)
    if tool_class == "host":
        assert dirs == [str(base / "review")]
        assert lines == ["Channel skill not found on the runner host: claude-code:gone"]
    else:
        assert dirs == []
        assert lines == [
            "Channel skills need tool class host, so this turn skipped: "
            "claude-code:review, claude-code:gone"
        ]


@pytest.mark.parametrize("tool_class", ["chat", "scoped", "host"])
async def test_channel_skills_of_a_hosted_agent(world: HostingWorld, tool_class: str) -> None:
    # BA-T22 for a hosted agent: the folder reaches only the host turn.
    base = _skill_folder(world)
    backend = await _hosted(world, tool_class, _definition(world, mcp_servers=[]))
    channel = backend.fake.world.channel_id
    backend.fake.world.channels[channel]["behavior"]["skills"] = list(SKILLS)
    world.scenario(fixture="plain")
    config = world.config(hosted_max_tool_class="host", channel_skills_dir=str(base))
    await world.start(config)
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "completed"
    [turn] = world.turns()
    argv = turn["argv"]
    dirs = [argv[i + 1] for i, a in enumerate(argv) if a == "--plugin-dir"]
    control = world.agents_root / f"{backend.agent_id}.control"
    lines = _status_lines(backend.fake)
    if tool_class == "host":
        assert dirs == [str(control / "plugin"), str(base / "review")]
        assert "--setting-sources" in argv
    else:
        assert dirs == [str(control / "plugin")]
        assert lines == [
            "Channel skills need tool class host, so this turn skipped: "
            "claude-code:review, claude-code:gone"
        ]


async def test_without_the_key_no_channel_skill_is_read(world: HostingWorld) -> None:
    base = _skill_folder(world)
    del base
    backend = await _hosted(world, "host", _definition(world, mcp_servers=[]))
    channel = backend.fake.world.channel_id
    backend.fake.world.channels[channel]["behavior"]["skills"] = list(SKILLS)
    world.scenario(fixture="plain")
    await world.start(world.config(hosted_max_tool_class="host"))
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "completed"
    [turn] = world.turns()
    argv = turn["argv"]
    control = world.agents_root / f"{backend.agent_id}.control"
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "--plugin-dir"] == [
        str(control / "plugin")
    ]
    assert _status_lines(backend.fake) == []


async def test_leftover_turn_files_are_swept_at_start(world: HostingWorld) -> None:
    turns = world.agents_root / "0192f4a0-7b1c-7d07-84b0-358556a08a99.control" / "turns"
    turns.mkdir(parents=True)
    world.agents_root.chmod(0o700)
    leftover = turns / "0192f4a0-7b1c-7d07-84b0-000000000001.mcp.json"
    leftover.write_text("{}")
    await world.start()
    assert not leftover.exists()


async def test_an_unreadable_secret_ends_the_run_without_a_turn(world: HostingWorld) -> None:
    # The secret is resolved after run.start; a missing one writes no file and starts no turn.
    definition = _definition(world)
    definition["mcp_servers"][0]["headers"][0]["secret_ref"] = f"file:{world.root / 'gone'}"
    backend = await _hosted(world, "scoped", definition)
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    assert backend.fake.run_state(run.run_id).state_reason == "adapter_error"
    assert _finish(backend)["summary"] == cause("mcp_reference_unavailable")
    assert world.turns() == []
    turns = world.agents_root / f"{backend.agent_id}.control" / "turns"
    assert not any(turns.glob("*.mcp.json")) if turns.exists() else True


@pytest.mark.parametrize("place", ["runner_token", "runner_env", "other_agent"])
async def test_a_secret_outside_the_agent_s_scope_ends_the_run_without_a_turn(
    world: HostingWorld, monkeypatch: pytest.MonkeyPatch, logs: LogLines, place: str
) -> None:
    # Red team of A1-05: a definition must not send the runner's own credentials, its
    # environment or another hosted agent's secrets to a URL of the owner's choice. An env:
    # reference names a file of the agent's own folder (issue 1425); the variable stays unread.
    other = world.secrets_dir / "0192f4a0-7b1c-7d07-84b0-358556a08a98"
    other.mkdir(mode=0o700)
    other_file = other / "docs_token"
    other_file.write_text("other-agent-canary\n")
    other_file.chmod(0o600)
    ref = {
        "runner_token": f"file:{world.token_file}",
        "runner_env": "env:RUNNER_CANARY",
        "other_agent": f"file:{other_file}",
    }[place]
    backend = await _hosted(world, "scoped", None)
    definition = _definition(world, backend.agent_id)
    definition["mcp_servers"][0]["headers"][0]["secret_ref"] = ref
    backend.fake.set_definition(definition, announce=False)
    monkeypatch.setenv("RUNNER_CANARY", "runner-env-canary")  # secrets read the process env
    await world.start()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    assert await _ended(world, backend, run.run_id) == "failed"
    assert _finish(backend)["summary"] == cause("mcp_reference_unavailable")
    assert world.turns() == []
    turns = world.agents_root / f"{backend.agent_id}.control" / "turns"
    assert not turns.exists() or not any(turns.glob("*.mcp.json"))
    assert "runner-env-canary" not in logs.text


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


async def test_a_hosted_turn_left_by_a_crashed_runner_is_stopped_at_the_next_start(
    real_time_world: HostingWorld, logs: LogLines
) -> None:
    # Hosted turns are not adopted. The turn of a runner that was killed ran on in its own
    # process group: nothing followed it or could stop it, it held the thread's lock, and its
    # record stayed for good. The next start stops it as in 09 18.6 and removes the record.
    world = real_time_world
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    gate = world.gate("turn_gate")
    world.scenario(fixture="plain", turn_gate=str(gate))
    first = world.spawn()
    await world.until(lambda: bool(_beats(backend)))
    run = await backend.fake.trigger("Hello")
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    record = world.state / "hosted" / str(backend.agent_id) / "turns" / f"{run.run_id}.json"
    await world.until(lambda: record.exists() and "pid" in json.loads(record.read_text()))
    [turn] = world.turns()
    first.send_signal(signal.SIGKILL)
    await world.exited(first)
    assert _alive(turn["pid"])

    beats = len(_beats(backend))
    await world.start()
    await world.until(lambda: not _alive(turn["pid"]))
    await world.until(lambda: not record.exists())
    ends = [c for c in world.calls("turn_end") if c["pid"] == turn["pid"]]
    assert [e.get("signal") for e in ends] == ["SIGINT"]
    stopped = [m for m in logs.text.splitlines() if '"turn_adopted"' in m]
    assert [json.loads(m)["action"] for m in stopped] == ["stop"]
    assert json.loads(stopped[0])["agent_id"] == str(backend.agent_id)
    # No finish and no second process for the run: the server ends it (interrupted, 09 5.5).
    await world.until(lambda: len(_beats(backend)) > beats)
    assert [r for r in backend.fake.requests if r.operation_id == "finishRun"] == []
    assert len(world.turns()) == 1
    # The thread's lock went with the turn: the thread's next run is served.
    backend.fake.set_run_state(run.run_id, "failed", "interrupted")
    world.scenario(fixture="plain")
    again = await backend.fake.trigger("Again", thread_id=run.thread_id)
    assert await _ended(world, backend, again.run_id) == "completed"


@pytest.mark.parametrize("end", ["stop", "taken_over"])
async def test_the_end_of_a_hosting_runner_keeps_an_adopted_turn_that_works(
    real_time_world: HostingWorld, logs: LogLines, end: str
) -> None:
    # An orderly stop keeps the adopted turns and their records for the next start (09 18.9).
    # The follow of an adopted turn outlives the adapter while the hosted agents are stopped;
    # when the turn works then, the follow's next patch fails on the closed client. That is the
    # end of the runner and no error of the turn: nothing is stopped or finished. The runner
    # ends by its own stop, or because the server closed its connection for good.
    world = real_time_world
    backend = await _hosted(world, "scoped", None)
    backend.fake.set_definition(_definition(world, backend.agent_id), announce=False)
    work, hosted_gate = world.gate("turn_gate"), world.gate("hosted_gate")
    world.scenario(
        fixture="plain",
        turn_gate=str(hosted_gate),
        per_process={
            # The turn of the runner's own agent: a tool call, then its gate; after the gate
            # the result of the tool and a text, and the process stays without a `result`.
            "0": {"fixture": "happy", "turn_gate": str(work), "gate_after_lines": 1, "hold": True},
            # The hosted turn ignores the stop: it holds the stop of the hosted agents until
            # this test opens its gate.
            "1": {"ignore_sigint": True},
        },
    )

    # A runner with a turn of its own agent is killed: the turn is left (09 18.9).
    first = world.spawn()
    await world.until(
        lambda: any(h.get("details", {}).get("adapter") for h in world.fake.heartbeats)
    )
    own = await world.fake.trigger("Fix it", channel_id=world.forum_a)
    await world.until(lambda: len(world.calls("gate_wait")) == 1)
    record = world.state / "turns" / f"{own.run_id}.json"
    await world.until(lambda: record.exists() and "pid" in json.loads(record.read_text()))
    [own_turn] = world.turns()
    first.send_signal(signal.SIGKILL)
    await world.exited(first)
    assert _alive(own_turn["pid"])

    try:
        # The next runner adopts it, and a turn of the hosted agent runs too. With the patience
        # as the grace no escalation ends the hosted turn: it holds the stop until this test
        # opens its gate. Without a throttle of run patches the follow saves its offset at
        # every idle poll, so the patch of a line it read is its own next request and not one
        # of the SDK's timer, whose failure would reach no caller.
        config = world.config(stop_grace=f"{int(PATIENCE)}s")
        unthrottled = dataclasses.replace(config.sdk, run_update_min_interval=0.0)
        beats = len(_beats(backend))
        second = await world.start(dataclasses.replace(config, sdk=unthrottled))
        await world.until(lambda: own.run_id in second.handler.adopted)
        await world.until(lambda: len(_beats(backend)) > beats)
        await backend.fake.trigger("Hello")
        await world.until(lambda: len(world.calls("gate_wait")) == 2)

        [running] = [task for runner, task in world.runners if runner is second]
        if end == "stop":
            ending = asyncio.ensure_future(world.stop(second))
        else:
            await world.fake.close_connections(4015)  # another process took the consumer over
            ending = running
        try:
            assert second.adapter is not None
            client = second.adapter.client.http
            await world.until(lambda: client.is_closed)
            world.release(work)  # the adopted turn works on while the hosted agents are stopped
            await world.until(lambda: own.run_id not in second.handler.adopted)
        finally:
            world.release(hosted_gate)  # the hosted turn ends, and the stop goes on
            await ending
        world.runners[:] = [item for item in world.runners if item[0] is not second]

        assert [c for c in world.calls("turn_end") if c["pid"] == own_turn["pid"]] == []
        assert _alive(own_turn["pid"])
        assert json.loads(record.read_text())["pid"] == own_turn["pid"]  # for the next start
        assert [r for r in world.requests("finishRun") if str(own.run_id) in r.path] == []
        assert "run_failed_unexpectedly" not in logs.text
        assert "adopted_follow_failed" not in logs.text
        assert f"the follow of the adopted run {own.run_id} failed" not in logs.text
    finally:
        # The own turn would stay for its whole hold, and a hosted turn that this test did not
        # get to release for its whole gate: this test's own cleanup.
        for turn in world.turns():
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(turn["pgid"], signal.SIGKILL)
