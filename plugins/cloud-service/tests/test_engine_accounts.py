# SPDX-License-Identifier: Apache-2.0
"""What the service asks and tells the accounts: a renewed login, a refusal for the limit."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fakes import RUN, Service, finishes, works
from test_engine import own_texts
from test_engine_faults import HOUR, boom, limit_reached, run_for

from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.ports import Grant, Hold, Wait
from bothy_cloud_service.wishes import Wishes


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


# CA-T60
@pytest.mark.parametrize("restart", [False, True])
def test_a_renewed_login_serves_a_session_at_work(service: Service, restart: bool) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    new = service.sign_in("main")
    if restart:
        service.restart()
    service.cloud.reply = finishes
    service.send(order, "and this")
    service.finish(order)
    assert service.state(order) == "finished"
    assert own_texts(service, order) == ["and this"]
    assert service.order(order).login == str(new)
    service.restart()
    service.send(order, "once more")
    service.finish(order)
    assert service.state(order) == "finished"


@pytest.mark.parametrize("restart", [False, True])
def test_a_renewed_login_serves_a_sleeping_session(service: Service, restart: bool) -> None:
    order = service.start()
    service.finish(order)
    new = service.sign_in("main")
    if restart:
        service.restart()
    service.send(order, "more")
    service.finish(order)
    assert (service.state(order), service.order(order).login) == ("finished", str(new))
    assert own_texts(service, order) == ["more"]


@pytest.mark.parametrize(
    "other",
    [
        Grant("b", Path("/srv/b"), "env_b", "id-main"),
        Grant("main", Path("/srv/b"), "env_main", "id-b"),
    ],
)
def test_no_answer_moves_a_session_to_another_account(
    service: Service, monkeypatch: pytest.MonkeyPatch, other: Grant
) -> None:
    service.accounts.add("main", id="id-main")
    order = service.start()
    service.finish(order)
    assert service.order(order).account_id == "id-main"
    login = service.order(order).login
    monkeypatch.setattr(service.accounts, "current", lambda _: other)
    service.send(order, "more")
    service.finish(order)
    assert (service.state(order), service.order(order).login) == ("finished", login)


def test_accounts_that_do_not_answer_hold_messages_but_no_reads(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    with monkeypatch.context() as patch:
        patch.setattr(service.accounts, "current", boom)
        reads = len(service.cloud.reads)
        run_for(service, 0.2)
        assert len(service.cloud.reads) > reads
        service.cloud.reply = finishes
        service.send(order, "and this")
        run_for(service, 0.2)
        assert service.cloud.sends == []
    service.finish(order)
    assert own_texts(service, order) == ["and this"]


# CA-T100
def test_a_stopped_turn_is_told_once(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: service.state(order) == "limit_reached")
    service.accounts.waits["main"] = Wait(Hold.LIMIT, service.now + 5 * HOUR)
    run_for(service, 2)
    service.restart()
    run_for(service, 2)
    assert service.accounts.limits == ["main"]
    service.accounts.waits.clear()
    service.until(lambda: len(service.accounts.limits) == 2)  # the next turn stopped as well
    assert len(service.cloud.sends) == 1


def test_a_refusal_that_cannot_be_told_changes_nothing(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service.accounts, "limited", boom)
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: service.state(order) == "limit_reached")
    service.cloud.reply = finishes
    service.finish(order)
    assert service.state(order) == "finished"


def test_a_limit_at_the_launch_leads_to_another_account(service: Service) -> None:
    service.accounts.add("other", five_hour=50)
    service.cloud.launch_plan = [LaunchProblem.LIMIT]
    order = service.start()
    service.finish(order)
    assert service.accounts.limits == ["main"]
    assert (service.order(order).account, service.state(order)) == ("other", "finished")
    assert service.order(order).attempts == 1


def test_a_limit_at_every_launch_waits_with_growing_pauses(service: Service) -> None:
    service.cloud.launch_plan = [LaunchProblem.LIMIT] * 1000
    order = service.start()
    run_for(service, 4)
    assert service.order(order).attempts == 0
    assert not service.order(order).holds_place
    assert 5 < len(service.cloud.launches) < 25
    service.cloud.launch_plan.clear()
    service.finish(order)
    assert service.state(order) == "finished"


# CA-T99
@pytest.mark.parametrize(
    ("wishes", "accounts", "limits", "said"),
    [
        ({}, {}, {}, 30 - 2),
        ({"places_per_account": 4}, {}, {}, 8 - 2),
        ({"places_per_account": 4}, {"places": 2}, {}, 6 - 2),
        ({"sessions": 5}, {}, {}, 5 - 2),
        ({"sessions": 5}, {"paused": True}, {}, 5 - 2),
        ({"sessions": 2}, {}, {}, 0),
        ({"sessions": 9}, {"hold": Hold.LIMIT, "places": 0}, {}, 9 - 2),
        ({"paused_accounts": frozenset({"id-b"})}, {}, {}, 15 - 2),
        ({}, {"cloud_enabled": False}, {}, 15 - 2),
        ({"starts_paused": True}, {}, {}, "starts_paused"),
        ({"orders_per_run": 2}, {}, {}, "run_limit"),
        ({"orders_per_run": 40}, {}, {"orders_per_run": 2}, 30 - 2),
        ({"orders_per_day": 2}, {}, {}, "day_limit"),
        ({"orders_per_day": 40}, {}, {"orders_per_day": 2}, 30 - 2),
    ],
)
def test_the_health_file_says_what_the_service_does(
    service: Service,
    wishes: dict[str, Any],
    accounts: dict[str, Any],
    limits: dict[str, Any],
    said: int | str,
) -> None:
    """The runner's hook refuses local agents by it (19.4), so it follows the owner's wishes."""
    service.cloud.reply = works
    service.accounts.add("main", id="id-main")
    orders = [service.start(), service.start()]
    service.until(lambda: all(service.state(order) == "working" for order in orders))
    service.accounts.add("b", id="id-b", **accounts)
    service.limits(**limits)
    service.wishes = Wishes(**wishes)

    health = service.engine.health() | service.desk.health()
    starts = health["starts"]
    cause = starts["blocked"] or starts["runs"].get(RUN)
    free = sum(account["free"] for account in health["accounts"])
    most = wishes.get("sessions")
    assert health["places_left"] == (None if most is None else most - 2)
    assert (cause or free) == said

    refused = ""
    for _ in range(free + 2):
        try:
            orders.append(service.start())
        except RequestRefusedError as error:
            refused = error.code
    run_for(service, 1.0)
    began = sum(service.orders.running().values()) - 2
    if isinstance(said, int):
        assert (began, refused) == (said, "")
    else:
        assert began == 0
        assert (refused or service.state(orders[-1])) == said


# CA-T142
def test_a_provider_that_cannot_say_what_is_free(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hook of the runner then counts nothing and lets local work go on (19.4)."""

    def free(*_: object) -> dict[str, int]:
        raise OSError("down")

    def said() -> list[int | None]:
        return [one["free"] for one in service.engine.health()["accounts"]]

    assert said() == [15]
    monkeypatch.setattr(service.accounts, "free", free, raising=False)
    assert said() == [None]
    before = SimpleNamespace(state=service.accounts.state)  # a provider without the call
    monkeypatch.setattr(service.engine, "_accounts", before)
    assert said() == [None]
