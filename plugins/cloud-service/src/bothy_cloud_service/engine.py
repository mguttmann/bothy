# SPDX-License-Identifier: Apache-2.0
"""The loop: brings every order one step further (docs/spec/28-cloud-agents.md 20.4).

`step` does one step of one order and says when the next one is due; `place` gives free places to
waiting orders. Both take everything from the disk, so a new process goes on where the last one
was cut off. No client runs between two steps, and orders only share a small number of workers:
a slow session costs one worker for one step and is then looked at less often.
"""

from __future__ import annotations

import dataclasses
import re
import threading
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from enum import IntEnum
from pathlib import Path
from typing import Any

from bothy_cloud_service.clientslots import SLOTS
from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.conversation import (
    Conversation,
    Delivery,
    ReadResult,
    Turn,
    TurnReading,
)
from bothy_cloud_service.handover import find_newest, find_result, find_saved
from bothy_cloud_service.hostclock import HostClock
from bothy_cloud_service.journal import failure, note
from bothy_cloud_service.launch import LaunchOrder, LaunchProblem
from bothy_cloud_service.launchtree import REPORT_FILE, is_guarded
from bothy_cloud_service.orders import NEW_WORK, FollowUp, Order, Orders, Phase
from bothy_cloud_service.outbox import MessageState, Outbox
from bothy_cloud_service.platform_tools import PLATFORM_SERVER, PlatformTool, ToolUse
from bothy_cloud_service.ports import (
    Accounts,
    AccountState,
    FreePlaces,
    Grant,
    Hold,
    RefusedResult,
    Wait,
    WorkOrder,
    WorkRepository,
)
from bothy_cloud_service.repositories import Repositories
from bothy_cloud_service.settings import CLOCK_SKEW
from bothy_cloud_service.store import StoreError, write_private
from bothy_cloud_service.wishes import Wishes
from bothy_cloud_service.workrepo import (
    Finding,
    Other,
    SecretFoundError,
    UnusableBaseError,
    WorkRepoError,
)

__all__ = ["ASK_FOR_RESULT", "GO_ON", "RESTORE", "STOP", "WRAP_UP", "Engine"]

FIRST_MESSAGE = (
    "Do the order {id} of the owner. The rules of this folder (CLAUDE.md) say where the order "
    "is and how to hand over its result."
)
WRAP_UP = "The time for this order is nearly over. Commit what you have now, and finish the order."
STOP = (
    "Stop now: the owner ended this order. Cancel a pending wake-up (ScheduleWakeup with `stop: "
    "true`), start nothing more and end your turn."
)
GO_ON = "The usage limit is over. Go on where you stopped, and finish the order."
ASK_FOR_RESULT = (
    "Your turn ended without the result line. Commit your work and finish the order as the rules "
    "of your start folder say, so that the result line is printed."
)
LEFT_RUNNING = (
    "You handed over a result, but this still runs in the background: {ids}. The order stays open "
    "until it ends. If the result does not need it, stop it with TaskStop and end your turn. If it "
    "does, let it run and finish the order again after it."
)
RESTORE = (
    "\n\n(Note of the service for one case only: if this machine said at its start that it was "
    "rebuilt, run `python3 .bothy/order.py restore {commit}` first, from your start folder and as "
    "a command of its own. Else ignore this note.)"
)
_SECRETS_NAMED = 100
_TOOLS_NAMED = 10
_SAID_MAX = 500
_REASON = re.compile(r"[a-z0-9_-]{1,60}")
_WAITING = dict.fromkeys((Hold.LIMIT, Hold.USAGE_UNKNOWN, Hold.RESERVED), "waiting_account")
_RUNNING = {
    Hold.LIMIT: "limit_reached",
    Hold.USAGE_UNKNOWN: "sending",
    Hold.PAID_USAGE_ON: "paid_usage_on",
    Hold.LOGIN_EXPIRED: "login_expired",
}
# These say why a message waits; that the transcript cannot be read either is less important.
_KEPT = (*_RUNNING.values(), "message_unclear", "client_missing")
_TOO_LONG = {
    Phase.PREPARING: "not_prepared",
    Phase.LAUNCHING: "launch_failed",
    Phase.IMPORTING: "import_failed",
}


class _NotNowError(Exception):
    """A step that cannot be done at the moment."""


class _BrokenError(Exception):
    """The stored conversation of an order cannot be read and never will be."""


class _ToolsSeenError(Exception):
    """The session has tools of the provider's server; its order was stopped for that."""


class _Step(IntEnum):
    """What a step costs, the most urgent first."""

    PLACE = 0
    WOKEN = 1
    """Something came for an open session: a message, an answer, a stop."""
    LAUNCH = 2
    """The launch of an order that is ready."""
    LONG = 3
    """Work with git."""
    LOOK = 4
    """A read that is due by the time."""


