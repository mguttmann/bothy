# SPDX-License-Identifier: Apache-2.0
"""What the service asks and tells the accounts: a renewed login, a refusal for the limit."""

from __future__ import annotations

from pathlib import Path

import pytest
from fakes import Service, finishes, works
from test_engine import own_texts
from test_engine_faults import HOUR, boom, limit_reached, run_for

from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.ports import Grant, Hold, Wait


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
