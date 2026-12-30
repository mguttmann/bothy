# SPDX-License-Identifier: Apache-2.0
"""Many sessions, few clients: nothing starves, and the load does not grow with the sessions."""

from __future__ import annotations

import dataclasses
import itertools
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import Service, ends, finishes, line, works
from test_engine import own_texts
from test_engine_faults import run_for

from bothy_cloud_service import conversation
from bothy_cloud_service.clientslots import ClientSlots
from bothy_cloud_service.config import Limits
from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.engine import LEFT_RUNNING
from bothy_cloud_service.orders import Phase

READ_CPU = 0.5  # seconds of one read, the most that was measured with a real client


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


# CA-T107
def test_slots_go_to_urgent_clients_first_and_reads_never_have_all() -> None:
    slots, order, leave = ClientSlots(2), list[str](), threading.Event()

    def client(name: str, urgent: bool) -> None:
        with slots.client(urgent=urgent):
            order.append(name)
            leave.wait(10)

    def begin(name: str, urgent: bool) -> threading.Thread:
        thread = threading.Thread(target=client, args=(name, urgent))
        thread.start()
        time.sleep(0.05)
        return thread

    threads = [begin("read 1", False), begin("read 2", False)]
    assert order == ["read 1"]  # one slot is kept for what brings work on
    threads += [begin("launch", True), begin("message", True)]
    assert order == ["read 1", "launch"]
    leave.set()
    for thread in threads:
        thread.join(10)
    assert (order[2], sorted(order[3:])) == ("message", ["read 2"])


def test_one_slot_and_a_client_that_fails() -> None:
    slots = ClientSlots(1)
    for urgent in (False, True):
        with pytest.raises(OSError), slots.client(urgent=urgent):  # noqa: PT011 - any one
            raise OSError
        with slots.client(urgent=urgent):
            pass


# CA-T108
@pytest.mark.parametrize(
    ("sessions", "interval"), [(1, 60), (30, 60), (40, 60), (75, 112.5), (150, 225)]
)
def test_the_reads_of_all_sessions_cost_the_same(
    service: Service, sessions: int, interval: float
) -> None:
    order = service.start()
    found = service.order(order)
    for number in range(sessions):
        name = f"{number:016x}"
        service.orders._orders[name] = dataclasses.replace(found, id=name, phase=Phase.OPEN)
    assert service.engine._interval("0" * 16) == interval
    assert sessions / interval * READ_CPU <= 0.34  # of one core


