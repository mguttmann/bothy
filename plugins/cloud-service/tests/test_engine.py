# SPDX-License-Identifier: Apache-2.0
"""The loop against a fake cloud: life of an order, kill at each step, places, limits, stop."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from fakes import (
    COMMIT,
    KilledError,
    Service,
    ends,
    finishes,
    line,
    markers,
    works,
)

from bothy_cloud_service.conversation import Conversation
from bothy_cloud_service.engine import ASK_FOR_RESULT, STOP, WRAP_UP, result_line
from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.orders import Phase
from bothy_cloud_service.ports import Hold, Wait


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def own_texts(service: Service, order: str) -> list[str]:
    """What the session got after its first message, without the markers."""
    return [text.split("\n", 1)[1] for text in service.session_of(order).texts()[1:]]


def test_an_order_from_start_to_result(service: Service, tmp_path: Path) -> None:
    file = tmp_path / "notes.txt"
    file.write_text("as it was")
    order = service.start(files=[str(file)], want="report")
    file.write_text("changed later")
    service.finish(order)
    result = service.desk.handle({"op": "result", "order": order})
    assert result["state"] == "finished"
    assert result["run_state"] == "completed"
    assert result["commit"] == COMMIT
    assert result["review"] == ["CLAUDE.md"]
    assert Path(result["report"]).read_bytes() == b"# Report\n"
    assert result["text"] == "All done."
    [(work, base, files)] = service.work.prepared
    assert (work.id, work.text, len(base)) == (order, "Audit the example.", 40)
    assert files == {"notes.txt": b"as it was"}
    assert service.work.published == [order]
    assert service.work.cleaned == [(order, False)]
    assert service.accounts.released == [order]
    [launched] = service.cloud.arguments
    assert (launched.model, launched.environment) == ("model-large", "env_main")
    assert "Audit the example." not in launched.text  # the process list shows only the name


# CA-T31
def test_killed_at_every_point_nothing_is_lost_or_doubled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One order with a follow-up; the process dies once at each point in turn."""
    point, seen = 0, set()
    while True:
        point += 1
        folder = tmp_path / str(point)
        folder.mkdir()
        with monkeypatch.context() as patch:
            service = Service(folder, patch)
            order = service.start()
            service.killer.passed.clear()
            service.killer.at = point
            died = False
            for _ in range(2):
                try:
                    service.until(lambda s=service, o=order: s.order(o).session is not None)
                    service.send(order, "And the tests?", key="follow-up")
                    service.until(
                        lambda s=service, o=order: (
                            s.order(o).cleaned or s.state(o) == "message_unclear"
                        )
                    )
                    if service.state(order) == "message_unclear":
                        # Lost on its way to an idle session: only the owner can know (6.2).
                        assert own_texts(service, order) == [], point
                        service.answer(order, "repeat")
                    service.finish(order)
                    break
                except KilledError as killed:
                    died = True
                    seen.add(str(killed))
                    service.restart()
            if not died:
                break
            ended = service.order(order)
            assert ended.state == "finished", (point, ended)
            assert ended.commit == COMMIT
            session = service.session_of(order)
            assert own_texts(service, order) == ["And the tests?"], point
            assert len(set(markers(session))) == len(markers(session)) == 2, point
            assert len(service.cloud.launches) <= 2, point
            assert len(set(service.cloud.launches)) == 1, "a second launch has the same marker"
            assert service.work.cleaned[-1] == (order, False)
    assert point > 40
    calls = ("write", "launch", "send", "read", "prepare", "publish", "import_result", "cleanup")
    assert seen >= {f"{when} {call}" for when in ("before", "after") for call in calls}


def test_a_launch_cut_off_is_not_repeated_while_its_client_may_live(service: Service) -> None:
    order = service.start()
    service.killer.on = "after launch"
    with pytest.raises(KilledError):
        service.finish(order)
    died = service.now
    service.restart()
    service.until(lambda: len(service.cloud.launches) == 2)
    assert service.now - died >= 190


