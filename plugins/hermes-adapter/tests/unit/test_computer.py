# SPDX-License-Identifier: Apache-2.0
"""Computer use in Hermes runs (docs/spec/27-computer-use.md 10.6, CU-09, test CU-T27).

The adapter's MCP client and run bridge against a stand-in for ``bothy-computer-mcp``
(`fake_computer_mcp`), with an SDK client double for the two server operations; the binding of a
tool call to the calling thread's run against the handler with the SDK's FakeServer.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from adapter_kit import FakeRuntime, rig
from bothy_sdk.errors import ProblemError

from bothy_hermes_adapter import computer
from bothy_hermes_adapter.config import ComputerKeys, ConfigError, load_settings
from bothy_hermes_adapter.entry import computer_schemas
from bothy_hermes_adapter.runtime import TurnOutcome, TurnRequest

pytestmark = pytest.mark.anyio

FAKE = Path(__file__).resolve().parents[1] / "fake_computer_mcp.py"
HOST = "0192d3a0-0000-7000-8000-0000000000d1"
DESKTOP = {
    "host_id": HOST,
    "name": "Desk",
    "platform": "macos",
    "online": True,
    "locked": False,
    "busy": False,
}
SECRET = "agent-token-never-in-c1"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class _Response:
    def __init__(self, body: Mapping[str, Any]) -> None:
        self.content = json.dumps(body).encode()


class _Client:
    """The run's SDK client as `bothy_sdk.computer.server_call` uses it."""

    def __init__(self, outcome: Any) -> None:
        self.outcome = outcome
        self.seen: list[str] = []
        self.bound = 0
        self.token = SECRET

    async def call_detailed(self, operation: Any, **kwargs: Any) -> _Response:
        self.seen.append(operation.__module__.rsplit(".", 1)[-1])
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return _Response(self.outcome)


def _binding(client: _Client) -> computer.Binding:
    @contextlib.contextmanager
    def bound() -> Iterator[bool]:
        client.bound += 1
        yield True

    return client, bound


def _starter(seen: list[Mapping[str, str]]) -> Any:
    def start(command: list[str], env: Mapping[str, str]) -> computer.McpClient:
        seen.append(dict(env))
        return computer.McpClient([sys.executable, str(FAKE)], env)

    return start


def _tools(tmp_path: Path, seen: list[Mapping[str, str]], **keys: Any) -> computer.ComputerTools:
    state = tmp_path / "state"
    state.mkdir(mode=0o700, exist_ok=True)
    settings = ComputerKeys(
        mcp_bin=Path("/opt/bothy/bin/bothy-computer-mcp"),
        request_timeout=keys.pop("request_timeout", 5.0),
        call_timeout=keys.pop("call_timeout", 10.0),
        **keys,
    )
    return computer.ComputerTools(
        settings,
        state,
        "https://chat.example.com/api/v1",
        asyncio.get_running_loop(),
        starter=_starter(seen),
    )


async def _call(tools: computer.ComputerTools, run: UUID, client: _Client, name: str) -> Any:
    return await asyncio.to_thread(tools.call, run, _binding(client), name, {})


# ---- tool schemas and results -------------------------------------------------------------


def test_every_tool_of_c1_is_a_hermes_tool() -> None:
    names = [name for name, _ in computer_schemas()]
    assert names[:2] == ["list_desktops", "open_session"]
    assert names[-2:] == ["batch", "done"]
    assert len(names) == 18
    for name, schema in computer_schemas():
        assert schema["name"] == f"bothy_computer_{name}"
        assert schema["parameters"]["type"] == "object"
        assert schema["description"]


