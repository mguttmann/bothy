# SPDX-License-Identifier: Apache-2.0
"""Computer use in a run of the pinned Hermes (docs/spec/27-computer-use.md 10.6, CU-09, CU-T27).

The gateway loads the adapter with ``hermes_adapter.computer_use`` and a stand-in for
``bothy-computer-mcp`` (`fake_computer_mcp`). The model calls the Hermes tools the plugin
registered: the call is bound to the run of its thread, its request reaches the server through
the request folder of the run, and an image of the stand-in reaches the model as an image of the
tool result. After the run the folder is gone.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from fake_hermes_kit import (
    PLATFORM_KEY,
    HermesWorld,
    _start_gateway,
    gateway_log,
    hermes_rig,
)
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

FAKE = Path(__file__).resolve().parents[1] / "fake_computer_mcp.py"
LIST = {"name": "bothy_computer_list_desktops", "arguments": {}}
SHOT = {"name": "bothy_computer_screenshot", "arguments": {}}
PNG = "iVBORw0KGgo="


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _tool_results(raw: list[dict[str, Any]]) -> list[Any]:
    """The tool result blocks of every model request (Anthropic's message format)."""
    found: list[Any] = []
    for body in raw:
        for message in body.get("messages") or []:
            content = message.get("content")
            if isinstance(content, list):
                found += [
                    b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"
                ]
    return found


async def test_a_run_operates_the_desktop_through_the_adapters_tools(world: HermesWorld) -> None:
    script = [
        ScriptTurn(tool_calls=(LIST,)),
        ScriptTurn(tool_calls=(SHOT,)),
        ScriptTurn(text=("The desk is listed.",)),
    ]
    async with hermes_rig(world, script, start=False, tool_class="host") as rig:
        # The stand-in runs with only the variables of 27 10.1, so it names its interpreter.
        stand_in = rig.homes.root / "fake_computer_mcp.py"
        shutil.copy(FAKE, stand_in)
        binary = rig.homes.root / "bothy-computer-mcp"
        binary.write_text(f"#!/bin/sh\nexec '{world.python}' '{stand_in}'\n", encoding="utf-8")
        binary.chmod(0o755)
        path = rig.home / "config.yaml"
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        extra = config["gateway"]["platforms"][PLATFORM_KEY]["extra"]
        extra["hermes_adapter.computer_use"] = True
        extra["hermes_adapter.computer_mcp_bin"] = str(binary)
        # A vision model, as the production profile's (Hermes sends a text summary otherwise).
        config["model"]["supports_vision"] = True
        path.write_text(yaml.safe_dump(config, sort_keys=True), encoding="utf-8")
        await _start_gateway(rig)
        triggered = await rig.fake.trigger("Which desktops do I have?", session_mode="new")
        try:
            await rig.until(lambda: rig.finished(triggered.run_id), "the end of the run")
        except AssertionError:
            raise AssertionError(gateway_log(rig)) from None
        assert rig.fake.run_state(triggered.run_id).state == "completed", gateway_log(rig)
        bodies = json.dumps(rig.model.raw)
        results = json.dumps(_tool_results(rig.model.raw))
        # The tools were offered, with the section of 27 10.3 on the user side.
        assert "bothy_computer_open_session" in bodies, gateway_log(rig)
        assert "## Computer use" in bodies
        # The list request went through the request folder: an answer document of 10.2 came
        # back (the FakeServer has no computer operations, so it is a refusal or a failure).
        assert '\\"v\\": 1' in results, results[:4000] + gateway_log(rig)
        assert "request_refused" not in results
        assert "not_owner_run" not in results, results[:4000]
        # The image reached the model as an image of the tool result.
        assert PNG in results, results[:4000]
        # The run left the adapter: its MCP server and request folder are gone.
        folder = rig.home / PLATFORM_KEY / "computer-requests" / str(triggered.run_id)
        await rig.until(lambda: not folder.exists(), "the removal of the request folder")


def test_the_pinned_hermes_tells_the_compression_tip(world: HermesWorld, tmp_path: Path) -> None:
    """The call that the adapter makes when a compression moved the session (27 10.6 item 2)."""
    home = tmp_path / "h"
    home.mkdir()
    script = (
        "import json\n"
        "from persistence_assembly import open_persistence, profile_scope\n"
        "with open_persistence(profile_scope()) as store:\n"
        "    print(json.dumps(str(store.lineage.tip('20261202_000000_abcdef'))))\n"
    )
    out = subprocess.run(
        [str(world.python), "-c", script],
        capture_output=True,
        text=True,
        check=False,
        env={"HOME": str(tmp_path), "HERMES_HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert out.returncode == 0, out.stderr[-3000:]
    # A session without a compression is its own tip.
    assert json.loads(out.stdout.strip().splitlines()[-1]) == "20261202_000000_abcdef"
