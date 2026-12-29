# SPDX-License-Identifier: Apache-2.0
"""The report to the server, and the owner's wishes from its answer (28-cloud-agents.md 20.8).

What is to be told stands in the orders themselves: each knows which of its changes the server
has. So nothing is lost while the server is down or the service is not, and what is sent twice
changes nothing. A part that the server refuses is left out; all others get through.
"""

from __future__ import annotations

import dataclasses
import json
import math
import re
import threading
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bothy_cloud_service import __version__
from bothy_cloud_service.desk import Desk
from bothy_cloud_service.journal import failure, note
from bothy_cloud_service.orders import Order, Orders
from bothy_cloud_service.ports import (
    ALERT_CODES,
    TASK_CODES,
    AccountKeeper,
    AccountState,
    AccountTask,
    TaskNews,
)
from bothy_cloud_service.serverlink import NoAnswerError, Reply, ServerLink
from bothy_cloud_service.store import write_private
from bothy_cloud_service.wishes import Answer, Wishes, answer_of

__all__ = ["Pace", "Reporter", "session_id"]

_ROUTE = "/api/v1/cloud/reports"
_CODE = "/api/v1/cloud/account-tasks/{}/take-answer"
_MOST = {
    "account_tasks": 50,
    "accounts": 50,
    "removed_account_ids": 50,
    "sessions": 200,
    "log": 200,
}
_ALERTS = 50
_NEWER = {"accounts": ("next",), "sessions": ("pull_request_url",)}
"""Members that came with the account tasks; a server of before them refuses the whole report."""
_AGAIN_AFTER = 3600.0
"""Seconds without the newer parts after a server refused a report that had them."""
_OPTIONAL = {
    "accounts": ("next", "usage", "login_expires_at"),
    "sessions": (
        *("thread_id", "account_id", "branch", "session_ref"),
        *("pull_request_url", "unclear_message_id"),
    ),
}
_POINTER = re.compile(r"/([a-z_]+)/([0-9]{1,4})(?:/([a-z_]+))?(?:/.*)?")
_SESSION = re.compile(r"session_[A-Za-z0-9_-]{1,128}")
_MESSAGE = re.compile(r"[0-9a-f]{32}")
_LOGINS = ("none", "available", "active")
_LONG_AGO = 1577836800.0
"""2020-01-01, the oldest time the server takes: a login of which nothing is known moves nothing."""
_NOTHING = object()


@dataclass(frozen=True)
class Pace:
    """When a report is due, in seconds.

    Attributes:
        interval: between two reports while nothing changes; how late a wish may arrive.
        gap: the shortest time between two reports.
        retry_min: the first pause after a failure; it doubles each time.
        retry_max: the longest one.
    """

    interval: float
    gap: float
    retry_min: float
    retry_max: float


@dataclass(frozen=True)
class _Item:
    """One part of a report: its list, its own ID, its body, and the order it tells of."""

    part: str
    key: str
    body: Any
    order: Order | None = None