# CA-T32
def test_places_per_account_hold_and_the_rest_waits(service: Service) -> None:
    service.cloud.reply = works
    orders = [service.start() for _ in range(7)]
    service.until(lambda: len(service.cloud.sessions) == 5)
    for _ in range(20):
        service.once()
    assert len(service.cloud.sessions) == 5
    assert [service.state(order) for order in orders[5:]] == ["waiting_place"] * 2
    service.desk.handle({"op": "cancel", "order": orders[0]})
    service.until(lambda: service.order(orders[0]).stop_sent)
    assert service.order(orders[0]).holds_place  # it may still work
    service.cloud.take(str(service.order(orders[0]).session), "wake")
    service.session_of(orders[0]).entries += ends("", "")
    service.until(lambda: len(service.cloud.sessions) == 6)
    assert service.order(orders[5]).session is not None  # the older one goes first


def test_an_account_can_have_its_own_number_of_places(service: Service) -> None:
    service.cloud.reply = works
    service.accounts.add("main", places=60)
    service.limits(orders_per_run=100)
    orders = [service.start() for _ in range(62)]
    service.until(lambda: len(service.cloud.sessions) == 60)
    assert sum(service.order(order).holds_place for order in orders) == 60


def test_the_cloud_has_no_room_so_the_order_waits(service: Service) -> None:
    """A refusal for too many sessions is never a failed order and costs no attempt."""
    service.accounts.add("main")
    service.cloud.room[str(service.accounts.grant("main").login)] = 1
    service.cloud.reply = works
    first, second = service.start(), service.start()
    service.until(lambda: service.now > 1798550000 + 4 * 3600 - 60, most=2000)
    assert service.state(second) == "waiting_place"
    assert service.order(second).attempts == 0
    assert len(service.cloud.launches) < 25  # with growing pauses
    service.cloud.room.clear()
    service.until(lambda: service.order(second).session is not None)
    assert service.order(first).session != service.order(second).session


def test_no_room_on_one_account_leads_to_another(service: Service) -> None:
    service.accounts.add("other", five_hour=50)
    service.cloud.launch_plan = [LaunchProblem.NO_PLACE]
    order = service.start()
    service.finish(order)
    assert service.order(order).account == "other"
    assert len(set(service.cloud.launches)) == 1


# CA-T33
def test_the_roomiest_account_then_the_fewest_sessions(service: Service) -> None:
    service.cloud.reply = works
    service.accounts.add("main", five_hour=10, seven_day=80)
    service.accounts.add("b", five_hour=40, seven_day=30)
    service.accounts.add("c", five_hour=40, seven_day=30)
    orders = [service.start() for _ in range(4)]
    service.until(lambda: len(service.cloud.sessions) == 4)
    assert [service.order(order).account for order in orders] == ["b", "c", "b", "c"]


def test_accounts_come_pause_and_go_while_the_service_runs(service: Service) -> None:
    first = service.start()
    service.finish(first)
    service.accounts.add("late", five_hour=0)
    service.accounts.add("main", paused=True)
    second = service.start()
    service.finish(second)
    assert service.order(second).account == "late"
    del service.accounts.accounts["late"]
    third = service.start()
    for _ in range(10):
        service.once()
    assert service.state(third) == "waiting_place"
    for order, account in ((first, "main"), (second, "late")):  # paused, and removed
        service.send(order, "One more thing.")
        service.finish(order)
        assert service.order(order).account == account
        assert own_texts(service, order) == ["One more thing."]
    assert len(service.cloud.sessions) == 2


def test_a_follow_up_waits_for_its_own_account(service: Service) -> None:
    order = service.start()
    service.finish(order)
    service.now += 9 * 86400
    service.accounts.add("empty")
    service.accounts.waits["main"] = Wait(Hold.LIMIT, service.now + 3600)
    service.send(order, "Go on.")
    for _ in range(10):
        service.once()
    assert service.state(order) == "waiting_account"
    assert service.order(order).until > service.now - 3600
    assert not service.cloud.sends
    del service.accounts.waits["main"]
    service.finish(order)
    assert len(service.cloud.sessions) == 1
    assert own_texts(service, order) == ["Go on."]


