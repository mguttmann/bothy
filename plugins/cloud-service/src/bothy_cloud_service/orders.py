# SPDX-License-Identifier: Apache-2.0
"""The orders on disk: one folder per order (docs/spec/28-cloud-agents.md 17.1).

`order.json` is replaced as a whole and is written before each step, so a new process finds the
step that was under way. An order exists from the moment its file is there.
"""

from __future__ import annotations

import dataclasses
import json
import re
import secrets
import shutil
import threading
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from bothy_cloud_service.store import StoreError, private_folder, write_private

__all__ = ["DAY", "NEW_WORK", "BrokenOrderError", "FollowUp", "Order", "Orders", "Phase"]

DAY = 86400.0
_ID = re.compile(r"[0-9a-f]{16}")


class BrokenOrderError(StoreError):
    """The file of `order` cannot be read."""

    def __init__(self, order: str) -> None:
        """Name the order."""
        super().__init__(f"the order {order} is broken")
        self.order = order


class Phase(StrEnum):
    """The step an order is at. A place is taken from `PREPARING` to `IMPORTING`."""

    WAITING = "waiting"
    PREPARING = "preparing"
    LAUNCHING = "launching"
    OPEN = "open"
    IMPORTING = "importing"
    DONE = "done"


@dataclass(frozen=True)
class FollowUp:
    """A message behind the first one.

    Attributes:
        text: its text.
        key: the key of the caller, empty for a message of the service.
        dropped: whether a stop came before it was sent; it is never sent then.
    """

    text: str
    key: str = ""
    dropped: bool = False


@dataclass(frozen=True)
class Order:
    """One order with everything the service must know after a restart.

    Attributes:
        id: 16 random hex digits.
        run: the run that ordered it, confirmed by the server.
        thread: the thread of that run.
        key: the idempotency key of the caller, unique per run.
        digest: what was ordered under that key.
        title: its title.
        text: its text.
        want: `report` or `branch`.
        repository: name of the target repository.
        base: commit the work starts from.
        files: names of its files, in the folder `files`.
        depth: 1 for an order of a run, one more for an order of an order.
        accepted_at: Unix time.
        changed_at: Unix time of the last change.
        phase: the step.
        phase_at: Unix time at which this step began.
        state: the state of section 10.
        detail: the name of a reason, or empty; the message ID with `message_unclear`.
        until: Unix time at which a wait may be over, 0 when unknown.
        account: label of the account, for the whole life of the session.
        account_id: ID of that account, empty when the provider names none.
        login: its login folder; a renewed login of the same account can have a new one.
        environment: its cloud environment.
        folder: launch folder, empty before the branches are pushed.
        attempts: launches so far, without those that the cloud had no place for.
        launched_at: Unix time of a launch that has not come back, else 0.
        session: ID of the cloud session.
        messages: follow-ups in their order; the ones that the conversation has not are new.
        answers: the owner's word on messages in doubt: message ID and `repeat` or `drop`.
        in_doubt: keys of messages of which nobody knows whether they arrived before a stop.
        unstarted: sendings in a row for which no client could be started.
        since: Unix time since which background work of the session has not reported, else 0.
        started_at: Unix time at which this piece of work began, moved on by every wait for a reset.
        limited_at: Unix time since which it waits for the reset of its account, else 0.
        limited: seconds of the earlier waits of this piece of work.
        limits: number of these waits.
        first: number of the message in the conversation with which this piece of work begins.
        wrapped_up: whether the session was told to commit and finish.
        asked: whether the session was asked for the result line.
        stop: `owner`, `time` or `tools` (of the provider's server) once the order shall stop.
        stopped_at: Unix time of that wish.
        stop_sent: whether the stop message is among `messages`.
        stop_marked: whether the work repository has the stop mark.
        quiet_since: Unix time of the stop, or of the last new entry after it.
        commit: the commit that the session handed over.
        tree: the tree that it named beside it.
        ref: the reference of the checked commit.
        review: changed paths that the owner must see.
        secrets: what looks like a secret in the base or, known from there, in the result: `base`
            or `result`, path and kind.
        explanation: what the work repository said when it refused the order or its result, or at
            the last failed try of preparing or importing; or which tools of the provider's server
            the session had.
        report: whether the folder holds `report.md`.
        ended_at: Unix time.
        cleaned: whether nothing of the ended work is left to be tidied up.
        unpublished: whether the clean-up took its branches from the work repository.
        fetched: whether the caller has read the result.
        expired: whether its deletion has begun; nothing wakes it any more.
    """

    id: str
    run: str
    thread: str
    key: str
    digest: str
    title: str
    text: str
    want: str
    repository: str
    base: str
    files: tuple[str, ...]
    depth: int
    accepted_at: float
    changed_at: float
    phase: Phase = Phase.WAITING
    phase_at: float = 0.0
    state: str = "waiting_place"
    detail: str = ""
    until: float = 0.0
    account: str = ""
    account_id: str = ""
    login: str = ""
    environment: str = ""
    folder: str = ""
    attempts: int = 0
    launched_at: float = 0.0
    session: str | None = None
    messages: tuple[FollowUp, ...] = ()
    answers: Mapping[str, str] = dataclasses.field(default_factory=dict)
    in_doubt: tuple[str, ...] = ()
    unstarted: int = 0
    since: float = 0.0
    started_at: float = 0.0
    limited_at: float = 0.0
    limited: float = 0.0
    limits: int = 0
    first: int = 0
    wrapped_up: bool = False
    asked: bool = False
    stop: str = ""
    stopped_at: float = 0.0
    stop_sent: bool = False
    stop_marked: bool = False
    quiet_since: float = 0.0
    commit: str = ""
    tree: str = ""
    ref: str = ""
    review: tuple[str, ...] = ()
    secrets: tuple[tuple[str, str, str], ...] = ()
    explanation: str = ""
    report: bool = False
    ended_at: float = 0.0
    cleaned: bool = False
    unpublished: bool = False
    fetched: bool = False
    expired: bool = False

    @property
    def holds_place(self) -> bool:
        """Whether its session counts against the places of its account."""
        return self.phase not in (Phase.WAITING, Phase.DONE)


