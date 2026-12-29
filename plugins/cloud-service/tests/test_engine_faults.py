# SPDX-License-Identifier: Apache-2.0
"""The loop when something stays broken, a stop comes at a bad moment, or a limit takes days."""

from __future__ import annotations

import dataclasses
import itertools
from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import COMMIT, START, KilledError, Service, finishes, works
from test_engine import own_texts

from bothy_cloud_service import conversation as conversation_module
from bothy_cloud_service.engine import GO_ON, STOP
from bothy_cloud_service.orders import Phase
from bothy_cloud_service.ports import Grant, Hold, Wait
from bothy_cloud_service.sender import NeverStartedError
from bothy_cloud_service.workrepo import WorkRepoError

HOUR = 3600.0


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def run_for(service: Service, hours: float) -> None:
    end = service.now + hours * HOUR
    for _ in range(20000):
        if service.now >= end:
            return
        service.once()
    raise AssertionError("the loop does not come to rest")


def boom(*_: Any, **__: Any) -> Any:
    raise OSError("secret-in-an-error")


def break_transcript(service: Service, order: str) -> None:
    file = service.orders.folder(order) / "conversation" / "transcript.jsonl"
    file.write_text("{bro\n" + file.read_text())
    service.restart()


def view(service: Service, order: str) -> dict[str, Any]:
    return service.desk.handle({"op": "status", "order": order})


def cancel(service: Service, order: str) -> None:
    service.desk.handle({"op": "cancel", "order": order})


def limit_reached(_: str, __: str) -> list[dict[str, Any]]:
    return [e.calls("Bash", "c1"), e.returns("c1", "half done"), e.limit()]


# ---- one failing order, a healthy one behind it -------------------------------------------------


# CA-T45
def test_an_account_that_raises_holds_up_only_its_own_order(service: Service) -> None:
    old = service.start()
    service.finish(old)
    service.accounts.add("second")
    del service.accounts.accounts["main"]
    real = service.accounts.may_send

    def may_send(grant: Grant) -> Wait | None:
        return boom() if grant.account == "main" else real(grant)

    service.accounts.may_send = may_send  # type: ignore[method-assign]
    service.send(old, "more")
    new = service.start()
    run_for(service, 1)
    assert service.state(new) == "finished"
    assert service.engine.health()["failing"][old] < 12  # with growing pauses
    cancel(service, old)
    run_for(service, 0.1)
    assert service.state(old) == "stopped"


