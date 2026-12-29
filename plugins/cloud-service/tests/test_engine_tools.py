# SPDX-License-Identifier: Apache-2.0
"""An order whose session has tools of the provider's server is stopped (CA-T59)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import COMMIT, KilledError, Service, works
from test_engine import own_texts
from test_engine_faults import cancel
from test_engine_late import add, finish_in_the_cloud, working

from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.engine import STOP

NAME = "mcp__claude-code-remote__create_session"
SERVER = "tools of the server claude-code-remote in the session"


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def offered(*names: str) -> dict[str, Any]:
    tools = [{"name": f"mcp__claude-code-remote__{name}"} for name in names]
    return e.entry("attachment", attachment={"type": "invented", "tools": tools})


def saves(service: Service) -> Any:
    """The session saves its work and ends its turn when it is told to stop."""

    def reply(session: str, text: str) -> list[dict[str, Any]]:
        del text
        order = next(o.id for o in service.orders.all() if o.session == session)
        saved = f"[bothy-saved order={order} commit={COMMIT} tree={'d' * 40}]"
        return [e.says("Stopped."), e.stop(hookInfos=[{"output": saved}])]

    return reply


def result(service: Service, order: str) -> dict[str, Any]:
    return service.desk.handle({"op": "result", "order": order})


# CA-T59
def test_a_call_stops_the_order_and_names_the_saved_work(service: Service) -> None:
    order = working(service)
    service.cloud.reply = saves(service)
    add(service, order, offered("list_repos"), e.calls(NAME, "c1", prompt="PRIVATE"))
    service.finish(order)
    got = result(service, order)
    assert (got["state"], got["run_state"], got["actor"]) == ("platform_tools", "failed", "owner")
    assert got["explanation"] == f"{SERVER}; called: create_session; offered: list_repos"
    assert (got["commit"], got["unchecked_commit"]) == (None, COMMIT)
    assert "PRIVATE" not in str(got)
    assert own_texts(service, order) == [STOP]
    assert service.work.stopped[order]
    assert service.work.imported == []


def test_a_waiting_message_is_dropped_and_a_later_one_refused(service: Service) -> None:
    order = working(service)
    add(service, order, offered(*(f"tool_{number}" for number in range(37))))
    service.until(lambda: service.order(order).stop == "tools")
    with pytest.raises(RequestRefusedError) as refused:
        service.send(order, "more")
    assert refused.value.code == "stopping"
    service.finish(order)
    assert result(service, order)["explanation"].endswith("tool_9 and 27 more")
    with pytest.raises(RequestRefusedError) as refused:
        service.send(order, "more")
    assert refused.value.code == "platform_tools"
    assert own_texts(service, order) == [STOP]


def test_a_finished_turn_is_not_woken_and_its_result_not_taken(service: Service) -> None:
    order = working(service)
    add(service, order, offered("create_session"))
    finish_in_the_cloud(service, order)
    service.finish(order)
    got = result(service, order)
    assert (got["state"], got["unchecked_commit"]) == ("platform_tools", COMMIT)
    assert service.cloud.sends == []
    assert service.work.stopped[order]
    assert service.work.imported == []


def test_seen_before_a_follow_up_the_message_is_not_sent(service: Service) -> None:
    order = service.start()
    service.finish(order)
    assert service.state(order) == "finished"
    add(service, order, offered("create_session"), e.stop())
    service.send(order, "SECOND")
    service.finish(order)
    assert service.state(order) == "platform_tools"
    assert service.cloud.sends == []


def test_a_stop_of_the_owner_stays_and_names_the_tools(service: Service) -> None:
    order = working(service)
    service.cloud.reply = works
    cancel(service, order)
    service.until(lambda: service.order(order).stop_sent)
    add(service, order, e.calls(NAME, "c1"), e.says("Stopped."), e.stop())
    service.finish(order)
    got = result(service, order)
    assert (got["state"], got["explanation"]) == ("stopped", f"{SERVER}; called: create_session")


def test_a_stop_for_time_becomes_one_for_the_tools(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.order(order).stop == "time" and service.order(order).stop_sent)
    add(service, order, e.calls(NAME, "c1"), e.says("Stopped."), e.stop())
    service.finish(order)
    assert service.state(order) == "platform_tools"
    assert own_texts(service, order).count(STOP) == 1


def test_a_text_that_names_the_server_stops_nothing(service: Service) -> None:
    order = working(service)
    add(service, order, e.says(f"I do not call {NAME}."))
    finish_in_the_cloud(service, order)
    service.finish(order)
    assert service.state(order) == "finished"


def test_killed_at_every_point_the_order_ends_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    point = 0
    while True:
        point += 1
        folder = tmp_path / str(point)
        folder.mkdir()
        with monkeypatch.context() as patch:
            service = Service(folder, patch)
            order = working(service)
            add(service, order, e.calls(NAME, "c1"))
            service.killer.passed.clear()
            service.killer.at = point
            died = False
            for _ in range(2):
                try:
                    service.finish(order)
                    break
                except KilledError:
                    died = True
                    service.restart()
        if not died:
            break
        assert service.state(order) == "platform_tools", point
        assert own_texts(service, order) in ([STOP], []), point
        assert "create_session" in service.order(order).explanation, point
    assert point > 10
