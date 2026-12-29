# SPDX-License-Identifier: Apache-2.0
"""A message of the service that cannot go out never holds an order whose session is done."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import Service, ends, finishes, works
from test_engine import own_texts
from test_engine_faults import HOUR, cancel, limit_reached, run_for

from bothy_cloud_service.engine import ASK_FOR_RESULT, GO_ON, LEFT_RUNNING, STOP, WRAP_UP
from bothy_cloud_service.orders import Phase
from bothy_cloud_service.ports import Hold, Wait
from bothy_cloud_service.report import _stamp

HOLDS = [Hold.LIMIT, Hold.PAID_USAGE_ON, Hold.USAGE_UNKNOWN, Hold.LOGIN_EXPIRED]
CALL = "toolu_c1"


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def hold(service: Service, why: Hold) -> None:
    until = service.now + 48 * HOUR if why is Hold.LIMIT else None
    service.accounts.waits["main"] = Wait(why, until)


def add(service: Service, order: str, rows: list[dict[str, Any]]) -> None:
    found = service.session_of(order)
    found.entries += [row | {"timestamp": e.moment(service.now)} for row in rows]


def leaves_a_command(session: str, text: str) -> list[dict[str, Any]]:
    call = e.calls("Bash", CALL, command="x", run_in_background=True)
    started = e.returns(CALL, "Started", backgroundTaskId="t1")
    return [call, started, *finishes(session, text)]


def finishes_itself(service: Service, order: str) -> None:
    add(service, order, finishes(str(service.order(order).session), ""))


def ended_soon(service: Service, order: str, state: str = "finished") -> None:
    """The order ends while the account is still held, within two looks."""
    began = service.now
    service.until(lambda: service.order(order).cleaned or service.now - began > HOUR)
    found = service.order(order)
    assert (found.phase, found.state, found.limited_at) == (Phase.DONE, state, 0.0)
    if state == "finished":
        assert found.commit
        assert service.work.imported == [found.commit]


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_command_left_running_is_told_of_only_when_it_can_be(service: Service, why: Hold) -> None:
    service.cloud.reply = leaves_a_command
    order = service.start()
    service.until(lambda: service.order(order).session is not None)
    hold(service, why)
    run_for(service, 0.5)
    assert (service.order(order).told_left, service.order(order).messages) == (False, ())
    add(service, order, [e.notice(CALL, "t1"), e.says("It was not needed."), e.stop()])
    ended_soon(service, order)
    assert own_texts(service, order) == []


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_message_about_a_command_that_got_stuck_is_dropped(service: Service, why: Hold) -> None:
    """The account is held between the storing of the message and its sending."""
    service.cloud.reply = leaves_a_command
    order = service.start()
    service.until(lambda: service.order(order).told_left)
    hold(service, why)
    run_for(service, 0.5)
    assert service.order(order).messages[0].text == LEFT_RUNNING.format(ids="t1")
    assert service.order(order).phase is Phase.OPEN
    add(service, order, [e.notice(CALL, "t1"), e.says("It was not needed."), e.stop()])
    ended_soon(service, order)
    assert own_texts(service, order) == []


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_wrap_up_that_got_stuck_is_dropped(service: Service, why: Hold) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    run_for(service, 1.9)
    hold(service, why)
    run_for(service, 0.3)
    assert [message.text for message in service.order(order).messages] == [WRAP_UP]
    finishes_itself(service, order)
    ended_soon(service, order)
    assert own_texts(service, order) == []


@pytest.mark.parametrize("why", HOLDS)
def test_a_session_that_still_works_gets_its_wrap_up_later(service: Service, why: Hold) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    run_for(service, 1.9)
    hold(service, why)
    run_for(service, 0.5)
    service.cloud.reply = finishes
    service.accounts.waits.clear()
    service.finish(order)
    assert (own_texts(service, order), service.state(order)) == ([WRAP_UP], "finished")


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
@pytest.mark.parametrize("late", [True, False])
def test_the_question_for_the_result_line(service: Service, why: Hold, late: bool) -> None:
    """It is needed as long as there is no result, and never counts as asked before it went out."""
    service.cloud.reply = ends
    order = service.start()
    service.until(lambda: service.order(order).asked)
    hold(service, why)
    run_for(service, 1)
    assert (service.order(order).phase, own_texts(service, order)) == (Phase.OPEN, [])
    if late:  # a late report woke the session
        finishes_itself(service, order)
        ended_soon(service, order)
        assert own_texts(service, order) == []
        return
    service.accounts.waits.clear()
    service.cloud.reply = finishes
    service.finish(order)
    assert (own_texts(service, order), service.state(order)) == ([ASK_FOR_RESULT], "finished")


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_go_on_that_got_stuck_is_dropped(service: Service, why: Hold) -> None:
    service.cloud.reply = limit_reached
    order = service.start()
    service.until(lambda: any(m.text == GO_ON for m in service.order(order).messages))
    hold(service, why)
    run_for(service, 0.2)
    finishes_itself(service, order)
    ended_soon(service, order)
    assert own_texts(service, order) == []


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_stop_that_got_stuck_ends_a_session_that_is_done(service: Service, why: Hold) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    hold(service, why)
    cancel(service, order)
    run_for(service, 0.1)
    assert [message.text for message in service.order(order).messages] == [STOP]
    add(service, order, [e.says("Done."), e.stop()])
    began = service.now
    service.finish(order)
    assert (service.state(order), service.order(order).detail) == ("stopped", "")
    assert service.now - began < 600


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_message_of_a_caller_is_never_dropped(service: Service, why: Hold) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    run_for(service, 1.9)
    hold(service, why)
    run_for(service, 0.3)  # the wrap-up waits already
    service.send(order, "and this")
    finishes_itself(service, order)
    run_for(service, 1)
    assert service.order(order).phase is Phase.OPEN
    service.cloud.reply = finishes
    service.accounts.waits.clear()
    service.finish(order)
    assert "and this" in own_texts(service, order)
    assert service.state(order) == "finished"


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
@pytest.mark.parametrize("down", [0, 1, 3])
def test_a_session_that_finished_while_the_service_was_down(
    service: Service, why: Hold, down: int
) -> None:
    """Also when the service comes back after the time of the order: it looks before it decides."""
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    run_for(service, 1.9)
    hold(service, why)
    run_for(service, 0.3)
    finishes_itself(service, order)
    service.now += down * HOUR
    service.restart()
    ended_soon(service, order)
    assert own_texts(service, order) == []


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
@pytest.mark.parametrize("own", [True, False])
@pytest.mark.parametrize("down", [0, 3])
def test_a_message_that_arrived_unconfirmed_holds_nothing(
    service: Service, why: Hold, own: bool, down: int
) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.reply = finishes
    service.cloud.send_plan = ["late"]  # it arrives, and the client gives no answer
    if own:
        run_for(service, 1.9)
    else:
        service.send(order, "and this")
    service.until(lambda: len(service.cloud.sends) == 1)
    hold(service, why)
    if down:
        service.now += down * HOUR
        service.restart()
    ended_soon(service, order)
    assert own_texts(service, order) == [WRAP_UP if own else "and this"]
    assert len(service.cloud.sends) == 1


# CA-T115
@pytest.mark.parametrize("why", HOLDS)
def test_a_message_that_got_lost_goes_out_once_after_the_hold(service: Service, why: Hold) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.send_plan = ["lost"]
    service.send(order, "and this")
    service.until(lambda: len(service.cloud.sends) == 1)
    hold(service, why)
    run_for(service, 0.2)  # a turn that ends only now proves that nothing waits in the queue
    finishes_itself(service, order)
    run_for(service, 1)
    assert (service.order(order).phase, len(service.cloud.sends)) == (Phase.OPEN, 1)
    service.accounts.waits.clear()
    service.cloud.reply = finishes
    service.finish(order)
    assert (own_texts(service, order), len(service.cloud.sends)) == (["and this"], 2)


def planned(due: float) -> Callable[[str, str], list[dict[str, Any]]]:
    asked = e.calls("ScheduleWakeup", "c1", delaySeconds=60, prompt="go on")
    done = e.returns("c1", "x", scheduledFor=int(due * 1000))
    return lambda session, text: [asked, done, *finishes(session, text)]


# CA-T111
def test_a_jump_of_the_clock_drops_no_wake_up(service: Service) -> None:
    service.cloud.reply = planned(service.now + HOUR)
    order = service.start()
    service.until(lambda: service.order(order).session is not None)
    run_for(service, 0.1)
    service.skew = 3 * HOUR
    run_for(service, 0.12)  # not yet the ten minutes after which the new time is believed
    service.skew = 0.0
    run_for(service, 0.3)
    assert service.order(order).phase is Phase.OPEN


def test_the_stop_names_the_wake_up(service: Service) -> None:
    assert "ScheduleWakeup" in STOP
    service.cloud.reply = planned(service.now + 3 * HOUR)
    order = service.start()
    service.until(lambda: service.order(order).session is not None)
    run_for(service, 0.1)
    cancelled = [e.calls("ScheduleWakeup", "c2", stop=True), e.returns("c2", "Cancelled.")]
    service.cloud.reply = lambda *_: [*cancelled, e.says("Stopped."), e.stop()]
    began = service.now
    cancel(service, order)
    service.finish(order)
    assert (service.state(order), service.order(order).detail) == ("stopped", "")
    assert service.now - began < 600


# CA-T117
def test_what_nobody_sees_is_no_change_for_the_owner(
    service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    service.cloud.reply = finishes
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.DONE)
    before = service.order(order)
    service.finish(order)
    service.now += 100
    assert service.desk.result(order=order)["state"] == "finished"
    after = service.order(order)
    assert (after.cleaned, after.fetched) == (True, True)
    assert (after.changed_at, after.revision) == (before.changed_at, before.revision)
    service.orders.change(order, lambda o: {"unstarted": o.unstarted + 1})
    assert service.order(order).changed_at == before.changed_at
    service.orders.change(order, lambda _: {"unstarted": 0, "explanation": "x"})
    assert service.order(order).changed_at == service.now


# CA-T117
def test_a_second_end_after_a_step_back_of_the_clock_is_a_new_one(service: Service) -> None:
    service.cloud.reply = finishes
    service.work.refusal = "secret"
    order = service.start()
    service.finish(order)
    first = service.order(order)
    service.skew = -3 * HOUR
    service.restart()
    run_for(service, 0.3)
    service.send(order, "again")
    service.finish(order)
    second = service.order(order)
    assert (first.state, second.state) == ("result_refused", "result_refused")
    assert _stamp(second.changed_at) != _stamp(first.changed_at)
    assert first.changed_at + 0.001 <= second.changed_at < first.changed_at + 1


def test_each_change_has_a_stamp_of_its_own(service: Service) -> None:
    """The stamp for the server has milliseconds, and a sum of fractions does not hit them."""
    order = service.start()
    service.skew = -HOUR
    stamps = []
    for number in range(3000):
        service.orders.change(order, lambda _, n=number: {"explanation": str(n)})  # type: ignore[misc]
        stamps.append(_stamp(service.order(order).changed_at))
    assert len(set(stamps)) == len(stamps)
    assert stamps == sorted(stamps, key=str)