def test_an_image_becomes_hermes_multimodal_result() -> None:
    result = computer.to_hermes(
        {
            "content": [
                {"type": "text", "text": "ok"},
                {"type": "image", "data": "QUJD", "mimeType": "image/jpeg"},
            ]
        }
    )
    assert result == {
        "_multimodal": True,
        "content": [
            {"type": "text", "text": "ok"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,QUJD"}},
        ],
        "text_summary": "ok",
    }
    assert computer.to_hermes({"content": [{"type": "text", "text": "busy: x"}]}) == "busy: x"


def test_the_server_value_is_the_origin() -> None:
    # C1 refuses a server value with a path (27 10.1).
    assert computer.origin_of("https://chat.example.com:8443/api/v1") == (
        "https://chat.example.com:8443"
    )


# ---- configuration -----------------------------------------------------------------------

_BASE = {
    "hermes_adapter.server_url": "https://chat.example.com/api/v1",
    "hermes_adapter.instance_id": "0192f4a0-7b1c-7000-8000-000000000001",
    "hermes_adapter.token_file": "/srv/hermes/bothy/token",
}


def test_computer_use_is_off_by_default() -> None:
    assert load_settings(_BASE).computer is None
    assert load_settings({**_BASE, "hermes_adapter.computer_use": False}).computer is None


def test_computer_use_needs_an_absolute_binary() -> None:
    on = {**_BASE, "hermes_adapter.computer_use": True}
    with pytest.raises(ConfigError, match=r"hermes_adapter\.computer_mcp_bin: required"):
        load_settings(on)
    with pytest.raises(ConfigError, match="must be an absolute path"):
        load_settings({**on, "hermes_adapter.computer_mcp_bin": "bothy-computer-mcp"})
    with pytest.raises(ConfigError, match=r"hermes_adapter\.computer_use: must be true or false"):
        load_settings({**_BASE, "hermes_adapter.computer_use": "yes"})
    keys = load_settings(
        {
            **on,
            "hermes_adapter.computer_mcp_bin": "/opt/bothy/bin/bothy-computer-mcp",
            "hermes_adapter.computer_call_timeout": "2m",
            "hermes_adapter.computer_ca_file": "/etc/bothy/ca.pem",
        }
    ).computer
    assert keys == ComputerKeys(
        Path("/opt/bothy/bin/bothy-computer-mcp"), 30.0, 120.0, Path("/etc/bothy/ca.pem")
    )


# ---- the bridge of a run -----------------------------------------------------------------


async def test_c1_gets_exactly_the_variables_of_10_1_and_no_credential(tmp_path: Path) -> None:
    seen: list[Mapping[str, str]] = []
    tools = _tools(tmp_path, seen, ca_file=Path("/etc/bothy/ca.pem"))
    run = uuid4()
    client = _Client({"items": [DESKTOP]})
    try:
        names = json.loads(await _call(tools, run, client, "env"))
    finally:
        tools.end_run(run)
    # The child sees what the adapter passed; the stand-in's own Python adds ``LC_CTYPE`` (PEP
    # 538) and macOS may add ``__CF_USER_TEXT_ENCODING``.
    assert {n for n in names if not n.startswith("__CF") and n != "LC_CTYPE"} == {
        *computer.computer.ENV_NAMES,
        computer.computer.CA_FILE_ENV,
    }
    env = seen[0]
    assert env["BOTHY_COMPUTER_SERVER"] == "https://chat.example.com"
    assert env["BOTHY_COMPUTER_DIR"] == str(tmp_path / "state" / "computer-requests" / str(run))
    assert env["BOTHY_COMPUTER_PINS"] == str(tmp_path / "state" / "computer" / "pins.json")
    assert env["BOTHY_COMPUTER_TIMEOUT_MS"] == "5000"
    assert SECRET not in json.dumps(env)


async def test_a_request_goes_to_the_server_with_the_runs_binding(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [])
    run = uuid4()
    client = _Client({"items": [{**DESKTOP, "extra": 1}], "cursor": None})
    try:
        answer = json.loads(await _call(tools, run, client, "list_desktops"))
        folder = tmp_path / "state" / "computer-requests" / str(run)
        assert (folder.stat().st_mode & 0o777) == 0o700
    finally:
        tools.end_run(run)
    assert answer == {"v": 1, "ok": True, "result": {"items": [DESKTOP]}}
    assert client.seen == ["list_computer_desktops"]
    assert client.bound == 1


async def test_a_refusal_of_the_server_reaches_c1(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [])
    run = uuid4()
    client = _Client(ProblemError(403, "forbidden", reason="computer_not_owner_run"))
    try:
        answer = json.loads(await _call(tools, run, client, "list_desktops"))
    finally:
        tools.end_run(run)
    assert answer == {
        "v": 1,
        "ok": False,
        "status": 403,
        "code": "forbidden",
        "reason": "computer_not_owner_run",
    }


async def test_a_request_with_another_nonce_is_refused(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [])
    run = uuid4()
    client = _Client({"items": []})
    try:
        answer = await asyncio.to_thread(
            tools.call, run, _binding(client), "list_desktops", {"nonce": "guessed"}
        )
    finally:
        tools.end_run(run)
    assert json.loads(answer)["code"] == "request_refused"
    assert client.seen == []


async def test_each_run_has_its_own_folder_and_nonce(tmp_path: Path) -> None:
    seen: list[Mapping[str, str]] = []
    tools = _tools(tmp_path, seen)
    first, second = uuid4(), uuid4()
    client = _Client({"items": []})
    try:
        await _call(tools, first, client, "env")
        await _call(tools, second, client, "env")
        await _call(tools, first, client, "env")
    finally:
        tools.close_all()
    assert len(seen) == 2  # one C1 per run, reused within the run
    assert seen[0]["BOTHY_COMPUTER_NONCE"] != seen[1]["BOTHY_COMPUTER_NONCE"]
    assert seen[0]["BOTHY_COMPUTER_DIR"] != seen[1]["BOTHY_COMPUTER_DIR"]


async def test_an_image_reaches_hermes(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [])
    run = uuid4()
    try:
        result = await _call(tools, run, _Client({}), "screenshot")
    finally:
        tools.end_run(run)
    assert result["_multimodal"] is True
    assert result["content"][1]["image_url"]["url"] == "data:image/png;base64,iVBORw0KGgo="


async def test_the_end_of_the_run_ends_c1_and_removes_the_folder(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [])
    run = uuid4()
    client = _Client({"items": []})
    await _call(tools, run, client, "env")
    folder = tmp_path / "state" / "computer-requests" / str(run)
    assert folder.is_dir()
    tools.end_run(run)
    assert not folder.exists()
    # A late call of the ended run starts nothing.
    assert await _call(tools, run, client, "env") == computer.NOT_OWNER_RUN
    assert not folder.exists()


async def test_a_c1_that_ends_or_hangs_answers_host_offline(tmp_path: Path) -> None:
    tools = _tools(tmp_path, [], call_timeout=1.0)
    run = uuid4()
    client = _Client({})
    try:
        assert await _call(tools, run, client, "exit") == computer.HOST_OFFLINE
        # The broken C1 is gone; the next call of the run starts a new one.
        assert await _call(tools, run, client, "sleep") == computer.HOST_OFFLINE
        assert computer.to_hermes({"content": []}) == ""
    finally:
        tools.end_run(run)


async def test_a_binary_that_does_not_start_answers_host_offline(tmp_path: Path) -> None:
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    tools = computer.ComputerTools(
        ComputerKeys(tmp_path / "missing", 5.0, 5.0),
        state,
        "https://chat.example.com/api/v1",
        asyncio.get_running_loop(),
    )
    run = uuid4()
    assert await _call(tools, run, _Client({}), "env") == computer.HOST_OFFLINE
    assert not (state / "computer-requests" / str(run)).exists()


def test_the_sweep_removes_left_folders(tmp_path: Path) -> None:
    left = tmp_path / "computer-requests" / str(uuid4())
    left.mkdir(parents=True)
    (left / "x.answer.json").write_text("{}", encoding="utf-8")
    assert computer.sweep(tmp_path) == 1
    assert not left.exists()
    assert computer.sweep(tmp_path / "none") == 0


# ---- the binding of a call to the thread's run (handler) ---------------------------------


class _Recorder:
    def __init__(self) -> None:
        self.ended: list[UUID] = []

    def end_run(self, run_id: UUID) -> None:
        self.ended.append(run_id)


async def test_only_an_open_run_binds_a_call_and_its_end_ends_the_tool(tmp_path: Path) -> None:
    during: list[Any] = []

    async def script(turn: TurnRequest, rt: FakeRuntime) -> TurnOutcome:
        during.append(rt.events.computer_binding(turn.thread_id))
        during.append(rt.events.computer_binding(uuid4()))
        await rt.events.on_answer(turn.thread_id, "Done.", str(turn.message_id))
        return TurnOutcome.COMPLETED

    rt = FakeRuntime(script=script)
    recorder = _Recorder()
    async with rig(tmp_path, runtime=rt, background_settle=0.2) as r:
        r.handler.computer = recorder  # type: ignore[assignment]
        assert r.handler.computer_binding(None) is None
        triggered = await r.fake.trigger()
        await r.until(lambda: r.finished(triggered.run_id), "the end of the run")
        await r.until(lambda: recorder.ended, "the end of the computer tool")
        assert r.handler.computer_binding(triggered.thread_id) is None
    run_id, (client, bound) = during[0]
    assert run_id == triggered.run_id
    assert callable(bound)
    assert client is not None
    assert during[1] is None
    assert recorder.ended == [triggered.run_id]


async def test_the_computer_toolset_raises_the_class_only_with_computer_use(
    tmp_path: Path,
) -> None:
    rt = FakeRuntime()
    rt.toolsets = frozenset({"clarify", "bothy_computer"})
    async with rig(tmp_path, runtime=rt) as r:
        assert r.handler.actual_tool_class().value == "chat"
    keys = ComputerKeys(Path("/opt/bothy/bin/bothy-computer-mcp"), 30.0, 300.0)
    async with rig(tmp_path / "on", runtime=rt, computer=keys) as r:
        assert r.handler.actual_tool_class().value == "host"


async def test_a_c1_that_does_not_answer_the_handshake_is_ended(tmp_path: Path) -> None:
    closed: list[bool] = []

    class _Silent:
        def initialize(self, timeout: float) -> None:
            raise computer.McpError("timeout")

        def close(self) -> None:
            closed.append(True)

    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    tools = computer.ComputerTools(
        ComputerKeys(Path("/opt/bothy/bin/bothy-computer-mcp"), 5.0, 5.0),
        state,
        "https://chat.example.com/api/v1",
        asyncio.get_running_loop(),
        starter=lambda command, env: _Silent(),  # type: ignore[arg-type,return-value]
    )
    run = uuid4()
    assert await _call(tools, run, _Client({}), "env") == computer.HOST_OFFLINE
    assert closed == [True]
    assert not (state / "computer-requests" / str(run)).exists()
