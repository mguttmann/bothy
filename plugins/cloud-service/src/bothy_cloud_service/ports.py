# SPDX-License-Identifier: Apache-2.0
"""What the service needs from others (docs/spec/28-cloud-agents.md 20).

Three protocols: the word of the Bothy server on a run, the accounts, and the work repository.
Every call may be repeated after a crash with the same order and must then do no harm. An
exception of a call means "not now": the service tries again with growing pauses.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Protocol, runtime_checkable

from bothy_cloud_service.workrepo import Imported, Prepared, WorkOrder
from bothy_cloud_service.workrepo import Refused as RefusedResult

__all__ = [
    "ALERT_CODES",
    "TASK_CODES",
    "AccountKeeper",
    "AccountState",
    "AccountTask",
    "Accounts",
    "Alert",
    "FreePlaces",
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
    "TaskNews",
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
    account was paused or removed from the list. `id` is that of `AccountState`: a label can go to
    another account, an ID never.
    """

    account: str
    login: Path
    environment: str
    id: str = ""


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
        id: a UUID that the provider of this interface chose, never one of the account itself.
        cloud_enabled: whether it may take cloud sessions at all.
        read_at: Unix time of the reading behind `used_percent`, None without one.
        local_login: whether the machines of the owner can use its login: `none`, `available` or
            `active`; `none` also when the provider does not know it.
        local_login_since: Unix time since which that holds, None when the provider does not know.
        next: whether the machines of the owner would change to it next, None when the provider does
            not know.
    """

    label: str
    places: int | None = None
    paused: bool = False
    hold: Hold | None = None
    used_percent: Mapping[str, float] = field(default_factory=dict)
    resets_at: Mapping[str, float] = field(default_factory=dict)
    login_expires_at: float | None = None
    id: str = ""
    cloud_enabled: bool = True
    read_at: float | None = None
    local_login: str = "none"
    local_login_since: float | None = None
    next: bool | None = None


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

    def current(self, grant: Grant) -> Grant:
        """The same account with its present login folder: a renewed login can get a new one.

        The service asks before it starts a client. It takes over nothing but the folder, and that
        only when label and ID are still those of `grant`.
        """

    def limited(self, grant: Grant, until: float | None = None) -> None:
        """Say that the cloud refused this account for its limit, whatever the last reading says.

        Args:
            grant: the account.
            until: Unix time of the reset when it was named.
        """

    def release(self, order: str) -> None:
        """Say that the session of `order` holds no place any more."""


@runtime_checkable
class FreePlaces(Protocol):
    """What a provider of accounts may offer beside `Accounts`: how much more it would start now.

    The hook of the runner refuses local agents by it (19.4). Without this interface, or when the
    call fails, nobody knows of a free place, and local work goes on.
    """

    def free(self, running: Mapping[str, int], places: Mapping[str, int]) -> Mapping[str, int]:
        """How many more new sessions `choose` would give to each account now.

        It is the decision of `choose` itself and no second rule, on the last readings: it asks
        nobody and does not wait. An account that would get none may be left out.

        Args:
            running: sessions that hold a place, per account.
            places: how many each account may have; 0 for one that the owner paused.
        """


TASK_CODES = frozenset(
    {
        *("replaced", "expired", "too_many_answers"),  # the server ends tasks with these too
        *("activation_unavailable", "account_excluded", "account_known", "other_account"),
        *("account_active", "active_unknown", "label_form", "label_taken", "no_link", "failed"),
    }
)
"""Why a task is refused; the owner reads a sentence for each (20.9). Any other is `failed`."""

ALERT_CODES = frozenset(
    {
        *("login_expires_soon", "login_unusable", "logins_locked", "usage_unreadable"),
        *("limit_unclear", "paid_usage_on", "environment_missing"),
    }
)
"""What the owner is warned about (20.9). Any other is not sent."""


@dataclass(frozen=True)
class Alert:
    """Something the owner should know: one of `ALERT_CODES`, since when, the ID of the account."""

    code: str
    since: float
    account_id: str = ""


@dataclass(frozen=True)
class AccountTask:
    """A task of the owner about an account, as the server names it while it is open (17.8).

    Attributes:
        id: its ID at the server.
        kind: `activate`, `remove`, `sign_in`, `add`, or one that nobody here knows.
        state: `waiting`, `link` or `checking`.
        expires_at: Unix time at which the server gives it up.
        account_id: the account, empty for `add`.
        label: the name for the new account, only for `add`.
        answer_ready: whether a code of the owner waits at the server.
    """

    id: str
    kind: str
    state: str
    expires_at: float
    account_id: str = ""
    label: str = ""
    answer_ready: bool = False


@dataclass(frozen=True)
class TaskNews:
    """Where a task stands: `link` with a link, `done`, or `refused` with one of `TASK_CODES`.

    The link is a secret of the owner until it is used, so it is not shown.
    """

    id: str
    state: str
    code: str = ""
    link: str = field(default="", repr=False)
    link_expires_at: float | None = None
    account_id: str = ""


@runtime_checkable
class AccountKeeper(Protocol):
    """What a provider of accounts may offer beside `Accounts`: alerts, and tasks of the owner.

    All calls come from the thread of the report and must not wait. Without this interface the
    tasks stay open at the server until another service or their time ends them.
    """

    def alerts(self) -> Sequence[Alert]:
        """Everything the owner should know now."""

    def follow(self, tasks: Sequence[AccountTask]) -> None:
        """Begin the tasks that are new, and give up those that are not named any more.

        It is called after every report. A task in the state `checking` whose link is still shown
        by `news` lost its code on the way: it needs a new link.
        """

    def news(self) -> Sequence[TaskNews]:
        """Where the tasks stand now; the same news again changes nothing."""

    def answer(self, task: str, code: str) -> None:
        """Take the code for the link that `news` shows. It must never be stored or logged."""


# ---- the work repository -------------------------------------------------------------------------


class WorkRepository(Protocol):
    """Brings orders into the cloud and results back; `workrepo.WorkRepository` is the shipped one.

    `prepare` raises ValueError for an order that can never be prepared; with a `SecretFoundError`
    or an `UnusableBaseError` the owner reads its text.
    """

    repository: Path
    """The local bare repository of the checked results."""

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Prepared:
        """Build the launch folder and the branches of `order` on the commit `base`."""

    def publish(self, prepared: Prepared) -> None:
        """Push these branches."""

    def renew(self, order: str) -> None:
        """Push again what `cleanup` took, before a message to an order that had ended."""

    def import_result(self, order: str, commit: str, tree: str) -> Imported | RefusedResult:
        """Fetch and check `commit`, which has to have the tree `tree`."""

    def read_file(self, commit: str, path: str, max_bytes: int) -> bytes | None:
        """A file of an imported commit, None without one; ValueError when it is larger."""

    def set_stop(self, order: str, *, stopped: bool) -> None:
        """Set or lift the mark that the session looks at while it works."""

    def cleanup(self, order: str, *, work: bool = False) -> None:
        """Remove what the order needed while it ran, with `work` also its results."""


class NoWorkRepository:
    """The default without a configured one: no order can be prepared."""

    repository = Path("/nonexistent")

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Prepared:
        """Refuse."""
        del order, base, files
        raise ValueError("there is no work repository")

    def publish(self, prepared: Prepared) -> None:
        """Never reached: nothing is prepared."""

    def renew(self, order: str) -> None:
        """Never reached: nothing is prepared."""

    def import_result(self, order: str, commit: str, tree: str) -> Imported | RefusedResult:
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