def test_a_quiet_session_is_read_less_often_until_something_happens(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    run_for(service, 0.1)
    assert service.engine._interval(order) == 60
    reads = len(service.cloud.reads)
    run_for(service, 1.4)
    assert 200 < service.engine._interval(order) <= 300
    assert 20 <= len(service.cloud.reads) - reads <= 50  # 84 with the shortest interval
    service.cloud.reply = finishes
    service.send(order, "and this")
    before = service.now
    service.until(lambda: service.state(order) == "finished")
    assert service.now - before < 60


@pytest.mark.parametrize("sessions", [75, 150])
def test_nothing_starves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sessions: int) -> None:
    """Real threads and all times a hundredth: 15 sessions per account, four clients."""
    service = Service(tmp_path, monkeypatch)
    for number in range(1, sessions // 15):
        service.accounts.add(f"more-{number}")
    usual = Limits()
    service.limits(
        read_interval=usual.read_interval / 100,
        read_interval_longest=usual.read_interval_longest / 100,
        reads_per_minute=usual.reads_per_minute * 100,
        retry_min=usual.retry_min / 100,
    )
    slots = ClientSlots(usual.client_processes)
    monkeypatch.setattr(conversation, "SLOTS", slots)
    monkeypatch.setattr("bothy_cloud_service.engine.SLOTS", slots)
    service.engine._clock = service.desk._clock = type(service.engine._clock)()  # the real time
    service.cloud.now = time.time  # type: ignore[assignment]
    service.cloud.reply = works
    lock, now_open, most = threading.Lock(), 0, 0
    read_at: dict[str, list[float]] = defaultdict(list)
    sent_at: dict[str, float] = {}
    kinds: Counter[str] = Counter()
    reading_time = [0.0]

    @contextmanager
    def client(kind: str, seconds: float) -> Iterator[None]:
        nonlocal now_open, most
        with lock:
            now_open += 1
            most = max(most, now_open)
            kinds[kind] += 1
        time.sleep(seconds)
        try:
            yield
        finally:
            with lock:
                now_open -= 1

    cloud = service.cloud
    launch, send, read = cloud.launch, cloud.send, cloud.read

    def launching(*arguments: Any) -> Any:
        with client("launch", 0.05), lock:
            return launch(*arguments)

    def sending(settings: Any, session: str, text: str) -> Any:
        with client("send", 0.03):
            sent_at[session] = time.monotonic()
            return send(settings, session, text)

    def reading(settings: Any, session: str, page: Any) -> None:
        began = time.monotonic()
        with client("read", 0.018):
            read_at[session].append(time.monotonic())
            read(settings, session, page)
        with lock:
            reading_time[0] += time.monotonic() - began

    for name, call in (("launch", launching), ("send", sending), ("read_transcript", reading)):
        monkeypatch.setattr(conversation, name, call)

    def until(reached: Any, seconds: float) -> None:
        end = time.monotonic() + seconds
        while not reached():
            assert time.monotonic() < end, service.orders.running()
            time.sleep(0.02)

    orders = [service.start() for _ in range(sessions)]
    stop = threading.Event()
    loop = threading.Thread(target=service.engine.run, args=(stop,), kwargs={"beat": 0.05})
    loop.start()
    try:
        until(lambda: all(service.state(order) == "working" for order in orders), 60)
        assert set(service.orders.running().values()) == {15}
        assert service.orders.running().total() == sessions
        begun, before, spent = time.monotonic(), kinds["read"], reading_time[0]

        def since(times: list[float]) -> list[float]:
            return [at for at in times if at > begun]

        until(lambda: all(len(since(read_at[one])) > 2 for one in list(read_at)), 60)
        reads = kinds["read"] - before
        gaps = [
            later - earlier
            for times in list(read_at.values())
            for earlier, later in itertools.pairwise(since(times))
        ]
        assert len(read_at) == sessions
        # Everybody gets a turn: no wait is much longer than one round of all, at the speed that
        # the reads have here, or than the longest interval.
        fair = sessions * (reading_time[0] - spent) / reads / (usual.client_processes - 1)
        assert max(gaps) < 2 * max(fair, usual.read_interval_longest / 100) + 1
        assert reads / (time.monotonic() - begun) < 1.2 * usual.reads_per_minute * 100 / 60
        # While all of them are read, messages and new sessions go out at once.
        asked = time.monotonic()
        for order in orders[:10]:
            service.send(order, "and this")
        service.accounts.add("one-more")
        late = service.start()
        until(lambda: len(sent_at) == 10 and service.order(late).session is not None, 10)
        assert max(sent_at.values()) - asked < 2
        assert most <= usual.client_processes
    finally:
        stop.set()
        loop.join(20)
    assert not loop.is_alive()


# CA-T109
SILENT = {
    "agent": (e.calls("Agent", "c1", prompt="x"), {"status": "async_launched", "agentId": "t1"}),
    "command": (
        e.calls("Bash", "c1", command="x", run_in_background=True),
        {"backgroundTaskId": "t1"},
    ),
}


def leaves(service: Service, kind: str) -> tuple[str, float]:
    """An order whose turn is over with its result, but whose background work never reports."""
    call, facts = SILENT[kind]
    service.limits(order_wrap_up_after=20 * 3600.0, order_stop_after=24 * 3600.0)
    service.cloud.reply = lambda session, text: [
        call,
        e.returns("c1", "Started", **facts),
        *finishes(session, text),
    ]
    order, began = service.start(), service.now
    service.until(lambda: service.order(order).session is not None)
    service.cloud.reply = finishes
    service.until(lambda: bool(service.order(order).unreported))
    hours = (service.now - began) / 3600
    assert (4 if kind == "agent" else 1) < hours < (5 if kind == "agent" else 2)
    return order, began


def reports(service: Service, order: str) -> None:
    late = [e.notice("c1", "t1"), *finishes(str(service.order(order).session), "")]
    service.session_of(order).entries += [x | {"timestamp": e.moment(service.now)} for x in late]


@pytest.mark.parametrize("kind", ["agent", "command"])
def test_an_order_waits_for_work_that_may_still_run(service: Service, kind: str) -> None:
    order, began = leaves(service, kind)
    run_for(service, 6)
    found, told = service.order(order), service.desk.status(order=order)["unreported"]
    assert (found.phase, found.state, found.detail) == (Phase.OPEN, "waiting_agent", kind)
    assert (found.asked, service.work.imported, service.work.cleaned) == (False, [], [])
    assert (told["kind"], told["since"]) == (kind, pytest.approx(began, abs=60))
    assert told["age"] == pytest.approx(service.now - told["since"])
    assert f"({kind}) that has not reported and may still run" in told["sentence"]
    with pytest.raises(RequestRefusedError):
        service.desk.result(order=order)

    reports(service, order)
    before = service.now
    service.finish(order)
    assert service.now - before < 900
    after = service.desk.result(order=order)
    assert (after["state"], after["unreported"]) == ("finished", None)
    assert after["commit"]


def stops_it(session: str, text: str) -> list[dict[str, Any]]:
    """Only what the service said is done: the command is stopped, nothing is handed over anew."""
    del session, text
    stopped = e.returns("s1", "x", message="x", task_id="t1", task_type="local_bash", command="x")
    return [e.calls("TaskStop", "s1", task_id="t1"), stopped, e.says("Stopped."), e.stop()]


# CA-T111
@pytest.mark.parametrize("needed", [False, True])
def test_a_session_is_told_once_what_it_left_running(service: Service, needed: bool) -> None:
    """Live proof 2: a hanging command held an order with a result for half an hour."""
    facts = SILENT["command"][1]
    call = e.calls("Bash", "toolu_c1", command="x", run_in_background=True)
    service.cloud.reply = lambda session, text: [
        call,
        e.returns("toolu_c1", "Started", **facts),
        *finishes(session, text),
    ]
    order, began = service.start(), service.now
    service.until(lambda: service.order(order).session is not None)
    service.cloud.reply = ends if needed else stops_it
    service.until(lambda: service.order(order).told_left)
    assert 120 <= service.now - began < 400
    if needed:
        run_for(service, 0.5)
        assert service.order(order).phase is Phase.OPEN  # it still runs, so nothing is over
        reports(service, order)
    service.finish(order)
    assert own_texts(service, order) == [LEFT_RUNNING.format(ids="t1")]
    assert service.now - began < (3000 if needed else 600)
    assert service.desk.result(order=order)["state"] == "finished"


def test_a_session_without_a_result_waits_for_its_command(service: Service) -> None:
    call, facts = SILENT["command"]
    service.cloud.reply = lambda *_: [call, e.returns("c1", "x", **facts), e.says("x"), e.stop()]
    order = service.start()
    run_for(service, 0.5)
    assert (service.order(order).phase, own_texts(service, order)) == (Phase.OPEN, [])


# CA-T111
@pytest.mark.parametrize("comes", [True, False])
def test_an_order_waits_for_a_wake_up_of_its_session(service: Service, comes: bool) -> None:
    due = service.now + 1200

    def plans(session: str, text: str) -> list[dict[str, Any]]:
        asked = e.calls("ScheduleWakeup", "c1", delaySeconds=1200, prompt="go on")
        done = e.returns("c1", "x", scheduledFor=int(due * 1000))
        return [asked, done, *finishes(session, text)]

    service.cloud.reply = plans
    order = service.start()
    service.until(lambda: service.now >= due)
    assert (service.order(order).phase, own_texts(service, order)) == (Phase.OPEN, [])
    if comes:
        turn = finishes(str(service.order(order).session), "")
        turn[1]["message"]["content"][0]["content"] = line(order, "e" * 40)
        rows = [e.user("go on", isMeta=True), *turn]
        service.session_of(order).entries += [x | {"timestamp": e.moment(due)} for x in rows]
    service.finish(order)
    found = service.order(order)
    assert (found.state, found.unreported) == ("finished", "")
    assert (found.commit == "e" * 40) is comes
    assert service.now - due < (700 if comes else 1300)


class Busy:
    """An executor whose steps never end."""

    def __init__(self) -> None:
        self.names: list[str] = []

    def submit(self, call: Any, name: str) -> None:
        del call
        self.names.append(name)


# CA-T113
def test_a_ready_order_starts_while_others_are_prepared(service: Service) -> None:
    """Live proof 2: the first of 20 orders was ready 75 s before its session was started."""
    orders = [service.start() for _ in range(12)]
    service.engine.place()
    busy = Busy()
    service.engine.dispatch(busy, Busy())  # type: ignore[arg-type]
    assert {service.order(name).phase for name in busy.names} == {Phase.PREPARING}
    assert len(busy.names) == service.config.limits.workers // 2 - 1
    ready = next(name for name in reversed(orders) if name not in busy.names)
    service.orders.change(ready, lambda _: {"phase": Phase.LAUNCHING})
    service.engine.dispatch(busy, Busy())  # type: ignore[arg-type]
    assert busy.names[3:] == [ready]


def test_a_message_goes_on_without_the_silent_work(service: Service) -> None:
    order, _ = leaves(service, "agent")
    service.restart()
    service.send(order, "Go on without it.")
    service.finish(order)
    after = service.desk.result(order=order)
    assert (after["state"], after["unreported"]["kind"]) == ("finished", "agent")
    assert "never reported" in after["unreported"]["sentence"]
    assert after["commit"]


def test_the_time_limits_hold_for_silent_work_too(service: Service) -> None:
    order, _ = leaves(service, "command")
    service.limits(order_wrap_up_after=24 * 3600.0, order_stop_after=25 * 3600.0)
    service.cloud.reply = lambda *_: []
    service.finish(order)
    after = service.desk.result(order=order)
    assert (after["state"], after["unreported"]["kind"]) == ("out_of_time", "command")
    assert after["unchecked_commit"]


def test_a_clock_that_jumps_does_not_make_work_silent(service: Service) -> None:
    call, facts = SILENT["agent"]
    service.cloud.reply = lambda session, text: [
        call,
        e.returns("c1", "Started", **facts),
        *finishes(session, text),
    ]
    order = service.start()
    run_for(service, 0.1)
    service.skew = 9 * 3600.0
    run_for(service, 0.1)
    assert service.order(order).phase is Phase.OPEN


def test_the_entries_of_a_sleeping_session_are_not_kept_in_memory(service: Service) -> None:
    service.cloud.reply = works
    order = service.start()
    run_for(service, 0.1)
    kept = service.engine._conversations[order]
    assert kept._store._entries is None
    assert len(kept.entries) == 2


def test_the_list_names_every_open_order(service: Service) -> None:
    order = service.start()
    found = service.order(order)
    for number in range(500):
        name, phase = f"{number:016x}", Phase.DONE if number >= 250 else Phase.OPEN
        service.orders._orders[name] = dataclasses.replace(found, id=name, phase=phase)
    listed = service.desk.listed()["orders"]
    assert sum(not one["ended"] for one in listed) == 251
    assert sum(one["ended"] for one in listed) == 200