@pytest.mark.parametrize(
    ("hold", "waiting", "running"),
    [
        (Hold.LIMIT, "waiting_account", "limit_reached"),
        (Hold.USAGE_UNKNOWN, "waiting_account", "sending"),
        (Hold.PAID_USAGE_ON, "account_blocked", "paid_usage_on"),
        (Hold.LOGIN_EXPIRED, "account_blocked", "login_expired"),
    ],
)
# CA-T34
def test_no_start_and_no_message_without_a_good_usage(
    service: Service, hold: Hold, waiting: str, running: str
) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.OPEN)
    service.accounts.waits["main"] = Wait(hold)
    service.send(order, "More.")
    other = service.start()
    for _ in range(12):
        service.once()
    assert service.state(order) == running
    assert service.state(other) == waiting
    assert len(service.cloud.launches) == 1
    assert not service.cloud.sends
    service.accounts.waits.clear()
    service.accounts.add("main")
    service.until(lambda: len(service.cloud.sends) == 1 and len(service.cloud.sessions) == 2)


def test_starts_paused_and_on_again(service: Service) -> None:
    service.config = dataclasses.replace(service.config, starts_paused=True)
    service.restart()
    order = service.start()
    service.once()
    assert service.state(order) == "starts_paused"
    service.config = dataclasses.replace(service.config, starts_paused=False)
    service.restart()
    service.finish(order)
    assert service.state(order) == "finished"


# CA-T35
def test_two_launch_attempts_then_a_notice(service: Service) -> None:
    service.cloud.launch_plan = [LaunchProblem.TIMEOUT, LaunchProblem.CLIENT_ENDED]
    order = service.start()
    service.finish(order)
    assert service.state(order) == "launch_failed"
    assert len(service.cloud.launches) == 2
    assert len(set(service.cloud.launches)) == 1
    with pytest.raises(Exception, match="no cloud session"):
        service.send(order, "Hello?")


def test_an_unknown_dialog_ends_the_order(service: Service) -> None:
    service.cloud.launch_plan = [LaunchProblem.UNKNOWN_DIALOG]
    order = service.start()
    service.finish(order)
    assert service.state(order) == "unknown_dialog"
    assert (service.orders.folder(order) / "screen.json").exists()


def test_wrap_up_after_two_hours_and_stop_after_four(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: WRAP_UP in own_texts(service, order) if service.cloud.sessions else False)
    began = service.order(order).started_at
    assert 7200 <= service.now - began < 7300
    service.until(lambda: STOP in own_texts(service, order))
    assert 14400 <= service.now - began < 14500
    assert service.state(order) == "out_of_time"
    assert service.work.stopped[order]
    assert own_texts(service, order) == [WRAP_UP, STOP]
    service.finish(order)  # nothing new for `stop_quiet`, so the place is free again
    assert service.state(order) == "out_of_time"
    assert service.order(order).detail == "not_seen_idle"
    service.cloud.reply = finishes
    service.send(order, "Take two hours more.")
    service.finish(order)
    assert service.state(order) == "finished"
    assert service.work.stopped[order] is False


def test_asked_once_for_the_result_line(service: Service) -> None:
    service.cloud.reply = ends
    order = service.start()
    service.finish(order)
    assert own_texts(service, order) == [ASK_FOR_RESULT]
    assert service.state(order) == "finished_without_marker"
    result = service.desk.handle({"op": "result", "order": order})
    assert result["text"] == "I stop here."
    assert result["commit"] is None


def test_a_refused_result_and_a_report_that_is_too_large(service: Service) -> None:
    service.work.refusal = "secret"
    first = service.start()
    service.finish(first)
    assert (service.state(first), service.order(first).detail) == ("result_refused", "secret")
    service.work.refusal, service.work.report = "", b"x" * 1048577
    second = service.start()
    service.finish(second)
    assert service.order(second).detail == "report_too_large"
    service.work.report = None
    third, fourth = service.start(want="report"), service.start(want="branch")
    service.finish(third, fourth)
    assert service.order(third).detail == "report_missing"
    assert service.state(fourth) == "finished"