def test_a_clean_up_that_raises_holds_up_nobody(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = service.start()
    service.finish(old)
    service.now += 31 * 24 * HOUR
    monkeypatch.setattr(service.work, "cleanup", boom)
    new = service.start()
    service.until(lambda: service.state(new) == "finished")
    assert service.orders.get(old) is not None
    monkeypatch.setattr(service.work, "cleanup", lambda *_, **__: None)
    run_for(service, 1)
    assert service.orders.get(old) is None


def test_a_broken_transcript_ends_its_order_and_holds_up_nobody(service: Service) -> None:
    old = service.start()
    service.finish(old)
    break_transcript(service, old)
    service.send(old, "more")
    new = service.start()
    run_for(service, 1)
    assert service.state(new) == "finished"
    assert service.state(old) == "records_broken"
    assert view(service, old)["actor"] == "owner"
    assert not service.cloud.sends


def test_an_account_list_that_raises_leaves_the_loop_and_the_health_file(service: Service) -> None:
    order = service.start()
    service.engine.place()
    service.accounts.state = boom  # type: ignore[method-assign]
    service.finish(order)
    assert service.state(order) == "finished"
    assert [account["label"] for account in service.engine.health()["accounts"]] == ["main"]


def test_a_follow_up_during_the_deletion_is_refused(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = service.start()
    service.finish(order)
    service.now += 31 * 24 * HOUR
    said: list[str] = []

    def cleanup(name: str, *, work: bool = False) -> None:
        assert work
        with pytest.raises(Exception, match="no such order") as caught:
            service.send(name, "go on")
        said.append(caught.value.code)  # type: ignore[attr-defined]

    monkeypatch.setattr(service.work, "cleanup", cleanup)
    service.until(lambda: service.orders.get(order) is None)
    assert said == ["unknown_order"]


# ---- a stop and what was not sent yet -----------------------------------------------------------


def after_the_stop(service: Service, order: str) -> list[str]:
    """Everything the session gets once a new message follows the ended stop."""
    service.accounts.waits.clear()
    service.cloud.reply = finishes
    service.send(order, "only fix the typo", key="next")
    service.finish(order)
    assert service.state(order) == "finished"
    return own_texts(service, order)


# CA-T46
def test_cancelled_while_a_follow_up_waits_for_a_place(service: Service) -> None:
    order = service.start()
    service.finish(order)
    service.accounts.waits["main"] = Wait(Hold.LIMIT)
    service.send(order, "DELETE", key="old")
    run_for(service, 0.1)
    cancel(service, order)
    service.finish(order)
    assert service.state(order) == "stopped"
    assert view(service, order)["dropped"] == ["old"]
    service.send(order, "DELETE", key="old")  # a late repeat of the request wakes nothing
    assert service.state(order) == "stopped"
    assert after_the_stop(service, order) == ["only fix the typo"]


def test_cancelled_during_the_import(service: Service) -> None:
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.IMPORTING)
    service.send(order, "DELETE")
    cancel(service, order)
    service.finish(order)
    assert after_the_stop(service, order) == ["only fix the typo"]


def test_cancelled_while_a_message_is_held_at_the_limit(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.accounts.waits["main"] = Wait(Hold.LIMIT)
    service.send(order, "DELETE")
    service.until(lambda: service.state(order) == "limit_reached")
    cancel(service, order)
    service.until(lambda: service.order(order).stop_sent)
    service.accounts.waits.clear()
    service.finish(order)
    assert own_texts(service, order) == [STOP]
    assert after_the_stop(service, order) == [STOP, "only fix the typo"]


def test_a_stop_message_that_never_went_out_is_withdrawn(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.accounts.waits["main"] = Wait(Hold.LIMIT)
    service.send(order, "DELETE")
    service.until(lambda: service.state(order) == "limit_reached")
    cancel(service, order)
    service.finish(order)
    assert service.order(order).detail == "not_seen_idle"
    assert own_texts(service, order) == []
    assert after_the_stop(service, order) == ["only fix the typo"]


def test_a_message_in_doubt_stays_in_doubt_after_a_stop(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.send_plan = ["lost"]
    service.send(order, "Did you get this?", key="doubt")
    service.until(lambda: len(service.cloud.sends) == 1)
    cancel(service, order)
    began = service.now
    service.until(lambda: STOP in own_texts(service, order))
    assert service.now - began < 300  # it does not wait for the old message
    service.finish(order)
    assert view(service, order)["in_doubt"] == ["doubt"]
    assert after_the_stop(service, order) == [STOP, "only fix the typo"]
    assert view(service, order)["in_doubt"] == ["doubt"]


# CA-T47
def test_killed_at_every_point_of_a_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    point = 0
    while True:
        point += 1
        folder = tmp_path / str(point)
        folder.mkdir()
        with monkeypatch.context() as patch:
            service = Service(folder, patch)
            service.cloud.reply = works
            order = service.start()
            service.until(lambda s=service, o=order: s.state(o) == "working")
            service.accounts.waits["main"] = Wait(Hold.LIMIT)
            service.send(order, "DELETE")
            service.until(lambda s=service, o=order: s.state(o) == "limit_reached")
            service.killer.passed.clear()
            service.killer.at = point
            died = False
            for _ in range(2):
                try:
                    cancel(service, order)
                    service.accounts.waits.clear()
                    service.finish(order)
                    break
                except KilledError:
                    died = True
                    service.restart()
            if not died:
                break
            assert service.state(order) == "stopped", point
            assert own_texts(service, order) in ([STOP], []), point
            assert "DELETE" not in after_the_stop(service, order), point
    assert point > 10


# ---- every phase that holds a place has an end --------------------------------------------------


# CA-T48
@pytest.mark.parametrize(
    ("call", "state", "detail"),
    [
        ("prepare", "not_prepared", "preparing_time"),
        ("publish", "not_prepared", "preparing_time"),
        ("import_result", "import_failed", "importing_time"),
    ],
)
def test_a_step_that_never_works_ends_and_frees_the_place(
    service: Service, monkeypatch: pytest.MonkeyPatch, call: str, state: str, detail: str
) -> None:
    service.limits(places_per_account=5)
    with monkeypatch.context() as patch:
        patch.setattr(service.work, call, boom)
        orders = [service.start() for _ in range(6)]
        run_for(service, 3.8)
        assert sum(service.orders.running().values()) == 5
        run_for(service, 5)
        assert [service.state(order) for order in orders] == [state] * 6
    seen = view(service, orders[0])
    assert (seen["actor"], seen["detail"], seen["ended"]) == ("owner", detail, True)
    result = service.desk.handle({"op": "result", "order": orders[0]})
    assert result["commit"] is None
    assert result["unchecked_commit"] == (COMMIT if call == "import_result" else None)
    assert not service.orders.running()


def test_an_import_that_git_refuses_every_time_ends_with_its_reason(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    tries = []

    def refuses(*args: Any) -> None:
        tries.append(args)
        raise WorkRepoError("the commit cannot be fetched: " + "x" * 1000)

    monkeypatch.setattr(service.work, "import_result", refuses)
    order = service.start()
    service.finish(order)
    result = service.desk.handle({"op": "result", "order": order})
    assert (result["state"], result["detail"]) == ("import_failed", "importing_time")
    assert (result["actor"], result["unchecked_commit"]) == ("owner", COMMIT)
    assert result["explanation"].startswith("the commit cannot be fetched: x")
    assert len(result["explanation"]) == 500
    assert 5 < len(tries) < 40
    assert not service.orders.running()


@pytest.mark.parametrize("call", ["prepare", "import_result"])
def test_the_reason_of_a_failed_try_goes_when_a_later_one_works(
    service: Service, monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    works_now, failed = getattr(service.work, call), []

    def once(*args: Any) -> Any:
        if not failed:
            failed.append(call)
            raise WorkRepoError("no answer")
        return works_now(*args)

    monkeypatch.setattr(service.work, call, once)
    order = service.start()
    service.until(lambda: service.order(order).explanation == "no answer")
    service.finish(order)
    assert (service.state(order), service.order(order).explanation) == ("finished", "")


def test_an_open_order_with_broken_records_ends(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    break_transcript(service, order)
    service.finish(order)
    assert service.state(order) == "records_broken"


@pytest.mark.parametrize("message", [False, True])
def test_records_that_break_while_the_service_runs_end_the_order(
    service: Service, message: bool
) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    conversation = service.engine._conversations[order]
    file = service.orders.folder(order) / "conversation" / "transcript.jsonl"
    file.write_text("{bro\n" + file.read_text())
    if message:
        service.send(order, "and this")
    conversation.forget()
    run_for(service, 1)
    assert (service.state(order), service.order(order).commit) == ("records_broken", "")
    assert not service.orders.running()


def test_a_conversation_that_cannot_be_opened_now(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error of the system may pass, so it is tried again, but not for ever."""
    service.cloud.reply = works
    first, second = service.start(), service.start()
    service.until(lambda: service.state(second) == "working")
    service.restart()
    monkeypatch.setattr("bothy_cloud_service.engine.Conversation", boom)
    cancel(service, second)
    run_for(service, 1.5)
    assert (service.state(second), service.order(second).cleaned) == ("stopped", True)
    assert service.order(first).holds_place
    run_for(service, 5)
    assert service.state(first) == "out_of_time"
    assert not service.orders.running()


def test_a_session_that_ignores_the_stop_reaches_an_end(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    cancel(service, order)
    began = service.now
    for number in range(4000):
        if service.order(order).cleaned:
            break
        service.once()
        if number % 3 == 0:
            service.session_of(order).entries.append(e.says("busy"))
    assert service.now - began < 2 * HOUR
    assert (service.state(order), service.order(order).detail) == ("stopped", "stop_ignored")


# ---- waiting for the reset ----------------------------------------------------------------------


# CA-T49
def test_a_follow_up_waits_for_the_reset_without_losing_time(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    reset = service.now + 30 * HOUR
    service.accounts.waits["main"] = Wait(Hold.LIMIT, reset)
    service.send(order, "and this")
    run_for(service, 29)
    assert (service.state(order), service.order(order).until) == ("limit_reached", reset)
    assert len(service.cloud.reads) < 200  # it is asked less often than a working one
    run_for(service, 1)
    service.accounts.waits.clear()
    run_for(service, 1.5)
    assert own_texts(service, order) == ["and this"]
    assert service.state(order) == "working"
    run_for(service, 3)
    assert service.state(order) == "out_of_time"


@pytest.mark.parametrize("tail", [[], [e.stop()], [e.entry("system", subtype="turn_duration")]])
def test_a_turn_that_ended_at_the_limit_goes_on_after_the_reset(
    service: Service, tail: list[dict[str, Any]]
) -> None:
    service.cloud.reply = lambda a, b: [*limit_reached(a, b), *tail]
    order = service.start()
    reset = START + 5 * HOUR
    service.accounts.add("main")
    service.until(lambda: service.order(order).session is not None)
    service.accounts.waits["main"] = Wait(Hold.LIMIT, reset)
    run_for(service, 4.9)
    assert (service.state(order), service.order(order).until) == ("limit_reached", reset)
    service.accounts.waits["main"] = Wait(Hold.USAGE_UNKNOWN)
    run_for(service, 1)
    assert service.state(order) == "limit_reached"
    assert not service.cloud.sends
    service.cloud.reply = finishes
    service.accounts.waits.clear()
    service.finish(order)
    assert own_texts(service, order) == [GO_ON]
    assert service.state(order) == "finished"


def test_a_limit_the_usage_does_not_show_is_asked_with_growing_pauses(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    run_for(service, 12)
    assert service.state(order) == "limit_reached"
    assert 5 < own_texts(service, order).count(GO_ON) < 16


def test_the_longest_wait_for_a_reset(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: service.order(order).session is not None)
    service.accounts.waits["main"] = Wait(Hold.LIMIT)
    run_for(service, 7.9 * 24)
    assert service.state(order) == "limit_reached"
    run_for(service, 4)
    assert service.state(order) == "limit_too_long"
    assert view(service, order)["actor"] == "owner"
    assert not service.orders.running()
    assert after_the_stop(service, order) == ["only fix the typo"]


def test_a_stop_at_the_limit_ends_at_once(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: service.order(order).session is not None)
    service.accounts.waits["main"] = Wait(Hold.LIMIT)
    service.until(lambda: service.state(order) == "limit_reached")
    began = service.now
    cancel(service, order)
    service.finish(order)
    assert service.now - began < 60
    assert not service.cloud.sends


# CA-T50
def test_an_agent_that_never_reports_is_shown_before_the_end(service: Service) -> None:
    started = [
        e.calls("Agent", "c1", prompt="x"),
        e.returns("c1", "Async agent launched", status="async_launched", agentId="t1"),
        e.says("I wait for it."),
        e.stop(),
    ]
    service.cloud.reply = lambda _, __: started
    order = service.start()
    run_for(service, 0.4)
    assert service.state(order) == "working"
    run_for(service, 0.3)
    seen = view(service, order)
    assert (seen["state"], seen["detail"]) == ("waiting_agent", "agent")
    assert START <= seen["since"] < START + 60
    service.finish(order)
    assert service.state(order) == "out_of_time"
    assert view(service, order)["since"] == seen["since"]


# ---- the client itself --------------------------------------------------------------------------


# CA-T51
def test_a_client_that_cannot_be_started_is_said(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    tries: list[float] = []

    def missing(*_: Any) -> str | None:
        tries.append(service.now)
        raise NeverStartedError("/srv/client: No such file or directory")

    with monkeypatch.context() as patch:
        patch.setattr(conversation_module, "send", missing)
        service.send(order, "more")
        service.until(lambda: service.state(order) == "client_missing")
        assert len(tries) == 5
        assert all(b - a >= 10 for a, b in itertools.pairwise(tries))
        seen = view(service, order)
        assert (seen["actor"], seen["detail"]) == ("owner", "no_such_file_or_directory")
        first = service.order(order).changed_at
        service.until(lambda: len(tries) == 6)
        assert service.order(order).changed_at == first  # not new to the owner at every try
        run_for(service, 1)
        assert len(tries) < 12
        assert service.state(order) == "client_missing"
    run_for(service, 0.5)
    assert own_texts(service, order) == ["more"]
    assert service.state(order) == "working"


def test_an_unreadable_session_with_a_message_in_doubt_asks_the_owner(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.send_plan = ["lost"]
    service.cloud.unreadable.add(str(service.order(order).session))
    service.send(order, "more")
    service.until(lambda: service.state(order) == "message_unclear")
    run_for(service, 0.5)
    assert service.state(order) == "message_unclear"


# ---- limits -------------------------------------------------------------------------------------


def test_no_places_means_none(service: Service) -> None:
    service.accounts.add("main", places=0)
    order = service.start()
    run_for(service, 1)
    assert service.state(order) == "waiting_place"
    assert not service.cloud.launches


def test_a_clock_that_jumps_forward_opens_no_limit(service: Service) -> None:
    service.limits(orders_per_day=1)
    service.start()
    service.once()
    service.skew = 25 * HOUR
    with pytest.raises(Exception, match="clock"):
        service.start()
    service.skew = 0
    with pytest.raises(Exception, match="24 hours"):
        service.start()


@pytest.mark.parametrize("waits", [False, True])
def test_a_start_in_the_future_is_pulled_back(service: Service, waits: bool) -> None:
    """Else no stop of the owner would count until that time."""
    service.cloud.reply = works
    if waits:
        service.accounts.choose = lambda *_: Wait(Hold.NO_ACCOUNT)  # type: ignore[method-assign]
    order = service.start()
    if not waits:
        service.until(lambda: service.state(order) == "working")
    ahead = service.now + 5 * HOUR
    service.orders.change(order, lambda _: {"accepted_at": ahead, "resumed_at": ahead})
    run_for(service, 0.1)
    assert service.order(order).phase is (Phase.WAITING if waits else Phase.OPEN)
    service.desk.stop_wished(order, service.now + 1.0)
    assert service.order(order).stop == "owner"


def test_one_usage_reading_per_account_and_pass(service: Service) -> None:
    orders = [service.start() for _ in range(5)]
    service.finish(*orders)
    asked: list[str] = []

    def may_send(grant: Grant) -> Wait:
        asked.append(grant.account)
        return Wait(Hold.USAGE_UNKNOWN)

    service.accounts.may_send = may_send  # type: ignore[method-assign]
    for order in orders:
        service.send(order, "x")
    service.engine.place()
    assert asked == ["main"]


def test_the_limits_of_a_file_list(service: Service, tmp_path: Path) -> None:
    service.config = dataclasses.replace(
        service.config, limits=dataclasses.replace(service.config.limits, order_max_files=2)
    )
    service.restart()
    paths = []
    for name in ("a", "b", "c"):
        (tmp_path / name).write_text(name)
        paths.append(str(tmp_path / name))
    service.start(files=paths[:2])
    with pytest.raises(Exception, match="at most 2 files") as caught:
        service.start(files=paths)
    assert caught.value.code == "file_limit"  # type: ignore[attr-defined]
