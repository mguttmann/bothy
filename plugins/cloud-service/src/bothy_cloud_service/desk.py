# SPDX-License-Identifier: Apache-2.0
"""What a caller can ask of the service (docs/spec/28-cloud-agents.md 20.2 and 20.3).

The desk checks and stores; it never talks to a cloud session. The loop does the rest.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import re
import shutil
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from bothy_cloud_service import process
from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.hostclock import HostClock
from bothy_cloud_service.inputfiles import InputError, InputLimits, copy_inputs
from bothy_cloud_service.journal import note
from bothy_cloud_service.orders import DAY, NEW_WORK, FollowUp, Order, Orders, Phase
from bothy_cloud_service.ports import Refused, RunCheck
from bothy_cloud_service.repositories import Repositories, RepositoryError
from bothy_cloud_service.secretscan import secrets_in
from bothy_cloud_service.states import STATES
from bothy_cloud_service.wishes import Wishes

__all__ = ["Desk", "RequestRefusedError"]

_KEY = re.compile(r"[\x21-\x7e]{1,128}")
_BASE = re.compile(r"[0-9A-Za-z_][0-9A-Za-z._/-]{0,199}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_REQUEST = re.compile(
    r"https://[A-Za-z0-9.-]{1,253}(?::[0-9]{1,5})?/[A-Za-z0-9._/-]{1,400}"
    r"/(?:pull|merge_requests)/[0-9]{1,9}"
)
_LISTED = 200
_OTHERS_MOST = 3
_MAY_RUN = (
    "The session started something in the background ({}) that has not reported and may still "
    "run. Wait for it, or send a message to go on without it."
)
_UNREPORTED = (
    "The session started something in the background ({}) that never reported. "
    "What became of it is not known."
)
_ACCEPTED = (
    "Accepted. Nobody has looked for a place yet, so this does not say that the cloud is full."
)
_RUN_LIMIT = (
    "This run has reached its limit of {} orders (cloud.orders_per_run, or the owner's setting at "
    "the server). The limit is there to stop a run that orders without end. Order nothing more in "
    "this run and tell the owner; the next message of the owner begins a new run."
)
_REFUSED_FOR = 600.0
"""Seconds for which the health file names the refusal of a start."""
_MENDABLE = frozenset(
    {
        *("bad_base", "bad_file", "bad_key", "bad_other", "bad_request", "bad_text", "bad_title"),
        *("bad_want", "file_limit", "key_conflict", "other_limit"),
        *("repository_check_failed", "repository_checking"),
        *("secret_in_request", "unknown_base"),
    }
)
"""Refusals that another request of the same run can avoid, or the same one a little later; they say
nothing about the next one."""
_COUNTED = frozenset({"clock_unknown", "day_limit", "run_limit"})
"""Refusals that `Desk.health` works out anew, because the owner can change their limits."""
_FOR_ALL = frozenset({"run_not_confirmed_now", "run_check_missing"})
"""Refusals that every run would get now."""


class RequestRefusedError(Exception):
    """A request that is not carried out; `code` is its name."""

    def __init__(self, code: str, message: str) -> None:
        """Name the reason and say it in one sentence."""
        super().__init__(message)
        self.code = code


class Desk:
    """The operations of the socket."""

    def __init__(  # noqa: PLR0913 - the parts of the service, the last one keyword only
        self,
        config: ServiceConfig,
        orders: Orders,
        runs: RunCheck,
        clock: HostClock,
        wake: Callable[[str], None],
        *,
        repositories: Repositories,
        wishes: Callable[[], Wishes] = Wishes,
    ) -> None:
        """Serve requests on `orders`; `wake` tells the loop that an order changed."""
        self._config, self._orders, self._runs = config, orders, runs
        self._clock, self._wake, self._wishes = clock, wake, wishes
        self._repositories = repositories
        self._refusals: dict[str, tuple[str, float]] = {}
        """The last refused start per run, or of every run under "": code and steady time."""

    def handle(self, request: Mapping[str, Any]) -> dict[str, Any]:
        """Carry out one request `{"op": ..., ...}`.

        Raises:
            RequestRefusedError: it is not carried out, and nothing changed.
        """
        members = dict(request)
        operation = self.operations().get(str(members.pop("op", None)))
        if operation is None:
            raise RequestRefusedError("unknown_operation", "This operation does not exist.")
        try:
            inspect.signature(operation).bind(self, **members)
        except TypeError:
            # Also how a caller learns that account, model, effort and environment are not theirs.
            raise _bad_request() from None
        if "_parent" in members:  # the service itself names the order that orders (CA-16)
            raise _bad_request()
        # Here, before any operation, so that no member can be forgotten: each may be stored,
        # logged, sent to a session or shown.
        for member, value in members.items():
            _refuse_secrets(f"The member '{member}'", _texts_in(value))
        if operation is not Desk.start_agent:
            return operation(self, **members)
        try:
            view = operation(self, **members)
        except RequestRefusedError as refusal:
            self._refused_start(members["run"], refusal.code)
            raise
        self._refusals.pop("", None)
        self._refusals.pop(members["run"], None)
        return view

    @staticmethod
    def operations() -> dict[str, Callable[..., dict[str, Any]]]:
        """The operations by the name in a request."""
        return {
            "start_agent": Desk.start_agent,
            "status": Desk.status,
            "list": Desk.listed,
            "send": Desk.send,
            "result": Desk.result,
            "cancel": Desk.cancel,
            "pull_request": Desk.pull_request,
        }

    # ---- what the health file says of new orders ------------------------------------------------

    def _refused_start(self, run: object, code: str) -> None:
        if code in _MENDABLE | _COUNTED or not isinstance(run, str):
            return
        if code == "unknown_repository" and self._config.repository_command:
            return  # every repository can be ordered, so this is no reason for a local agent
        self._refusals["" if code in _FOR_ALL else run] = (code, self._clock.steady())

    def health(self) -> dict[str, Any]:
        """Why no new order would come to a start now, for all runs or for single ones.

        A local agent is only worth refusing while the cloud can take its work (19.4). A refusal
        counts for ten minutes, so that a cause that is over is tried again.
        """
        since = self._clock.steady() - _REFUSED_FOR
        for run, (_, at) in list(self._refusals.items()):
            if at < since:
                self._refusals.pop(run, None)
        codes = {run: code for run, (code, _) in list(self._refusals.items())}
        blocked = codes.pop("", None)
        per_run, per_day = self._most_orders()
        orders = self._orders.all()
        if self._config.starts_paused or self._wishes().starts_paused:
            blocked = "starts_paused"
        elif self._repositories.none():
            blocked = "no_repository"
        elif not self._clock.trusted():
            blocked = "clock_unknown"
        elif per_day and self._ordered_today(orders) >= per_day:
            blocked = "day_limit"
        ordered = Counter(order.run for order in orders)
        full = {run: "run_limit" for run, count in ordered.items() if count >= per_run}
        return {"starts": {"blocked": blocked, "runs": codes | full}}

    # ---- operations ---------------------------------------------------------------------------

    def start_agent(  # noqa: PLR0913 - the members of the request
        self,
        *,
        run: str,
        key: str,
        text: str,
        repository: str,
        base: str,
        want: str,
        title: str,
        files: list[str] | None = None,
        others: list[dict[str, str]] | None = None,
        _parent: str | None = None,
    ) -> dict[str, Any]:
        """Take an order. The same key of the same run gives the same order again."""
        asked = (text, repository, base, want, title, files or [])
        if not all(isinstance(value, str) for value in (run, *asked[:-1])):
            raise _bad_request()
        if not isinstance(asked[-1], list) or not all(isinstance(name, str) for name in asked[-1]):
            raise _bad_request()
        self._check_key(key)
        # Without others the digest is the one of an order that an older service took.
        ordered = [*asked, others] if others else asked
        digest = hashlib.sha256(json.dumps(ordered).encode()).hexdigest()
        for known in self._orders.all():
            if (known.run, known.key) == (run, key):
                return self._again(known, digest)
        self._check_text(text)
        self._check_order(want, title)
        depth = self._depth(_parent)
        if not self._clock.trusted():
            raise RequestRefusedError("clock_unknown", STATES["clock_unknown"].sentence)
        self._check_limits(self._orders.all(), run)
        thread = self._confirm(run)
        until = time.monotonic() + self._repositories.wait
        repository = self._repository(repository, until)
        commit = self._commit(repository, base)
        further = self._others(others or [], repository, until)
        folder = self._orders.new_folder()
        try:
            names = self._copy(asked[-1], folder / "files")
            _refuse_secret_files(folder / "files")
            now = self._clock.now()
            order = Order(
                id=folder.name,
                run=run,
                thread=thread,
                key=key,
                digest=digest,
                title=title,
                text=text,
                want=want,
                repository=repository,
                base=commit,
                files=names,
                others=further,
                depth=depth,
                accepted_at=now,
                changed_at=now,
            )
            twin: list[Order] = []

            def check(orders: list[Order]) -> str | None:
                twin.extend(other for other in orders if (other.run, other.key) == (run, key))
                if twin:
                    return "twin"
                self._check_limits(orders, run)
                return None

            problem = self._orders.add(order, check)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        if problem is not None:
            shutil.rmtree(folder, ignore_errors=True)
            return self._again(twin[0], digest)
        self._wake(order.id)
        paused = self._config.starts_paused or self._wishes().starts_paused
        said = STATES["starts_paused"].sentence if paused else _ACCEPTED
        return self._view(order) | {"sentence": said}

    def status(self, *, order: str) -> dict[str, Any]:
        """Say where an order stands."""
        found = self._get(order)
        return self._view(found) | self._findings(found) | {"text": self._text(found)[-2000:]}

    def listed(self, *, run: str | None = None) -> dict[str, Any]:
        """Name the orders, newest first, all or those of one run; of ended ones the last 200."""
        orders = [order for order in self._orders.all() if run in (None, order.run)][::-1]
        ended = [order.id for order in orders if order.phase is Phase.DONE]
        left_out = set(ended[_LISTED:])
        return {"orders": [self._view(order) for order in orders if order.id not in left_out]}

    def send(  # noqa: PLR0913 - the members of the request
        self,
        *,
        order: str,
        run: str,
        key: str = "",
        text: str = "",
        message: str = "",
        answer: str = "",
    ) -> dict[str, Any]:
        """Store a message for the session, or the owner's word on a message in doubt.

        With `text` the message goes to the same session on the same account, also long after
        its end. With `message` and `answer` (`repeat` or `drop`) the message that status names in
        `detail` is sent again or left.
        """
        if not all(isinstance(value, str) for value in (run, text, message, answer)):
            raise _bad_request()
        found = self._get(order)
        if message or answer:
            if answer not in ("repeat", "drop") or text or key:
                raise _bad_request()
            self._confirm(run)
            if found.state != "message_unclear" or found.detail != message:
                raise RequestRefusedError("not_in_doubt", "This message is not in doubt.")
            changed = self._orders.change(
                order, lambda now: {"answers": {**now.answers, message: answer}}
            )
            self._wake(order)
            return self._view(changed)
        self._check_key(key)
        self._check_text(text)
        if self._sent(found, key, text):
            return self._view(found)
        self._confirm(run)
        woken: list[str] = []

        def add(now: Order) -> dict[str, Any]:
            if now.expired:
                raise _unknown_order()
            if self._sent(now, key, text):
                return {}
            if now.phase is Phase.DONE and now.session is None:
                raise RequestRefusedError("no_session", "This order has no cloud session.")
            if now.phase is not Phase.DONE and now.stop:
                raise RequestRefusedError("stopping", "This order is being stopped.")
            if now.stop == "tools":
                raise RequestRefusedError("platform_tools", STATES["platform_tools"].sentence)
            at = self._clock.now()
            more = {"messages": (*now.messages, FollowUp(text, key, at=at, run=run))}
            if now.phase is not Phase.DONE:
                return more
            woken.append(now.id)
            first = len(now.messages) + 1  # behind the first message, which the launch gave
            begun = {"phase": Phase.WAITING, "state": "waiting_place", "first": first}
            return {**NEW_WORK, **more, **begun, "resumed_at": at}

        changed = self._orders.change(order, add)
        self._wake(order)
        return self._view(changed) | ({"sentence": _ACCEPTED} if woken else {})

    def result(self, *, order: str) -> dict[str, Any]:
        """Hand over what an ended order left."""
        found = self._get(order)
        if found.phase is not Phase.DONE:
            raise RequestRefusedError("not_finished", STATES[found.state].sentence)
        if not found.fetched:
            found = self._orders.change(
                order, lambda now: {"fetched": True} if now.phase is Phase.DONE else {}
            )
        report = self._orders.folder(order) / "report.md"
        return self._view(found) | {
            **self._findings(found),
            "text": self._text(found),
            "commit": found.commit if found.ref else None,
            "unchecked_commit": None if found.ref else found.commit or None,
            "ref": found.ref or None,
            "review": list(found.review),
            "session_links": list(found.session_links),
            "session_files": list(found.session_files),
            "report": str(report) if found.report else None,
        }

    def cancel(self, *, order: str) -> dict[str, Any]:
        """Store the wish to stop; an order that has ended stays as it is."""
        self._get(order)

        changed = self._orders.change(order, self._stopped)
        self._wake(order)
        return self._view(changed)

    def pull_request(self, *, order: str, url: str) -> dict[str, Any]:
        """Note the pull or merge request that the caller made of a result."""
        found = self._get(order)
        if not found.ref:
            raise RequestRefusedError("no_result", "This order has no checked result.")
        if not isinstance(url, str) or not _REQUEST.fullmatch(url):
            raise RequestRefusedError(
                "bad_url", "This is no https address of a pull or merge request."
            )
        return self._view(self._orders.made_request(order, url))

    # ---- wishes from the server -----------------------------------------------------------------

    def stop_wished(self, order: str, moment: float) -> bool:
        """Stop an order as the owner wished at the server; False when its work is over.

        A wish of before the present work, `moment`, meant the work before it.
        """

        def stopped(now: Order) -> dict[str, Any]:
            return self._stopped(now) if moment > max(now.accepted_at, now.resumed_at) else {}

        changed = self._orders.change(order, stopped)
        self._wake(order)
        return bool(changed.owed) or changed.phase is not Phase.DONE

    def word_given(self, order: str, message: str, word: str) -> bool:
        """Take the owner's word on a message; False when the order does not wait for it."""

        def waits(now: Order) -> bool:
            return now.state == "message_unclear" and now.detail == message and not now.owed

        changed = self._orders.change(
            order,
            lambda now: {"answers": {**now.answers, message: word}} if waits(now) else {},
        )
        self._wake(order)
        return bool(changed.owed) or waits(changed)

    def _stopped(self, now: Order) -> dict[str, Any]:
        if now.phase is Phase.DONE or now.stop:
            return {}
        stopped = {"stop": "owner", "stopped_at": self._clock.now(), "state": "stopping"}
        return stopped | {"detail": "", "until": 0.0, "since": 0.0}

    # ---- checks -------------------------------------------------------------------------------

    def _get(self, order: object) -> Order:
        found = self._orders.get(order) if isinstance(order, str) else None
        if found is None:
            raise _unknown_order()
        return found

    def _confirm(self, run: str) -> str:
        """The thread of the run, once the server said that the owner triggered it."""
        try:
            word = self._runs.confirm(run)
        except Exception:
            raise RequestRefusedError(
                "run_not_confirmed_now", "The server cannot confirm the run at the moment."
            ) from None
        if isinstance(word, Refused):
            raise RequestRefusedError(word.code, "The run is not confirmed as the owner's.")
        if word.run != run:
            raise RequestRefusedError("run_mismatch", "The answer is about another run.")
        return word.thread

    def _check_limits(self, orders: list[Order], run: str) -> None:
        per_run, per_day = self._most_orders()
        own = [order for order in orders if order.run == run]
        if len(own) >= per_run:
            first = min(own, key=lambda order: (order.accepted_at, order.id))
            if not first.loop_guarded:  # the owner hears of it once per run
                self._orders.change(first.id, lambda _: {"loop_guarded": True})
                note("run_limit_reached", order=first.id)
            raise RequestRefusedError("run_limit", _RUN_LIMIT.format(per_run))
        if per_day and self._ordered_today(orders) >= per_day:
            raise RequestRefusedError("day_limit", "There are no orders left in these 24 hours.")

    def _most_orders(self) -> tuple[int, int]:
        """The limits per run and per day that hold now; 0 per day is none."""
        limits, wishes = self._config.limits, self._wishes()
        per_day = wishes.orders_per_day or limits.orders_per_day
        return wishes.orders_per_run or limits.orders_per_run, per_day

    def _ordered_today(self, orders: list[Order]) -> int:
        since = self._clock.now() - DAY
        return sum(order.accepted_at > since for order in orders)

    def _depth(self, parent: str | None) -> int:
        depth = 1 if parent is None else self._get(parent).depth + 1
        if depth > self._config.limits.order_max_depth:
            raise RequestRefusedError("depth_limit", "An ordered session cannot order.")
        return depth

    def _check_key(self, key: object) -> None:
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise RequestRefusedError("bad_key", "A key has 1 to 128 visible ASCII characters.")

    def _check_text(self, text: str) -> None:
        most = self._config.limits.order_text_max_bytes
        try:
            size = len(text.encode())
        except UnicodeEncodeError:
            size = 0
        if not text.strip() or "\0" in text or not 0 < size <= most:
            raise RequestRefusedError("bad_text", f"A text has 1 to {most} bytes and no NUL.")

    @staticmethod
    def _check_order(want: str, title: str) -> None:
        if want not in ("report", "branch"):
            raise RequestRefusedError("bad_want", "An order wants a report or a branch.")
        if not title.strip() or len(title) > 120 or title[0] == "-" or not title.isprintable():
            raise RequestRefusedError("bad_title", "A title is one line of 1 to 120 characters.")

    def _again(self, known: Order, digest: str) -> dict[str, Any]:
        if known.digest != digest:
            raise RequestRefusedError("key_conflict", "This key was used for another order.")
        return self._view(known)

    @staticmethod
    def _sent(order: Order, key: str, text: str) -> bool:
        known = next((message for message in order.messages if message.key == key), None)
        if known is not None and known.text != text:
            raise RequestRefusedError("key_conflict", "This key was used for another message.")
        return known is not None

    def _others(self, given: object, main: str, until: float) -> tuple[tuple[str, str], ...]:
        """The further repositories of an order, each with the commit its base names now."""
        if not isinstance(given, list) or not all(isinstance(one, dict) for one in given):
            raise _bad_request()
        if len(given) > _OTHERS_MOST:
            most = f"An order has at most {_OTHERS_MOST} further repositories."
            raise RequestRefusedError("other_limit", most)
        found: dict[str, str] = {}
        for one in given:
            name, base = one.get("repository"), one.get("base")
            if set(one) != {"repository", "base"} or not isinstance(name, str):
                raise _bad_request()
            name = self._repository(name, until)
            if name == main or name in found:
                raise RequestRefusedError("bad_other", "A repository stands twice in the order.")
            found[name] = self._commit(name, base)
        return tuple(found.items())

    def _repository(self, asked: str, until: float) -> str:
        """The name of the repository that a caller means; a search may last until `until`."""
        try:
            return self._repositories.find(asked, until)
        except RepositoryError as error:
            raise RequestRefusedError(error.code, str(error)) from None

    def _commit(self, repository: str, base: object) -> str:
        """The commit that `base` names in a known repository."""
        if not isinstance(base, str) or not _BASE.fullmatch(base):
            raise RequestRefusedError("bad_base", "The base is no branch and no commit.")
        source = self._repositories.known().get(repository)
        if source is None:  # another clone took its place in this moment
            raise _unknown_base()
        return _commit_of(source, base)

    def _copy(self, paths: list[str], folder: Path) -> tuple[str, ...]:
        """Copy the files of an order, because the originals may change before the launch."""
        most = self._config.limits
        limits = InputLimits(most.order_max_files, most.file_max_bytes, most.order_files_max_bytes)
        try:
            return copy_inputs(paths, folder, limits)
        except InputError as error:
            _refuse_secrets("The name of a file", _texts_in(str(error)))
            raise RequestRefusedError(error.code, str(error)) from None

    # ---- answers ------------------------------------------------------------------------------

    def _text(self, order: Order) -> str:
        path = self._orders.folder(order.id) / "text.json"
        return str(json.loads(path.read_bytes())) if path.exists() else ""

    def _findings(self, order: Order) -> dict[str, Any]:
        """What the owner must know beside the state; never the value of a secret."""
        members = ("origin", "path", "kind")
        secrets = [dict(zip(members, place, strict=True)) for place in order.secrets]
        unreported = None
        if order.unreported:
            since = order.unreported_since or None
            age = None if since is None else max(0.0, self._clock.now() - since)
            said = _UNREPORTED if order.phase is Phase.DONE else _MAY_RUN
            said = said.format(order.unreported)
            unreported = {"kind": order.unreported, "since": since, "age": age, "sentence": said}
        return {
            "explanation": order.explanation,
            "secrets": secrets,
            "others": [{"repository": name, "base": base} for name, base in order.others],
            "unreported": unreported,
        }

    @staticmethod
    def _view(order: Order) -> dict[str, Any]:
        state = STATES[order.state]
        session = order.session
        return {
            "order": order.id,
            "run": order.run,
            "fed_by": _fed_by(order),
            "thread": order.thread,
            "title": order.title,
            "state": order.state,
            "run_state": state.run_state,
            "actor": state.actor,
            "sentence": state.sentence,
            "detail": order.detail,
            "until": order.until or None,
            "since": order.since or None,
            "pull_request": order.pull_request or None,
            "dropped": [
                message.key
                for message in order.messages
                if message.dropped and message.key and message.key not in order.in_doubt
            ],
            "in_doubt": list(order.in_doubt),
            "ended": order.phase is Phase.DONE,
            "fetched": order.fetched,
            "account": order.account or None,
            "session_url": f"https://claude.ai/code/{session}" if session else None,
            "accepted_at": order.accepted_at,
            "ended_at": order.ended_at or None,
        }