class Engine:
    """Everything that happens to orders after they were taken."""

    def __init__(  # noqa: PLR0913 - the parts of the service, the last one keyword only
        self,
        config: ServiceConfig,
        orders: Orders,
        accounts: Accounts,
        work: WorkRepository,
        clock: HostClock,
        *,
        repositories: Repositories,
        wishes: Callable[[], Wishes] = Wishes,
    ) -> None:
        """Work on `orders`; every order is due at once."""
        self._config, self._limits = config, config.limits
        self._orders, self._accounts, self._work = orders, accounts, work
        self._clock, self._wishes = clock, wishes
        self._repositories = repositories
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._due: dict[str, float] = {}
        self._busy: dict[str, _Step] = {}
        self._moved: dict[str, float] = {}  # order -> steady time of its last sign of life
        self._again: set[str] = set()
        self._failures: Counter[str] = Counter()
        self._refused: dict[str, tuple[float, int, int]] = {}  # until, sessions then, in a row
        self._not_before: dict[str, float] = {}  # order -> steady time of its next try
        self._tried: dict[str, tuple[Phase, str]] = {}  # last step of each order in this process
        self._overdue: dict[str, float] = {}  # order -> steady time at which its time was over
        self._known: Sequence[AccountState] = ()
        self._conversations: dict[str, Conversation] = {}
        for order in orders.all():
            clock.saw(max(order.changed_at, order.accepted_at))

    # ---- the loop -----------------------------------------------------------------------------

    def wake(self, order: str) -> None:
        """Say that `order` changed: it is looked at as soon as possible."""
        with self._lock:
            self._due[order] = self._due[""] = 0.0
            self._again |= {order, ""}
            self._event.set()

    def run(self, stop: threading.Event, *, beat: float = 5.0) -> None:
        """Work until `stop` is set; steps that are under way are finished first."""
        with (
            ThreadPoolExecutor(self._limits.workers, "step") as workers,
            ThreadPoolExecutor(1, "place") as placing,
        ):
            while not stop.is_set():
                pause = self.dispatch(workers, placing)
                self._event.wait(min(beat, pause))
                self._event.clear()

    def dispatch(self, workers: ThreadPoolExecutor, placing: ThreadPoolExecutor) -> float:
        """Hand out every step that is due and return the seconds until the next one is."""
        now, pause = self._clock.steady(), 3600.0
        before = self._delete_before()
        orders = [order for order in self._orders.all() if not _at_rest(order, before)]
        with self._lock:
            known = dict(self._due)
        steps = [(_Step.PLACE, known.get("", 0.0), "")]
        for order in orders:
            if order.phase is not Phase.WAITING:  # `place` looks after them
                due = known.get(order.id)
                steps.append((_step_of(order.phase, due), due or 0.0, order.id))
        for step, due, name in sorted(steps, key=lambda one: one[:2]):  # then the oldest order
            with self._lock:
                if name in self._busy or not self._room(step):
                    continue  # its end sets the event
                if due > now:
                    pause = min(pause, due - now)
                    continue
                self._busy[name] = step
                self._again.discard(name)
            (workers if name else placing).submit(self._guarded, name)
        return pause

    def _room(self, step: _Step) -> bool:
        """Whether a worker may take one more of these; no kind takes the workers of all."""
        if step is _Step.PLACE:
            return True
        busy, workers = Counter(self._busy.values()), self._limits.workers
        if busy.total() - busy[_Step.PLACE] >= workers:
            return False
        if step is _Step.WOKEN:
            return True
        half = max(1, workers // 2)
        if step is not _Step.LOOK and busy[_Step.LAUNCH] + busy[_Step.LONG] >= half:
            return False
        # A launch is short and its order is ready, so work with git leaves it one of the places.
        return step is _Step.LAUNCH or busy[step] < max(1, half - 1)

    def _guarded(self, name: str) -> None:
        """One step with everything that can go wrong in it."""
        pause: float | None
        try:
            pause = self.step(name) if name else self.place()
            self._failures.pop(name, None)
        except _NotNowError as error:
            pause = self._backoff(name)
            note("not_now", order=name, code=str(error))
        except Exception as error:
            pause = self._backoff(name)
            failure("step_failed", error, order=name)
        conversation = self._conversations.get(name)
        if conversation is not None:
            conversation.forget()  # many sessions sleep between two looks
        with self._lock:
            del self._busy[name]
            wait = 3600.0 if pause is None else pause
            self._due[name] = 0.0 if name in self._again else self._clock.steady() + wait
            self._event.set()

    def _backoff(self, name: str) -> float:
        self._failures[name] += 1
        return self._growing(self._failures[name])

    def _growing(self, times: int) -> float:
        return float(min(self._limits.retry_max, self._limits.retry_min * 2 ** min(times - 1, 20)))

    def health(self) -> dict[str, Any]:
        """What the health file says of the loop: names and numbers only."""
        orders = self._orders.all()
        with self._lock:
            failing = {name or "places": times for name, times in self._failures.items()}
            steps = len(self._busy)
        states, running = self._states(), self._orders.running()
        paused = {state.label for state in states} - self._open_labels() | self._paused_labels()
        places = self._places_left(states, running, paused)
        free = self._free(states, running, paused)
        most = self._wishes().sessions
        return {
            "clock_trusted": self._clock.trusted(),
            "steps_running": steps,
            "failing": failing,
            "orders": dict(Counter(order.state for order in orders)),
            "places_taken": dict(running),
            "places_left": None if most is None else max(0, most - running.total()),
            "accounts": [
                {
                    "label": state.label,
                    "paused": state.label in paused,
                    "hold": state.hold,
                    "places": places[state.label],
                    "free": None if free is None else free.get(state.label, 0),
                    "used_percent": dict(state.used_percent),
                    "resets_at": dict(state.resets_at),
                    "login_expires_at": state.login_expires_at,
                }
                for state in states
            ],
        }

    # ---- places -------------------------------------------------------------------------------

    def place(self) -> float | None:
        """Give places to waiting orders, the oldest first; only one call runs at a time.

        An order whose turn fails is left out for a growing time, so it holds up no other. The
        usage of an account is asked for once in a pass.
        """
        waiting = [order for order in self._orders.all() if order.phase is Phase.WAITING]
        asked: dict[str, Wait | None] = {}  # what `may_send` said, per account
        held: Wait | None = None  # what holds one new session holds all
        for order in sorted(waiting, key=lambda order: not order.stop):
            if self._later(order.id) > 0 and not order.stop:
                continue
            try:
                self._keep_time(order)
                if order.session is None and not order.stop and held is not None:
                    self._hold(order.id, held, _WAITING, "account_blocked")
                else:
                    held = self._place_one(order, asked) or held
                self._failures.pop(order.id, None)
            except _BrokenError:
                self._end(order.id, "records_broken", None)
            except Exception as error:
                self._not_before[order.id] = self._clock.steady() + self._backoff(order.id)
                failure("place_failed", error, order=order.id)
        return self._limits.read_interval if waiting else None

    def _later(self, name: str) -> float:
        """Seconds until the next try for an order that failed; 0 when it may be now."""
        return max(0.0, self._not_before.get(name, 0.0) - self._clock.steady())

    def _place_one(self, order: Order, asked: dict[str, Wait | None]) -> Wait | None:
        """Bring one waiting order on; return what holds every new session."""
        if order.stop:
            self._end(order.id, "stopped", None)
        elif not self._clock.trusted():
            self._state(order.id, "clock_unknown")
        elif order.session is not None:
            self._place_known(order, asked)
        elif self._starts_paused():
            self._state(order.id, "starts_paused")
        else:
            held = self._place_new(order)
            if held is not None:
                self._hold(order.id, held, _WAITING, "account_blocked")
            return held
        return None

    def _place_new(self, order: Order) -> Wait | None:
        running = self._orders.running()
        full = {label for label in self._labels() if not self._has_place(label, running)}
        paused = self._paused_labels()
        if paused and not self._open_labels() - paused:
            return Wait(Hold.RESERVED)
        got = self._accounts.choose(order.id, running, full | paused)
        if isinstance(got, Wait):
            return got
        if got.account in paused:
            return Wait(Hold.RESERVED)
        if not self._has_place(got.account, running):
            return Wait(Hold.NO_PLACE)  # the limit holds whatever the account interface says
        self._take_place(
            order.id,
            Phase.LAUNCHING if order.folder else Phase.PREPARING,
            "launching",
            account=got.account,
            account_id=got.id or self._id_of(got.account),
            login=str(got.login),
            environment=got.environment,
        )
        return None

    def _place_known(self, order: Order, asked: dict[str, Wait | None]) -> None:
        """A place for a session that sleeps; it stays on its account whatever happens there."""
        if not self._has_place(order.account, self._orders.running()):
            self._state(order.id, "waiting_place")
            return
        if order.account not in asked:
            asked[order.account] = self._accounts.may_send(_grant(self._renewed(order)))
        wait = asked[order.account]
        if wait is not None:
            self._hold(order.id, wait, _WAITING, "account_blocked")
            return
        conversation = self._conversation(order)
        conversation.withdraw()  # new work never sends what an ended one left behind
        self._take_place(order.id, Phase.OPEN, "sending")

    def _take_place(self, name: str, phase: Phase, state: str, **more: Any) -> None:
        def take(now: Order) -> dict[str, Any]:
            if now.stop:
                return {}
            fresh = {"phase": phase, "state": state, "detail": "", "until": 0.0}
            return fresh | {"started_at": self._clock.now()} | more

        order = self._orders.change(name, take)
        if order.phase is phase:
            note("place_taken", order=name, phase=order.phase, state=order.state)
        self.wake(name)

    def _states(self) -> Sequence[AccountState]:
        """The accounts, as last known when the interface fails: that must not stop the loop."""
        try:
            self._known = self._accounts.state()
        except Exception as error:
            failure("accounts_failed", error)
        return self._known

    def _labels(self) -> set[str]:
        states = {state.label for state in self._states()}
        return states | {order.account for order in self._orders.all() if order.holds_place}

    def _open_labels(self) -> set[str]:
        return {state.label for state in self._states() if state.cloud_enabled and not state.paused}

    def _paused_labels(self) -> set[str]:
        """The accounts that the owner paused at the server."""
        paused = self._wishes().paused_accounts
        return {state.label for state in self._states() if state.id in paused} if paused else set()

    def _starts_paused(self) -> bool:
        return self._config.starts_paused or self._wishes().starts_paused

    def _id_of(self, label: str) -> str:
        return next((state.id for state in self._states() if state.label == label), "")

    def _has_place(self, account: str, running: Counter[str]) -> bool:
        most = self._wishes().sessions
        if most is not None and running.total() >= most:
            return False
        return running[account] < self._places(account, running)

    def _places(self, account: str, running: Counter[str]) -> int:
        """How many sessions the account may have now, without a limit over all accounts."""
        own = {state.label: state.places for state in self._states()}.get(account)
        most = self._wishes().places_per_account
        places = most or self._limits.places_per_account
        if own is not None:
            places = own if most is None else min(own, most)
        until, sessions, _ = self._refused.get(account, (0.0, 0, 0))
        if self._clock.steady() < until:
            return min(places, sessions)  # the cloud had no room for one more
        return places

    def _places_left(
        self, states: Sequence[AccountState], running: Counter[str], paused: Collection[str]
    ) -> dict[str, int]:
        """The places per account, so that all free ones together keep the limit over all."""
        most = self._wishes().sessions
        places = {state.label: self._places(state.label, running) for state in states}
        if most is None:
            return places
        left = max(0, most - running.total())
        for state in states:
            if state.label in paused or state.hold not in (None, Hold.USAGE_UNKNOWN):
                continue  # it takes nothing now, so what is left goes to the others
            free = min(left, max(0, places[state.label] - running[state.label]))
            places[state.label] = min(places[state.label], running[state.label] + free)
            left -= free
        return places

    def _free(
        self, states: Sequence[AccountState], running: Counter[str], paused: Collection[str]
    ) -> dict[str, int] | None:
        """How many more sessions each account would get now, None when the provider cannot say."""
        if not isinstance(self._accounts, FreePlaces):
            return None
        places = {
            state.label: 0 if state.label in paused else self._places(state.label, running)
            for state in states
        }
        try:
            free = dict(self._accounts.free(running, places))
        except Exception as error:
            failure("accounts_failed", error)
            return None
        most = self._wishes().sessions
        left = sum(free.values()) if most is None else max(0, most - running.total())
        for label, count in free.items():
            free[label] = min(count, left)
            left -= free[label]
        return free

    # ---- steps --------------------------------------------------------------------------------

    def step(self, name: str) -> float | None:
        """Bring one order that holds a place, or has just ended, one step further.

        Returns:
            Seconds until the next step is due, None when nothing is to be done.
        """
        order = self._orders.get(name)
        if order is None or order.phase is Phase.WAITING:
            return None
        steps = {
            Phase.PREPARING: self._prepare,
            Phase.LAUNCHING: self._launch,
            Phase.OPEN: self._follow,
            Phase.IMPORTING: self._import,
            Phase.DONE: self._tidy,
        }
        order, over = self._keep_time(order)
        if over is not None:
            pause = self._end(name, over[0], None, detail=over[1])
        else:
            if order.holds_place:
                self._tried[name] = (order.phase, order.stop)
            try:
                pause = steps[order.phase](order)
            except _BrokenError:
                pause = self._end(name, "records_broken", None)
            except _ToolsSeenError:
                pause = 0.0
            except WorkRepoError as error:
                # Tried again until the time of the step is over; the owner then reads this.
                if order.phase in (Phase.PREPARING, Phase.IMPORTING):
                    said = str(error)[:_SAID_MAX]
                    self._orders.change(name, lambda _: {"explanation": said})
                raise
        after = self._orders.get(name)
        if after is not None and (after.phase, after.state) != (order.phase, order.state):
            note("order", order=name, phase=after.phase, state=after.state, code=_code(after))
        return pause

    def _prepare(self, order: Order) -> float | None:
        if order.stop:
            return self._end(order.id, "stopped", None)
        files = self._orders.folder(order.id) / "files"
        known = self._repositories.known()
        source = known.get(order.repository)
        try:
            others = tuple(
                Other(name, str(known.get(name) or ""), commit) for name, commit in order.others
            )
            if source is None or not all(other.source for other in others):
                raise ValueError("the repository is no longer known")
            prepared = self._work.prepare(
                WorkOrder(order.id, order.text, str(source), others),
                order.base,
                {name: files / name for name in order.files},
            )
        except ValueError as error:
            failure("not_prepared", error, order=order.id)
            named = {SecretFoundError: "secret_in_order", UnusableBaseError: "unusable_base"}
            code = named.get(type(error), "unusable")
            said = str(error) if type(error) in named else ""  # any other text may show a value
            return self._end(order.id, "not_prepared", None, detail=code, explanation=said)
        if not is_guarded(prepared.folder):
            return self._end(order.id, "not_prepared", None, detail="unguarded_folder")
        self._work.publish(prepared)
        folder, secrets = str(prepared.folder), _places("base", prepared.secrets)
        ready = {"phase": Phase.LAUNCHING, "folder": folder, "secrets": secrets, "explanation": ""}
        self._orders.change(order.id, lambda _: ready)
        return 0.0

    def _launch(self, order: Order) -> float | None:
        conversation = self._conversation(order)
        if conversation.session is not None:  # a crash came after the launch
            return self._opened(order.id, conversation.session)
        if order.launched_at > self._clock.now() + CLOCK_SKEW:  # the clock was wrong then
            now = self._clock.now()
            order = self._orders.change(order.id, lambda _: {"launched_at": now})
        if order.launched_at:
            # A crash came during the launch. Its client may still be at work until its alarm.
            limit = conversation.settings.launch_timeout + conversation.settings.kill_grace
            left = order.launched_at + limit - self._clock.now()
            if left > 0:
                return left
        if order.stop or order.attempts >= self._limits.launch_attempts:
            detail = order.detail or ("session_may_exist" if order.attempts else "")
            return self._end(order.id, "launch_failed", None, detail=detail)
        held = self._starts_paused() or order.account_id in self._wishes().paused_accounts
        wait = None if held else self._accounts.may_send(_grant(self._renewed(order)))
        if held or wait is not None:
            # The place goes back, so an account that is held does not keep others waiting.
            self._back_to_waiting(order.id, self._limits.retry_min)
            return None
        return self._start_client(order, conversation)

    def _start_client(self, order: Order, conversation: Conversation) -> float | None:
        """Start the client that creates the session, and say what became of it."""
        if not is_guarded(Path(order.folder)):
            # Made by another version of the service. `_prepare` ends an order that never gets one.
            self._orders.change(order.id, lambda _: {"phase": Phase.PREPARING, "folder": ""})
            return 0.0
        started = LaunchOrder(
            text=FIRST_MESSAGE.format(id=order.id),
            title=order.title,
            model=self._config.model,
            effort=self._config.effort,
            environment=order.environment,
            permission_mode=self._config.permission_mode,
        )
        with SLOTS.client(urgent=True):
            now = self._clock.now()
            order = self._orders.change(
                order.id,
                lambda o: (
                    {}
                    if o.stop
                    else {"attempts": o.attempts + 1, "launched_at": now, "started_at": now}
                ),
            )
            if order.stop:
                return 0.0  # it came during the wait
            note("launch", order=order.id, attempt=order.attempts)
            got = conversation.launch(started, Path(order.folder), repeat=True)
        if got.left is not None:
            note("client_left", order=order.id)
        if got.session is not None:
            self._refused.pop(order.account, None)
            return self._opened(order.id, got.session)
        code = str(got.problem)
        note("launch_problem", order=order.id, code=code)
        if got.problem in (LaunchProblem.NO_PLACE, LaunchProblem.LIMIT):
            running = self._orders.running()[order.account] - 1
            if got.problem is LaunchProblem.LIMIT:
                self._tell_limit(order)
                running = 0  # the end of another session gives no new usage
            times = self._refused.get(order.account, (0.0, 0, 0))[2] + 1
            until = self._clock.steady() + self._growing(times)
            self._refused[order.account] = (until, running, times)
            self._back_to_waiting(order.id, 0.0, attempts=order.attempts - 1)
            return None
        write_private(self._orders.folder(order.id) / "screen.json", got.screen)
        if got.problem is LaunchProblem.UNKNOWN_DIALOG:
            return self._end(order.id, "unknown_dialog", None)
        self._orders.change(order.id, lambda _: {"launched_at": 0.0, "detail": code})
        return self._growing(order.attempts)

    def _opened(self, name: str, session: str) -> float:
        opened = {"phase": Phase.OPEN, "session": session, "launched_at": 0.0, "detail": ""}
        self._orders.change(
            name, lambda o: opened | ({} if o.stop else {"state": "starting"}) | {"folder": ""}
        )
        return 0.0

    def _back_to_waiting(self, name: str, pause: float, **more: Any) -> None:
        back = {"phase": Phase.WAITING, "state": "waiting_place", "launched_at": 0.0}
        self._conversations.pop(name, None)  # another account may be chosen
        self._orders.change(name, lambda _: back | more)
        self._accounts.release(name)
        with self._lock:
            self._due[""] = self._clock.steady() + pause
            self._event.set()

    def _follow(self, order: Order) -> float | None:
        conversation = self._conversation(order)
        conversation.own = _own(order)  # the first look judges the turn as well
        self._check_tools(order, conversation)  # what a step that failed had read
        due = self._time_up(order)
        if due:
            pause = self._look(order, conversation, due)
            if pause is not None:
                return pause
            order = self._orders.get(order.id) or order
        if order.stop_marked != bool(order.stop):
            self._mark(order)
        if order.stop and not order.stop_sent:
            self._try_renew(order)
            left = conversation.withdraw(wait=True)
            if left > 0:
                return left  # the client of a message that is under way may still deliver it
            order = self._send_stop(order, conversation)
        return self._send_and_read(order, conversation)

    def _send_and_read(self, order: Order, conversation: Conversation) -> float | None:
        """Send what is open, unless the session is done without it; then see where it stands."""
        for follow_up in order.messages[len(conversation.messages) - 1 :]:
            conversation.queue(follow_up.text, dropped=follow_up.dropped)
        conversation.own = _own(order)
        pause = self._look_before_sending(order, conversation)
        if pause is not None:
            return pause
        sending = conversation.open_messages
        waits = self._deliver(order, conversation)
        read = self._read(order, conversation)
        if read.new or sending:
            self._moved[order.id] = self._clock.steady()
        turn = conversation.turn()
        if turn.text:
            write_private(self._orders.folder(order.id) / "text.json", turn.text)
        self._check_tools(order, conversation)
        if order.stop:
            return self._stopping(order, conversation, read.new, turn)
        if not read.complete:
            self._state(order.id, "unreadable", keep=waits)
            raise _NotNowError("unreadable")
        if waits is None:
            return self._working(order, conversation, turn)
        order = self._orders.get(order.id) or order
        if order.limited_at:
            return waits  # the look before the next try sees a session that is done
        return min(self._interval(order.id), max(1.0, waits), self._time_left(order))

    def _look_before_sending(self, order: Order, conversation: Conversation) -> float | None:
        """Read the session before a message whose sense or note depends on where it stands.

        A message of the service itself has no sense any more once the session is done. The account
        may hold it for days, so the order goes on without it. The stop needs no such look: it goes
        out at once, and `_stopping` judges the turn in the same way when it cannot.

        Returns:
            Seconds until the next step when nothing is to be sent now, else None.
        """
        renews = order.unpublished and not order.stop  # it had ended, and its machine may be new
        goes_on = conversation.waiting(GO_ON)
        own = conversation.only_own_waiting and not order.stop
        if not renews and not goes_on and not own:
            return None
        complete = self._read(order, conversation).complete
        self._check_tools(order, conversation)
        if not complete:
            if not renews and not goes_on:
                return None
            self._state(order.id, "unreadable")
            raise _NotNowError("unreadable")
        if goes_on and not conversation.turn().limited:
            conversation.take_back(GO_ON)  # the session went on by itself
        if renews:
            self._work.renew(order.id)
            self._orders.change(order.id, lambda _: {"unpublished": False})
        turn = conversation.turn()
        if own and turn.state is Turn.SETTLING:
            self._state(order.id, "settling")
            return self._next_read(order.id, turn)
        if own and self._goes_without_own(order, conversation, turn):
            return self._working(order, conversation, turn)
        return None

    def _goes_without_own(
        self, order: Order, conversation: Conversation, turn: TurnReading
    ) -> bool:
        """Whether the turn is over and no message of the service is needed any more.

        Only the question for the result line is needed after the end, as long as there is none.
        """
        return _is_over(turn) and not (
            conversation.waiting(ASK_FOR_RESULT)
            and self._time_up(order) != "stop"
            and find_result(conversation.entries_since(order.first), order.id) is None
        )

    def _check_tools(self, order: Order, conversation: Conversation) -> None:
        """Stop an order whose session has tools of the provider's server.

        With them it could start other sessions, so nothing but the stop is sent to it any more. A
        session whose turn is over gets not even that. A stop of the owner stays his.

        Raises:
            _ToolsSeenError: the stop is stored now, and the next step carries it out.
        """
        if order.stop and order.explanation:
            return  # said before
        tools = conversation.platform_tools()
        if not tools:
            return
        begins = {"stopped_at": self._clock.now(), "detail": "", "until": 0.0, "since": 0.0}

        def stop(o: Order) -> dict[str, Any]:
            said = {"explanation": _tools_named(tools)}
            if o.stop == "owner":
                return said
            return said | {"stop": "tools", "state": "platform_tools"} | ({} if o.stop else begins)

        stopped = self._orders.change(order.id, stop)
        note("platform_tools", order=order.id, code=min(tool.use for tool in tools))
        if order.stop:
            return
        closed = conversation.withdraw(wait=True) <= 0  # else a client may still deliver one
        if closed and conversation.turn().state in (Turn.SETTLING, Turn.ENDED):
            self._mark(stopped)  # the message would wake it, and the mark holds it as well
            self._end(order.id, "platform_tools", None)
        raise _ToolsSeenError

    def _working(self, order: Order, conversation: Conversation, turn: TurnReading) -> float | None:
        """Every message arrived: see how far the session is."""
        if turn.limited:
            return self._at_limit(order, conversation, turn.limited_since)
        if turn.waits_for is None or self._clock.trusted():  # its silence is a time as well
            order = self._unreported(order, turn)
        if _is_over(turn):
            return self._ended(order, conversation)
        if turn.left and not order.told_left and self._tell_left(order, conversation, turn.left):
            return 0.0
        now = self._clock.now()
        order = self._orders.change(order.id, lambda o: _limit_ends(o, now))
        self._show(order.id, conversation, turn)
        return min(self._next_read(order.id, turn), self._time_left(order))

    def _tell_left(self, order: Order, conversation: Conversation, left: Sequence[str]) -> bool:
        """Tell the session once what it left running behind its result, if there is a result.

        Whether the result needs that work is known to the session alone, so nothing is read as
        ended here: a command that hangs would hold the order for `cloud.command_silence`.
        """
        if find_result(conversation.entries_since(order.first), order.id) is None:
            return False
        if self._accounts.may_send(_grant(self._renewed(order))) is not None:
            return False  # by the time it could go out, the work may be long over
        more = FollowUp(LEFT_RUNNING.format(ids=", ".join(left)))

        def tell(o: Order) -> dict[str, Any]:
            return {} if o.stop else {"told_left": True, "messages": (*o.messages, more)}

        return self._orders.change(order.id, tell).told_left

    def _unreported(self, order: Order, turn: TurnReading) -> Order:
        """Keep for which background work nobody knows what became of it; a late report ends that.

        A turn that works names only the work it waits for, so it says nothing about the other.
        """
        task = turn.waits_for
        if turn.limited or (task is not None and turn.state is not Turn.ENDED and not order.stop):
            return order
        kept = {
            "unreported": task.kind if task else "",
            "unreported_since": (task.since if task else None) or 0.0,
        }
        return self._orders.change(order.id, lambda _: kept)

    def _next_read(self, name: str, turn: TurnReading) -> float:
        """Seconds until the next read; sooner when that one can prove the end of the turn."""
        interval = self._interval(name)
        return min(interval, max(1.0, turn.wait)) if turn.state is Turn.SETTLING else interval

    def _interval(self, name: str) -> float:
        """Seconds between two reads of a session that works.

        It grows with the number of open sessions, so that all of them together cost the same, and
        for a session without anything new for a long time.
        """
        limits, now = self._limits, self._clock.steady()
        sessions = sum(order.phase is Phase.OPEN for order in self._orders.all())
        quiet = (now - self._moved.setdefault(name, now)) / 10
        return max(
            limits.read_interval,
            sessions * 60 / limits.reads_per_minute,
            min(limits.read_interval_longest, quiet),
        )

    def _show(self, name: str, conversation: Conversation, turn: TurnReading) -> None:
        """The state of a session that is at work."""
        task = turn.waits_for
        if turn.state is Turn.SETTLING:
            self._state(name, "settling")
        elif (task and not task.given_up) and (
            turn.state is Turn.ENDED
            or task.age is None
            or task.age >= self._limits.agent_silent_after
        ):
            # An ended turn does not end the order here: the work may still run and report.
            self._state(name, "waiting_agent", detail=task.kind, since=task.since or 0.0)
        elif any(entry.get("type") == "assistant" for entry in conversation.entries):
            self._state(name, "working")
        else:
            self._state(name, "starting")

    def _at_limit(self, order: Order, conversation: Conversation, since: float | None) -> float:
        """The turn stopped at a usage limit: wait for the reset, then say once to go on."""
        had, now = len(conversation.messages) - 1, self._clock.now()
        # The limit may have come while the service was down; that time does not count either.
        began = min(now, max(since or now, order.started_at))
        first = not order.limited_at
        order = self._orders.change(order.id, lambda o: {} if o.stop else _limit_begins(o, began))
        if first:
            self._tell_limit(order)
        wait = self._accounts.may_send(_grant(self._renewed(order)))
        if wait is None:
            # The usage may have been read before the session met the limit, or not show it.
            least = max(self._limits.retry_max, self._limits.usage_max_age)
            ready = order.limited_at + least * min(4, 2 ** max(0, order.limits - 1))
            now = self._clock.now()
            if now >= ready:

                def go_on(o: Order) -> dict[str, Any]:
                    if o.stop:
                        return {}
                    more = () if len(o.messages) > had else (FollowUp(GO_ON),)
                    shown = {"state": "sending", "detail": "", "until": 0.0}
                    return shown | {"messages": (*o.messages, *more)} | _limit_ends(o, now)

                self._orders.change(order.id, go_on)
                return 0.0
            wait = Wait(Hold.LIMIT, ready)
        return self._held(order, wait, limited=True)

    def _tell_limit(self, order: Order) -> None:
        """Tell the accounts of a refusal; the order waits for its reset even when that fails."""
        try:
            self._accounts.limited(_grant(self._renewed(order)))
        except Exception as error:
            failure("limit_not_told", error, order=order.id)

    def _held(self, order: Order, wait: Wait, *, limited: bool = False) -> float:
        """The account holds an open order. The time until the reset is not time of the work."""
        now = self._clock.now()
        limited = limited or wait.hold is Hold.LIMIT
        reset = wait.hold in (Hold.LIMIT, Hold.USAGE_UNKNOWN)

        def change(o: Order) -> dict[str, Any]:
            if o.stop:
                return {}
            paused = limited or bool(o.limited_at and reset)
            state = "limit_reached" if paused and reset else _RUNNING.get(wait.hold, "sending")
            until = wait.until or (o.until if paused else 0.0)
            shown = {"state": state, "detail": wait.hold.value, "until": until, "since": 0.0}
            return shown | (_limit_begins(o, now) if paused else _limit_ends(o, now))

        until = self._orders.change(order.id, change).until
        if wait.hold is Hold.USAGE_UNKNOWN:
            return max(self._limits.retry_min, self._limits.read_interval)
        pause = until - now if until else self._limits.retry_max
        return min(self._limits.retry_max, max(self._limits.read_interval, pause))

    def _keep_time(self, order: Order) -> tuple[Order, tuple[str, str] | None]:
        """Hold the time limits of an order that has a place, before anything else can fail.

        A time that a wrong clock wrote is pulled back first, also while the order still waits.

        Nothing ends for its time alone: after an outage the work may be long done. So a step
        gets a try in this process first, and an open session is read first (`_look`).

        Returns:
            The order as it is now, and state and reason when it has to end at once.
        """
        now = self._clock.now()
        if order.phase is Phase.DONE or not self._clock.trusted():
            return order, None
        names = ("accepted_at", "resumed_at", "started_at", "phase_at", "stopped_at", "limited_at")
        wrong = {name: now for name in names if getattr(order, name) > now + CLOCK_SKEW}
        if wrong:  # the clock was wrong when this was written
            order = self._orders.change(order.id, lambda _: wrong)
        if not order.holds_place:
            return order, None
        if order.stop or order.limited_at or order.phase is not Phase.OPEN:
            return order, self._over(order, now)
        if self._time_up(order) == "stop":
            self._overdue.setdefault(order.id, self._clock.steady())
        else:
            self._overdue.pop(order.id, None)
        return order, None

    def _time_up(self, order: Order) -> str:
        """What is due by the time of the work: `stop`, `wrap_up` or nothing."""
        if order.stop or order.limited_at or not self._clock.trusted():
            return ""
        spent = self._clock.now() - order.started_at
        if spent >= self._limits.order_stop_after:
            return "stop"
        return (
            "wrap_up" if spent >= self._limits.order_wrap_up_after and not order.wrapped_up else ""
        )

    def _stop_for_time(self, order: Order) -> Order:
        stop = {"stop": "time", "stopped_at": self._clock.now(), "state": "out_of_time"}
        return self._orders.change(order.id, lambda o: {} if o.stop else stop)

    def _look(self, order: Order, conversation: Conversation, due: str) -> float | None:
        """A limit of time is reached: read the session, and only then decide.

        Returns:
            Seconds until the next step when the turn is over or stopped at a usage limit; None
            when the session still works and was told to finish, or shall be stopped now.
        """
        try:
            complete = self._read(order, conversation).complete
            conversation.find_sent()  # one that arrived holds the turn no longer
        except Exception:
            if not self._blind_for_long(order, conversation):
                raise
            complete = False
        self._check_tools(order, conversation)
        turn = conversation.turn()
        settling = turn.state is Turn.SETTLING
        if (not complete or settling) and self._blind_for_long(order, conversation):
            self._stop_for_time(order)
            return None
        if not complete:
            if due == "wrap_up":
                return None  # the message can wait for the next look
            self._state(order.id, "unreadable", keep=0.0)
            raise _NotNowError("unreadable")
        if settling:
            self._state(order.id, "settling")
            return self._next_read(order.id, turn)
        if turn.state is Turn.ENDED:
            order = self._unreported(order, turn)
        had = len(conversation.messages) - 1
        if turn.state is Turn.ENDED and _new_work(order, had) is not None:
            return self._end(order.id, "finished", had)  # the new message is work of its own
        told = conversation.open_messages or len(order.messages) > had
        # A limit that something was already said to is over; its wait counts only once.
        if self._goes_without_own(order, conversation, turn) or (turn.limited and not told):
            return self._working(order, conversation, turn)
        if due == "stop":
            self._stop_for_time(order)
        else:
            more = FollowUp(WRAP_UP)
            self._orders.change(
                order.id,
                lambda o: {} if o.stop else {"wrapped_up": True, "messages": (*o.messages, more)},
            )
        return None

    def _blind_for_long(self, order: Order, conversation: Conversation | None) -> bool:
        """Whether the time has been over for too long without a look that decides.

        A session that looked ended gets twice the time, because one more read may prove it.
        """
        since = self._overdue.get(order.id)
        turn = conversation.turn().state if conversation is not None else Turn.NOT_SEEN
        looked_over = turn in (Turn.SETTLING, Turn.ENDED)
        most = self._limits.stop_longest * (2 if looked_over else 1)
        return since is not None and self._clock.steady() - since >= most

    def _over(self, order: Order, now: float) -> tuple[str, str] | None:
        """State and reason when a stop, a wait for a reset or a short step took too long."""
        limits = self._limits
        if order.stop:
            over = now - order.stopped_at >= limits.stop_longest
            what = "stopped", "stop_ignored" if order.stop_sent else "stop_not_sent"
        elif order.limited_at:
            over = order.limited + now - order.limited_at >= limits.limit_wait_longest
            what = "limit_too_long", "limit"
        else:
            over = now - order.phase_at >= limits.order_stop_after
            what = _TOO_LONG[order.phase], f"{order.phase}_time"
        tried = self._tried.get(order.id) == (order.phase, order.stop)
        return what if over and tried else None

    def _time_left(self, order: Order) -> float:
        end = self._limits.order_stop_after
        if not order.wrapped_up:
            end = self._limits.order_wrap_up_after
        return max(1.0, order.started_at + end - self._clock.now())

    def _send_stop(self, order: Order, conversation: Conversation) -> Order:
        """Put the stop behind what the conversation has; nothing else is sent any more."""
        now = self._clock.now()

        def change(o: Order) -> dict[str, Any]:
            left = _left_behind(o, conversation)
            messages = (*left["messages"], FollowUp(STOP))
            return left | {"messages": messages, "stop_sent": True, "quiet_since": now}

        return self._orders.change(order.id, change)

    def _mark(self, order: Order) -> None:
        """Set or lift the stop mark in the work repository; a failure never delays a message."""
        stopped = bool(order.stop)
        try:
            self._work.set_stop(order.id, stopped=stopped)
        except Exception as error:
            failure("stop_mark_failed", error, order=order.id)
            if not stopped:  # a session that still sees the mark would refuse to work
                raise
            return
        self._orders.change(order.id, lambda _: {"stop_marked": stopped})

    def _deliver(self, order: Order, conversation: Conversation) -> float | None:
        """Send what is open, as far as possible now; None once everything arrived."""
        while conversation.open_messages:
            if later := self._later(order.id):
                return later
            wait = self._accounts.may_send(_grant(self._renewed(order)))
            if wait is not None:
                if conversation.find_sent():
                    continue  # it arrived before the account was held
                return self._held(order, wait)
            now = self._clock.now()
            latest = self._orders.change(order.id, lambda o, at=now: _limit_ends(o, at))  # type: ignore[misc]
            if latest.stop and not order.stop:
                return 1.0  # the next step withdraws what is open
            newest = None if order.stop else find_newest(conversation.entries, order.id)
            got = conversation.deliver(RESTORE.format(commit=newest.commit) if newest else "")
            note("deliver", order=order.id, code=got.kind)
            if got.kind is Delivery.NOT_STARTED:
                return self._not_started(order.id, got.retry_after, got.detail)
            self._orders.change(order.id, lambda _: {"unstarted": 0})
            if got.kind is Delivery.TAKEN:
                continue
            unclear = got.message.id if got.message and got.kind is Delivery.UNCLEAR else ""
            if unclear and self._settled(order, conversation, unclear):
                continue
            self._state(order.id, "message_unclear" if unclear else "sending", detail=unclear)
            return max(1.0, got.retry_after or self._limits.retry_min)
        return None

    def _not_started(self, name: str, least: float, reason: str) -> float:
        """No client ran: try again with growing pauses, and tell the owner after some tries."""
        times = self._orders.change(name, lambda o: {"unstarted": o.unstarted + 1}).unstarted
        pause = max(least, self._growing(times))
        if times >= self._limits.send_start_attempts:
            self._state(name, "client_missing", detail=_reason_of(reason))
            pause = max(least, self._limits.retry_max)
        else:
            self._state(name, "sending")
        self._not_before[name] = self._clock.steady() + pause
        return pause

    def _settled(self, order: Order, conversation: Conversation, message: str) -> bool:
        """Follow the owner's word on a message in doubt, if there is one."""
        word = (self._orders.get(order.id) or order).answers.get(message)
        if word is None:
            if order.stop:
                conversation.withdraw()  # it is the stop itself
            return bool(order.stop)
        conversation.resolve(message, arrived=word != "repeat")
        # A further doubt needs a new word.
        self._orders.change(
            order.id, lambda o: {"answers": {k: v for k, v in o.answers.items() if k != message}}
        )
        return True

    def _stopping(
        self, order: Order, conversation: Conversation, new: int, turn: TurnReading
    ) -> float | None:
        """Wait until the session is seen idle, or nothing new came for `stop_quiet`."""
        now = self._clock.now()
        self._unreported(order, turn)
        if turn.state is Turn.ENDED or turn.limited:
            return self._end(order.id, "stopped", None)
        if new or order.quiet_since > now + CLOCK_SKEW:
            self._orders.change(order.id, lambda _: {"quiet_since": now})
        elif now - order.quiet_since >= self._limits.stop_quiet:
            return self._end(order.id, "stopped", None, detail="not_seen_idle")
        return self._next_read(order.id, turn)

    def _ended(self, order: Order, conversation: Conversation) -> float | None:
        """The turn is over: import the named commit, or ask once for the result line."""
        conversation.take_back_own()
        now = self._clock.now()
        self._orders.change(  # an own message may have waited for a reset
            order.id,
            lambda o: _limit_ends(o, now) | {"detail": "", "until": 0.0} if o.limited_at else {},
        )
        had = len(conversation.messages) - 1
        result = find_result(conversation.entries_since(order.first), order.id)
        may_ask = self._time_up(order) != "stop"  # it would be a further turn over time

        def go_on(now: Order) -> dict[str, Any]:
            if now.stop or _new_work(now, had) is not None:
                return {}  # something came in while the transcript was read
            if result is not None:
                named = {"commit": result.commit, "tree": result.tree}
                return {"phase": Phase.IMPORTING, "state": "importing"} | named
            if not now.asked and may_ask:
                known = _without_own(now, had)
                return {"asked": True, "messages": (*known, FollowUp(ASK_FOR_RESULT))}
            return {}

        after = self._orders.change(order.id, go_on)
        waits = after.stop or _new_work(after, had) is not None or after.asked != order.asked
        if after.phase is Phase.OPEN and not waits:
            return self._end(order.id, "finished_without_marker", had)
        return 0.0

    def _import(self, order: Order) -> float | None:
        if order.stop:
            return self._end(order.id, "stopped", None)
        had = len(self._conversation(order).messages) - 1
        got = self._work.import_result(order.id, order.commit, order.tree)
        if order.explanation:  # of an earlier try
            self._orders.change(order.id, lambda _: {"explanation": ""})
        if isinstance(got, RefusedResult):
            code, said = _named(got.reason), got.detail
            return self._end(order.id, "result_refused", had, detail=code, explanation=said)
        try:
            report = self._work.read_file(order.commit, REPORT_FILE, self._limits.report_max_bytes)
        except ValueError:
            return self._end(order.id, "result_refused", had, detail="report_too_large")
        if report is None and order.want == "report":
            return self._end(order.id, "result_refused", had, detail="report_missing")
        if report is not None:
            path = self._orders.folder(order.id) / "report.md"
            path.touch(mode=0o600)
            path.write_bytes(report)
        known = tuple(place for place in order.secrets if place[0] == "base")
        left = {"ref": got.ref, "review": got.review, "report": report is not None}
        left |= {"session_links": got.session_links, "session_files": got.session_files}
        left |= {"secrets": known + _places("result", got.known_secrets)}
        return self._end(order.id, "finished", had, **left)

    def _end(self, name: str, state: str, had: int | None, **more: Any) -> float | None:
        """End the work, or go on at once with a follow-up that came in meanwhile.

        Args:
            name: ID of the order.
            state: its state from now on, unless a stop was asked for.
            had: number of follow-ups that the conversation has; None ends in any case, and
                whatever was not sent yet is never sent.
            more: further members of the order.
        """
        conversation = self._conversations.get(name)
        outbox = self._closed_outbox(name)
        known = self._orders.get(name)
        named = ""
        if conversation is not None and known is not None and not known.commit:
            try:
                named = "" if known.stop == "owner" else _handed_over(conversation, known)
            except (OSError, StoreError) as error:  # it must not keep the order from its end
                failure("records_broken", error, order=name)
                state, had, more = "records_broken", None, {}

        def end(now: Order) -> dict[str, Any]:
            new = None if had is None else _new_work(now, had)
            if now.session is not None and not now.stop and had is not None and new is not None:
                return {
                    **NEW_WORK,
                    "phase": Phase.OPEN,
                    "state": "sending",
                    "started_at": self._clock.now(),
                    "messages": _without_own(now, had),
                    "first": new + 1,
                    # A stop from before this message meant the work before it.
                    "resumed_at": max(now.resumed_at, now.messages[new].at),
                }
            ends = {"": state, "owner": "stopped", "time": "out_of_time"}
            ends |= {"tools": "platform_tools"}
            over = {"phase": Phase.DONE, "state": ends[now.stop], "ended_at": self._clock.now()}
            over |= {"detail": "", "until": 0.0, "launched_at": 0.0, "limited_at": 0.0}
            return over | {"commit": now.commit or named} | _left_behind(now, outbox) | more

        order = self._orders.change(name, end)
        for kept in (self._not_before, self._overdue, self._tried, self._moved):
            kept.pop(name, None)
        if order.phase is Phase.DONE:
            note("ended", order=name, state=order.state, code=_code(order))
        self.wake(name)  # there may be a place for the next one
        return 0.0

    def _closed_outbox(self, name: str) -> Conversation | Outbox | None:
        """Withdraw what is still open, also from a conversation that cannot be loaded.

        An error here must not keep the order from its end; the next piece of work withdraws again.
        """
        try:
            conversation = self._conversations.get(name)
            if conversation is not None:
                conversation.withdraw()
                return conversation
            outbox = Outbox(self._orders.folder(name) / "conversation" / "messages")
            outbox.withdraw()
        except (OSError, StoreError) as error:
            failure("withdraw_failed", error, order=name)
            return None
        return outbox

    def _tidy(self, order: Order) -> float | None:
        """After the end: remove what is no longer needed, and the order when its time is over."""
        if not order.cleaned:
            self._accounts.release(order.id)
            self._orders.change(order.id, lambda _: {"unpublished": True})
            self._work.cleanup(order.id)
            self._conversations.pop(order.id, None)
            self._orders.change(
                order.id, lambda o: {"cleaned": True} if o.phase is Phase.DONE else {}
            )
            return None
        before = self._delete_before()
        # From here on a follow-up is refused, so nothing wakes an order that is half deleted.
        order = self._orders.change(
            order.id,
            lambda o: (
                {"expired": True} if o.phase is Phase.DONE and not _at_rest(o, before) else {}
            ),
        )
        if order.expired:
            self._work.cleanup(order.id, work=True)
            self._orders.remove(order.id)
            note("order_deleted", order=order.id)
        return None

    def _delete_before(self) -> float:
        """Orders that ended before this time are deleted; none while the clock is in doubt."""
        if not self._clock.trusted():
            return 0.0
        return self._clock.now() - self._limits.order_retention

    # ---- helpers ------------------------------------------------------------------------------

    def _renewed(self, order: Order) -> Order:
        """The order with the present login folder of its account, which never becomes another."""
        order = self._orders.get(order.id) or order
        asked = _grant(order)
        got = self._accounts.current(asked)
        if got.account != asked.account or (got.id and asked.id and got.id != asked.id):
            note("account_mismatch", order=order.id)
        elif got.login != asked.login:
            order = self._orders.change(order.id, lambda _: {"login": str(got.login)})
            note("login_renewed", order=order.id)
        conversation = self._conversations.get(order.id)
        if conversation is not None:
            conversation.use_login(Path(order.login))
        return order

    def _try_renew(self, order: Order) -> None:
        """The same before a client that costs nothing: it may run with the folder known so far."""
        try:
            self._renewed(order)
        except Exception as error:
            failure("accounts_failed", error, order=order.id)

    def _read(self, order: Order, conversation: Conversation) -> ReadResult:
        self._try_renew(order)
        return conversation.refresh()

    def _conversation(self, order: Order) -> Conversation:
        """The conversation of an order; its lock is that only one step of an order runs."""
        found = self._conversations.get(order.id)
        if found is None:
            try:
                found = Conversation(
                    self._config.client_settings(Path(order.login)),
                    self._orders.folder(order.id) / "conversation",
                    wall=self._clock.now,
                    steady=self._clock.steady,
                    account=order.account_id or order.account,
                    trusted=self._clock.trusted,
                )
            except (StoreError, ValueError) as error:
                failure("records_broken", error, order=order.id)
                raise _BrokenError from error
            except OSError:
                if self._blind_for_long(order, None):
                    self._stop_for_time(order)
                raise
            self._conversations[order.id] = found
        try:
            _ = found.entries  # they may have to be read again
        except StoreError as error:
            failure("records_broken", error, order=order.id)
            raise _BrokenError from error
        return found

    def _state(
        self,
        name: str,
        state: str,
        *,
        detail: str = "",
        since: float = 0.0,
        keep: float | None = None,
    ) -> None:
        """Set the state; a stop keeps its own, and `keep` one that says why a message waits."""

        def change(now: Order) -> dict[str, Any]:
            if now.stop or (keep is not None and now.state in (*_KEPT, "sending")):
                return {}
            return {"state": state, "detail": detail, "until": 0.0, "since": since}

        self._orders.change(name, change)

    def _hold(self, name: str, wait: Wait, states: Mapping[Hold, str], other: str) -> None:
        """Show why the account holds an order that waits for a place."""
        state = "waiting_place" if wait.hold is Hold.NO_PLACE else states.get(wait.hold, other)
        shown = {"state": state, "detail": wait.hold.value, "until": wait.until or 0.0}
        self._orders.change(name, lambda o: {} if o.stop else shown)


def _step_of(phase: Phase, due: float | None) -> _Step:
    if phase is Phase.LAUNCHING:
        return _Step.LAUNCH
    if phase is not Phase.OPEN:
        return _Step.LONG
    return _Step.WOKEN if due is not None and due <= 0.0 else _Step.LOOK


def _is_over(turn: TurnReading) -> bool:
    """Whether nothing more is to be expected: work that fell silent may still run and report.

    Once a message came after the silence, the session goes on without that work.
    """
    task = turn.waits_for
    return turn.state is Turn.ENDED and (task is None or task.given_up)


def _at_rest(order: Order, delete_before: float) -> bool:
    """Whether nothing is to be done for an order; one that waits for deletion is not at rest."""
    old = order.expired or order.ended_at < delete_before
    return order.phase is Phase.DONE and order.cleaned and not old


def _limit_begins(order: Order, now: float) -> dict[str, Any]:
    return {} if order.limited_at else {"limited_at": now, "limits": order.limits + 1}


def _limit_ends(order: Order, now: float) -> dict[str, Any]:
    """The wait for a reset is over; the limits of the work begin that much later."""
    if not order.limited_at:
        return {}
    waited = max(0.0, now - order.limited_at)
    return {
        "limited_at": 0.0,
        "limited": order.limited + waited,
        "started_at": order.started_at + waited,
    }


def _new_work(order: Order, had: int) -> int | None:
    """Number of the first message of a caller behind the first `had`; the service's are no work."""
    numbers = range(had, len(order.messages))
    return next((number for number in numbers if order.messages[number].key), None)


def _handed_over(conversation: Conversation, order: Order) -> str:
    """The commit that the session named last in this piece of work, or nothing."""
    entries = conversation.entries_since(order.first)
    last = find_result(entries, order.id) or find_saved(entries, order.id)
    return last.commit if last is not None else ""


def _own(order: Order) -> frozenset[int]:
    """Numbers of the service's own messages in the conversation, where the order itself is 1."""
    return frozenset(n for n, message in enumerate(order.messages, start=2) if not message.key)


def _without_own(order: Order, had: int) -> tuple[FollowUp, ...]:
    """The messages, those of the service behind the first `had` dropped: they came too late."""
    return tuple(
        message if number < had or message.key else dataclasses.replace(message, dropped=True)
        for number, message in enumerate(order.messages)
    )


def _left_behind(order: Order, outbox: Conversation | Outbox | None) -> dict[str, Any]:
    """What became of the follow-ups when a piece of work was ended: dropped, or in doubt.

    Without a readable outbox nobody knows what arrived. All are closed then, and all are in doubt.
    """
    known = outbox.messages[1:] if outbox is not None else []
    messages, doubt = [], list(order.in_doubt)
    for number, message in enumerate(order.messages):
        state = known[number].state if number < len(known) else MessageState.DROPPED
        dropped = message.dropped or state is MessageState.DROPPED
        messages.append(dataclasses.replace(message, dropped=dropped))
        unknown = state is MessageState.DOUBT or (outbox is None and not message.dropped)
        if unknown and message.key and message.key not in doubt:
            doubt.append(message.key)
    return {"messages": tuple(messages), "in_doubt": tuple(doubt)}


def _grant(order: Order) -> Grant:
    return Grant(order.account, Path(order.login), order.environment, order.account_id)


def _places(origin: str, found: Sequence[Finding]) -> tuple[tuple[str, str, str], ...]:
    """What the owner reads of `found`, which can be a very long list."""
    places = [(origin, finding.path, finding.kind) for finding in found[:_SECRETS_NAMED]]
    if len(found) > _SECRETS_NAMED:
        places.append((origin, "", f"{len(found) - _SECRETS_NAMED} more"))
    return tuple(places)


def _tools_named(tools: Sequence[PlatformTool]) -> str:
    """The names of the tools, those that the session called before those that it only had."""
    called = [tool.tool for tool in tools if tool.use is ToolUse.CALLED]
    offered = [tool.tool for tool in tools if tool.tool not in called]
    parts = []
    for use, names in (("called", called), ("offered", offered)):
        if names:
            more = len(names) - _TOOLS_NAMED
            rest = f" and {more} more" if more > 0 else ""
            parts.append(f"{use}: {', '.join(names[:_TOOLS_NAMED])}{rest}")
    return f"tools of the server {PLATFORM_SERVER} in the session; {'; '.join(parts)}"


def _named(reason: str) -> str:
    return reason if _REASON.fullmatch(reason) else "refused"


def _reason_of(text: str) -> str:
    """The reason of the operating system in `text` as a name; no path gets into it."""
    said = text.rsplit(": ", 1)[-1]
    name = re.sub(r"[^a-z0-9]+", "_", said.lower()).strip("_")[:60]
    return name if name and "/" not in said else "not_started"


def _code(order: Order) -> str | None:
    return order.detail or None
