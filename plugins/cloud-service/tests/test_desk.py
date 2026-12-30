# SPDX-License-Identifier: Apache-2.0
"""What the service accepts: the owner's run, keys, the limits, and nothing else."""

from __future__ import annotations

import inspect
import json
import os
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fakes import RUN, Service, works
from test_engine import own_texts
from test_workrepo import FAKE

from bothy_cloud_service.config import Limits
from bothy_cloud_service.desk import Desk, RequestRefusedError
from bothy_cloud_service.engine import STOP, WRAP_UP
from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.orders import Orders
from bothy_cloud_service.ports import NoRunCheck
from bothy_cloud_service.store import StoreError


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def refused(service: Service, call: Any, *arguments: Any, **more: Any) -> str:
    """The code of the refusal; nothing may be left behind."""
    before = [order.id for order in service.orders.all()]
    with pytest.raises(RequestRefusedError) as caught:
        call(*arguments, **more)
    assert [order.id for order in service.orders.all()] == before
    root = service.config.state_dir / "orders"
    assert sorted(path.name for path in root.iterdir()) == sorted(before)
    return caught.value.code


# CA-T39
def test_only_a_run_that_the_server_confirms(service: Service) -> None:
    assert refused(service, service.start, run="run-of-somebody") == "not_owner_run"
    order = service.start()
    assert refused(service, service.send, order, "x", run="run-of-somebody") == "not_owner_run"
    service.runs.down = True
    assert refused(service, service.start) == "run_not_confirmed_now"
    service.desk._runs = NoRunCheck()
    assert refused(service, service.start) == "run_check_missing"


# CA-T40
def test_the_same_key_gives_the_same_order(service: Service, tmp_path: Path) -> None:
    file = tmp_path / "a.txt"
    file.write_text("a")
    first = service.start(key="one", files=[str(file)])
    file.unlink()
    service.runs.owner.clear()  # the run may have ended since
    assert service.start(key="one", files=[str(file)]) == first
    assert refused(service, service.start, key="one", text="Something else.") == "key_conflict"
    service.runs.owner = {RUN, "run-2"}
    assert service.start(key="one", run="run-2") != first
    service.restart()
    assert service.start(key="one", files=[str(file)]) == first
    assert len(service.orders.all()) == 2


def test_the_same_key_gives_the_same_message(service: Service) -> None:
    order = service.start()
    service.send(order, "ja", key="m")
    service.send(order, "ja", key="m")
    service.send(order, "ja", key="n")
    assert [message.text for message in service.order(order).messages] == ["ja", "ja"]
    assert refused(service, service.send, order, "nein", key="m") == "key_conflict"


# CA-T41
def test_orders_per_run_and_per_day(service: Service) -> None:
    service.limits(orders_per_run=2, orders_per_day=3)
    service.start()
    service.start()
    assert refused(service, service.start) == "run_limit"
    service.start(run="run-2")
    assert refused(service, service.start, run="run-2") == "day_limit"
    service.restart()
    assert refused(service, service.start, run="run-2") == "day_limit"
    service.now += 86401
    service.start(run="run-2")
    assert refused(service, service.start, run=RUN) == "run_limit"


def test_a_loop_is_stopped_and_told_once(service: Service) -> None:
    service.limits(orders_per_run=2)
    service.orders.listen(lambda: None)
    first = service.start()
    service.start()
    for _ in range(3):
        with pytest.raises(RequestRefusedError, match=r"limit of 2 orders.*tell the owner"):
            service.start()
    codes = [entry[3] for order in service.orders.all() for entry in order.log]
    assert codes.count("run_limit_reached") == 1
    assert "run_limit_reached" in [entry[3] for entry in service.order(first).log]


def test_no_limit_per_day_by_default(service: Service) -> None:
    for _ in range(150):
        service.start()
    assert len(service.orders.all()) == 150


def test_an_ordered_session_cannot_order(service: Service) -> None:
    parent = service.start()
    request = {"run": RUN, "key": "k", "text": "x", "repository": "example", "base": "main"}
    request |= {"want": "report", "title": "x"}
    ask = service.desk.start_agent
    assert refused(service, ask, **request, _parent=parent) == "depth_limit"
    service.limits(order_max_depth=2)
    child = service.desk.start_agent(**request, _parent=parent)
    assert service.order(child["order"]).depth == 2