def test_steps_that_fail_are_repeated(service: Service) -> None:
    service.work.failures = ["prepare", "publish", "import_result", "import_result", "cleanup"]
    order = service.start()
    service.finish(order)
    assert service.state(order) == "finished"
    assert len(service.cloud.launches) == 1


def test_the_same_result_line_does_not_count_twice(service: Service) -> None:
    """A follow-up needs a result of its own; the old line is not taken for it."""
    order = service.start()
    service.finish(order)
    service.cloud.reply = ends
    service.send(order, "And now?")
    service.finish(order)
    assert service.state(order) == "finished_without_marker"
    assert service.work.imported == [COMMIT]


def test_only_a_tool_of_the_session_names_the_result() -> None:
    import entries as e

    order, mine = "a" * 16, line("a" * 16, "1" * 40)
    said = [
        e.user(mine),
        e.says(mine),
        e.returns("x", f"quote: {mine}"),
        e.returns("y", line("b" * 16)),
    ]
    assert result_line(said, order) is None
    side = e.returns("z", mine) | {"isSidechain": True}
    assert result_line([*said, side], order) is None
    blocks = e.returns("z", "")
    blocks["message"]["content"][0]["content"] = [{"type": "text", "text": f"ok\n{mine}\n"}]
    assert result_line([blocks, *said], order) == "1" * 40


# ---- stop ---------------------------------------------------------------------------------------


# CA-T36
@pytest.mark.parametrize("phase", [phase for phase in Phase if phase is not Phase.DONE])
def test_cancel_in_every_phase(service: Service, phase: Phase) -> None:
    order = service.start()
    service.until(lambda: service.order(order).phase is phase)
    answer = service.desk.handle({"op": "cancel", "order": order})
    assert (answer["state"], answer["run_state"]) == ("stopping", "cancelled")
    service.finish(order)
    assert service.state(order) == "stopped"
    assert service.work.imported == []
    assert len(service.cloud.sessions) == (phase in (Phase.OPEN, Phase.IMPORTING))
    assert service.desk.handle({"op": "cancel", "order": order})["state"] == "stopped"


def test_cancel_drops_what_was_not_sent_yet(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.OPEN)
    service.send(order, "Later.")
    service.desk.handle({"op": "cancel", "order": order})
    with pytest.raises(Exception, match="being stopped"):
        service.send(order, "Too late.")
    service.finish(order)
    assert own_texts(service, order) == [STOP]
    assert service.work.stopped[order]


def test_cancel_after_a_launch_without_a_session_id(service: Service) -> None:
    service.cloud.launch_plan = [LaunchProblem.TIMEOUT]
    order = service.start()
    service.until(lambda: service.order(order).detail == "timeout")
    service.desk.handle({"op": "cancel", "order": order})
    service.finish(order)
    assert (service.state(order), service.order(order).detail) == ("stopped", "session_may_exist")


def test_a_stop_does_not_fail_with_its_mark(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.OPEN)
    service.work.failures = ["set_stop"]
    service.desk.handle({"op": "cancel", "order": order})
    service.finish(order)
    assert own_texts(service, order) == [STOP]
    assert service.work.stopped[order]


# ---- messages in doubt, unreadable sessions -----------------------------------------------------


@pytest.mark.parametrize(("answer", "sends"), [("repeat", 2), ("drop", 1)])
def test_the_owner_decides_about_a_message_in_doubt(
    service: Service, answer: str, sends: int
) -> None:
    import entries as e

    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.order(order).phase is Phase.OPEN)
    service.cloud.send_plan = ["lost"]
    service.send(order, "Did you get this?")
    service.until(lambda: len(service.cloud.sends) == 1)
    service.session_of(order).entries.append(e.compaction(service.now + 5))
    service.until(lambda: service.state(order) == "message_unclear")
    doubt = service.desk.handle({"op": "status", "order": order})["detail"]
    request = {"op": "send", "order": order, "run": "run-1", "message": doubt}
    with pytest.raises(Exception, match="not in doubt"):
        service.desk.handle(request | {"message": "0" * 32, "answer": answer})
    service.desk.handle(request | {"answer": answer})
    service.until(lambda: service.state(order) != "message_unclear")
    for _ in range(5):
        service.once()
    assert len(service.cloud.sends) == sends