def session_id(order: str) -> str:
    """The ID of an order at the server: always the same UUID."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bothy-cloud-order:{order}"))


class Reporter:
    """Tells the server what changed and brings the wishes of the owner back."""

    def __init__(  # noqa: PLR0913, PLR0917 - the parts of the service
        self,
        link: ServerLink,
        orders: Orders,
        accounts: Callable[[], Sequence[AccountState]],
        file: Path,
        pace: Pace,
        keeper: AccountKeeper | None = None,
    ) -> None:
        """Take up what the last process knew.

        Args:
            link: the way to the server.
            orders: the orders, which note what the server does not know yet.
            accounts: the accounts as they are known now.
            file: keeps the last wishes and the IDs of the accounts that the server knows.
            pace: when a report is due.
            keeper: who does the account tasks and knows what to warn of, None for nobody.
        """
        self._link, self._orders, self._accounts = link, orders, accounts
        self._file, self._pace = file, pace
        self._event = threading.Event()
        self._changed: Callable[[], None] = lambda: None
        self._desk: Desk | None = None
        self._sent: dict[str, Any] = {}  # account ID -> body that the server has
        self._refused: dict[tuple[str, str], Any] = {}  # ID and member -> value it refused
        self._again: set[tuple[str, int]] = set()  # orders told anew for a wish that stays
        self._keeper = keeper
        self._knows_tasks = False  # whether the server takes the newer parts; its answer tells
        self._without_newer_until = 0.0
        self._said: dict[str, Any] = {}  # what the server has of `service` and `alerts`
        self._news: dict[str, Any] = {}  # task ID -> body that the server has
        self._most = sum(_MOST.values())
        self._failures = 0
        self._refusals = 0  # reports in a row that the server refused as a whole
        self._reported_at: float | None = None
        self._log = [_entry(str(uuid.uuid4()), orders.now(), "started", "service_started")]
        self.wishes, self._known = self._load()
        self._saved = self.wishes
        orders.listen(self._event.set)

    def serve(self, desk: Desk, changed: Callable[[], None]) -> None:
        """Name who carries out a stop or a word on a message, and whom new wishes wake."""
        self._desk, self._changed = desk, changed

    def run(self, stop: threading.Event) -> None:
        """Report until `stop` is set; no error ends it."""
        while not stop.is_set():
            pause, hurried = self.once()
            waited = 0.0
            while waited < pause and not stop.is_set():
                if hurried and waited >= self._pace.gap and self._event.is_set():
                    break
                stop.wait(min(0.5, pause - waited))
                waited += 0.5

    def once(self) -> tuple[float, bool]:
        """Send one report and follow its answer.

        Returns:
            Seconds until the next one, and whether a change may bring it sooner. After a failure
            none may: a server in trouble is not asked more often because much happens here.
        """
        self._event.clear()
        try:
            more, wait = self._exchange()
        except NoAnswerError as error:
            return self._failed(str(error), 0.0)
        except Exception as error:
            failure("report_failed", error)
            return self._failed("error", 0.0)
        if wait is not None:
            return self._failed(f"http_{wait.status}", wait.retry_after)
        if self._refusals:  # it answers, but it has taken nothing yet
            return self._pace.gap, True
        if self._failures:
            note("server_back", attempt=self._failures)
        self._failures = 0
        return (self._pace.gap if more else self._pace.interval), True

    def health(self) -> dict[str, Any]:
        """What the health file says of the server."""
        failures = self._failures + self._refusals
        return {"server": {"reported_at": self._reported_at, "failures": failures}}

    def _failed(self, code: str, least: float) -> tuple[float, bool]:
        self._failures += 1
        note("not_reported", code=code, attempt=self._failures)
        pause = self._pace.retry_min * 2 ** min(self._failures - 1, 20)
        return min(self._pace.retry_max, max(pause, least)), False

    def _exchange(self) -> tuple[bool, Reply | None]:
        """One report: whether there is more to do soon, and an answer that means "later"."""
        newer = self._knows_tasks and self._orders.now() >= self._without_newer_until
        items, more = self._collect(newer=newer)
        about = self._about_itself() if newer else {}
        report: dict[str, Any] = dict(about)
        for item in items:
            report.setdefault(item.part, []).append(item.body)
        self._remember(self._known | {item.key for item in items if item.part == "accounts"})
        reply = self._link.post(_ROUTE, report)
        if reply.status in (400, 413) and newer and not _names_an_older_part(reply):
            # Perhaps the server was set back to a version that does not know them.
            self._without_newer_until = self._orders.now() + _AGAIN_AFTER
            self._refusals += 1
            note("report_refused", code="newer_parts", count=len(items))
            return True, None
        if reply.status in (400, 413) and items:
            return self._refusal(items, reply), None
        if reply.status != 200:
            return False, reply
        self._refusals = 0
        try:
            answer = answer_of(reply.data)
        except ValueError:
            raise NoAnswerError("answer_not_understood") from None
        again = self._leave_out(items, answer.skipped)
        self._told([item for item in items if item not in again])
        self._said |= about
        named = self._known_again(items)
        self._most = min(sum(_MOST.values()), self._most * 2)
        self._reported_at = self._orders.now()
        self._follow(answer)
        learned = self._learn(answer.tasks is not None)
        busy = self._keep_accounts(answer.tasks or ())
        return more or named or bool(again) or learned or busy, None

    def _learn(self, knows_tasks: bool) -> bool:
        """Note whether the server takes the newer parts; True when it does since this answer."""
        learned = knows_tasks and not self._knows_tasks
        self._knows_tasks = knows_tasks
        if learned:
            for order in self._orders.all():
                if order.pull_request:
                    self._orders.tell_again(order.id)
        return learned

    # ---- what is told -------------------------------------------------------------------------

    def _about_itself(self) -> dict[str, Any]:
        """The members about the service itself that the server does not have yet."""
        seconds = min(86400, max(1, round(self._pace.interval)))
        found: dict[str, Any] = {
            "service": {"version": __version__, "report_interval_seconds": seconds}
        }
        if self._keeper is not None:
            try:
                found["alerts"] = [
                    {"code": alert.code, "since": _stamp(alert.since)}
                    | ({"account_id": alert.account_id} if _is_uuid(alert.account_id) else {})
                    for alert in self._keeper.alerts()[:_ALERTS]
                    if alert.code in ALERT_CODES
                ]
            except Exception as error:
                failure("alerts_failed", error)
        return {name: said for name, said in found.items() if self._said.get(name) != said}

    def _task_items(self) -> list[_Item]:
        if self._keeper is None:
            return []
        try:
            news = {one.id: _task_news(one) for one in self._keeper.news()}
        except Exception as error:
            failure("account_tasks_failed", error)
            return []
        self._news = {name: body for name, body in self._news.items() if name in news}
        return [
            _Item("account_tasks", name, body)
            for name, body in news.items()
            if self._news.get(name) != body
        ]

    def _collect(self, *, newer: bool) -> tuple[list[_Item], bool]:
        """The parts of the next report, and whether some had to wait for the one after it.

        Without `newer` it holds only what a server of before the account tasks knows.
        """
        # First the tasks: the account that a finished one names is then in the same report.
        found = self._task_items() if newer else []
        found += [*self._account_items(newer=newer), *(_Item("log", x["id"], x) for x in self._log)]
        for order in self._orders.untold():
            owed = order.owed[0] if order.owed else None
            if owed is not None or order.told != order.revision:
                body = _known_to(newer, "sessions", _session(order, owed))
                body = self._without_refused(order.id, "sessions", body)
                found.append(_Item("sessions", order.id, body, order))
            for number, moment, action, code in order.log:
                entry = _entry(number, moment, action, code, session_id(order.id))
                found.append(_Item("log", number, entry, order))
        items: list[_Item] = []
        count = dict.fromkeys(_MOST, 0)
        for item in found[: self._most]:
            if count[item.part] < _MOST[item.part]:
                count[item.part] += 1
                items.append(item)
        return items, len(items) < len(found) or any(
            item.order and item.order.owed for item in items
        )

    def _account_items(self, *, newer: bool) -> list[_Item]:
        try:
            states = self._accounts()
        except Exception as error:
            failure("accounts_failed", error)
            return []
        items, there = [], set()
        for state in states:
            if not _is_uuid(state.id):
                continue  # nothing to call it by
            there.add(state.id)
            if state.label == "" or len(state.label) > 64 or not _plain(state.label):
                if self._refused.get((state.id, "label"), _NOTHING) != state.label:
                    self._refused[state.id, "label"] = state.label
                    note("not_told", code="account_label")
                continue
            body = _known_to(newer, "accounts", _account(state))
            body = self._without_refused(state.id, "accounts", body)
            if self._sent.get(state.id) != body:
                items.append(_Item("accounts", state.id, body))
        gone = sorted(self._known - there)
        return items + [_Item("removed_account_ids", name, name) for name in gone]

    def _without_refused(self, key: str, part: str, body: dict[str, Any]) -> dict[str, Any]:
        """`body` without the members that the server refused with just this value."""
        return {
            name: value
            for name, value in body.items()
            if name not in _OPTIONAL[part] or self._refused.get((key, name), _NOTHING) != value
        }

    # ---- what the server says to it -----------------------------------------------------------

    def _leave_out(self, items: Sequence[_Item], pointers: Sequence[str]) -> list[_Item]:
        """Note what the server refused; return the items that shall go again without it.

        An item whose refused member is not optional is not sent again until it changes.
        """
        again = []
        for pointer in pointers:
            place = _POINTER.fullmatch(pointer)
            part, number, member = place.groups() if place else ("", "0", None)
            here = [item for item in items if item.part == part]
            if int(number) >= len(here):
                note("not_told", code="unknown_pointer")
                continue
            item = here[int(number)]
            note(
                "not_told",
                code=f"{part}.{member or 'item'}",
                order=item.order.id if item.order else None,
            )
            if member in _OPTIONAL.get(part, ()) and member in item.body:
                self._refused[item.key, member] = item.body[member]
                again.append(item)
        return again

    def _refusal(self, items: Sequence[_Item], reply: Reply) -> bool:
        """The server took nothing: leave out what it names, else send less at a time."""
        self._refusals += 1
        self._without_newer_until = 0.0  # refused without them too, so they were not the reason
        note("report_refused", code=f"http_{reply.status}", count=len(items))
        if self._leave_out(items, _pointers(reply)):
            return True
        if len(items) == 1:
            alone = items[0].order
            note("not_told", code=items[0].part, order=alone.id if alone else None)
            self._told(items)  # this one never gets through and must not hold up the others
        self._most = max(1, len(items) // 2)
        return True

    def _told(self, items: Sequence[_Item]) -> None:
        """Note what the server has now, or never takes."""
        notes = {item.key for item in items if item.part == "log"}
        states = {item.key for item in items if item.part == "sessions"}
        self._log = [entry for entry in self._log if entry["id"] not in notes]
        for order in {item.order.id: item.order for item in items if item.order}.values():
            self._orders.told(order, state=order.id in states, notes=notes)
        for item in items:
            if item.part == "accounts":
                self._sent[item.key] = item.body
            elif item.part == "account_tasks":
                self._news[item.key] = item.body
        gone = {item.key for item in items if item.part == "removed_account_ids"}
        self._remember(self._known - gone)
        for name in gone:
            self._sent.pop(name, None)

    def _known_again(self, items: Sequence[_Item]) -> bool:
        """Name an account that the server just took also in the sessions that had to omit it.

        Returns:
            Whether there are such sessions.
        """
        taken = {item.key for item in items if item.part == "accounts" and item.key in self._sent}
        found = [
            key for key, value in self._refused.items() if key[1] == "account_id" and value in taken
        ]
        for key in found:
            del self._refused[key]
            self._orders.tell_again(key[0])
        return bool(found)

    # ---- the account tasks --------------------------------------------------------------------

    def _keep_accounts(self, tasks: Sequence[AccountTask]) -> bool:
        """Hand the open tasks and their codes to the provider; whether there are any."""
        if self._keeper is None or not self._knows_tasks:
            return False
        try:
            self._keeper.follow(tasks)
            for task in tasks:
                # A code that waits belongs to the link that the server has. After a restart that
                # is not the one of the provider, whose own link then makes the code void.
                if task.answer_ready and self._news.get(task.id, {}).get("link") in {
                    one.link for one in self._keeper.news() if one.id == task.id and one.link
                }:
                    self._hand_over(self._keeper, task.id)
        except Exception as error:
            failure("account_tasks_failed", error)
        return bool(tasks)

    def _hand_over(self, keeper: AccountKeeper, task: str) -> None:
        """Take a code from the server and give it to the provider; it stays nowhere else."""
        try:
            reply = self._link.take_code(_CODE.format(task))
        except NoAnswerError as error:
            note("code_not_taken", code=str(error))
            return
        code = reply.data.get("answer")
        if reply.status == 200 and isinstance(code, str):
            keeper.answer(task, code)
        else:
            note("code_not_taken", code=f"http_{reply.status}")

    # ---- the wishes ---------------------------------------------------------------------------

    def _follow(self, answer: Answer) -> None:
        if answer.wishes != self.wishes:
            self.wishes = answer.wishes
            note("wishes_changed")
            self._changed()
        if self._saved != answer.wishes:  # they hold also when the disk is full
            self._save(answer.wishes, self._known)
        if self._desk is None or not (answer.stop or answer.words):
            return
        orders = {session_id(order.id): order for order in self._orders.all()}
        for name, moment in answer.stop:
            order = orders.get(name)
            if order is None:
                continue
            goes_on = self._desk.stop_wished(order.id, moment)
            # Only now: a report with this time takes the wish away, so it has to be stored.
            self._orders.stop_seen(order.id, moment)
            if not goes_on:
                self._tell_again(order)
        for word in answer.words:
            order = orders.get(word.session)
            if order is None or not _MESSAGE.fullmatch(word.message):
                continue
            answered = "repeat" if word.send_again else "drop"
            if not self._desk.word_given(order.id, word.message, answered):
                self._tell_again(order)

    def _tell_again(self, order: Order) -> None:
        """The server still waits for something that is over here: tell it once more."""
        if (order.id, order.revision) not in self._again:
            self._again.add((order.id, order.revision))
            self._orders.tell_again(order.id)

    # ---- on disk ------------------------------------------------------------------------------

    def _load(self) -> tuple[Wishes, frozenset[str]]:
        """The last wishes; a file that cannot be read holds every start until the server speaks."""
        try:
            data = json.loads(self._file.read_bytes())
            paused = frozenset(data["wishes"].pop("paused_accounts"))
            return Wishes(paused_accounts=paused, **data["wishes"]), frozenset(data["accounts"])
        except FileNotFoundError:
            return Wishes(), frozenset()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            failure("wishes_broken", error)
            return Wishes(starts_paused=True), frozenset()

    def _save(self, wishes: Wishes, known: frozenset[str]) -> None:
        kept = dataclasses.asdict(wishes) | {"paused_accounts": sorted(wishes.paused_accounts)}
        write_private(self._file, {"wishes": kept, "accounts": sorted(known)})
        self._saved = wishes

    def _remember(self, known: frozenset[str]) -> None:
        """Keep the accounts that the server knows, so one that is gone here is removed there."""
        if known != self._known:
            self._save(self.wishes, known)
            self._known = known


def _pointers(reply: Reply) -> list[str]:
    """The members that the server names in a refusal of the whole report."""
    errors = reply.data.get("errors")
    named = [x.get("pointer") for x in errors if isinstance(x, dict)] if errors else []
    return [x for x in named if isinstance(x, str) and x]


def _names_an_older_part(reply: Reply) -> bool:
    places = [_POINTER.fullmatch(pointer) for pointer in _pointers(reply)]
    return any(place and place[1] in _MOST and place[1] != "account_tasks" for place in places)


def _known_to(newer: bool, part: str, body: dict[str, Any]) -> dict[str, Any]:
    left_out = () if newer else _NEWER[part]
    return {name: value for name, value in body.items() if name not in left_out}


def _task_news(news: TaskNews) -> dict[str, Any]:
    body: dict[str, Any] = {"id": news.id, "state": news.state}
    if news.state == "link":
        body |= {"link": news.link, "link_expires_at": _stamp(news.link_expires_at)}
    elif news.state == "refused":
        body["code"] = news.code if news.code in TASK_CODES else "failed"
    elif _is_uuid(news.account_id):
        body["account_id"] = news.account_id
    return body


def _session(order: Order, owed: tuple[str, float] | None) -> dict[str, Any]:
    """An order as the server may see it: no text, no title, no path, no reason."""
    # The owner's word is there and is being carried out, so he is not asked again.
    answered = order.state == "message_unclear" and order.detail in order.answers
    state, moment = owed or ("sending" if answered else order.state, order.changed_at)
    if order.wished_at:
        # The clock here may be behind the one of the server, which keeps a stop until it hears of
        # an end that does not lie before it. A stamp has milliseconds, hence one more.
        moment = max(moment, order.wished_at + 0.001)
    body = {"id": session_id(order.id), "state": state, "changed_at": _stamp(moment)}
    if _is_uuid(order.thread):
        body["thread_id"] = order.thread
    if _is_uuid(order.account_id):
        body["account_id"] = order.account_id
    if order.ref:
        body["branch"] = f"work/{order.id}/result/{order.commit}"
    if order.session and _SESSION.fullmatch(order.session):
        body["session_ref"] = order.session
    if order.pull_request:
        body["pull_request_url"] = order.pull_request
    if state == "message_unclear" and _MESSAGE.fullmatch(order.detail):
        body["unclear_message_id"] = order.detail
    return body


def _account(state: AccountState) -> dict[str, Any]:
    known = state.local_login in _LOGINS and state.local_login_since is not None
    body: dict[str, Any] = {
        "id": state.id,
        "label": state.label,
        "cloud_enabled": state.cloud_enabled,
        "local_login": state.local_login if known else "none",
        "local_login_since": _stamp(state.local_login_since if known else None)
        or _stamp(_LONG_AGO),
    }
    read_at = _stamp(state.read_at)
    if read_at is not None:
        usage: dict[str, Any] = {"read_at": read_at}
        for window in ("five_hour", "seven_day"):
            used = state.used_percent.get(window)
            if used is None or not math.isfinite(used):
                continue
            usage[window] = {"used_percent": min(100, max(0, round(used)))}
            resets_at = _stamp(state.resets_at.get(window))
            if resets_at is not None:
                usage[window]["resets_at"] = resets_at
        body["usage"] = usage
    if state.next is not None:
        body["next"] = state.next
    ends = _stamp(state.login_expires_at)
    return body if ends is None else body | {"login_expires_at": ends}


def _entry(
    number: str, moment: float, action: str, code: str, session: str | None = None
) -> dict[str, Any]:
    head = {"id": number, "occurred_at": _stamp(moment), "action": action, "code": code}
    if session is None:
        return head | {"subject": "service"}
    return head | {"subject": "session", "subject_id": session}


def _stamp(moment: float | None) -> str | None:
    """RFC 3339 in UTC with milliseconds, None for a time that is none."""
    if moment is None:
        return None
    try:
        text = datetime.fromtimestamp(moment, UTC).isoformat(timespec="milliseconds")
    except (ValueError, OverflowError, OSError):
        return None
    return text.replace("+00:00", "Z")


def _is_uuid(text: str) -> bool:
    try:
        return str(uuid.UUID(text)) == text
    except ValueError:
        return False


def _plain(label: str) -> bool:
    """Whether a label can go out: never an address of a person."""
    return "@" not in label and label.isprintable()
