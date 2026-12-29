# SPDX-License-Identifier: Apache-2.0
"""What the service needs from others (docs/spec/28-cloud-agents.md 17).

Three protocols: the word of the Bothy server on a run, the accounts, and the work repository.
Every call may be repeated after a crash with the same order and must then do no harm. An
exception of a call means "not now": the service tries again with growing pauses.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

__all__ = [
    "AccountState",
    "Accounts",
    "Grant",
    "Hold",
    "Imported",
    "NoRunCheck",
    "NoWorkRepository",
    "OwnerRun",
    "Prepared",
    "Refused",
    "RefusedResult",
    "RunCheck",
    "Wait",
    "WorkOrder",
    "WorkRepository",
]


@dataclass(frozen=True)
class Refused:
    """A final no with its name: lower case letters, digits and underscores, never a free text."""

    code: str


# ---- the run -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class OwnerRun:
    """A run that the server confirmed: it is running and the owner triggered it."""

    run: str
    thread: str


class RunCheck(Protocol):
    """Asks the Bothy server about a run.

    The server has the call: `POST /runs/{run_id}/launch-check` (`checkRunLaunch`) allows only a
    running run whose person may still trigger the agent, and answers `billing_mode`; with
    `personal` that person is the holder of the subscription (10, I1 and I2), and `GET
    /runs/{run_id}` names thread and trigger. Both need the token of the run's agent, which the
    runner has and this service has not.
    """

    def confirm(self, run: str) -> OwnerRun | Refused:
        """Return the run when the server confirms it now; raise when the server cannot say."""


class NoRunCheck:
    """The default: nobody can confirm a run, so every order is refused."""

    def confirm(self, run: str) -> OwnerRun | Refused:
        """Refuse."""
        del run
        return Refused("run_check_missing")


# ---- the accounts --------------------------------------------------------------------------------


class Hold(StrEnum):
    """Why an account may not start or send now."""

    LIMIT = "limit"
    USAGE_UNKNOWN = "usage_unknown"
    PAID_USAGE_ON = "paid_usage_on"
    LOGIN_EXPIRED = "login_expired"
    NO_ACCOUNT = "no_account"
    NO_PLACE = "no_place"
    RESERVED = "reserved"
    """Accounts could be used, but their owner keeps them for something else for now."""


@dataclass(frozen=True)
class Wait:
    """Not now: the reason, and the Unix time from which it may be over, when known."""

    hold: Hold
    until: float | None = None


@dataclass(frozen=True)
class Grant:
    """The account of an order for its whole life: label, login folder, cloud environment.

    The service keeps it with the order, so a session can still be read and answered after its
    account was paused or removed from the list.
    """

    account: str
    login: Path
    environment: str


@dataclass(frozen=True)
class AccountState:
    """What is known of an account of the list; which is all the owner may see (9).

    Attributes:
        label: the name the owner chose.
        places: its own number of places, None for `cloud.places_per_account`.
        paused: whether it gets no new session.
        hold: why it cannot be used now, None when nothing is known against it.
        used_percent: used share per usage window.
        resets_at: Unix time of the reset per window.
        login_expires_at: Unix time at which the login expires, None when unknown.
    """

    label: str
    places: int | None = None
    paused: bool = False
    hold: Hold | None = None
    used_percent: Mapping[str, float] = field(default_factory=dict)
    resets_at: Mapping[str, float] = field(default_factory=dict)
    login_expires_at: float | None = None


class Accounts(Protocol):
    """Names the account for a new session and says whether a session may get a message.

    The list may change at any time: the service asks each time and keeps no list of its own.
    Calls come from several threads. A slow account must not hold up the others.
    """

    def state(self) -> Sequence[AccountState]:
        """Every account of the list as it is known now, without asking the provider."""

    def choose(self, order: str, running: Mapping[str, int], full: Collection[str]) -> Grant | Wait:
        """Choose the account of the new session of `order`; the service calls one at a time.

        Args:
            order: ID of the order. After a crash the same one may be asked for again.
            running: sessions that hold a place, per account.
            full: accounts without a free place.

        Returns:
            Of the accounts that are neither paused nor in `full` and whose fresh usage is good
            and says that paid usage is off: the one with the largest free share of both windows,
            then the one with the fewest running sessions (`account.roomiest`).
        """

    def may_send(self, grant: Grant) -> Wait | None:
        """None when a paid turn may start on this account now, also on a paused or removed one."""

    def release(self, order: str) -> None:
        """Say that the session of `order` holds no place any more."""


# ---- the work repository -------------------------------------------------------------------------


@dataclass(frozen=True)
class WorkOrder:
    """What the work repository needs to know of an order.

    Attributes:
        id: the ID of the order, 16 hex digits.
        text: its text.
        source: path of the local repository that holds the base commit.
    """

    id: str
    text: str
    source: str


class Prepared(Protocol):
    """An order that is ready to be pushed and launched."""

    @property
    def folder(self) -> Path:
        """Where the client starts: a repository that holds only the launch commit."""


class Imported(Protocol):
    """A checked commit in the local bare repository."""

    @property
    def commit(self) -> str:
        """Its ID."""

    @property
    def ref(self) -> str:
        """The reference that keeps it."""

    @property
    def review(self) -> tuple[str, ...]:
        """Changed paths that steer agents, hooks or automation; the owner must see them."""


class RefusedResult(Protocol):
    """A commit that was not taken."""

    @property
    def reason(self) -> str:
        """The name of the reason."""


class WorkRepository(Protocol):
    """Brings orders into the cloud and results back (CA-05).

    `prepare` raises ValueError for an order that can never be prepared.
    """

    repository: Path
    """The local bare repository of the checked results."""

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Prepared:
        """Build the launch folder and the branches of `order` on the commit `base`."""

    def publish(self, prepared: Any) -> None:
        """Push these branches."""

    def import_result(self, order: str, commit: str) -> Imported | RefusedResult:
        """Fetch and check `commit`; a result has the attribute `ref`, a refusal `reason`."""

    def read_file(self, commit: str, path: str, max_bytes: int) -> bytes | None:
        """A file of an imported commit, None without one; ValueError when it is larger."""

    def set_stop(self, order: str, *, stopped: bool) -> None:
        """Set or lift the mark that the session looks at while it works."""

    def cleanup(self, order: str, *, work: bool = False) -> None:
        """Remove what the order needed while it ran, with `work` also its results."""


class NoWorkRepository:
    """The default until CA-05 is joined: no order can be prepared."""

    repository = Path("/nonexistent")

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Prepared:
        """Refuse."""
        del order, base, files
        raise ValueError("there is no work repository")

    def publish(self, prepared: Any) -> None:
        """Never reached: nothing is prepared."""

    def import_result(self, order: str, commit: str) -> Imported | RefusedResult:
        """Never reached: nothing is prepared."""
        raise ValueError("there is no work repository")

    def read_file(self, commit: str, path: str, max_bytes: int) -> bytes | None:
        """Never reached: nothing is prepared."""
        del commit, path, max_bytes
        return None

    def set_stop(self, order: str, *, stopped: bool) -> None:
        """Nothing is there to be stopped."""

    def cleanup(self, order: str, *, work: bool = False) -> None:
        """Nothing was prepared."""
