# SPDX-License-Identifier: Apache-2.0
"""The account interface for one configured account, and the choice among several (20.5).

A paid turn needs a fresh reading of the usage that says two things: paid usage is off, and the
windows have room. Without such a reading there is no start and no message.
"""

from __future__ import annotations

import dataclasses
import threading
import time
from collections.abc import Callable, Collection, Mapping, Sequence

from bothy_cloud_service.hostclock import continuous
from bothy_cloud_service.ports import AccountState, Grant, Hold, Wait
from bothy_cloud_service.reader import ReadError
from bothy_cloud_service.usage import Usage

__all__ = ["OneAccount", "roomiest"]

_AGAIN_AFTER = 15.0
"""Seconds before a reading that failed, or that holds the account, is repeated."""


def roomiest(
    states: Sequence[AccountState], running: Mapping[str, int], full: Collection[str]
) -> str | None:
    """The account for a new session: most free share of both windows, then fewest sessions.

    Accounts that are switched off, paused, held, full or without usage are left out.

    Examples:
        >>> a = AccountState("a", used_percent={"five_hour": 80, "seven_day": 10})
        >>> b = AccountState("b", used_percent={"five_hour": 20, "seven_day": 30})
        >>> roomiest([a, b], {"b": 4}, ())
        'b'
    """
    usable = [
        (max(state.used_percent.values()), running.get(state.label, 0), number, state.label)
        for number, state in enumerate(states)
        if state.cloud_enabled
        and not state.paused
        and state.hold is None
        and state.used_percent
        and state.label not in full
    ]
    return min(usable)[3] if usable else None


class OneAccount:
    """The provider for exactly one account."""

    def __init__(  # noqa: PLR0913 - the last four are keyword only
        self,
        grant: Grant,
        read: Callable[[], Usage],
        *,
        max_age: float,
        start_headroom: float,
        steady: Callable[[], float] = continuous,
        wall: Callable[[], float] = time.time,
    ) -> None:
        """Offer the account of `grant`.

        Args:
            grant: the account.
            read: a fresh reading; raises ReadError.
            max_age: `cloud.usage_max_age`.
            start_headroom: `cloud.start_headroom`.
            steady: monotonic time that counts the sleep of the host. The age of a reading never
                depends on the wall clock.
            wall: Unix time, only to say when a reading was made.
        """
        self._grant, self._read = grant, read
        self._max_age, self._headroom = max_age, start_headroom
        self._steady, self._wall = steady, wall
        self._reading = threading.Lock()
        self._last: tuple[float, Usage] | None = None
        self._bad_until = 0.0

    def state(self) -> list[AccountState]:
        """The account with its last reading."""
        known = AccountState(self._grant.account, hold=Hold.USAGE_UNKNOWN, id=self._grant.id)
        last = self._fresh()
        if last is None:
            return [known]
        began, usage = last
        wait = _hold(usage, 0.0)
        return [
            dataclasses.replace(
                known,
                hold=wait.hold if wait else None,
                used_percent=usage.used_percent,
                resets_at=usage.resets_at,
                read_at=self._wall() - (self._steady() - began),
            )
        ]

    def choose(self, order: str, running: Mapping[str, int], full: Collection[str]) -> Grant | Wait:
        """The account, while it has a place and enough room for a new session."""
        del order
        if self._grant.account in full:
            return Wait(Hold.NO_PLACE)
        return self._closed(self._usage(), running) or self._grant

    def _closed(self, usage: Usage | None, running: Mapping[str, int]) -> Wait | None:
        """Why no new session may start on this usage."""
        if usage is None:
            return Wait(Hold.USAGE_UNKNOWN)
        wait = _hold(usage, self._headroom)
        if wait is None and roomiest(self.state(), running, ()) is None:
            wait = Wait(Hold.USAGE_UNKNOWN)
        return wait

    def free(self, running: Mapping[str, int], places: Mapping[str, int]) -> Mapping[str, int]:
        """The places that are left, while `choose` would give one."""
        last, label = self._fresh(), self._grant.account
        if last is None or self._closed(last[1], running) is not None:
            return {}
        return {label: max(0, places.get(label, 0) - running.get(label, 0))}

    def may_send(self, grant: Grant) -> Wait | None:
        """Whether a message may go out; another account than the configured one is unknown."""
        if grant.account != self._grant.account:
            return Wait(Hold.NO_ACCOUNT)
        usage = self._usage()
        return Wait(Hold.USAGE_UNKNOWN) if usage is None else _hold(usage, 0.0)

    def tend(self) -> None:
        """Read the usage when nothing else did for half of `max_age`, so that it is always known.

        Without orders nobody asks `choose` or `may_send`, and the owner would see no usage.
        """
        last = self._last
        if last is None or self._steady() - last[0] >= self._max_age / 2:
            self._usage(anew=True)

    def current(self, grant: Grant) -> Grant:
        """The configured login never moves."""
        return grant

    def limited(self, grant: Grant, until: float | None = None) -> None:
        """Drop the reading, which did not show the limit."""
        del until
        if grant.account == self._grant.account:
            self._last = None

    def release(self, order: str) -> None:
        """Nothing is kept per order."""

    def _fresh(self) -> tuple[float, Usage] | None:
        """The last reading with the time at which it began, None when it is too old."""
        last = self._last
        if last is None or not 0 <= self._steady() - last[0] <= self._max_age:
            return None
        return last

    def _usage(self, *, anew: bool = False) -> Usage | None:
        """The last good reading while it is fresh and names no hold, else or with `anew` a new one.

        One caller reads; the others do not wait for it, so a slow reading holds up nobody.
        """
        last = self._fresh()
        usage = last[1] if last is not None else None
        if not anew and usage is not None and _hold(usage, self._headroom) is None:
            return usage
        if self._steady() < self._bad_until:
            return usage
        if not self._reading.acquire(blocking=False):
            return usage
        try:
            if not anew:
                self._last = None
            began = self._steady()
            usage = self._read()
            self._last = (began, usage)
        except ReadError:
            return usage if anew else None
        finally:
            self._bad_until = self._steady() + _AGAIN_AFTER  # one slow reading is enough at a time
            self._reading.release()
        return usage


def _hold(usage: Usage, headroom: float) -> Wait | None:
    if usage.paid:
        return Wait(Hold.PAID_USAGE_ON)
    if usage.free_percent > headroom:
        return None
    full = [window for window, used in usage.used_percent.items() if 100.0 - used <= headroom]
    resets = [usage.resets_at.get(window) for window in full]
    known = [moment for moment in resets if moment is not None]
    return Wait(Hold.LIMIT, max(known) if len(known) == len(full) else None)
