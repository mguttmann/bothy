# SPDX-License-Identifier: Apache-2.0
"""The wall clock, with a word on whether it can be believed (28-cloud-agents.md 20.4).

Day counts and durations need the time of day. A clock that is far behind what the service has
already written, that stands before this program was made, or that jumped ahead of the steady clock
is not believed: then nothing new starts and nothing is deleted.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from bothy_cloud_service.settings import CLOCK_SKEW

__all__ = ["HostClock", "continuous"]

_FLOOR = 1767225600.0  # 2026-01-01
_HEALED_AFTER = 600.0


def continuous() -> float:
    """Seconds that also count while the host sleeps, so waking up is no jump of the wall clock."""
    return time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))


class HostClock:
    """Wall clock and steady clock of the host."""

    def __init__(
        self,
        wall: Callable[[], float] = time.time,
        steady: Callable[[], float] = continuous,
    ) -> None:
        """Begin without knowing any earlier time."""
        self._wall, self.steady = wall, steady
        self._lock = threading.Lock()
        self._latest = _FLOOR
        self._good: float | None = None  # wall minus steady, when the clock was last believed
        self._odd: tuple[float, float] | None = None  # steady and wall minus steady since a jump

    def saw(self, moment: float) -> None:
        """Note a time that the service wrote down before its last end."""
        with self._lock:
            self._latest = max(self._latest, moment)

    def now(self) -> float:
        """Unix time as the host has it."""
        return self._wall()

    def trusted(self) -> bool:
        """Whether the time can be believed now.

        After a jump the clock is believed again when it is back where it was, or when it then
        ran evenly for ten minutes: somebody set it right, and it was wrong before.
        """
        wall, steady = self._wall(), self.steady()
        gap = wall - steady
        with self._lock:
            ahead = self._good is not None and gap - self._good > CLOCK_SKEW
            if wall < self._latest - CLOCK_SKEW or ahead:
                if self._odd is None or abs(gap - self._odd[1]) > 5:
                    self._odd = (steady, gap)
                if wall < _FLOOR or steady - self._odd[0] < _HEALED_AFTER:
                    return False
                self._latest = wall
            self._latest, self._good, self._odd = max(self._latest, wall), gap, None
            return True