def test_sizes(service: Service, tmp_path: Path) -> None:
    most = Limits().order_text_max_bytes
    service.start(text="x" * most)
    assert refused(service, service.start, text="x" * (most + 1)) == "bad_text"
    order = service.orders.all()[0].id
    assert refused(service, service.send, order, "x" * (most + 1)) == "bad_text"
    service.limits(file_max_bytes=10)
    file = tmp_path / "a.bin"
    file.write_bytes(b"x" * 10)
    service.start(files=[str(file)])
    file.write_bytes(b"x" * 11)
    assert refused(service, service.start, files=[str(file)]) == "file_limit"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"text": " "}, "bad_text"),
        ({"text": "a\0b"}, "bad_text"),
        ({"text": "\ud800"}, "bad_text"),
        ({"title": "-p"}, "bad_title"),
        ({"title": "a\nb"}, "bad_title"),
        ({"want": "money"}, "bad_want"),
        ({"repository": "other"}, "unknown_repository"),
        ({"base": "--help"}, "bad_base"),
        ({"base": "missing"}, "unknown_base"),
        ({"key": ""}, "bad_key"),
        ({"files": "x"}, "bad_request"),
        ({"files": ["relative.txt"]}, "bad_file"),
        ({"files": ["/nonexistent/a.txt"]}, "bad_file"),
        ({"text": 5}, "bad_request"),
        ({"model": "model-best"}, "bad_request"),
        ({"account": "main"}, "bad_request"),
        ({"effort": "max"}, "bad_request"),
        ({"environment": "env_x"}, "bad_request"),
        ({"_parent": "x"}, "bad_request"),
    ],
)
def test_requests_that_are_refused(service: Service, change: dict[str, Any], code: str) -> None:
    assert refused(service, service.start, **change) == code


# CA-T145


def refused_secret(service: Service, call: Any, *arguments: Any, **more: Any) -> str:
    """The words of the refusal of a secret; its value is nowhere, and nothing was sent."""
    sends = list(service.cloud.sends)
    with pytest.raises(RequestRefusedError) as caught:
        call(*arguments, **more)
    assert caught.value.code == "secret_in_request"
    for _ in range(50):
        service.once()
    assert service.cloud.sends == sends
    assert FAKE not in str(service.cloud.arguments) + str(service.cloud.launches)
    for path in service.config.state_dir.rglob("*"):
        assert FAKE not in path.name
        assert not path.is_file() or FAKE.encode() not in path.read_bytes()
    words = str(caught.value)
    assert "GitHub token" in words
    assert "Nothing was stored or sent" in words
    assert FAKE not in words
    return words


def test_a_secret_in_an_order_is_refused(service: Service, tmp_path: Path) -> None:
    for member in ("text", "title"):
        words = refused_secret(service, service.start, **{member: f"Use {FAKE} now"})
        assert f"'{member}'" in words
    (tmp_path / "a.txt").write_text("plain")
    (tmp_path / "b.txt").write_bytes(b"\xff\0key=" + FAKE.encode())
    files = [str(tmp_path / name) for name in ("a.txt", "b.txt")]
    assert "'b.txt'" in refused_secret(service, service.start, files=files)
    (tmp_path / FAKE).write_text("plain")
    assert "'files'" in refused_secret(service, service.start, files=[str(tmp_path / FAKE)])
    assert service.orders.all() == []
    assert list((service.config.state_dir / "orders").iterdir()) == []
    # Another request of the run avoids it, so it says nothing about the next one.
    assert service.desk.health() == {"starts": {"blocked": None, "runs": {}}}


def test_a_secret_in_a_follow_up_is_refused(service: Service) -> None:
    service.cloud.reply = works
    open_order = service.start()
    service.until(lambda: service.state(open_order) == "working")
    refused_secret(service, service.send, open_order, f"The key is {FAKE}.")
    assert service.order(open_order).messages == ()


def test_a_secret_in_a_follow_up_to_an_ended_order_is_refused(service: Service) -> None:
    order = service.start()
    service.finish(order)
    before = service.order(order)
    refused_secret(service, service.send, order, f"The key is {FAKE}.")
    assert service.order(order) == before
    service.send(order, "And the tests?")
    service.finish(order)
    assert own_texts(service, order) == ["And the tests?"]


def caller_members() -> Iterator[tuple[str, str]]:
    """Every member of every operation; a new one is in here by itself."""
    for name, operation in Desk.operations().items():
        for member in inspect.signature(operation).parameters:
            if member not in ("self", "_parent"):
                yield name, member


@pytest.mark.parametrize(("name", "member"), list(caller_members()))
@pytest.mark.parametrize("shape", ["text", "list", "nested"])
def test_no_member_takes_a_secret(service: Service, name: str, member: str, shape: str) -> None:
    value = {"text": FAKE, "list": ["a", FAKE], "nested": [{"a": {FAKE: 1}}]}[shape]
    needed = {
        other: "x"
        for other, given in inspect.signature(Desk.operations()[name]).parameters.items()
        if given.default is inspect.Parameter.empty and other != "self"
    }
    words = refused_secret(service, service.desk.handle, {"op": name} | needed | {member: value})
    assert f"'{member}'" in words


