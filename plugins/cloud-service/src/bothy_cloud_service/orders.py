# SPDX-License-Identifier: Apache-2.0
"""The orders on disk: one folder per order (docs/spec/28-cloud-agents.md 20.1).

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
import uuid
from collections import Counter
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from bothy_cloud_service.store import StoreError, private_folder, write_private

__all__ = ["DAY", "NEW_WORK", "BrokenOrderError", "FollowUp", "Order", "Orders", "Phase"]

DAY = 86400.0
_ID = re.compile(r"[0-9a-f]{16}")
_OWED_MAX = 5
_LOG_MAX = 50
_UNSEEN = ("unstarted", "fetched", "cleaned", "unpublished", "expired")
"""Members that only keep the service's own work going: nobody outside sees them."""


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
        at: Unix time at which the caller gave it, 0 for a message of the service.
        run: the run that gave it, confirmed by the server; empty for a message of the service and
            in the file of an older service.
    """

    text: str
    key: str = ""
    dropped: bool = False
    at: float = 0.0
    run: str = ""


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
        others: further repositories: name and the commit each is laid out at.
        depth: 1 for an order of a run, one more for an order of an order.
        accepted_at: Unix time.
        resumed_at: Unix time of the message with which the present work began, 0 for the order.
        changed_at: Unix time of the last change that the server may have to hear of, never before
            the one before it.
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
        told_left: whether it was told of a command that it left running behind its result.
        stop: `owner`, `time` or `tools` (of the provider's server) once the order shall stop.
        stopped_at: Unix time of that wish.
        stop_sent: whether the stop message is among `messages`.
        stop_marked: whether the work repository has the stop mark.
        quiet_since: Unix time of the stop, or of the last new entry after it.
        commit: the commit that the session handed over.
        tree: the tree that it named beside it.
        ref: the reference of the checked commit.
        review: changed paths that the owner must see.
        session_links: commits of the result whose text links a cloud session.
        session_files: changed files of the result that do so.
        secrets: what looks like a secret in the base or, known from there, in the result: `base`
            or `result`, path and kind.
        explanation: what the work repository said when it refused the order or its result, or at
            the last failed try of preparing or importing; or which tools of the provider's server
            the session had.
        unreported: kind of the oldest background work whose outcome is not known, because it was
            silent for longer than its limit (7.3) or its order was stopped, or empty.
        unreported_since: Unix time at which that work began, 0 when unknown.
        loop_guarded: whether its run was refused a further order (`cloud.orders_per_run`).
        report: whether the folder holds `report.md`.
        ended_at: Unix time.
        cleaned: whether nothing of the ended work is left to be tidied up.
        unpublished: whether the clean-up took its branches from the work repository.
        fetched: whether the caller has read the result.
        expired: whether its deletion has begun; nothing wakes it any more.
        revision: number of its changes.
        told: the revision that the server knows, -1 for none.
        owed: states with their time that the server must hear before the present one, because
            they end a wish of the owner: else an old answer would meet a new doubt.
        wished_at: Unix time of the owner's last stop that the server named, 0 for none.
        pull_request: address of the pull or merge request that was made of its result.
        log: what the server's log does not have yet: ID, Unix time, action, code.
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
    others: tuple[tuple[str, str], ...] = ()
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
    resumed_at: float = 0.0
    wrapped_up: bool = False
    asked: bool = False
    told_left: bool = False
    stop: str = ""
    stopped_at: float = 0.0
    stop_sent: bool = False
    stop_marked: bool = False
    quiet_since: float = 0.0
    commit: str = ""
    tree: str = ""
    ref: str = ""
    review: tuple[str, ...] = ()
    session_links: tuple[str, ...] = ()
    session_files: tuple[str, ...] = ()
    secrets: tuple[tuple[str, str, str], ...] = ()
    explanation: str = ""
    unreported: str = ""
    unreported_since: float = 0.0
    loop_guarded: bool = False
    report: bool = False
    ended_at: float = 0.0
    cleaned: bool = False
    unpublished: bool = False
    fetched: bool = False
    expired: bool = False
    revision: int = 0
    told: int = -1
    owed: tuple[tuple[str, float], ...] = ()
    wished_at: float = 0.0
    pull_request: str = ""
    log: tuple[tuple[str, float, str, str], ...] = ()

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
    "told_left": False,
    "stop": "",
    "stopped_at": 0.0,
    "stop_sent": False,
    "quiet_since": 0.0,
    "commit": "",
    "tree": "",
    "ref": "",
    "review": (),
    "session_links": (),
    "session_files": (),
    "explanation": "",
    "unreported": "",
    "unreported_since": 0.0,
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
    more |= {
        name: tuple(tuple(x) for x in data.get(name, ())) for name in ("owed", "log", "others")
    }
    lists = {name: tuple(data[name]) for name in ("files", "review", "in_doubt")}
    # Not in the files of an older service.
    lists |= {name: tuple(data.get(name, ())) for name in ("session_links", "session_files")}
    return Order(**(data | more | lists))


class Orders:
    """All orders of the service. Every change goes through `add` or `change`."""

    def __init__(self, folder: Path, now: Callable[[], float]) -> None:
        """Load the orders of `folder`; a folder without its order file is an order never taken.

        Raises:
            BrokenOrderError: a file is broken. Going on without it would lose an order or a place.
        """
        self._root = private_folder(folder)
        self.now = now
        self._tell: Callable[[], None] | None = None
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
                if self._tell is not None:
                    order = dataclasses.replace(
                        order, log=(_logged(self.now(), "started", "order_taken"),)
                    )
                write_private(self.folder(order.id) / "order.json", dataclasses.asdict(order))
                self._orders[order.id] = order
                self._say()
            return problem

    def change(self, order: str, change: Callable[[Order], Mapping[str, Any]]) -> Order:
        """Store the members that `change` returns for the order as it stands now."""
        with self._lock:
            old = self._orders[order]
            new = dataclasses.replace(old, **change(old))
            if new != old:
                now = self.now()
                # Never before the last change, also when the clock was set back: the server takes
                # an earlier state for a late one and would not hear of an end.
                # And always later by a whole stamp of the server, which has milliseconds: the same
                # time again is a repetition to it.
                changed = max(now, round(old.changed_at + 0.0015, 3))
                seen = dataclasses.replace(old, **{name: getattr(new, name) for name in _UNSEEN})
                if new != seen:  # each later time is a new end or a new need for the owner (17.2)
                    new = dataclasses.replace(new, changed_at=changed, revision=old.revision + 1)
                if new.phase is not old.phase:
                    new = dataclasses.replace(new, phase_at=now)
                if self._tell is not None:
                    new = dataclasses.replace(new, **_to_tell(old, new))
                write_private(self.folder(order) / "order.json", dataclasses.asdict(new))
                self._orders[order] = new
                self._say()
            return new

    def listen(self, tell: Callable[[], None]) -> None:
        """Call `tell` after each change; only then something is kept for the server."""
        self._tell = tell

    def _say(self) -> None:
        if self._tell is not None:
            self._tell()

    def untold(self) -> list[Order]:
        """The orders of which the server does not know everything, oldest change first."""
        found = [order for order in self.all() if order.told != order.revision or order.log]
        return sorted(found, key=lambda order: order.changed_at)

    def told(self, sent: Order, *, state: bool, notes: Collection[str]) -> None:
        """Note what the server has: of `sent` its state, or the first one it was owed, and `notes`.

        What changed since stays untold.
        """
        with self._lock:
            now = self._orders.get(sent.id)
            if now is None:
                return
            known: dict[str, Any] = {"log": tuple(x for x in now.log if x[0] not in notes)}
            if state and sent.owed:
                known["owed"] = tuple(x for x in now.owed if x != sent.owed[0])
            elif state:
                known["told"] = sent.revision
            self._keep(now, known)

    def tell_again(self, order: str) -> None:
        """Take the present state of an order as not told."""
        with self._lock:
            now = self._orders.get(order)
            if now is not None:
                self._keep(now, {"told": -1})

    def made_request(self, order: str, url: str) -> Order:
        """Note the pull request of a result.

        It is no change of the order: a newer time would ask the owner about its end once more.
        """
        with self._lock:
            now = self._orders[order]
            self._keep(now, {"pull_request": url, "told": -1})
            self._say()
            return self._orders[order]

    def stop_seen(self, order: str, moment: float) -> None:
        """Note the time of a stop at the server; no later report may lie before it."""
        with self._lock:
            now = self._orders.get(order)
            if now is not None and moment > now.wished_at:
                self._keep(now, {"wished_at": moment})

    def _keep(self, old: Order, told: Mapping[str, Any]) -> None:
        """Store what only concerns the server; it is no change of the order."""
        new = dataclasses.replace(old, **told)
        if new != old:
            write_private(self.folder(old.id) / "order.json", dataclasses.asdict(new))
            self._orders[old.id] = new

    def remove(self, order: str) -> None:
        """Delete an order with its messages, its files and its transcript copy."""
        with self._lock:
            folder = self.folder(order)
            (folder / "order.json").unlink()  # without it, the next start deletes what is left
            del self._orders[order]
            shutil.rmtree(folder, ignore_errors=True)


def _logged(moment: float, action: str, code: str) -> tuple[str, float, str, str]:
    return str(uuid.uuid4()), moment, action, code


def _to_tell(old: Order, new: Order) -> dict[str, Any]:
    """What the server must hear of a change beside the present state (20.8)."""
    owed, said = list(old.owed), []
    ended, begun = new.phase is Phase.DONE, old.phase is Phase.DONE
    if begun and not ended:
        owed.append((old.state, old.changed_at))
        said.append(("started", "session_resumed"))
    if new.answers.keys() - old.answers.keys():
        owed.append(("sending", new.changed_at))
    if new.session is not None and old.session is None:
        said.append(("started", "session_launched"))
    if new.stop and not old.stop:
        said.append(("stopped", f"stop_{new.stop}"))
    if new.loop_guarded and not old.loop_guarded:
        said.append(("changed", "run_limit_reached"))
    if ended and not begun:
        said.append(("changed", f"ended_{new.state}"))
    more = [_logged(new.changed_at, action, code) for action, code in said]
    return {"owed": tuple(owed[-_OWED_MAX:]), "log": (*old.log, *more)[-_LOG_MAX:]}