def _fed_by(order: Order) -> list[str]:
    """The runs whose words the session got; an empty name for one that nobody noted."""
    runs = {order.run} | {message.run for message in order.messages if message.key}
    if order.depth > 1:  # its text comes from the session of another order
        runs.add("")
    return sorted(runs)


def _bad_request() -> RequestRefusedError:
    text = "A member is missing, is not known or has the wrong type."
    return RequestRefusedError("bad_request", text)


def _unknown_base() -> RequestRefusedError:
    return RequestRefusedError("unknown_base", "The repository does not have this base.")


def _unknown_order() -> RequestRefusedError:
    return RequestRefusedError("unknown_order", "There is no such order.")


def _texts_in(value: object) -> Iterator[bytes]:
    """Every text in a member of a request, however deep."""
    if isinstance(value, str):
        yield value.encode(errors="surrogatepass")
    elif isinstance(value, Mapping):
        for name, item in value.items():
            yield from _texts_in(name)
            yield from _texts_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from _texts_in(item)


def _refuse_secrets(place: str, texts: Iterable[bytes]) -> None:
    """Refuse a known form of a secret, by its place and kind and never by its value."""
    for text in texts:
        if kinds := sorted(set(secrets_in(text).values())):
            raise RequestRefusedError(
                "secret_in_request",
                f"{place} holds a secret ({', '.join(kinds)}). Nothing was stored or sent to the "
                "cloud. Take it out and ask again; a cloud session gets no secrets.",
            )


def _refuse_secret_files(folder: Path) -> None:
    """Refuse secrets in the copied files of an order; their paths were a member of it."""
    for path in sorted(folder.rglob("*")):
        name = str(path.relative_to(folder))
        _refuse_secrets("The name of a file", _texts_in(name))
        if path.is_file():
            _refuse_secrets(f"The file '{name}'", [path.read_bytes()])


def _commit_of(source: Path, base: str) -> str:
    """The commit that `base` names in the local repository `source`, now and for good."""
    argv = ["/usr/bin/git", "-c", "core.fsmonitor=false", "rev-parse", "--verify", "--quiet"]
    environment = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_GLOBAL": "/dev/null"}
    folder = source if source.is_dir() else Path("/")
    ended = process.run([*argv, f"{base}^{{commit}}"], environment, folder, timeout=20.0)
    commit = ended.output.decode("ascii", "replace").strip()
    if ended.code != 0 or not _COMMIT.fullmatch(commit):
        raise _unknown_base()
    return commit
