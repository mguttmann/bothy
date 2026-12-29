# SPDX-License-Identifier: Apache-2.0
"""The tools against the real desk and socket of ``plugins/cloud-service`` (28 20.2, 19.1).

`fake_cloud.FakeCloud` plays the service everywhere else; this test shows that the real one takes
the same requests and that its answers have the members the runner reads.
"""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fake_cloud import FakeCloud
from scenarios import conftest as scenarios

from claude_code_runner.cloudmcp import CloudTools
from claude_code_runner.cloudsocket import RefusedError, ask

SERVICE = Path(__file__).resolve().parents[3] / "cloud-service" / "src"
ORDER = {
    "title": "Review",
    "text": "Review it.",
    "repository": "website",
    "base": "main",
    "want": "report",
}

short_dir = scenarios.short_dir


@pytest.fixture
def real(short_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """The real desk behind the real socket, without the loop that talks to the cloud."""
    monkeypatch.syspath_prepend(str(SERVICE))
    parts = {
        name: importlib.import_module(f"bothy_cloud_service.{name}")
        for name in ("config", "desk", "orders", "ports", "server")
    }
    source = short_dir / "source"
    git = ["/usr/bin/git", "-C", str(source), "-c", "user.name=Alex"]
    git += ["-c", "user.email=alex@example.com"]
    source.mkdir()
    for words in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run([*git, *words], check=True, env={"PATH": "/usr/bin:/bin"})
    state = short_dir / "s"
    state.mkdir(mode=0o700)
    config = parts["config"].ServiceConfig(
        client=Path("/nonexistent"), state_dir=state, model="m", repositories={"website": source}
    )
    clock = SimpleNamespace(now=lambda: 1_800_000_000.0, trusted=lambda: True)
    orders = parts["orders"].Orders(state / "orders", clock.now)

    class Runs:
        def confirm(self, run: str) -> Any:
            if run == "run-1":
                return parts["ports"].OwnerRun(run, "thread-1")
            return parts["ports"].Refused("run_not_owner")

    desk = parts["desk"].Desk(config, orders, Runs(), clock, lambda order: None)
    server = parts["server"].SocketServer(config.socket, desk.handle)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield SimpleNamespace(socket=config.socket, orders=orders, phase=parts["orders"].Phase)
    server.shutdown()
    server.server_close()
    for name in [n for n in sys.modules if n.startswith("bothy_cloud_service")]:
        del sys.modules[name]


# CA-T69
def test_the_tools_and_the_fake_agree_with_the_service(real: Any, short_dir: Path) -> None:
    tools = CloudTools(real.socket, "run-1", "thread-1", "/srv/results.git")
    text, failed = tools.call("start_agent", ORDER)
    assert not failed, text
    [order] = ask(real.socket, {"op": "list"}, 5.0)["orders"]
    fake = FakeCloud(short_dir / "f", lambda run: "thread-1")
    fake.op_start_agent(run="run-1", key="k", **ORDER)
    lacking = set(order) - set(fake.op_list()["orders"][0])
    assert lacking == {"until", "since", "dropped", "in_doubt"}
    assert not set(fake.op_list()["orders"][0]) - set(order)
    name = order["order"]
    assert tools.call("status", {"order": name})[1] is False
    assert name in tools.call("list", {})[0]
    assert "not_finished" in tools.call("result", {"order": name})[0]
    text, failed = tools.call("send", {"order": name, "text": "Also the docs."})
    assert not failed, text
    assert (
        "not_in_doubt" in tools.call("send", {"order": name, "message": "m1", "answer": "drop"})[0]
    )
    assert tools.call("cancel", {"order": name})[1] is False
    real.orders.change(
        name,
        lambda now: {
            "phase": real.phase.DONE,
            "state": "finished",
            "ended_at": 1_800_000_001.0,
            "commit": "a" * 40,
            "ref": "refs/bothy/results/x",
            "review": (".github/workflows/ci.yml",),
            "unreported": "workflow",
        },
    )
    text, failed = tools.call("result", {"order": name})
    assert not failed, text
    assert "git fetch --no-tags /srv/results.git refs/bothy/results/x" in text
    assert ".github/workflows/ci.yml" in text
    for said in (text, tools.call("status", {"order": name})[0]):
        assert "(workflow) that never reported" in said
    fake.end(fake.orders[0]["order"])
    real_result = ask(real.socket, {"op": "result", "order": name}, 5.0)
    assert set(fake.op_result(fake.orders[0]["order"])) <= set(real_result)
    assert real_result["fetched"] is True


# CA-T69
def test_a_run_of_another_person_is_refused_by_the_service(real: Any) -> None:
    text, failed = CloudTools(real.socket, "run-2", "thread-2").call("start_agent", ORDER)
    assert failed
    assert "run_not_owner" in text
    with pytest.raises(RefusedError):
        ask(real.socket, {"op": "nothing"}, 5.0)


# CA-T69
def test_another_thread_sees_nothing_of_an_order(real: Any) -> None:
    CloudTools(real.socket, "run-1", "thread-1").call("start_agent", ORDER)
    [order] = ask(real.socket, {"op": "list"}, 5.0)["orders"]
    other = CloudTools(real.socket, "run-9", "thread-9")
    assert other.call("list", {}) == ("This thread has no orders.", False)
    for tool in ("status", "result", "cancel"):
        text, failed = other.call(tool, {"order": order["order"]})
        assert failed
        assert "unknown_order" in text
    assert json.loads(json.dumps(order))["ended"] is False
