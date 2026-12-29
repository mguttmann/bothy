# SPDX-License-Identifier: Apache-2.0
"""The provider for one account: no paid turn without a good usage that says paid usage is off."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from conftest import World

from bothy_cloud_service.account import OneAccount, roomiest
from bothy_cloud_service.ports import AccountState, Grant, Hold, Wait
from bothy_cloud_service.reader import ReadError
from bothy_cloud_service.usage import Usage, read_usage

GRANT = Grant("main", Path("/srv/login"), "env_example1")


class Readings:
    def __init__(self, *readings: Usage | None) -> None:
        self.left = list(readings)
        self.count = 0
        self.now = 0.0

    def __call__(self) -> Usage:
        self.count += 1
        reading = self.left.pop(0) if len(self.left) > 1 else self.left[0]
        if reading is None:
            raise ReadError("invented")
        return reading

    def account(self) -> OneAccount:
        return OneAccount(GRANT, self, max_age=600, start_headroom=10, steady=lambda: self.now)


def usage(five_hour: float, seven_day: float = 0, *, paid: bool = False) -> Usage:
    resets = {"five_hour": 1000.0, "seven_day": 9000.0}
    return Usage(paid, {"five_hour": five_hour, "seven_day": seven_day}, resets)


@pytest.mark.parametrize(
    ("reading", "start", "message"),
    [
        (usage(50), GRANT, None),
        (usage(92), Wait(Hold.LIMIT, 1000.0), None),
        (usage(100), Wait(Hold.LIMIT, 1000.0), Wait(Hold.LIMIT, 1000.0)),
        (usage(100, 100), Wait(Hold.LIMIT, 9000.0), Wait(Hold.LIMIT, 9000.0)),
        (usage(1, paid=True), Wait(Hold.PAID_USAGE_ON), Wait(Hold.PAID_USAGE_ON)),
        (None, Wait(Hold.USAGE_UNKNOWN), Wait(Hold.USAGE_UNKNOWN)),
    ],
)
def test_what_a_reading_allows(reading: Usage | None, start: Any, message: Any) -> None:
    assert Readings(reading).account().choose("o", {}, ()) == start
    assert Readings(reading).account().may_send(GRANT) == message


def test_a_reading_is_used_for_its_time_and_never_longer() -> None:
    readings = Readings(usage(5), None)
    account = readings.account()
    assert account.may_send(GRANT) is None
    readings.now = 600.0
    assert account.may_send(GRANT) is None
    assert readings.count == 1
    readings.now = 601.0
    assert account.state()[0].hold is Hold.USAGE_UNKNOWN
    assert account.may_send(GRANT) == Wait(Hold.USAGE_UNKNOWN)
    assert account.may_send(GRANT) == Wait(Hold.USAGE_UNKNOWN)  # the old one never comes back


def test_a_limit_or_a_failure_is_looked_at_again_soon_but_not_at_once() -> None:
    readings = Readings(usage(100), None, usage(0))
    account = readings.account()
    for now, said in ((0.0, Wait(Hold.LIMIT, 1000.0)), (15.0, Wait(Hold.USAGE_UNKNOWN))):
        readings.now = now
        assert account.may_send(GRANT) == said
        readings.now += 14
        assert account.may_send(GRANT) == said
        assert account.choose("o", {}, ()) == said
    assert readings.count == 2
    readings.now = 30.0
    assert account.may_send(GRANT) is None


def test_a_refusal_of_the_provider_drops_the_reading() -> None:
    readings = Readings(usage(5), usage(100))
    account = readings.account()
    readings.now = 100.0
    assert account.may_send(GRANT) is None
    account.limited(Grant("other", Path("/srv/other"), "env_x"))
    assert account.state()[0].used_percent
    account.limited(GRANT)
    assert account.state()[0].used_percent == {}
    readings.now += 15
    assert account.may_send(GRANT) == Wait(Hold.LIMIT, 1000.0)
    assert account.current(GRANT) == GRANT


def test_the_state_holds_what_a_report_needs() -> None:
    """Every member of `CloudAccountReport` (CA-18) has its source here."""
    readings = Readings(usage(5, 40))
    grant = replace(GRANT, id="7d0a7f0e-0000-5000-8000-000000000001")
    account = OneAccount(
        grant,
        readings,
        max_age=600,
        start_headroom=10,
        steady=lambda: readings.now,
        wall=lambda: 5000.0 + readings.now,
    )
    before = account.state()[0]
    assert (before.id, before.label, before.read_at) == (grant.id, "main", None)
    account.may_send(grant)
    readings.now = 90.0
    state = account.state()[0]
    assert state.read_at == 5000.0
    assert state.used_percent == {"five_hour": 5, "seven_day": 40}
    assert state.resets_at == {"five_hour": 1000.0, "seven_day": 9000.0}
    assert (state.cloud_enabled, state.local_login, state.login_expires_at) == (True, "none", None)


def test_full_and_foreign_accounts() -> None:
    account = Readings(usage(5)).account()
    assert account.choose("o", {"main": 5}, {"main"}) == Wait(Hold.NO_PLACE)
    assert account.may_send(Grant("gone", Path("/srv/other"), "env_x")) == Wait(Hold.NO_ACCOUNT)


def test_a_slow_reading_holds_up_nobody() -> None:
    reading, go_on = threading.Event(), threading.Event()

    def slow() -> Usage:
        reading.set()
        go_on.wait(10)
        return usage(5)

    account = OneAccount(GRANT, slow, max_age=600, start_headroom=10)
    first = threading.Thread(target=account.may_send, args=(GRANT,))
    first.start()
    assert reading.wait(10)
    assert account.may_send(GRANT) == Wait(Hold.USAGE_UNKNOWN)
    go_on.set()
    first.join(10)
    assert account.may_send(GRANT) is None


def test_roomiest() -> None:
    def state(label: str, five_hour: float, seven_day: float, **more: Any) -> AccountState:
        used = {"five_hour": five_hour, "seven_day": seven_day}
        return AccountState(label, used_percent=used, **more)

    states = [
        state("week", 0, 90),
        state("a", 30, 20),
        state("b", 10, 30),
        state("paused", 0, 0, paused=True),
        state("held", 0, 0, hold=Hold.PAID_USAGE_ON),
        state("off", 0, 0, cloud_enabled=False),
        AccountState("unread"),
    ]
    assert roomiest(states, {}, ()) == "a"
    assert roomiest(states, {"a": 2, "b": 1}, ()) == "b"
    assert roomiest(states, {}, {"a", "b"}) == "week"
    assert roomiest(states[3:], {}, ()) is None


def test_usage_is_read_with_a_control_request_only(world: World) -> None:
    got = read_usage(world.settings, 30.0)
    assert got.paid is False
    assert got.used_percent == {"five_hour": 12.5, "seven_day": 40.0}
    assert list(got.resets_at) == ["five_hour"]
    assert got.free_percent == 60.0
    assert not world.calls("send")


GOOD = {"utilization": 1, "resets_at": None}


@pytest.mark.parametrize(
    "answer",
    [
        {},
        {"rate_limits": None},
        {"rate_limits": {"five_hour": GOOD, "seven_day": GOOD}},
        {"rate_limits": {"five_hour": GOOD, "seven_day": GOOD, "extra_usage": {"is_enabled": 0}}},
        {"rate_limits": {"five_hour": GOOD, "extra_usage": {"is_enabled": False}}},
        {
            "rate_limits": {
                "five_hour": {"utilization": None},
                "seven_day": GOOD,
                "extra_usage": {"is_enabled": False},
            }
        },
    ],
)
def test_a_usage_of_another_form_is_no_usage(world: World, answer: dict[str, Any]) -> None:
    world.plan(read={"usage": answer})
    with pytest.raises(ReadError):
        read_usage(world.settings, 30.0)


def test_the_age_of_a_reading_counts_the_sleep_of_the_host() -> None:
    import inspect

    from bothy_cloud_service.hostclock import HostClock, continuous

    for made in (OneAccount, HostClock):
        assert inspect.signature(made).parameters["steady"].default is continuous


# CA-T114
def test_the_usage_stays_known_without_orders() -> None:
    readings = Readings(usage(10), usage(20), None, usage(30))
    account = readings.account()
    account.tend()
    assert account.state()[0].used_percent["five_hour"] == 10
    readings.now = 299
    account.tend()
    assert readings.count == 1
    readings.now = 300
    account.tend()
    assert (readings.count, account.state()[0].used_percent["five_hour"]) == (2, 20)
    readings.now = 600
    account.tend()  # fails, and the last reading still counts for its time
    assert (readings.count, account.state()[0].used_percent["five_hour"]) == (3, 20)
    readings.now = 660
    account.tend()
    assert (readings.count, account.state()[0].used_percent["five_hour"]) == (4, 30)


@pytest.mark.parametrize(
    ("reading", "free"),
    [
        (usage(50), {"main": 3}),
        (usage(92), {}),
        (usage(1, paid=True), {}),
        (None, {}),
    ],
)
def test_the_free_places_follow_the_choice(reading: Usage | None, free: dict[str, int]) -> None:
    account = Readings(reading).account()
    assert account.free({"main": 2}, {"main": 5}) == {}  # nothing is read yet
    account.tend()
    assert account.free({"main": 2}, {"main": 5}) == free
    assert not account.free({"main": 5}, {"main": 5}).get("main")
