# SPDX-License-Identifier: Apache-2.0
"""The tools against the real desk and socket of ``plugins/cloud-service`` (28 20.2, 19.1).

`bothy_sdk.testing.fake_cloud.FakeCloud` plays the service everywhere else; here both get the same
requests and must give the same answers, so that no scenario passes on something only the fake does.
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
from bothy_sdk.cloud import end_of, ends_told
from bothy_sdk.testing.fake_cloud import STATES, FakeCloud
from scenarios import conftest as scenarios

from claude_code_runner.cloudguard import cannot_start, free_places
from claude_code_runner.cloudmcp import TOOLS, CloudTools
from claude_code_runner.cloudorders import CLOUD_PROMPT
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
        for name in (
            "config",
            "desk",
            "engine",
            "orders",
            "ports",
            "repositories",
            "server",
            "states",
        )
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
        client=Path("/nonexistent"),
        state_dir=state,
        model="m",
        repositories={"website": source, "server": source},
    )
    clock = SimpleNamespace(now=lambda: 1_800_000_000.0, trusted=lambda: True, steady=lambda: 100.0)
    orders = parts["orders"].Orders(state / "orders", clock.now)

    class Runs:
        def confirm(self, run: str) -> Any:
            if run == "run-1":
                return parts["ports"].OwnerRun(run, "thread-1")
            return parts["ports"].Refused("run_not_owner")

    known = parts["repositories"].Repositories(config)
    desk = parts["desk"].Desk(config, orders, Runs(), clock, lambda order: None, repositories=known)
    server = parts["server"].SocketServer(config.socket, desk.handle)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    accounts = SimpleNamespace(
        state=lambda: [parts["ports"].AccountState("one")],
        free=lambda running, places: {"one": places["one"] - running["one"]},
    )
    engine = parts["engine"].Engine(
        config, orders, accounts, parts["ports"].NoWorkRepository(), clock, repositories=known
    )
    yield SimpleNamespace(
        socket=config.socket,
        orders=orders,
        phase=parts["orders"].Phase,
        states=parts["states"].STATES,
        health=lambda: engine.health() | desk.health(),
        places=config.limits.places_per_account,
    )
    server.shutdown()
    server.server_close()
    for name in [n for n in sys.modules if n.startswith("bothy_cloud_service")]:
        del sys.modules[name]


def _finish(real: Any, order: str, text: str, report: str | None, **members: Any) -> None:
    """What the loop of the service stores at the end of an order (28 20.1)."""
    folder = real.orders.folder(order)
    (folder / "text.json").write_text(json.dumps(text))
    if report is not None:
        (folder / "report.md").write_text(report, "utf-8")
    ended = {"phase": real.phase.DONE, "state": "finished", "ended_at": 1_800_000_001.0}
    real.orders.change(order, lambda now: ended | {"report": report is not None} | members)


# CA-T69
def test_the_committed_report_is_what_the_session_reads(real: Any) -> None:
    """A session writes its findings into the report file and often only "done" into the chat."""
    tools = CloudTools(real.socket, "run-1", "thread-1")
    tools.call("start_agent", ORDER)
    [order] = ask(real.socket, {"op": "list"}, 5.0)["orders"]
    name = order["order"]
    _finish(real, name, "All done.", "# Blocker: the finding\n")
    text, failed = tools.call("result", {"order": name})
    assert not failed, text
    assert "# Blocker: the finding" in text
    assert "All done." not in text
    assert ends_told(tools.call("status", {"order": name})[0]) == {name: end_of(1_800_000_001.0)}
    report = str(real.orders.folder(name) / "report.md")
    _finish(real, name, "All done.", "z" * 50000)
    text, _ = tools.call("result", {"order": name})
    assert report in text
    assert len(text) < 42000
    (real.orders.folder(name) / "report.md").unlink()
    text, _ = tools.call("result", {"order": name})
    assert "All done." in text
    assert f"cannot be read: {report}" in text
    _finish(real, name, "Only in the chat.", None)
    assert "Only in the chat." in tools.call("result", {"order": name})[0]


# CA-T69
def test_the_fake_answers_like_the_service(real: Any, short_dir: Path) -> None:
    fake = FakeCloud(short_dir / "f", lambda run: "thread-1" if run == "run-1" else None)
    names: dict[str, str] = {}

    def both(**request: Any) -> dict[str, Any]:
        """Ask both; the answers may differ in IDs, times, folders and the words of a refusal."""
        order = names.get("real", "none")
        mine = fake.answer(json.loads(json.dumps(request).replace("ORDER", names.get("fake", "-"))))
        asked = json.loads(json.dumps(request).replace("ORDER", order))
        refusal, theirs = "", {}
        try:
            theirs = {"ok": True, **ask(real.socket, asked, 5.0)}
        except RefusedError as refused:
            refusal = refused.code
        assert mine.get("error", {}).get("code", "") == refusal, request
        if refusal:
            return mine
        plain = [_plain(answer) for answer in (json.loads(json.dumps(mine)), theirs)]
        assert plain[0] == plain[1], request
        return theirs

    others = [{"repository": "server", "base": "main"}]
    start = {"op": "start_agent", "run": "run-1", "key": "k", **ORDER, "others": others}
    both(**start | {"run": "run-2"})
    both(**start | {"title": " "})
    both(**start | {"want": "all"})
    both(**start | {"text": ""})
    both(**start, account="one")
    assert _starts(fake) == real.health()["starts"]
    names["real"] = both(**start)["order"]
    names["fake"] = fake.orders[0]["order"]
    session = f"session_{names['real']}"
    # The step of the loop that the fake does right after its answer.
    real.orders.change(
        names["real"],
        lambda now: {
            "phase": real.phase.OPEN,
            "state": "working",
            "account": "one",
            "session": session,
        },
    )
    both(**start)
    both(**start | {"text": "Something else."})
    both(**start | {"others": []})
    both(op="status", order="ORDER")
    both(op="status", order="x")
    both(op="list")
    both(op="list", run="run-9")
    both(op="nothing")
    both(op="result", order="ORDER")
    send = {"op": "send", "order": "ORDER", "run": "run-1", "key": "m", "text": "Also the docs."}
    both(**send | {"run": "run-2"})
    both(**send | {"key": ""})
    both(**send | {"key": "a b"})
    both(**start | {"key": "\u00e9"})
    both(**send | {"text": ""})
    both(**send)
    both(**send)
    both(**send | {"text": "Something else."})
    both(op="send", order="ORDER", run="run-1", message="m1", answer="drop")
    both(op="send", order="ORDER", run="run-1", message="m1", answer="maybe")
    for report, more in (
        ("# Finding", {}),
        (None, {"commit": "a" * 40, "ref": "refs/bothy/results/x", "review": ("AGENTS.md",)}),
        (None, {"commit": "a" * 40}),
    ):
        _finish(real, names["real"], "Done.", report, **more)
        fake.end(names["fake"], "Done.", report=report, **more)
        both(op="status", order="ORDER")
        both(op="result", order="ORDER")
        both(op="list")
        both(**send | {"key": f"after-{len(more)}"})  # new work takes the result back
        real.orders.change(
            names["real"], lambda now: {"phase": real.phase.OPEN, "state": "working"}
        )
        both(op="status", order="ORDER")
    both(op="cancel", order="ORDER")
    real.orders.change(
        names["real"],
        lambda now: {"phase": real.phase.DONE, "state": "stopped", "ended_at": 1_800_000_002.0},
    )
    both(op="cancel", order="ORDER")
    both(op="result", order="ORDER")
    for state, words in STATES.items():
        assert words == tuple(getattr(real.states[state], k) for k in _STATE), state


_STATE = ("run_state", "actor", "sentence")


def _starts(fake: FakeCloud) -> Any:
    return json.loads((fake.folder / "health.json").read_text())["starts"]


def _plain(value: Any) -> Any:
    """An answer without what differs between two services."""
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if not isinstance(value, dict):
        return value
    varied = ("order", "session_url", "accepted_at", "ended_at", "report", "base")
    return {k: bool(v) if k in varied else _plain(v) for k, v in value.items()}


# CA-T70
def test_the_hook_reads_the_health_of_the_service(real: Any, short_dir: Path) -> None:
    health = {"at": 1000.0, "running": True, **real.health()}
    assert free_places(health, [], 1000.0) == real.places
    assert cannot_start(health, "run-2") == ""
    with pytest.raises(RefusedError):
        ask(real.socket, {"op": "start_agent", "run": "run-2", "key": "k", **ORDER}, 5.0)
    assert cannot_start(real.health(), "run-2") == "run_not_owner"
    fake = FakeCloud(short_dir / "f", lambda run: "thread-1")
    fake.health()
    mine = json.loads((fake.folder / "health.json").read_text())
    assert set(mine) <= set(health)
    assert set(mine["accounts"][0]) <= set(health["accounts"][0])
    assert set(mine["starts"]) == set(health["starts"])


# CA-T69
def test_the_tools_name_the_commit_of_the_service(real: Any) -> None:
    tools = CloudTools(real.socket, "run-1", "thread-1", "/srv/results.git")
    text, failed = tools.call("start_agent", ORDER)
    assert not failed, text
    [order] = ask(real.socket, {"op": "list"}, 5.0)["orders"]
    name = order["order"]
    assert tools.call("status", {"order": name})[1] is False
    assert name in tools.call("list", {})[0]
    assert "not_finished" in tools.call("result", {"order": name})[0]
    text, failed = tools.call("send", {"order": name, "text": "Also the docs."})
    assert not failed, text
    assert tools.call("cancel", {"order": name})[1] is False
    commit = {"commit": "a" * 40, "ref": "refs/bothy/results/x", "unreported": "workflow"}
    commit |= {"session_links": ("b" * 40,), "session_files": ("docs/a.md",)}
    _finish(real, name, "Done.", None, **commit, review=(".github/workflows/ci.yml",))
    text, failed = tools.call("result", {"order": name})
    assert not failed, text
    assert "git fetch --no-tags /srv/results.git refs/bothy/results/x" in text
    assert ".github/workflows/ci.yml" in text
    assert "link to the cloud session" in text
    assert "b" * 40 in text
    assert '"docs/a.md"' in text
    for said in (text, tools.call("status", {"order": name})[0]):
        assert "(workflow) that never reported" in said


# CA-T69
def test_a_run_of_another_person_is_refused_by_the_service(real: Any) -> None:
    text, failed = CloudTools(real.socket, "run-2", "thread-2").call("start_agent", ORDER)
    assert failed
    assert "run_not_owner" in text
    with pytest.raises(RefusedError):
        ask(real.socket, {"op": "nothing"}, 5.0)


# CA-T146
def test_the_refusal_of_a_secret_reaches_the_session(real: Any) -> None:
    secret = "ghp_" + "c3" * 18
    tools = CloudTools(real.socket, "run-1", "thread-1")
    start, failed = tools.call("start_agent", ORDER | {"title": f"With {secret}"})
    assert failed
    assert real.orders.all() == []
    assert real.health()["starts"]["runs"] == {}
    tools.call("start_agent", ORDER)
    [order] = real.orders.all()
    send, failed = tools.call("send", {"order": order.id, "text": f"The key is {secret}."})
    assert failed
    assert real.orders.get(order.id).messages == ()
    for text, member in ((start, "title"), (send, "text")):
        assert "Refused (secret_in_request)" in text
        assert f"The member '{member}' holds a secret (GitHub token)" in text
        assert "Take it out and ask again; a cloud session gets no secrets." in text
        assert secret not in text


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


# CA-T69
def test_the_tool_says_that_a_report_is_a_commit() -> None:
    """An order that forbids every commit could not hand its report over."""
    [start] = [tool for tool in TOOLS if tool["name"] == "start_agent"]
    want = start["inputSchema"]["properties"]["want"]["description"]
    task = start["inputSchema"]["properties"]["text"]["description"]
    for text in (task, want, CLOUD_PROMPT):
        assert "commit" in text
        assert "report" in text
    assert "make no commits" in task
    assert "make no commits" in CLOUD_PROMPT
