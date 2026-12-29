# SPDX-License-Identifier: Apache-2.0
"""The report to the server and the owner's wishes, against a stand-in that keeps its rules."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import Service, finishes, works
from test_engine_faults import boom, run_for

from bothy_cloud_service import __version__
from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.orders import Phase
from bothy_cloud_service.ports import ALERT_CODES, TASK_CODES, AccountTask, Alert, TaskNews
from bothy_cloud_service.report import Pace, Reporter, _stamp, session_id
from bothy_cloud_service.serverlink import NoAnswerError, Reply
from bothy_cloud_service.states import STATES

THREAD = "0192f4a0-7b1c-7c02-8a05-5b6c7d8e9f05"
MAIN = "0192f4a0-7b1c-4d11-8a01-5b6c7d8e9f01"
OTHER = "0192f4a0-7b1c-4d11-8a01-5b6c7d8e9f02"
STAMP = re.compile(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z")
OVER = ("completed", "failed", "cancelled")
TASK = "0192f4a0-7b1c-7d66-8a08-5b6c7d8e9f01"
LINK = "https://login.example.com/authorize?state=first"
NEW_PARTS = {"account_tasks", "service", "alerts"}
NEW_MEMBERS = {"next", "pull_request_url"}


class Server:
    """Stores reports as section 17 of the server says and answers with the wishes."""

    def __init__(self) -> None:
        self.accounts: dict[str, Any] = {}
        self.sessions: dict[str, Any] = {}
        self.log: dict[str, Any] = {}
        self.settings: dict[str, Any] = {"starts_paused": False, "default_place": "local"}
        self.paused: list[str] = []
        self.stops: dict[str, float] = {}
        self.words: dict[str, tuple[str, bool]] = {}
        self.reports: list[dict[str, list[Any]]] = []
        self.refuse: Callable[[str, Any], str | None] = lambda part, item: None
        self.plan: list[Reply | Exception] = []
        self.lose_answer = False
        self.old = False  # a server of before the account tasks
        self.tasks: dict[str, dict[str, Any]] = {}
        self.links: dict[str, str] = {}
        self.codes: dict[str, str] = {}  # what the owner entered
        self.taken: list[str] = []
        self.service: dict[str, Any] = {}
        self.alerts: list[Any] = []

    def post(self, path: str, body: dict[str, Any]) -> Reply:
        assert path == "/api/v1/cloud/reports"
        body = json.loads(json.dumps(body))
        self.reports.append(dict(body))
        members = {
            name for part in ("accounts", "sessions") for x in body.get(part, ()) for name in x
        }
        if self.old and (NEW_PARTS & body.keys() or NEW_MEMBERS & members):
            return Reply(400, {"code": "validation_failed"})
        if self.plan:
            planned = self.plan.pop(0)
            if isinstance(planned, Exception):
                raise planned
            return planned
        skipped = []
        stores = {"accounts": self.accounts, "sessions": self.sessions, "log": self.log}
        self.service |= body.pop("service", {})
        self.alerts = body.pop("alerts", self.alerts)
        for part, items in body.items():
            for number, item in enumerate(items):
                member = self.refuse(part, item)
                if member is not None:
                    skipped.append({"pointer": f"/{part}/{number}{member}", "code": "invalid"})
                elif part == "removed_account_ids":
                    self.accounts.pop(item, None)
                elif part == "sessions":
                    self.take(item)
                elif part == "account_tasks":
                    self.news(item)
                else:
                    stores[part].setdefault(item["id"], item)
                    stores[part][item["id"]] = item
        if self.lose_answer:
            self.lose_answer = False
            raise NoAnswerError("no_answer")
        words = [
            {"session_id": name, "message_id": word[0], "send_again": word[1]}
            for name, word in self.words.items()
        ]
        new = {} if self.old else {"account_tasks": self.open()}
        return Reply(
            200,
            new
            | {
                "settings": self.settings,
                "paused_account_ids": self.paused,
                "stop_session_ids": sorted(self.stops),
                "stop_requests": [
                    {"session_id": name, "requested_at": e.moment(at)}
                    for name, at in self.stops.items()
                ],
                "message_answers": words,
                "skipped": skipped,
            },
        )

    def task(self, kind: str, **more: Any) -> None:
        """The owner starts a task."""
        times = {"created_at": e.moment(0), "expires_at": e.moment(900)}
        self.tasks[TASK] = {"id": TASK, "kind": kind, "state": "waiting"} | times | more

    def open(self) -> list[dict[str, Any]]:
        return [
            task | {"answer_ready": task["state"] == "link" and name in self.codes}
            for name, task in self.tasks.items()
            if task["state"] not in ("done", "refused")
        ]

    def news(self, item: dict[str, Any]) -> None:
        if item["state"] == "link" and self.links.get(item["id"]) != item["link"]:
            self.codes.pop(item["id"], None)  # a code belongs to its link
            self.links[item["id"]] = item["link"]
        self.tasks[item["id"]] |= {"state": item["state"], "code": item.get("code")}

    def take_code(self, path: str) -> Reply:
        name = path.removeprefix("/api/v1/cloud/account-tasks/").removesuffix("/take-answer")
        self.taken.append(name)
        if name not in self.codes:
            return Reply(409, {"reason": "no_answer"})
        self.tasks[name]["state"] = "checking"
        code = self.codes.pop(name)
        if self.lose_answer:
            self.lose_answer = False
            raise NoAnswerError("no_answer")
        return Reply(200, {"answer": code})

    def take(self, item: dict[str, Any]) -> None:
        known = self.sessions.get(item["id"])
        if known is not None and item["changed_at"] < known["changed_at"]:
            return
        self.sessions[item["id"]] = item
        if STATES[item["state"]].run_state in OVER:
            self.stops.pop(item["id"], None)
        if item.get("unclear_message_id") != self.words.get(item["id"], ("",))[0]:
            self.words.pop(item["id"], None)


class Keeper:
    """What a provider offers beside the choice, as the test says."""

    def __init__(self) -> None:
        self.warned: list[Alert] = []
        self.told: list[TaskNews] = []
        self.followed: list[list[AccountTask]] = []
        self.answers: list[tuple[str, str]] = []

    def alerts(self) -> list[Alert]:
        return self.warned

    def follow(self, tasks: Sequence[AccountTask]) -> None:
        self.followed.append(list(tasks))

    def news(self) -> list[TaskNews]:
        return self.told

    def answer(self, task: str, code: str) -> None:
        self.answers.append((task, code))


class World(Service):
    """A service that reports to `server`; `report` sends until there is nothing left to say."""

    def __init__(self, folder: Path, patch: pytest.MonkeyPatch) -> None:
        self.caplog: Any = None
        self.server = Server()
        self.keeper = Keeper()
        super().__init__(folder, patch)
        self.accounts.add("main", id=MAIN)
        confirm = self.runs.confirm
        patch.setattr(self.runs, "confirm", lambda run: _in_thread(confirm(run)))

    def restart(self) -> None:
        super().restart()
        self.reporter = Reporter(
            self.server,  # type: ignore[arg-type]
            self.orders,
            self.accounts.state,
            self.config.state_dir / "server.json",
            Pace(30.0, 5.0, 15.0, 900.0),
            self.keeper,
        )
        self.reporter.serve(self.desk, lambda: self.engine.wake(""))

    @property  # type: ignore[override]
    def wishes(self) -> Any:
        return self.reporter.wishes

    @wishes.setter
    def wishes(self, value: Any) -> None:
        """The base class sets a default."""

    def report(self) -> None:
        for _ in range(100):
            pause, _ = self.reporter.once()
            if pause != 5.0 and not self.reporter._event.is_set():
                return
        raise AssertionError(self.server.reports[-1])

    def log(self) -> str:
        return "\n".join(self.caplog.messages)

    def events(self) -> list[str]:
        return [json.loads(line)["event"] for line in self.caplog.messages]

    def told(self, order: str) -> dict[str, Any]:
        return dict(self.server.sessions[session_id(order)])

    def sent(self, part: str) -> list[Any]:
        """What the reports said of `part`, one entry per report that named it."""
        return [report[part] for report in self.server.reports if part in report]

    def codes(self) -> list[str]:
        return [entry["code"] for entry in self.server.log.values()]


def _in_thread(word: Any) -> Any:
    return replace(word, thread=THREAD) if hasattr(word, "thread") else word


@pytest.fixture
def world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> World:
    caplog.set_level("INFO", "bothy_cloud_service")
    made = World(tmp_path, monkeypatch)
    made.caplog = caplog
    return made


def flat(value: object) -> str:
    return json.dumps(value)


# CA-T101
def test_what_the_server_learns_of_an_order(world: World) -> None:
    order = world.start(title="A secret title", text="A secret text")
    world.finish(order)
    world.report()
    told, name = world.told(order), session_id(order)
    assert told == {
        "id": name,
        "state": "finished",
        "changed_at": told["changed_at"],
        "thread_id": THREAD,
        "account_id": MAIN,
        "branch": f"work/{order}/result/{'c' * 40}",
        "session_ref": world.order(order).session,
    }
    assert STAMP.fullmatch(told["changed_at"])
    assert name == session_id(order) == str(uuid.UUID(name))
    assert world.codes() == ["service_started", "order_taken", "session_launched", "ended_finished"]
    entry = list(world.server.log.values())[2]
    assert (entry["action"], entry["subject"], entry["subject_id"]) == ("started", "session", name)
    assert "subject_id" not in next(iter(world.server.log.values()))
    sent = flat(world.server.reports)
    for hidden in ("secret", "All done", str(world.folder), "login-main", "env_main", "run-1"):
        assert hidden not in sent
    before = len(world.server.reports)
    world.report()
    assert world.server.reports[before:] == [{}]  # nothing new, only the question for wishes


def test_accounts_in_the_form_of_the_server(world: World) -> None:
    world.accounts.add(
        "main",
        12.4,
        99.6,
        id=MAIN,
        read_at=world.now,
        resets_at={"five_hour": world.now + 60},
        login_expires_at=world.now + 3600,
        local_login="active",
        local_login_since=world.now - 5,
    )
    world.accounts.add("b", id=OTHER, cloud_enabled=False, local_login="active")
    world.accounts.add("alex@example.com", id="0192f4a0-7b1c-4d11-8a01-5b6c7d8e9f03")
    world.accounts.add("nameless")
    world.report()
    assert set(world.server.accounts) == {MAIN, OTHER}
    main = world.server.accounts[MAIN]
    assert main["usage"]["five_hour"]["used_percent"] == 12
    assert main["usage"]["seven_day"] == {"used_percent": 100}
    times = [main["login_expires_at"], main["local_login_since"], main["usage"]["read_at"]]
    assert all(STAMP.fullmatch(x) for x in [*times, main["usage"]["five_hour"]["resets_at"]])
    other = world.server.accounts[OTHER]
    # Without a time the word on the login is none, and it is older than any real one.
    assert (other["local_login"], other["local_login_since"]) == (
        "none",
        "2020-01-01T00:00:00.000Z",
    )
    assert other["cloud_enabled"] is False
    assert "@" not in flat(world.server.reports)


def test_an_account_that_is_gone_is_removed_once_also_after_a_restart(world: World) -> None:
    world.accounts.add("b", id=OTHER)
    world.report()
    del world.accounts.accounts["b"]
    world.restart()
    world.report()
    assert set(world.server.accounts) == {MAIN}
    world.report()
    assert sum("removed_account_ids" in report for report in world.server.reports) == 1


def test_accounts_that_cannot_be_named_now_are_not_removed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.report()
    monkeypatch.setattr(world.reporter, "_accounts", boom)
    world.report()
    assert set(world.server.accounts) == {MAIN}


# CA-T102
@pytest.mark.parametrize("restart", [False, True])
def test_a_server_that_is_down_holds_up_nothing_and_hears_all_once(
    world: World, restart: bool
) -> None:
    world.server.plan = [NoAnswerError("no_answer")] * 3 + [Reply(503, {}, 40.0), Reply(401, {})]
    order = world.start()
    pauses = [world.reporter.once() for _ in range(2)]
    world.finish(order)
    pauses += [world.reporter.once() for _ in range(3)]
    # Growing pauses that no change cuts short, never shorter than what the server asks for.
    assert pauses == [(15.0, False), (30.0, False), (60.0, False), (120.0, False), (240.0, False)]
    assert world.reporter.health()["server"] == {"reported_at": None, "failures": 5}
    if restart:
        world.restart()
    world.server.lose_answer = True  # stored, but the service does not know
    assert world.reporter.once()[1] is False
    world.report()
    assert world.told(order)["state"] == "finished"
    expected = ["service_started", "order_taken", "session_launched", "ended_finished"]
    assert world.codes() == expected
    assert world.order(order).log == ()
    assert world.reporter.health()["server"] == {"reported_at": world.now, "failures": 0}


def test_an_answer_that_is_not_understood_changes_nothing(world: World) -> None:
    order = world.start()
    world.server.plan = [
        Reply(200, {"settings": {"starts_paused": True}}),
        Reply(200, {}),
        Reply(200, {"settings": {"starts_paused": True, "max_sessions": 0}}),
    ]
    for _ in range(3):
        assert world.reporter.once()[1] is False
    assert not world.wishes.starts_paused
    assert world.order(order).log != ()


# CA-T103
def test_a_refused_part_is_left_out_and_the_rest_gets_through(world: World) -> None:
    first, second = world.start(), world.start()
    world.finish(first, second)
    bad = session_id(first)

    def refuse(part: str, item: Any) -> str | None:
        if part == "sessions" and item["id"] == bad and "branch" in item:
            return "/branch"
        if part == "accounts" and "usage" in item:
            return "/usage/read_at"
        return "/code" if part == "log" and item["code"] == "order_taken" else None

    world.server.refuse = refuse
    world.accounts.add("main", 10, 10, id=MAIN, read_at=world.now)
    world.server.settings = {"starts_paused": True}
    world.report()
    assert "branch" not in world.told(first)
    assert "branch" in world.told(second)
    assert "usage" not in world.server.accounts[MAIN]
    assert world.wishes.starts_paused
    assert "order_taken" not in world.codes()
    assert world.codes().count("ended_finished") == 2
    before = len(world.server.reports)
    world.report()
    assert len(world.server.reports) == before + 1  # it does not go on trying
    world.accounts.add("main", 20, 10, id=MAIN, read_at=world.now + 1)
    world.report()
    assert "usage" in world.server.reports[-2]["accounts"][0]  # a new reading is a new try


def test_a_state_that_the_server_does_not_know_is_told_once(world: World) -> None:
    order = world.start()
    world.finish(order)
    world.server.refuse = lambda part, item: "/state" if part == "sessions" else None
    world.report()
    assert sum("sessions" in report for report in world.server.reports) == 1
    assert world.order(order).told == world.order(order).revision


def test_a_report_refused_as_a_whole_is_cut_down_to_the_bad_part(world: World) -> None:
    names = [world.start() for _ in range(5)]
    world.finish(*names)
    bad = session_id(names[2])
    post = world.server.post

    def strict(path: str, body: Any) -> Reply:
        if bad in flat(body.get("sessions", [])):
            world.server.reports.append(body)
            return Reply(400, {"code": "validation_failed", "errors": [{"pointer": "", "x": 1}]})
        return post(path, body)

    world.server.post = strict  # type: ignore[method-assign]
    world.report()
    assert set(world.server.sessions) == {session_id(x) for x in names} - {bad}
    assert world.codes().count("ended_finished") == 5
    assert world.reporter.health()["server"]["failures"] == 0


def test_a_server_that_refuses_every_report_shows_in_the_health_file(world: World) -> None:
    world.start()
    world.server.plan = [Reply(400, {"code": "validation_failed"})] * 3
    for number in range(1, 4):
        world.reporter.once()
        assert world.reporter.health()["server"] == {"reported_at": None, "failures": number}
    world.report()
    assert world.reporter.health()["server"] == {"reported_at": world.now, "failures": 0}


def test_an_account_refused_once_is_named_when_it_is_known_again(world: World) -> None:
    order = world.start()
    world.finish(order)
    known: set[str] = set()

    def refuse(part: str, item: Any) -> str | None:
        account = item.get("account_id") if part == "sessions" else None
        return "/account_id" if account is not None and account not in known else None

    world.server.refuse = refuse
    world.report()
    assert "account_id" not in world.told(order)
    known.add(MAIN)
    world.report()
    assert "account_id" not in world.told(order)  # nothing changed here, so nobody asks again
    world.accounts.add("main", 20, 10, id=MAIN, read_at=world.now)
    world.report()
    assert world.told(order)["account_id"] == MAIN


def test_many_orders_go_in_parts(world: World) -> None:
    order = world.start()
    world.finish(order)
    found = world.order(order)
    for number in range(450):
        name = f"{number:016x}"
        world.orders._orders[name] = replace(found, id=name, log=(), accepted_at=float(number))
        world.orders.folder(name).mkdir()
    world.report()
    assert len(world.server.sessions) == 451
    assert max(len(report.get("sessions", ())) for report in world.server.reports) == 200


# CA-T104
def test_the_owner_pauses_all_starts(world: World) -> None:
    world.server.settings = {"starts_paused": True}
    world.report()
    world.restart()  # the server may be down now: the wish holds
    assert world.wishes.starts_paused
    order = world.start()
    run_for(world, 0.1)
    assert world.state(order) == "starts_paused"
    world.server.settings = {"starts_paused": False}
    world.report()
    world.finish(order)
    assert world.state(order) == "finished"


def test_a_pause_reaches_an_order_between_two_launches(world: World) -> None:
    world.cloud.launch_plan = [LaunchProblem.TIMEOUT]
    order = world.start()
    world.until(lambda: world.order(order).attempts == 1 and not world.order(order).launched_at)
    world.server.paused = [MAIN]
    world.report()
    run_for(world, 0.5)
    assert (world.state(order), len(world.cloud.launches)) == ("waiting_account", 1)
    world.accounts.add("b", id=OTHER)
    world.finish(order)
    assert world.order(order).account == "b"


def test_a_paused_account_gets_no_new_session_and_keeps_its_old_ones(world: World) -> None:
    old = world.start()
    world.finish(old)
    world.server.paused = [MAIN]
    world.report()
    new = world.start()
    run_for(world, 0.1)
    assert world.state(new) == "waiting_account"
    world.send(old, "more")
    world.finish(old)
    assert world.state(old) == "finished"
    world.accounts.add("b", id=OTHER)
    world.finish(new)
    assert world.order(new).account == "b"


def test_limits_of_the_owner(world: World) -> None:
    world.cloud.reply = works
    world.accounts.add("b", id=OTHER)
    world.server.settings |= {"max_sessions": 3, "max_sessions_per_account": 2}
    world.server.settings |= {"max_orders_per_run": 5, "max_orders_per_day": 6}
    world.report()
    for _ in range(5):
        world.start()
    run_for(world, 0.1)
    assert sum(world.orders.running().values()) == 3
    assert max(world.orders.running().values()) == 2
    with pytest.raises(RequestRefusedError, match="run"):
        world.start()
    world.start(run="run-2")
    with pytest.raises(RequestRefusedError, match="24 hours"):
        world.start(run="run-2")
    world.server.settings = {"starts_paused": False}  # an absent limit is the own one again
    world.report()
    world.start()
    run_for(world, 0.1)
    assert sum(world.orders.running().values()) == 7


def test_wishes_that_cannot_be_read_hold_every_start(world: World) -> None:
    world.report()
    (world.config.state_dir / "server.json").write_text("{")
    world.restart()
    assert world.wishes.starts_paused
    world.report()
    assert not world.wishes.starts_paused


# CA-T105
def test_the_owner_stops_a_session(world: World) -> None:
    world.cloud.reply = works
    order = world.start()
    world.until(lambda: world.state(order) == "working")
    world.now += 1.0
    world.server.stops = dict.fromkeys((session_id(order), str(uuid.uuid4())), world.now)
    world.report()
    assert world.told(order)["state"] == "stopping"
    world.cloud.reply = lambda session, text: [e.says("I stop."), e.stop()]
    world.finish(order)
    world.report()
    assert (world.told(order)["state"], world.order(order).stop) == ("stopped", "owner")
    assert "stop_owner" in world.codes()


def test_an_old_stop_does_not_meet_new_work(world: World) -> None:
    world.cloud.reply = works
    order = world.start()
    world.until(lambda: world.state(order) == "working")
    world.report()
    world.server.stops = {session_id(order): world.now}  # the owner presses stop
    world.session_of(order).entries += [
        x | {"timestamp": e.moment(world.now)}
        for x in finishes(str(world.order(order).session), "")
    ]
    world.finish(order)  # it ended by itself, and nobody told the server yet
    world.send(order, "new work")
    world.until(lambda: world.state(order) == "working")
    world.report()
    states = [x["state"] for r in world.server.reports for x in r.get("sessions", ())]
    assert states[-2:] == ["finished", "working"]
    assert world.order(order).stop == ""
    assert world.server.stops == {}


def test_a_stop_counts_for_the_work_of_before_it(world: World) -> None:
    """Also when the server never hears of the end, for example because it refuses it."""
    world.cloud.reply = works
    order = world.start()
    world.until(lambda: world.state(order) == "working")
    world.report()
    world.server.stops = {session_id(order): world.now}
    world.session_of(order).entries += [
        x | {"timestamp": e.moment(world.now)}
        for x in finishes(str(world.order(order).session), "")
    ]
    world.finish(order)
    world.server.take = lambda item: None  # type: ignore[method-assign]
    world.send(order, "new work")
    world.until(lambda: world.state(order) == "working")
    world.report()
    world.restart()
    world.report()
    assert (world.order(order).stop, len(world.server.stops)) == ("", 1)
    world.now += 1.0
    world.server.stops = {session_id(order): world.now}  # pressed once more, for this work
    world.report()
    assert world.order(order).stop == "owner"


def test_every_end_reaches_the_server_before_new_work(world: World) -> None:
    """Also when the clock was set back a little, and when a report is lost in between."""
    order = world.start()
    world.finish(order)
    world.report()
    for number in range(3):
        world.cloud.reply = works
        world.send(order, f"part {number}")
        world.until(lambda: world.state(order) == "working")
        world.report()
        world.server.stops = {session_id(order): world.now}
        world.skew -= 200.0
        world.session_of(order).entries += [
            x | {"timestamp": e.moment(world.now)}
            for x in finishes(str(world.order(order).session), "")
        ]
        world.finish(order)
        world.send(order, "new work")
        world.until(lambda: world.state(order) == "working")
        world.server.plan = [NoAnswerError("no_answer")]
        world.reporter.once()
        world.report()
        assert (world.server.stops, world.order(order).stop) == ({}, "")
        assert world.told(order)["state"] == "working"
        world.cloud.reply = finishes
        world.send(order, "and end")
        world.finish(order)
        world.report()
        assert world.told(order)["state"] == "finished"


def test_an_old_stop_does_not_meet_a_message_that_goes_on_in_the_same_place(world: World) -> None:
    order = world.start()
    world.until(lambda: world.order(order).phase is Phase.IMPORTING)
    before = world.now + 1.0
    world.now += 2.0
    world.cloud.reply = works
    world.send(order, "more")
    sent = world.now
    world.until(lambda: world.state(order) == "working")
    assert world.order(order).resumed_at == sent
    world.server.stops = {session_id(order): before}
    world.report()
    assert world.order(order).stop == ""
    world.server.stops = {session_id(order): sent + 0.5}  # pressed when the message was there
    world.report()
    assert world.order(order).stop == "owner"


@pytest.mark.parametrize("ended", [False, True])
def test_an_end_never_lies_before_a_stop_that_was_seen(world: World, ended: bool) -> None:
    """The clock of the server is ahead; it keeps a stop until an end that is not before it."""
    take = world.server.take

    def strict(item: dict[str, Any]) -> None:
        wish = world.server.stops.get(item["id"])
        take(item)
        if wish is not None and item["changed_at"] < e.moment(wish):
            world.server.stops[item["id"]] = wish

    world.server.take = strict  # type: ignore[method-assign]
    world.cloud.reply = finishes if ended else works
    order = world.start()
    if ended:
        world.finish(order)
    else:
        world.until(lambda: world.state(order) == "working")
    world.report()
    world.server.stops = {session_id(order): world.now + 4 * 3600.0}
    world.report()
    world.cloud.reply = lambda session, text: [e.says("I stop."), e.stop()]
    world.finish(order)
    world.restart()
    world.report()
    assert world.told(order)["state"] == ("finished" if ended else "stopped")
    assert world.server.stops == {}
    # The own times stay those of the own clock, but for the 1 ms between two changes.
    assert world.order(order).changed_at < world.now + 1


def test_a_stop_that_stays_after_the_end_is_answered_once_more(world: World) -> None:
    order = world.start()
    world.finish(order)
    world.report()
    del world.server.sessions[session_id(order)]  # the server went back to an older copy
    world.server.stops = {session_id(order): world.now}
    world.report()
    world.report()
    assert world.told(order)["state"] == "finished"
    assert world.server.stops == {}


@pytest.mark.parametrize("again", [True, False])
def test_the_word_on_a_message_counts_for_one_doubt(world: World, again: bool) -> None:
    world.cloud.reply = works
    order = world.start()
    world.until(lambda: world.state(order) == "working")
    world.cloud.send_plan = ["lost", "lost"]
    world.send(order, "and this")
    world.until(lambda: world.state(order) == "message_unclear")
    world.report()
    message = world.told(order)["unclear_message_id"]
    assert message == world.order(order).detail
    world.server.words[session_id(order)] = (message, again)
    world.reporter.once()
    assert world.order(order).answers == {message: "repeat" if again else "drop"}
    sends = len(world.cloud.sends)
    if not again:
        world.until(lambda: world.state(order) == "working")
        assert len(world.cloud.sends) == sends
        return
    # The repetition is lost as well: that is a new doubt, and the old word does not answer it.
    world.until(lambda: len(world.cloud.sends) == sends + 1)
    world.until(lambda: world.state(order) == "message_unclear")
    world.report()
    assert world.server.words == {}
    assert world.order(order).answers == {}
    assert world.told(order)["state"] == "message_unclear"
    run_for(world, 0.5)
    assert len(world.cloud.sends) == sends + 1


def test_without_a_server_nothing_is_kept_for_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = Service(tmp_path, monkeypatch)
    order = service.start()
    service.finish(order)
    service.send(order, "more")
    service.finish(order)
    assert (service.order(order).log, service.order(order).owed) == ((), ())


# ---- account tasks, alerts and what the service says of itself --------------------------------


def link_of(address: str) -> TaskNews:
    return TaskNews(TASK, "link", link=address, link_expires_at=1_800_000_900.0)


# CA-T118
def test_the_service_names_its_version_and_warnings_once(world: World) -> None:
    world.accounts.add("main", id=MAIN, next=True)
    world.keeper.warned = [
        Alert("login_expires_soon", world.now, MAIN),
        Alert("logins_locked", 1.7e9),
    ]
    world.report()
    world.report()
    assert world.sent("service") == [{"version": __version__, "report_interval_seconds": 30}]
    assert world.sent("alerts") == [
        [
            {"code": "login_expires_soon", "since": _stamp(world.now), "account_id": MAIN},
            {"code": "logins_locked", "since": _stamp(1.7e9)},
        ]
    ]
    assert world.server.accounts[MAIN]["next"] is True
    world.keeper.warned = []
    world.report()
    assert world.server.alerts == []


def test_an_older_server_gets_the_report_it_knows(world: World) -> None:
    world.server.old = True
    world.accounts.add("main", id=MAIN, next=True)
    order = world.start()
    world.finish(order)
    world.desk.handle({"op": "pull_request", "order": order, "url": PULL})
    world.keeper.warned = [Alert("logins_locked", world.now)]
    world.report()
    assert world.told(order)["state"] == "finished"
    assert "next" not in world.server.accounts[MAIN]
    assert world.keeper.followed == []
    assert (
        "report_refused" not in world.events()
    )  # it was never asked to take what it does not know
    world.server.old = False  # the server is updated while the service runs
    world.report()
    assert world.told(order)["pull_request_url"] == PULL
    assert world.server.accounts[MAIN]["next"] is True
    assert [one["code"] for one in world.server.alerts] == ["logins_locked"]
    world.server.old = True  # and set back again
    world.accounts.add("main", 50, id=MAIN, next=True, read_at=world.now)
    world.keeper.warned = []
    world.report()
    assert world.server.accounts[MAIN]["usage"]["five_hour"]["used_percent"] == 50
    assert world.reporter.health()["server"]["failures"] == 0


PULL = "https://code.example.com/alex/example/pull/7"


def test_refused_newer_parts_are_tried_again_after_five_minutes(world: World) -> None:
    world.report()
    refuses, post = [True], world.server.post
    newer = {"service", "alerts", "account_tasks"}
    world.server.post = lambda path, body: (  # type: ignore[method-assign]
        Reply(400, {}) if refuses and newer & body.keys() else post(path, body)
    )
    world.keeper.warned = [Alert("logins_locked", world.now)]
    world.report()
    refuses.clear()
    world.now += 299
    world.report()
    assert world.server.alerts == []
    world.now += 2
    world.report()
    assert [one["code"] for one in world.server.alerts] == ["logins_locked"]


def test_a_bad_part_does_not_take_the_account_tasks_with_it(world: World) -> None:
    """A server that names nothing in its refusal: the bad part goes, the newer ones come back."""
    world.report()
    names = [world.start() for _ in range(3)]
    world.finish(*names)
    bad, post = session_id(names[1]), world.server.post
    world.server.post = lambda path, body: (  # type: ignore[method-assign]
        Reply(400, {}) if bad in flat(body.get("sessions", [])) else post(path, body)
    )
    world.server.task("sign_in", account_id=MAIN)
    world.keeper.told = [TaskNews(TASK, "refused", code="no_link")]
    world.report()
    assert world.server.tasks[TASK]["state"] == "refused"
    assert {session_id(names[0]), session_id(names[2])} <= set(world.server.sessions)


def test_the_pull_request_of_a_result(world: World) -> None:
    order = world.start()
    world.finish(order)
    world.report()
    before = world.told(order)
    world.now += 60
    view = world.desk.handle({"op": "pull_request", "order": order, "url": PULL})
    assert (view["pull_request"], view["state"]) == (PULL, "finished")
    world.report()
    # The time of the change stays: a newer one would ask the owner about this end again.
    assert world.told(order) == before | {"pull_request_url": PULL}
    for bad in (PULL + "?a=1", PULL + "/files", "http://code.example.com/a/b/pull/7", "x", 7):
        with pytest.raises(RequestRefusedError):
            world.desk.handle({"op": "pull_request", "order": order, "url": bad})


# CA-T119
def test_a_code_goes_once_from_the_server_to_the_provider(world: World) -> None:
    world.server.task("sign_in", account_id=MAIN)
    world.reporter.once()
    assert world.reporter.once() == (5.0, True)  # an open task is looked after at once
    task = world.keeper.followed[-1][0]
    assert (task.id, task.kind, task.account_id, task.state) == (TASK, "sign_in", MAIN, "waiting")
    world.keeper.told = [link_of(LINK)]
    world.reporter.once()
    world.reporter.once()
    assert world.server.links == {TASK: LINK}
    assert len(world.sent("account_tasks")) == 1
    assert world.server.taken == []
    world.server.codes[TASK] = "SECRET-CODE"
    world.reporter.once()
    world.reporter.once()
    assert world.keeper.answers == [(TASK, "SECRET-CODE")]
    assert world.server.taken == [TASK]
    assert world.keeper.followed[-1][0].state == "checking"
    world.keeper.told = [TaskNews(TASK, "done", account_id=OTHER)]
    world.report()
    assert world.sent("account_tasks")[-1] == [{"id": TASK, "state": "done", "account_id": OTHER}]
    assert world.keeper.followed[-1] == []
    kept = (world.config.state_dir / "server.json").read_text() + world.log()
    for secret in ("SECRET-CODE", LINK, "login.example.com"):
        assert secret not in kept
        assert secret not in repr(world.keeper.told) + repr(link_of(LINK))
    assert "SECRET-CODE" not in repr(Reply(200, {"answer": "SECRET-CODE"}))


def test_a_code_for_a_former_link_is_left_alone(world: World) -> None:
    """After a restart the provider has a new link, and the code that waits is for the old one."""
    world.server.task("add", label="second")
    world.keeper.told = [link_of(LINK)]
    world.reporter.once()
    world.reporter.once()
    world.server.codes[TASK] = "OLD"
    world.restart()
    world.keeper.told = []
    world.reporter.once()
    world.reporter.once()
    assert world.server.taken == []
    world.keeper.told = [link_of(LINK + "2")]
    world.reporter.once()
    assert (world.server.taken, world.server.codes) == ([], {})


@pytest.mark.parametrize("lost", [True, False])
def test_a_code_that_does_not_arrive_fails_no_report(world: World, lost: bool) -> None:
    world.server.task("sign_in", account_id=MAIN)
    world.keeper.told = [link_of(LINK)]
    world.reporter.once()
    world.reporter.once()
    world.server.codes[TASK] = "SECRET-CODE"
    if lost:
        take = world.server.take_code

        def losing(path: str) -> Reply:
            world.server.lose_answer = True
            return take(path)

        world.server.take_code = losing  # type: ignore[method-assign]
    else:  # another node of the server has it
        world.server.take_code = lambda _: Reply(409, {})  # type: ignore[method-assign]
    world.reporter.once()
    world.reporter.once()
    assert world.keeper.answers == []
    assert world.reporter.health()["server"]["failures"] == 0
    assert world.keeper.followed[-1][0].state == ("checking" if lost else "link")


def test_a_refused_task_and_one_that_is_over_are_told_once(world: World) -> None:
    world.server.task("activate", account_id=MAIN)
    world.keeper.told = [TaskNews(TASK, "refused", code="activation_unavailable")]
    world.report()
    assert world.sent("account_tasks") == [
        [{"id": TASK, "state": "refused", "code": "activation_unavailable"}]
    ]
    world.restart()  # the provider still has it, the server is through with it
    world.server.refuse = lambda part, _: "/state" if part == "account_tasks" else None
    world.report()
    world.report()
    assert len(world.sent("account_tasks")) == 2


def test_only_codes_of_the_list_go_out(world: World) -> None:
    """The apps have a sentence for each of them."""
    world.server.task("activate", account_id=MAIN)
    world.keeper.told = [TaskNews(TASK, "refused", code="something_else")]
    world.keeper.warned = [Alert("something_else", 1.7e9), Alert("paid_usage_on", 1.7e9)]
    world.report()
    assert world.server.tasks[TASK]["code"] == "failed"
    assert [one["code"] for one in world.server.alerts] == ["paid_usage_on"]


def test_the_list_of_the_codes_is_whole() -> None:
    """28-cloud-agents.md 20.9 has one line per code, with when it is sent and what to do."""
    chapter = Path(__file__).parents[3] / "docs" / "spec" / "28-cloud-agents.md"
    section = chapter.read_text(encoding="utf-8").split("\n### 20.9 ", 1)[1].split("\n## ", 1)[0]
    tables = section.split("**Alerts.**")
    for table, codes in zip(tables, (TASK_CODES, ALERT_CODES), strict=True):
        lines = re.findall(r"^\| `([a-z_]+)` \| [^|]+[^| ] \| [^|]+[^| ] \|$", table, re.MULTILINE)
        assert sorted(lines) == sorted(codes)


def test_a_provider_that_fails_holds_up_no_report(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.server.task("sign_in", account_id=MAIN)
    for name in ("alerts", "news", "follow"):
        monkeypatch.setattr(world.keeper, name, boom)
    world.reporter.once()
    world.reporter.once()
    assert set(world.server.accounts) == {MAIN}
    assert world.reporter.health()["server"]["failures"] == 0


def test_a_provider_without_tasks_leaves_them_alone(world: World) -> None:
    world.server.task("sign_in", account_id=MAIN)
    world.reporter._keeper = None
    world.report()
    assert world.sent("account_tasks") == []
    assert world.sent("alerts") == []
    assert world.sent("service") != []
