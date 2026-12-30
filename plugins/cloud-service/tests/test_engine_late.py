# SPDX-License-Identifier: Apache-2.0
"""A limit of time is applied only after a look: finished work is never reported as too late."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import COMMIT, FINISH, KilledError, Service, ends, finishes, line, works
from test_engine import own_texts
from test_engine_faults import HOUR, boom, cancel, limit_reached, run_for, view

from bothy_cloud_service.engine import GO_ON, STOP, WRAP_UP
from bothy_cloud_service.orders import Phase
from bothy_cloud_service.ports import Hold, Wait


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def working(service: Service) -> str:
    """An order whose session works; whatever it is told from now on, it only ends its turn."""
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.reply = ends
    return order


def add(service: Service, order: str, *rows: dict[str, Any]) -> None:
    stamp = {"timestamp": e.moment(service.now)}
    service.session_of(order).entries += [row | stamp for row in rows]


def finish_in_the_cloud(service: Service, order: str) -> None:
    result = e.returns("late", line(order))
    add(
        service,
        order,
        e.calls("Bash", "late", command=FINISH),
        result,
        e.says("All done."),
        e.stop(),
    )


def outcome(service: Service, order: str) -> tuple[str, str | None, int]:
    service.finish(order)
    result = service.desk.handle({"op": "result", "order": order})
    return result["state"], result["commit"], len(service.cloud.sends)


# CA-T52
@pytest.mark.parametrize("hours", [1.0, 3.0, 5.0, 200.0])
def test_finished_while_the_service_was_down(service: Service, hours: float) -> None:
    order = working(service)
    service.now += 1800
    finish_in_the_cloud(service, order)
    service.now += hours * HOUR
    service.restart()
    assert outcome(service, order) == ("finished", COMMIT, 0)


@pytest.mark.parametrize("limit", [2, 4])
def test_finished_in_the_last_interval_before_a_limit(service: Service, limit: int) -> None:
    order = working(service)
    service.cloud.reply = works  # it also goes on after the wrap-up message
    end = service.order(order).started_at + limit * HOUR
    service.until(lambda: service.now > end - 60)
    service.now = max(service.now, end - 1)
    sent = len(service.cloud.sends)
    finish_in_the_cloud(service, order)
    assert outcome(service, order) == ("finished", COMMIT, sent)


def test_a_transcript_that_was_unreadable_for_hours_after_the_end(service: Service) -> None:
    order = working(service)
    service.now += 1800
    finish_in_the_cloud(service, order)
    session = str(service.order(order).session)
    service.cloud.unreadable.add(session)
    run_for(service, 4.2)
    service.cloud.unreadable.clear()
    assert outcome(service, order) == ("finished", COMMIT, 0)


def test_a_result_after_the_stop_for_time_is_named(service: Service) -> None:
    order = working(service)
    service.cloud.reply = works
    service.until(lambda: service.order(order).stop == "time" and service.order(order).stop_sent)
    finish_in_the_cloud(service, order)
    service.finish(order)
    result = service.desk.handle({"op": "result", "order": order})
    assert (result["state"], result["commit"]) == ("out_of_time", None)
    assert result["unchecked_commit"] == COMMIT


def test_a_turn_over_time_without_a_result_costs_no_further_one(service: Service) -> None:
    order = working(service)
    add(service, order, e.says("I stop here."), e.stop())
    service.now += 5 * HOUR
    service.restart()
    assert outcome(service, order) == ("finished_without_marker", None, 0)


def test_still_at_work_after_a_long_outage(service: Service) -> None:
    order = working(service)
    service.now += 5 * HOUR
    service.restart()
    state, _, _ = outcome(service, order)
    assert state == "out_of_time"
    assert WRAP_UP not in own_texts(service, order)


def test_a_follow_up_to_work_that_ended_long_ago_gets_time_of_its_own(service: Service) -> None:
    order = working(service)
    finish_in_the_cloud(service, order)
    service.now += 5 * HOUR
    service.restart()
    service.cloud.reply = finishes
    service.send(order, "And the tests?")
    assert outcome(service, order) == ("finished", COMMIT, 1)
    assert own_texts(service, order) == ["And the tests?"]


# CA-T53
def test_importing_and_preparing_get_a_try_after_an_outage(service: Service) -> None:
    first = service.start()
    service.until(lambda: service.order(first).phase is Phase.IMPORTING)
    second = service.start()
    service.engine.place()
    assert service.order(second).phase is Phase.PREPARING
    service.now += 5 * HOUR
    service.restart()
    assert outcome(service, first)[:2] == ("finished", COMMIT)
    assert outcome(service, second)[:2] == ("finished", COMMIT)


def test_launching_looks_at_the_stored_session_after_an_outage(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = service.start()

    def die(*_: Any) -> float:
        raise KilledError("before the order has the session")

    monkeypatch.setattr(service.engine, "_opened", die)
    with pytest.raises(KilledError):
        service.finish(order)
    service.now += 5 * HOUR
    service.restart()
    assert outcome(service, order) == ("finished", COMMIT, 0)
    assert len(service.cloud.sessions) == 1


def test_a_try_that_fails_after_an_outage_still_ends(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.IMPORTING)
    service.now += 5 * HOUR
    service.restart()
    monkeypatch.setattr(service.work, "import_result", boom)
    began = service.now
    service.finish(order)
    assert service.state(order) == "import_failed"
    assert service.now - began < 300


def test_a_session_that_stays_unreadable_ends(service: Service) -> None:
    order = working(service)
    service.cloud.unreadable.add(str(service.order(order).session))
    began = service.now
    service.finish(order)
    assert service.state(order) == "out_of_time"
    assert service.now - began < 6.5 * HOUR


def test_a_limit_that_came_during_an_outage_is_no_time_of_the_work(service: Service) -> None:
    order = working(service)
    service.now += 1800
    add(service, order, *limit_reached("", ""))
    service.now += 5 * HOUR
    service.restart()
    service.cloud.reply = finishes
    service.finish(order)
    assert service.state(order) == "finished"
    assert own_texts(service, order) == [GO_ON]


# CA-T54
@pytest.mark.parametrize("since_limit", [0.0, 0.3, 4.1])
def test_a_transcript_readable_again_just_before_the_blind_stop(
    service: Service, since_limit: float
) -> None:
    order = working(service)
    service.now += 1.9 * HOUR
    finish_in_the_cloud(service, order)
    service.now += since_limit * HOUR + 2 * HOUR
    service.restart()
    session = str(service.order(order).session)
    service.cloud.unreadable.add(session)
    run_for(service, 0.8)
    service.cloud.unreadable.clear()
    assert outcome(service, order) == ("finished", COMMIT, 0)


def test_a_session_whose_end_never_settles_is_stopped(service: Service) -> None:
    order = working(service)
    service.now += 4 * HOUR
    began = service.now
    for _ in range(5000):
        if service.order(order).cleaned:
            break
        service.once()
        add(service, order, e.says("again"), e.stop())
    assert service.state(order) == "out_of_time"
    assert service.now - began < 4 * HOUR


@pytest.mark.parametrize("down", [1.0, 6.0])
def test_the_wait_for_a_reset_is_taken_off_once(service: Service, down: float) -> None:
    order = working(service)
    service.now += 2.5 * HOUR
    add(service, order, *limit_reached("", ""))
    service.now += down * HOUR
    service.restart()
    service.cloud.reply = works
    began = service.now - down * HOUR
    service.until(lambda: own_texts(service, order)[:1] == [GO_ON])
    waited = service.now - began
    service.until(lambda: service.order(order).stop == "time")
    assert service.order(order).limited == pytest.approx(waited, abs=60)


def test_a_result_of_the_earlier_piece_is_none_of_a_follow_up(service: Service) -> None:
    order = working(service)
    service.cloud.reply = works
    service.finish(order)
    assert service.state(order) == "out_of_time"
    finish_in_the_cloud(service, order)  # nobody reads it any more
    service.now += HOUR
    service.cloud.reply = ends
    service.send(order, "Now the docs.")
    service.finish(order)
    result = service.desk.handle({"op": "result", "order": order})
    assert (result["state"], result["commit"]) == ("finished_without_marker", None)
    assert result["unchecked_commit"] is None


def test_a_message_of_the_service_is_no_new_work(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = working(service)
    service.cloud.reply = works
    end = service.order(order).started_at + 2 * HOUR
    service.until(lambda: service.now > end - 60)
    change = service.orders.change

    def die(name: str, what: Any) -> Any:
        if change(name, what).wrapped_up:
            raise KilledError("the message is stored and not sent")
        return service.order(name)

    monkeypatch.setattr(service.orders, "change", die)
    with pytest.raises(KilledError):
        run_for(service, 1)
    finish_in_the_cloud(service, order)
    service.now += 3 * HOUR
    service.restart()
    sent = len(service.cloud.sends)
    assert outcome(service, order) == ("finished", COMMIT, sent)
    service.cloud.reply = finishes
    service.send(order, "And the tests?")
    service.finish(order)
    assert own_texts(service, order) == ["And the tests?"]


# ---- small ones ---------------------------------------------------------------------------------


def test_no_go_on_for_a_session_that_goes_on_by_itself(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: len(service.order(order).messages) == 1)
    service.accounts.waits["main"] = Wait(Hold.USAGE_UNKNOWN)
    run_for(service, 0.2)
    add(service, order, e.says("on it again"))
    service.accounts.waits.clear()
    run_for(service, 0.3)
    assert service.state(order) == "working"
    assert own_texts(service, order) == []
    assert view(service, order)["dropped"] == []  # it was no message of the caller


def test_a_go_on_that_was_lost_is_not_followed_by_more_of_them(service: Service) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: service.state(order) == "limit_reached")
    service.cloud.send_plan = ["lost"]
    service.finish(order)  # nobody answers the question whether it arrived
    assert service.state(order) == "out_of_time"
    assert [message.text for message in service.order(order).messages] == [GO_ON, WRAP_UP, STOP]


def test_a_follow_up_wins_against_a_deletion_that_begins(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = service.start()
    service.finish(order)
    service.now += 31 * 24 * HOUR
    before = service.engine._delete_before
    said: list[str] = []

    def late() -> float:
        if not said:
            said.append(service.send(order, "go on")["state"])
        return before()

    monkeypatch.setattr(service.engine, "_delete_before", late)
    service.engine.step(order)
    assert said == ["waiting_place"]
    service.finish(order)
    assert own_texts(service, order) == ["go on"]


def test_messages_that_cannot_be_read_are_in_doubt_and_not_dropped(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.send(order, "one", key="arrived")
    service.until(lambda: len(service.cloud.sends) == 1)
    message = service.orders.folder(order) / "conversation" / "messages" / "000002.json"
    message.write_text("{")
    service.restart()
    cancel(service, order)
    service.finish(order)
    seen = view(service, order)
    assert (seen["state"], seen["dropped"], seen["in_doubt"]) == ("stopped", [], ["arrived"])


def test_an_account_can_be_held_back_until_a_time(service: Service) -> None:
    until = service.now + 3 * HOUR
    service.accounts.waits["main"] = Wait(Hold.RESERVED, until)
    order = service.start()
    run_for(service, 0.1)
    seen = view(service, order)
    assert (seen["state"], seen["detail"], seen["until"]) == ("waiting_account", "reserved", until)


def test_a_report_without_an_answer_is_waited_for_with_few_reads(service: Service) -> None:
    order = working(service)
    add(service, order, e.calls("Bash", "b", command="x"))
    add(service, order, e.returns("b", "x", backgroundTaskId="t1"))
    finish_in_the_cloud(service, order)
    add(service, order, e.notice("b", "t1", "stopped"))
    service.until(lambda: service.state(order) == "settling")
    began, reads = service.now, len(service.cloud.reads)
    assert outcome(service, order) == ("finished", COMMIT, 0)
    assert service.now - began >= 900
    assert len(service.cloud.reads) - reads < 20
