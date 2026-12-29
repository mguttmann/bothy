# SPDX-License-Identifier: Apache-2.0
"""The loop: brings every order one step further (docs/spec/28-cloud-agents.md 17.4).

`step` does one step of one order and says when the next one is due; `place` gives free places to
waiting orders. Both take everything from the disk, so a new process goes on where the last one
was cut off. No client runs between two steps, and orders only share a small number of workers:
a slow session costs one worker for one step and is then looked at less often.
"""

from __future__ import annotations

import re
import threading
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.conversation import Conversation, Delivery, Turn
from bothy_cloud_service.hostclock import HostClock
from bothy_cloud_service.journal import failure, note
from bothy_cloud_service.launch import LaunchOrder, LaunchProblem
from bothy_cloud_service.orders import NEW_WORK, FollowUp, Order, Orders, Phase
from bothy_cloud_service.ports import Accounts, Grant, Hold, Wait, WorkOrder, WorkRepository
from bothy_cloud_service.settings import CLOCK_SKEW
from bothy_cloud_service.store import write_private

__all__ = ["ASK_FOR_RESULT", "REPORT_FILE", "STOP", "WRAP_UP", "Engine", "result_line"]

FIRST_MESSAGE = (
    "Do the order {id} of the owner. The rules of this folder (CLAUDE.md) say where the order "
    "is and how to hand over its result."
)
WRAP_UP = "The time for this order is nearly over. Commit what you have now, and finish the order."
STOP = "Stop now: the owner ended this order. Start nothing more and end your turn."
ASK_FOR_RESULT = (
    "Your turn ended without the result line. Commit your work and finish the order as the rules "
    "of your start folder say, so that the result line is printed."
)
REPORT_FILE = "bothy-report.md"
"""Where a session commits its report."""

_RESULT = re.compile(
    r"^\[bothy-result order=([0-9a-f]{16}) commit=([0-9a-f]{40}) tree=[0-9a-f]{40}\]\s*$",
    re.MULTILINE,
)
_REASON = re.compile(r"[a-z0-9_-]{1,60}")
_WAITING = {Hold.LIMIT: "waiting_account", Hold.USAGE_UNKNOWN: "waiting_account"}
_RUNNING = {
    Hold.LIMIT: "limit_reached",
    Hold.USAGE_UNKNOWN: "sending",
    Hold.PAID_USAGE_ON: "paid_usage_on",
    Hold.LOGIN_EXPIRED: "login_expired",
}


class _NotNowError(Exception):
    """A step that cannot be done at the moment."""


def result_line(entries: Sequence[Mapping[str, Any]], order: str) -> str | None:
    """The commit of the last result line of `order` that a tool of the session itself printed.

    Text that somebody wrote does not count, only the output of a tool (R7 of the design).
    """
    for entry in reversed(entries):
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if entry.get("type") != "user" or entry.get("isSidechain") or not isinstance(content, list):
            continue
        for block in reversed(content):
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                continue
            inner = block.get("content")
            parts = inner if isinstance(inner, list) else [{"text": inner}]
            texts = [part.get("text") for part in parts if isinstance(part, dict)]
            text = "\n".join(text for text in texts if isinstance(text, str))
            named = [commit for name, commit in _RESULT.findall(text) if name == order]
            if named:
                return str(named[-1])
    return None