def test_an_unreadable_session_is_asked_less_and_less(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.cloud.unreadable.add(str(service.order(order).session))
    service.cloud.reads.clear()
    began = service.now
    service.until(lambda: service.now > began + 3600)
    assert service.state(order) == "unreadable"
    assert len(service.cloud.reads) < 12
    service.cloud.unreadable.clear()
    service.until(lambda: service.state(order) == "working")


# ---- time and storage ---------------------------------------------------------------------------


# CA-T37
def test_a_clock_that_went_back_starts_nothing(service: Service) -> None:
    order = service.start()
    service.skew = -86400
    for _ in range(3):
        service.once()
    assert service.state(order) == "clock_unknown"
    assert not service.cloud.launches
    service.restart()  # the times on the disk still say so
    service.once()
    assert service.state(order) == "clock_unknown"
    with pytest.raises(Exception, match="clock"):
        service.start()
    service.finish(order)  # it runs evenly again: somebody set it right
    assert service.now > 1798550000 + 600


def test_a_clock_that_goes_back_during_work_does_not_make_it_endless(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    service.until(lambda: service.state(order) == "working")
    service.skew = -30 * 86400
    began = service.now
    service.finish(order)
    assert service.state(order) == "out_of_time"
    assert service.now - began < 7 * 3600


def test_old_orders_are_deleted_with_all_they_left(service: Service) -> None:
    order = service.start()
    service.finish(order)
    folder = service.orders.folder(order)
    assert (folder / "conversation" / "transcript.jsonl").exists()
    service.now += 31 * 86400
    service.until(lambda: service.orders.get(order) is None)
    assert not folder.exists()
    assert service.work.cleaned[-1] == (order, True)


# ---- many sessions ------------------------------------------------------------------------------


# CA-T38
def test_a_slow_session_does_not_hold_up_thirty_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real threads: one read hangs; every other order ends, with few clients at once."""
    import threading
    import time

    from bothy_cloud_service import conversation

    service = Service(tmp_path, monkeypatch)
    for label in "abcde":
        service.accounts.add(label)
    service.limits(read_interval=0.05, retry_min=0.05)
    service.config = dataclasses.replace(service.config, client_values={"turn_settle": 0.01})
    service.restart()
    service.engine._clock = service.desk._clock = type(service.engine._clock)()  # the real time
    orders = [service.start() for _ in range(31)]
    slow, gate, lock = orders[0], threading.Event(), threading.Lock()
    now_open, most = 0, 0
    read = service.cloud.read

    def reading(settings: object, session: str, page: object) -> None:
        nonlocal now_open, most
        with lock:
            now_open += 1
            most = max(most, now_open)
        try:
            if session == service.order(slow).session:
                gate.wait(20)
            time.sleep(0.01)
            read(settings, session, page)  # type: ignore[arg-type]
        finally:
            with lock:
                now_open -= 1

    monkeypatch.setattr(conversation, "read_transcript", reading)
    stop = threading.Event()
    loop = threading.Thread(target=service.engine.run, args=(stop,), kwargs={"beat": 0.05})
    loop.start()
    try:
        end = time.monotonic() + 15
        while time.monotonic() < end and not all(service.order(o).cleaned for o in orders[1:]):
            time.sleep(0.02)
        assert [service.state(order) for order in orders[1:]] == ["finished"] * 30
        assert not service.order(slow).cleaned
        assert most <= service.config.limits.workers
    finally:
        gate.set()
        stop.set()
        loop.join(20)
    assert not loop.is_alive()


def test_the_conversation_layer_is_the_real_one() -> None:
    assert Conversation.launch.__module__ == "bothy_cloud_service.conversation"
