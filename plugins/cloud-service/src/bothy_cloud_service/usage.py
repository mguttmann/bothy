# SPDX-License-Identifier: Apache-2.0
"""Read the usage of an account without a model call (docs/spec/28-cloud-agents.md 20.5).

The client answers the control request `get_usage`. Its form is internal and may change
with any version (the live proofs read it with 2.1.358), so a value that is missing or odd makes the
whole reading useless instead of counting as zero.
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass
from datetime import datetime

from bothy_cloud_service.clientslots import SLOTS
from bothy_cloud_service.reader import ReadError, control_channel
from bothy_cloud_service.settings import ClientSettings

__all__ = ["WINDOWS", "Usage", "read_usage"]

WINDOWS = ("five_hour", "seven_day")
"""The two usage windows that count."""

_ANSWER_BYTES = 262144


@dataclass(frozen=True)
class Usage:
    """One good reading.

    Attributes:
        paid: whether usage beyond the subscription would be billed.
        used_percent: used share per window of `WINDOWS`, 0 to 100.
        resets_at: Unix time of the reset per window, without the windows that name none.
    """

    paid: bool
    used_percent: dict[str, float]
    resets_at: dict[str, float]

    @property
    def free_percent(self) -> float:
        """What is free in both windows."""
        return 100.0 - max(self.used_percent.values())


def read_usage(settings: ClientSettings, timeout: float) -> Usage:
    """Return the usage of the account of `settings`.

    Raises:
        ReadError: no answer in time, or one of another form.
    """
    bounded = dataclasses.replace(settings, read_timeout=timeout)
    with SLOTS.client(urgent=True), control_channel(bounded, _ANSWER_BYTES) as channel:
        limits = channel.ask({"subtype": "get_usage"}).get("rate_limits")
        extra = limits.get("extra_usage") if isinstance(limits, dict) else None
        paid = extra.get("is_enabled") if isinstance(extra, dict) else None
        if not isinstance(limits, dict) or not isinstance(paid, bool):
            raise ReadError("the usage does not say whether paid usage is on")
        used, resets = {}, {}
        for window in WINDOWS:
            found = limits.get(window)
            share = found.get("utilization") if isinstance(found, dict) else None
            if (
                not isinstance(found, dict)
                or not isinstance(share, int | float)
                or isinstance(share, bool)
                or not math.isfinite(share)
                or share < 0
            ):
                raise ReadError(f"the usage names no share of the window {window}")
            used[window] = min(100.0, float(share))
            moment = _moment(found.get("resets_at"))
            if moment is not None:
                resets[window] = moment
        return Usage(paid, used, resets)


def _moment(text: object) -> float | None:
    try:
        moment = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return moment.timestamp() if moment.tzinfo else None