class Engine:
    """Everything that happens to orders after they were taken."""

    def __init__(
        self,
        config: ServiceConfig,
        orders: Orders,
        accounts: Accounts,
        work: WorkRepository,
        clock: HostClock,
    ) -> None:
        """Work on `orders`; every order is due at once."""
        self._config, self._limits = config, config.limits
        self._orders, self._accounts, self._work = orders, accounts, work
        self._clock = clock
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._due: dict[str, float] = {}
        self._busy: dict[str, Phase] = {}
        self._again: set[str] = set()
        self._failures: Counter[str] = Counter()
        self._refused: dict[str, tuple[float, int, int]] = {}  # until, sessions then, in a row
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
        orders = [order for order in self._orders.all() if not _at_rest(order)]
        for name, phase in [("", Phase.WAITING), *((order.id, order.phase) for order in orders)]:
            if name and phase is Phase.WAITING:
                continue  # `place` looks after them
            with self._lock:
                due = self._due.get(name, 0.0)
                # Launches are the longest steps; they never take all workers.
                launches = sum(busy is Phase.LAUNCHING for busy in self._busy.values())
                room = phase is not Phase.LAUNCHING or launches < max(1, self._limits.workers // 2)
                free = len([busy for busy in self._busy if busy]) < self._limits.workers
                if name in self._busy or (name and not (room and free)):
                    continue  # its end sets the event
                if due > now:
                    pause = min(pause, due - now)
                    continue
                self._busy[name] = phase
                self._again.discard(name)
            (workers if name else placing).submit(self._guarded, name)
        return pause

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
        return {
            "clock_trusted": self._clock.trusted(),
            "steps_running": steps,
            "failing": failing,
            "orders": dict(Counter(order.state for order in orders)),
            "places_taken": dict(self._orders.running()),
            "accounts": [
                {
                    "label": state.label,
                    "paused": state.paused,
                    "hold": state.hold,
                    "used_percent": dict(state.used_percent),
                    "resets_at": dict(state.resets_at),
                    "login_expires_at": state.login_expires_at,
                }
                for state in self._accounts.state()
            ],
        }

    # ---- places -------------------------------------------------------------------------------

    def place(self) -> float | None:
        """Give places to waiting orders, the oldest first; only one call runs at a time."""
        self._prune()
        waiting = [order for order in self._orders.all() if order.phase is Phase.WAITING]
        held: Wait | None = None  # what holds one new session holds all
        for order in waiting:
            if order.stop:
                self._end(order.id, "stopped", 0)
            elif not self._clock.trusted():
                self._state(order.id, "clock_unknown")
            elif order.session is not None:
                self._place_known(order)
            elif self._config.starts_paused:
                self._state(order.id, "starts_paused")
            else:
                held = held or self._place_new(order)
                if held is not None:
                    self._hold(order.id, held, _WAITING, "account_blocked")
        return self._limits.read_interval if waiting else None

    def _place_new(self, order: Order) -> Wait | None:
        running = self._orders.running()
        full = {label for label in self._labels() if not self._has_place(label, running)}
        got = self._accounts.choose(order.id, running, full)
        if isinstance(got, Wait):
            return got
        if not self._has_place(got.account, running):
            return Wait(Hold.NO_PLACE)  # the limit holds whatever the account interface says
        self._take_place(
            order.id,
            Phase.LAUNCHING if order.folder else Phase.PREPARING,
            "launching",
            account=got.account,
            login=str(got.login),
            environment=got.environment,
        )
        return None

    def _place_known(self, order: Order) -> None:
        """A place for a session that sleeps; it stays on its account whatever happens there."""
        if not self._has_place(order.account, self._orders.running()):
            self._state(order.id, "waiting_place")
            return
        wait = self._accounts.may_send(_grant(order))
        if wait is not None:
            self._hold(order.id, wait, _WAITING, "account_blocked")
            return
        seen = len(self._conversation(order).entries)
        self._take_place(order.id, Phase.OPEN, "sending", seen_before=seen)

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

    def _labels(self) -> set[str]:
        states = {state.label for state in self._accounts.state()}
        return states | {order.account for order in self._orders.all() if order.holds_place}

    def _has_place(self, account: str, running: Counter[str]) -> bool:
        own = {state.label: state.places for state in self._accounts.state()}
        places = own.get(account) or self._limits.places_per_account
        until, sessions, _ = self._refused.get(account, (0.0, 0, 0))
        if self._clock.steady() < until and running[account] >= sessions:
            return False  # the cloud had no room for one more, and none has ended since
        return running[account] < places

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
        pause = steps[order.phase](order)
        after = self._orders.get(name)
        if after is not None and (after.phase, after.state) != (order.phase, order.state):
            note("order", order=name, phase=after.phase, state=after.state, code=_code(after))
        return pause

    def _prepare(self, order: Order) -> float | None:
        if order.stop:
            return self._end(order.id, "stopped", 0)
        files = self._orders.folder(order.id) / "files"
        source = self._config.repositories.get(order.repository)
        try:
            if source is None:
                raise ValueError("the repository is no longer configured")
            prepared = self._work.prepare(
                WorkOrder(order.id, order.text, str(source)),
                order.base,
                {name: files / name for name in order.files},
            )
        except ValueError as error:
            failure("not_prepared", error, order=order.id)
            return self._end(order.id, "not_prepared", 0, detail="unusable")
        self._work.publish(prepared)
        folder = str(prepared.folder)
        self._orders.change(order.id, lambda _: {"phase": Phase.LAUNCHING, "folder": folder})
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
            return self._end(order.id, "launch_failed", 0, detail=detail)
        wait = self._accounts.may_send(_grant(order))
        if wait is not None:
            # The place goes back, so an account that is held does not keep others waiting.
            self._back_to_waiting(order.id, self._limits.retry_min)
            return None
        return self._start_client(order, conversation)

    def _start_client(self, order: Order, conversation: Conversation) -> float | None:
        """Start the client that creates the session, and say what became of it."""
        now = self._clock.now()
        order = self._orders.change(
            order.id, lambda o: {"attempts": o.attempts + 1, "launched_at": now, "started_at": now}
        )
        note("launch", order=order.id, attempt=order.attempts)
        started = LaunchOrder(
            text=FIRST_MESSAGE.format(id=order.id),
            title=order.title,
            model=self._config.model,
            effort=self._config.effort,
            environment=order.environment,
            permission_mode=self._config.permission_mode,
        )
        got = conversation.launch(started, Path(order.folder), repeat=True)
        if got.left is not None:
            note("client_left", order=order.id)
        if got.session is not None:
            self._refused.pop(order.account, None)
            return self._opened(order.id, got.session)
        code = str(got.problem)
        note("launch_problem", order=order.id, code=code)
        if got.problem is LaunchProblem.NO_PLACE:
            running = self._orders.running()[order.account] - 1
            times = self._refused.get(order.account, (0.0, 0, 0))[2] + 1
            until = self._clock.steady() + self._growing(times)
            self._refused[order.account] = (until, running, times)
            self._back_to_waiting(order.id, 0.0, attempts=order.attempts - 1)
            return None
        write_private(self._orders.folder(order.id) / "screen.json", got.screen)
        if got.problem is LaunchProblem.UNKNOWN_DIALOG:
            return self._end(order.id, "unknown_dialog", 0)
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
        order = self._keep_time(order)
        if order.stop and not order.stop_sent:
            order = self._send_stop(order, conversation)
        if order.stop_marked != bool(order.stop):
            self._mark(order)
        for follow_up in order.messages[len(conversation.messages) - 1 :]:
            conversation.queue(follow_up.text)
        waits = self._deliver(order, conversation)
        read = conversation.refresh()
        turn = conversation.turn()
        if turn.text:
            write_private(self._orders.folder(order.id) / "text.json", turn.text)
        if order.stop:
            return self._stopping(order, conversation, read.new, turn.state)
        if not read.complete:
            self._state(order.id, "unreadable", keep=waits)
            raise _NotNowError("unreadable")
        if turn.state is Turn.ENDED:
            return self._ended(order, conversation)
        if waits is None:
            began = any(entry.get("type") == "assistant" for entry in conversation.entries)
            working = "working" if began else "starting"
            self._state(order.id, "settling" if turn.state is Turn.SETTLING else working)
        pause = self._limits.read_interval
        if turn.state is Turn.SETTLING:
            pause = conversation.settings.turn_settle
        elif waits:
            pause = min(pause, waits)
        return min(pause, self._time_left(order))

    def _keep_time(self, order: Order) -> Order:
        """Send the wrap-up message, or begin the stop, when the time has come."""
        now, limits = self._clock.now(), self._limits
        if order.stop or not self._clock.trusted():
            return order
        if order.started_at > now + CLOCK_SKEW:  # the clock was wrong when the work began
            return self._orders.change(order.id, lambda _: {"started_at": now})
        spent = now - order.started_at
        if spent >= limits.order_stop_after:
            stop = {"stop": "time", "state": "out_of_time"}
            return self._orders.change(order.id, lambda o: {} if o.stop else stop)
        if spent >= limits.order_wrap_up_after and not order.wrapped_up:
            return self._orders.change(
                order.id,
                lambda o: {"wrapped_up": True, "messages": (*o.messages, FollowUp(WRAP_UP))},
            )
        return order

    def _time_left(self, order: Order) -> float:
        end = self._limits.order_stop_after
        if not order.wrapped_up:
            end = self._limits.order_wrap_up_after
        return max(1.0, order.started_at + end - self._clock.now())

    def _send_stop(self, order: Order, conversation: Conversation) -> Order:
        """Put the stop behind what the conversation has; later follow-ups are dropped."""
        had = len(conversation.messages) - 1
        now = self._clock.now()
        return self._orders.change(
            order.id,
            lambda o: {
                "messages": (*o.messages[:had], FollowUp(STOP)),
                "stop_sent": True,
                "quiet_since": now,
            },
        )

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
        while any(message.state != "taken" for message in conversation.messages):
            wait = self._accounts.may_send(_grant(order))
            if wait is not None:
                return self._hold(order.id, wait, _RUNNING, "sending")
            got = conversation.deliver()
            note("deliver", order=order.id, code=got.kind)
            if got.kind is Delivery.TAKEN:
                continue
            if got.kind is Delivery.UNCLEAR and got.message is not None:
                latest = self._orders.get(order.id) or order
                word = latest.answers.get(got.message.id)
                if word is not None or latest.stop:  # a stop must not wait for an old message
                    conversation.resolve(got.message.id, arrived=word != "repeat")
                    self._answered(order.id, got.message.id)
                    continue
                self._state(order.id, "message_unclear", detail=got.message.id)
                return self._limits.read_interval
            self._state(order.id, "sending")
            return max(1.0, got.retry_after or self._limits.retry_min)
        return None

    def _answered(self, name: str, message: str) -> None:
        """Forget the owner's word once it was followed: a further doubt needs a new one."""
        self._orders.change(
            name, lambda o: {"answers": {k: v for k, v in o.answers.items() if k != message}}
        )

    def _stopping(
        self, order: Order, conversation: Conversation, new: int, turn: Turn
    ) -> float | None:
        """Wait until the session is seen idle, or nothing new came for `stop_quiet`."""
        now, had = self._clock.now(), len(conversation.messages) - 1
        if turn is Turn.ENDED:
            return self._end(order.id, "stopped", had)
        if new or order.quiet_since > now + CLOCK_SKEW:
            self._orders.change(order.id, lambda _: {"quiet_since": now})
        elif now - order.quiet_since >= self._limits.stop_quiet:
            return self._end(order.id, "stopped", had, detail="not_seen_idle")
        if turn is Turn.SETTLING:
            return conversation.settings.turn_settle
        return self._limits.read_interval

    def _ended(self, order: Order, conversation: Conversation) -> float | None:
        """The turn is over: import the named commit, or ask once for the result line."""
        had = len(conversation.messages) - 1
        commit = result_line(conversation.entries[order.seen_before :], order.id)

        def go_on(now: Order) -> dict[str, Any]:
            if now.stop or len(now.messages) > had:
                return {}  # something came in while the transcript was read
            if commit is not None:
                return {"phase": Phase.IMPORTING, "state": "importing", "commit": commit}
            if not now.asked:
                return {"asked": True, "messages": (*now.messages, FollowUp(ASK_FOR_RESULT))}
            return {}

        after = self._orders.change(order.id, go_on)
        if after.phase is Phase.OPEN and not after.stop and len(after.messages) == had:
            return self._end(order.id, "finished_without_marker", had)
        return 0.0

    def _import(self, order: Order) -> float | None:
        had = len(self._conversation(order).messages) - 1
        if order.stop:
            return self._end(order.id, "stopped", had)
        got = self._work.import_result(order.id, order.commit)
        ref = getattr(got, "ref", None)
        if ref is None:
            reason = str(getattr(got, "reason", ""))
            return self._end(order.id, "result_refused", had, detail=_named(reason))
        review = tuple(getattr(got, "review", ()))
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
        left = {"ref": ref, "review": review, "report": report is not None}
        return self._end(order.id, "finished", had, **left)

    def _end(self, name: str, state: str, had: int, **more: Any) -> float | None:
        """End the work, or go on at once with a follow-up that came in meanwhile.

        Args:
            name: ID of the order.
            state: its state from now on, unless a stop was asked for.
            had: number of follow-ups that the conversation has.
            more: further members of the order.
        """
        conversation = self._conversations.get(name)
        seen = len(conversation.entries) if conversation is not None else 0

        def end(now: Order) -> dict[str, Any]:
            if now.session is not None and not now.stop and len(now.messages) > had:
                return {
                    **NEW_WORK,
                    "phase": Phase.OPEN,
                    "state": "sending",
                    "started_at": self._clock.now(),
                    "seen_before": seen,
                }
            ends = {"": state, "owner": "stopped", "time": "out_of_time"}[now.stop]
            over = {"phase": Phase.DONE, "state": ends, "ended_at": self._clock.now()}
            return {"detail": "", "until": 0.0, "launched_at": 0.0} | over | more

        order = self._orders.change(name, end)
        if order.phase is Phase.DONE:
            note("ended", order=name, state=order.state, code=_code(order))
        self.wake(name)  # there may be a place for the next one
        return 0.0

    def _tidy(self, order: Order) -> float | None:
        """After the end: give the account back and remove what is no longer needed."""
        if not order.cleaned:
            self._accounts.release(order.id)
            self._work.cleanup(order.id)
            self._conversations.pop(order.id, None)
            self._orders.change(
                order.id, lambda o: {"cleaned": True} if o.phase is Phase.DONE else {}
            )
        return None

    def _prune(self) -> None:
        """Delete orders whose time is over, with everything they left."""
        if not self._clock.trusted():
            return
        before = self._clock.now() - self._limits.order_retention
        for order in self._orders.all():
            if order.phase is Phase.DONE and order.cleaned and order.ended_at < before:
                self._work.cleanup(order.id, work=True)
                self._orders.remove(order.id)
                note("order_deleted", order=order.id)

    # ---- helpers ------------------------------------------------------------------------------

    def _conversation(self, order: Order) -> Conversation:
        """The conversation of an order; its lock is that only one step of an order runs."""
        found = self._conversations.get(order.id)
        if found is None:
            found = Conversation(
                self._config.client_settings(Path(order.login)),
                self._orders.folder(order.id) / "conversation",
                wall=self._clock.now,
                steady=self._clock.steady,
            )
            self._conversations[order.id] = found
        return found

    def _state(self, name: str, state: str, *, detail: str = "", keep: float | None = None) -> None:
        """Set the state; a stop keeps its own, and `keep` one that says why a message waits."""

        def change(now: Order) -> dict[str, Any]:
            if now.stop or (keep is not None and now.state in (*_RUNNING.values(), "sending")):
                return {}
            return {"state": state, "detail": detail, "until": 0.0}

        self._orders.change(name, change)

    def _hold(self, name: str, wait: Wait, states: Mapping[Hold, str], other: str) -> float:
        """Show why the account holds the order; return when to ask again."""
        state = "waiting_place" if wait.hold is Hold.NO_PLACE else states.get(wait.hold, other)
        until = wait.until or 0.0
        shown = {"state": state, "detail": wait.hold.value, "until": until}
        self._orders.change(name, lambda o: {} if o.stop else shown)
        return self._limits.retry_min if wait.hold is Hold.USAGE_UNKNOWN else 3600.0


def _at_rest(order: Order) -> bool:
    return order.phase is Phase.DONE and order.cleaned


def _grant(order: Order) -> Grant:
    return Grant(order.account, Path(order.login), order.environment)


def _named(reason: str) -> str:
    return reason if _REASON.fullmatch(reason) else "refused"


def _code(order: Order) -> str | None:
    return order.detail or None
