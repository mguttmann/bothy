# SPDX-License-Identifier: Apache-2.0
"""How many clients run at the same time (docs/spec/28-cloud-agents.md 17.4).

A client is a short process of some 160 MB. This bounds the processes, never the sessions: a
session that works needs none until its next read.
"""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager

__all__ = ["SLOTS", "ClientSlots"]


class ClientSlots:
    """The slots for clients, given out in the order of asking.

    What brings work on goes before the reads of transcripts, and with more than one slot the reads
    never have all of them: so reads that hang hold up no launch and no message.
    """

    def __init__(self, most: int) -> None:
        """Allow `most` clients at once."""
        self.most = most
        self._changed = threading.Condition()
        self._running = {True: 0, False: 0}
        self._waiting: dict[bool, deque[object]] = {True: deque(), False: deque()}

    @contextmanager
    def client(self, *, urgent: bool) -> Iterator[None]:
        """Wait for a slot and hold it; never ask for a second one inside.

        Args:
            urgent: a launch, a message or a reading of the usage, which those two need.
        """
        ticket, line = object(), self._waiting[urgent]
        with self._changed:
            line.append(ticket)
            try:
                self._changed.wait_for(lambda: line[0] is ticket and self._free(urgent))
                self._running[urgent] += 1
            finally:
                line.remove(ticket)
                self._changed.notify_all()
        try:
            yield
        finally:
            with self._changed:
                self._running[urgent] -= 1
                self._changed.notify_all()

    def _free(self, urgent: bool) -> bool:
        if sum(self._running.values()) >= self.most:
            return False
        return urgent or (not self._waiting[True] and self._running[False] < max(1, self.most - 1))


SLOTS = ClientSlots(4)
"""The slots of this process; the service sets their number from `cloud.client_processes`."""
