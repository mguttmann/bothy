# SPDX-License-Identifier: Apache-2.0
"""The wall clock, with a word on whether it can be believed (28-cloud-agents.md 17.4).

Day counts and durations need the time of day. A clock that is far behind what the service has
already written, or that stands before this program was made, is wrong: then nothing new starts.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from bothy_cloud_service.settings import CLOCK_SKEW

__all__ = ["HostClock"]

_FLOOR = 1767225600.0  # 2026-01-01
_HEALED_AFTER = 600.0


class HostClock:
    """Wall clock and steady clock of the host."""

    def __init__(
        self,
        wall: Callable[[], float] = time.time,
        steady: Callable[[], float] = time.monotonic,
    ) -> None:
        """Begin without knowing any earlier time."""
        self._wall, self.steady = wall, steady
        self._lock = threading.Lock()
        self._latest = _FLOOR
        self._back: tuple[float, float] | None = None

    def saw(self, moment: float) -> None:
        """Note a time that the service wrote down before its last end."""
        with self._lock:
            self._latest = max(self._latest, moment)

    def now(self) -> float:
        """Unix time as the host has it."""
        return self._wall()

    def trusted(self) -> bool:
        """Whether the time can be believed now.

        After a jump back the clock is believed again when it caught up, or when it then ran
        evenly for ten minutes: somebody set it right, and it was wrong before.
        """
        wall, steady = self._wall(), self.steady()
        with self._lock:
            if wall >= self._latest - CLOCK_SKEW:
                self._latest, self._back = max(self._latest, wall), None
                return True
            if self._back is None or abs((wall - self._back[0]) - (steady - self._back[1])) > 5:
                self._back = (wall, steady)
            if wall < _FLOOR or steady - self._back[1] < _HEALED_AFTER:
                return False
            self._latest, self._back = wall, None
            return True