def test_what_the_service_sends_later_was_checked(service: Service) -> None:
    """A start on another account and the own messages of the service hold no unchecked text."""
    service.accounts.add("other", five_hour=50)
    service.cloud.launch_plan = [LaunchProblem.LIMIT]
    service.cloud.reply = works
    order = service.start(text="Look at it.", title="A look")
    service.send(order, "One more thing.")
    service.until(lambda: service.state(order) == "out_of_time")
    assert service.order(order).account == "other"
    assert len(service.cloud.launches) == 2
    assert {one.title for one in service.cloud.arguments} == {"A look"}
    kept = json.loads((service.orders.folder(order) / "order.json").read_text())
    assert (kept["text"], kept["title"]) == ("Look at it.", "A look")
    assert own_texts(service, order) == ["One more thing.", WRAP_UP, STOP]


def test_links_pipes_and_twins_are_no_files(service: Service, tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "link").symlink_to(tmp_path / "a.txt")
    os.mkfifo(tmp_path / "pipe")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "A.txt").write_text("a")
    for names in (["link"], ["pipe"], ["b"], ["a.txt", "b/A.txt"]):
        files = [str(tmp_path / name) for name in names]
        assert refused(service, service.start, files=files) == "bad_file"


def test_status_list_and_result(service: Service) -> None:
    service.cloud.reply = works
    first, second = service.start(), service.start(run="run-2")
    service.until(lambda: service.state(first) == "working")
    status = service.desk.handle({"op": "status", "order": first})
    assert status["sentence"] == "The cloud session works."
    assert status["text"] == "Still at it."
    assert status["session_url"].startswith("https://claude.ai/code/session_")
    assert "login" not in str(status)
    everything = service.desk.handle({"op": "list"})["orders"]
    assert [order["order"] for order in everything] == [second, first]
    mine = service.desk.handle({"op": "list", "run": RUN})["orders"]
    assert [order["order"] for order in mine] == [first]
    assert refused(service, service.desk.handle, {"op": "result", "order": first}) == "not_finished"
    assert refused(service, service.desk.handle, {"op": "status", "order": "x"}) == "unknown_order"
    assert refused(service, service.desk.handle, {"op": "status", "order": []}) == "unknown_order"
    assert refused(service, service.desk.handle, {"op": "format"}) == "unknown_operation"


def test_a_result_is_marked_as_fetched(service: Service) -> None:
    order = service.start()
    service.finish(order)
    assert service.desk.handle({"op": "status", "order": order})["fetched"] is False
    service.desk.handle({"op": "result", "order": order})
    assert service.desk.handle({"op": "status", "order": order})["fetched"] is True


def test_what_a_crash_left_of_an_order_never_taken(service: Service) -> None:
    order = service.start()
    left = service.orders.new_folder()
    (left / "files").mkdir()
    service.restart()
    assert not left.exists()
    assert service.orders.get(order) is not None


def test_a_broken_order_stops_the_start(service: Service) -> None:
    order = service.start()
    (service.orders.folder(order) / "order.json").write_text("{}")
    with pytest.raises(StoreError):
        Orders(service.config.state_dir / "orders", lambda: 0.0)


def test_the_health_file_says_when_no_order_can_start(service: Service) -> None:
    """The runner's hook refuses local agents only while the cloud can take their work (19.4)."""

    def starts() -> Any:
        return service.desk.health()["starts"]

    assert starts() == {"blocked": None, "runs": {}}
    service.runs.owner = {RUN, "run-2"}
    assert refused(service, service.start, title="") == "bad_title"
    assert starts() == {"blocked": None, "runs": {}}  # the next order may be a good one
    assert refused(service, service.start, repository="other") == "unknown_repository"
    assert starts() == {"blocked": None, "runs": {RUN: "unknown_repository"}}
    service.start(run="run-2")
    assert starts()["runs"] == {RUN: "unknown_repository"}
    service.start()
    assert starts() == {"blocked": None, "runs": {}}
    service.runs.down = True
    assert refused(service, service.start) == "run_not_confirmed_now"
    assert starts() == {"blocked": "run_not_confirmed_now", "runs": {}}
    service.now += 601.0
    assert starts()["blocked"] is None  # tried again after a while
    service.limits(orders_per_run=1)
    assert starts() == {"blocked": None, "runs": {RUN: "run_limit", "run-2": "run_limit"}}
    service.config = replace(service.config, repositories={})
    service.restart()
    assert starts()["blocked"] == "no_repository"
    service.config = replace(service.config, starts_paused=True)
    service.restart()
    assert starts()["blocked"] == "starts_paused"


def test_the_health_file_names_the_places_of_each_account(service: Service) -> None:
    service.limits(places_per_account=7)
    assert {a["places"] for a in service.engine.health()["accounts"]} == {7}