NEW_WORK: Mapping[str, Any] = {
    "detail": "",
    "until": 0.0,
    "unstarted": 0,
    "since": 0.0,
    "started_at": 0.0,
    "limited_at": 0.0,
    "limited": 0.0,
    "limits": 0,
    "wrapped_up": False,
    "asked": False,
    "stop": "",
    "stopped_at": 0.0,
    "stop_sent": False,
    "quiet_since": 0.0,
    "commit": "",
    "tree": "",
    "ref": "",
    "review": (),
    "explanation": "",
    "report": False,
    "ended_at": 0.0,
    "cleaned": False,
    "fetched": False,
}
"""What a further message to the same session begins anew."""


def _loaded(data: dict[str, Any]) -> Order:
    messages = tuple(FollowUp(**message) for message in data["messages"])
    secrets = tuple(tuple(place) for place in data["secrets"])
    more = {"phase": Phase(data["phase"]), "messages": messages, "secrets": secrets}
    lists = {name: tuple(data[name]) for name in ("files", "review", "in_doubt")}
    return Order(**(data | more | lists))


class Orders:
    """All orders of the service. Every change goes through `add` or `change`."""

    def __init__(self, folder: Path, now: Callable[[], float]) -> None:
        """Load the orders of `folder`; a folder without its order file is an order never taken.

        Raises:
            BrokenOrderError: a file is broken. Going on without it would lose an order or a place.
        """
        self._root = private_folder(folder)
        self._now = now
        self._lock = threading.RLock()
        self._orders: dict[str, Order] = {}
        for path in sorted(folder.iterdir()):
            if not _ID.fullmatch(path.name):
                continue
            file = path / "order.json"
            if not file.exists():
                shutil.rmtree(path, ignore_errors=True)
                continue
            try:
                self._orders[path.name] = _loaded(json.loads(file.read_bytes()))
            except (ValueError, TypeError, KeyError) as error:
                raise BrokenOrderError(path.name) from error

    def new_folder(self) -> Path:
        """A folder with a fresh ID for an order that is not taken yet."""
        folder = self._root / secrets.token_hex(8)
        folder.mkdir(mode=0o700)
        return folder

    def folder(self, order: str) -> Path:
        """The folder of an order."""
        return self._root / order

    def get(self, order: str) -> Order | None:
        """The order as it stands now."""
        with self._lock:
            return self._orders.get(order)

    def all(self) -> list[Order]:
        """All orders, oldest first."""
        with self._lock:
            return sorted(self._orders.values(), key=lambda order: (order.accepted_at, order.id))

    def running(self) -> Counter[str]:
        """Orders that hold a place, per account."""
        return Counter(order.account for order in self.all() if order.holds_place)

    def add(self, order: Order, check: Callable[[list[Order]], str | None]) -> str | None:
        """Store a new order unless `check` names a reason against it; nobody can come between."""
        with self._lock:
            problem = check(list(self._orders.values()))
            if problem is None:
                write_private(self.folder(order.id) / "order.json", dataclasses.asdict(order))
                self._orders[order.id] = order
            return problem

    def change(self, order: str, change: Callable[[Order], Mapping[str, Any]]) -> Order:
        """Store the members that `change` returns for the order as it stands now."""
        with self._lock:
            old = self._orders[order]
            new = dataclasses.replace(old, **change(old))
            if new != old:
                now = self._now()
                new = dataclasses.replace(new, changed_at=now)
                if new.phase is not old.phase:
                    new = dataclasses.replace(new, phase_at=now)
                write_private(self.folder(order) / "order.json", dataclasses.asdict(new))
                self._orders[order] = new
            return new

    def remove(self, order: str) -> None:
        """Delete an order with its messages, its files and its transcript copy."""
        with self._lock:
            folder = self.folder(order)
            (folder / "order.json").unlink()  # without it, the next start deletes what is left
            del self._orders[order]
            shutil.rmtree(folder, ignore_errors=True)
