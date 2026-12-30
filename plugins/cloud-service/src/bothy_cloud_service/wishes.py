# SPDX-License-Identifier: Apache-2.0
"""What the owner wishes, as the server names it (docs/spec/28-cloud-agents.md 20.8)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from bothy_cloud_service.ports import AccountTask

__all__ = ["Answer", "MessageWord", "Wishes", "answer_of"]

_LIMITS = {
    "max_sessions": "sessions",
    "max_sessions_per_account": "places_per_account",
    "max_orders_per_run": "orders_per_run",
    "max_orders_per_day": "orders_per_day",
}


@dataclass(frozen=True)
class Wishes:
    """The wishes that hold until the owner changes them; the default is no wish at all.

    Attributes:
        starts_paused: whether no new session is started.
        paused_accounts: IDs of accounts that get no new session.
        sessions: most sessions at once, None without a limit over all accounts.
        places_per_account: replaces `cloud.places_per_account`; None keeps it.
        orders_per_run: replaces `cloud.orders_per_run`; None keeps it.
        orders_per_day: replaces `cloud.orders_per_day`; None keeps it.
    """

    starts_paused: bool = False
    paused_accounts: frozenset[str] = frozenset()
    sessions: int | None = None
    places_per_account: int | None = None
    orders_per_run: int | None = None
    orders_per_day: int | None = None


@dataclass(frozen=True)
class MessageWord:
    """The owner's word on a message in doubt: send it again, or leave it."""

    session: str
    message: str
    send_again: bool


@dataclass(frozen=True)
class Answer:
    """The answer to a report.

    Attributes:
        wishes: what holds from now on.
        stop: sessions that shall end, with the Unix time of the wish.
        words: answers about messages in doubt.
        skipped: pointers to the parts of the report that were not stored.
        tasks: the open account tasks, None from a server that does not know them.
    """

    wishes: Wishes
    stop: tuple[tuple[str, float], ...]
    words: tuple[MessageWord, ...]
    skipped: tuple[str, ...]
    tasks: tuple[AccountTask, ...] | None = None


def answer_of(data: Mapping[str, Any]) -> Answer:
    """Read the answer; members that are not known are left alone.

    Raises:
        ValueError: a member is missing or has a wrong type; then nothing of it counts.
    """
    settings = data.get("settings")
    if not isinstance(settings, dict) or not isinstance(settings.get("starts_paused"), bool):
        raise ValueError("settings")
    limits = {ours: _limit(settings.get(theirs)) for theirs, ours in _LIMITS.items()}
    words = []
    for word in _list(data, "message_answers", dict):
        session, message, again = (word.get(x) for x in ("session_id", "message_id", "send_again"))
        if not (isinstance(session, str) and isinstance(message, str) and isinstance(again, bool)):
            raise ValueError("message_answers")
        words.append(MessageWord(session, message, again))
    return Answer(
        Wishes(
            starts_paused=settings["starts_paused"],
            paused_accounts=frozenset(_list(data, "paused_account_ids", str)),
            **limits,
        ),
        tuple(_stop(wish) for wish in _list(data, "stop_requests", dict)),
        tuple(words),
        tuple(str(field.get("pointer")) for field in _list(data, "skipped", dict)),
        tuple(_task(task) for task in _list(data, "account_tasks", dict))
        if "account_tasks" in data
        else None,
    )


def _task(task: Mapping[str, Any]) -> AccountTask:
    name, kind, state, ready = (task.get(x) for x in ("id", "kind", "state", "answer_ready"))
    if not (isinstance(name, str) and isinstance(kind, str) and isinstance(state, str)):
        raise ValueError("account_tasks")
    account, label = str(task.get("account_id") or ""), str(task.get("label") or "")
    ends = _moment(task.get("expires_at"), "account_tasks")
    return AccountTask(name, kind, state, ends, account, label, ready is True)


def _stop(wish: Mapping[str, Any]) -> tuple[str, float]:
    session, moment = wish.get("session_id"), wish.get("requested_at")
    if not isinstance(session, str):
        raise ValueError("stop_requests")
    return session, _moment(moment, "stop_requests")


def _moment(text: object, name: str) -> float:
    if not isinstance(text, str):
        raise ValueError(name)
    found = datetime.fromisoformat(text)
    if found.tzinfo is None:
        raise ValueError(name)
    return found.timestamp()


def _limit(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("limit")
    return value


def _list(data: Mapping[str, Any], name: str, kind: type) -> list[Any]:
    found = data.get(name)
    if not isinstance(found, list) or not all(isinstance(one, kind) for one in found):
        raise ValueError(name)
    return found
