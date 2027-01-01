# SPDX-License-Identifier: Apache-2.0
"""A whole service in one thread: fake cloud, accounts, work repository, run check and time.

Everything is constructed (entries.py). `Killer` ends the "process" at a chosen point: it raises
through all of the code, and the test then makes a new service from what is on the disk.
"""

from __future__ import annotations

import subprocess
import threading
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import entries as e
import pytest

from bothy_cloud_service import conversation, engine, orders, outbox
from bothy_cloud_service.account import roomiest
from bothy_cloud_service.config import Limits, ServiceConfig
from bothy_cloud_service.desk import Desk
from bothy_cloud_service.engine import Engine
from bothy_cloud_service.hostclock import HostClock
from bothy_cloud_service.launch import LaunchProblem, LaunchResult
from bothy_cloud_service.launchtree import launch_files
from bothy_cloud_service.marker import markers_of
from bothy_cloud_service.orders import Order, Orders
from bothy_cloud_service.ports import AccountState, Grant, Hold, OwnerRun, Refused, Wait, WorkOrder
from bothy_cloud_service.reader import ReadError
from bothy_cloud_service.repositories import Repositories
from bothy_cloud_service.wishes import Wishes
from bothy_cloud_service.workrepo import Finding, Imported, Prepared, Refusal
from bothy_cloud_service.workrepo import Refused as RefusedResult

RUN = "run-1"
COMMIT = "c" * 40
FINISH = "python3 .bothy/order.py finish"
START = 1798550000.0


class KilledError(BaseException):
    """The process is gone."""


class Killer:
    """Counts the points at which a process can die and dies at the chosen one."""

    def __init__(self) -> None:
        self.passed: list[str] = []
        self.at: int | None = None
        self.on = ""

    def point(self, name: str) -> None:
        self.passed.append(name)
        if self.at is not None and len(self.passed) == self.at:
            self.at = None
            raise KilledError(name)
        if self.on == name:
            self.on = ""
            raise KilledError(name)

    def around(self, name: str, call: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **more: Any) -> Any:
            self.point(f"before {name}")
            got = call(*args, **more)
            self.point(f"after {name}")
            return got

        return wrapped


@dataclass
class Session:
    login: str
    entries: list[dict[str, Any]] = field(default_factory=list)

    def texts(self) -> list[str]:
        found = [x["message"]["content"] for x in self.entries if x["type"] == "user"]
        return [text for text in found if isinstance(text, str)]


class Cloud:
    """Sessions that do their work in the moment a message arrives."""

    def __init__(self, now: Callable[[], float]) -> None:
        self.now = now
        self.sessions: dict[str, Session] = {}
        self.launches: list[str] = []
        self.launch_plan: list[LaunchProblem] = []
        self.sends: list[tuple[str, str]] = []
        self.send_plan: list[str] = []
        self.reads: list[str] = []
        self.unreadable: set[str] = set()
        self.room: dict[str, int] = {}
        self.reply: Callable[[str, str], list[dict[str, Any]]] = finishes
        self.arguments: list[Any] = []
        self.launched_from = Path()

    def launch(self, settings: Any, order: Any, folder: Path) -> LaunchResult:
        assert folder.is_dir()
        self.launches.append(order.text)
        self.arguments.append(order)
        self.launched_from = folder
        login = str(settings.config_dir)
        problem = self.launch_plan.pop(0) if self.launch_plan else None
        here = [session for session in self.sessions.values() if session.login == login]
        if login in self.room and len(here) >= self.room[login]:
            problem = LaunchProblem.NO_PLACE
        if problem is not None:
            return LaunchResult(None, None, problem, "a screen")
        name = f"session_{len(self.sessions):016d}"
        self.sessions[name] = Session(login)
        self.take(name, order.text)
        return LaunchResult(name, None, None, "")

    def take(self, session: str, text: str) -> None:
        if "Do the order " in text:
            _orders[session] = text.split("Do the order ")[1][:16]
        rows = [e.user(text), *self.reply(session, text)]
        self.sessions[session].entries += [x | {"timestamp": e.moment(self.now())} for x in rows]

    def send(self, settings: Any, session: str, text: str) -> str | None:
        assert self.sessions[session].login == str(settings.config_dir)
        self.sends.append((session, text))
        plan = self.send_plan.pop(0) if self.send_plan else "take"
        if plan != "lost":
            self.take(session, text)
        return None if plan == "take" else "invented"

    def read(self, settings: Any, session: str, page: Callable[[list[Any]], None]) -> None:
        self.reads.append(session)
        assert self.sessions[session].login == str(settings.config_dir)
        if session in self.unreadable:
            raise ReadError("invented")
        page(list(self.sessions[session].entries))


def line(order: str, commit: str = COMMIT) -> str:
    return f"[bothy-result order={order} commit={commit} tree={'d' * 40}]"


_orders: dict[str, str] = {}


def finishes(session: str, text: str) -> list[dict[str, Any]]:
    """Do the work at once and print the result line."""
    call = f"call-{len(text)}-{id(text)}"
    return [
        e.calls("Bash", call, command=FINISH),
        e.returns(call, line(_orders[session])),
        e.says("All done."),
        e.stop(),
    ]


def ends(session: str, text: str) -> list[dict[str, Any]]:
    """End the turn without a result line."""
    del session, text
    return [e.says("I stop here."), e.stop()]


def works(session: str, text: str) -> list[dict[str, Any]]:
    """Never end the turn."""
    del session, text
    return [e.says("Still at it.")]


class Pool:
    """Several accounts whose list the test changes while the service runs."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.accounts: dict[str, AccountState] = {}
        self.waits: dict[str, Wait] = {}
        self.released: list[str] = []
        self.logins: dict[str, Path] = {}  # new login folders
        self.limits: list[str] = []
        self.choosing = threading.Lock()
        self.add("main")

    def add(self, label: str, five_hour: float = 0, seven_day: float = 0, **more: Any) -> None:
        used = {"five_hour": five_hour, "seven_day": seven_day}
        self.accounts[label] = AccountState(label, used_percent=used, **more)

    def grant(self, label: str) -> Grant:
        login = self.logins.get(label, self.folder / f"login-{label}")
        return Grant(label, login, f"env_{label}", self.accounts[label].id)

    def state(self) -> Sequence[AccountState]:
        return list(self.accounts.values())

    def choose(self, order: str, running: Mapping[str, int], full: Collection[str]) -> Grant | Wait:
        del order
        assert self.choosing.acquire(blocking=False), "two choices at once"
        try:
            for label, wait in self.waits.items():
                if label in self.accounts:
                    self.accounts[label] = replace(self.accounts[label], hold=wait.hold)
            best = roomiest(self.state(), running, full)
            if best is not None:
                return self.grant(best)
            held = [wait for label, wait in self.waits.items() if label in self.accounts]
            return held[0] if held else Wait(Hold.NO_PLACE)
        finally:
            self.choosing.release()

    def free(self, running: Mapping[str, int], places: Mapping[str, int]) -> Mapping[str, int]:
        """By the same choice, one session after the other."""
        taken, found = Counter(running), Counter[str]()
        while True:
            full = {label for label in self.accounts if taken[label] >= places[label]}
            best = roomiest(self.state(), taken, full)
            if best is None:
                return found
            taken[best] += 1
            found[best] += 1

    def may_send(self, grant: Grant) -> Wait | None:
        return self.waits.get(grant.account)

    def current(self, grant: Grant) -> Grant:
        return replace(grant, login=self.logins.get(grant.account, grant.login))

    def limited(self, grant: Grant, until: float | None = None) -> None:
        assert until is None
        self.limits.append(grant.account)

    def release(self, order: str) -> None:
        self.released.append(order)


def guard(folder: Path, order: str) -> None:
    """Fill a launch folder with what every session starts from."""
    for name, data in launch_files({"order": order, "base": "", "input": None}, "x", "").items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)


class Work:
    """The work repository: the calls of `ports.WorkRepository`."""

    def __init__(self, folder: Path) -> None:
        self.repository = folder / "results.git"
        self.folder = folder
        self.prepared: list[tuple[WorkOrder, str, dict[str, bytes]]] = []
        self.published: list[str] = []
        self.imported: list[str] = []
        self.cleaned: list[tuple[str, bool]] = []
        self.stopped: dict[str, bool] = {}
        self.refusal = ""
        self.report: bytes | None = b"# Report\n"
        self.base_secrets: tuple[Finding, ...] = ()
        self.renewed: list[str] = []
        self.failures: list[str] = []

    def _fail(self, call: str) -> None:
        if call in self.failures:
            self.failures.remove(call)
            raise OSError("secret-in-an-error")

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Any:
        self._fail("prepare")
        self.prepared.append((order, base, {name: p.read_bytes() for name, p in files.items()}))
        folder = self.folder / f"launch-{order.id}"
        guard(folder, order.id)
        return Prepared(order.id, base, folder, "", (), self.base_secrets)

    def publish(self, prepared: Any) -> None:
        self._fail("publish")
        self.published.append(prepared.order)

    def renew(self, order: str) -> None:
        self._fail("renew")
        self.renewed.append(order)

    def import_result(self, order: str, commit: str, tree: str) -> Any:
        self._fail("import_result")
        self.imported.append(commit)
        if self.refusal:
            return RefusedResult(order, commit, Refusal(self.refusal), "invented")
        ref = f"refs/x/{order}/{commit}"
        return Imported(order, commit, tree, ref, ("CLAUDE.md",), ("CLAUDE.md",), ())

    def read_file(self, commit: str, path: str, max_bytes: int) -> bytes | None:
        del commit, path
        if self.report is not None and len(self.report) > max_bytes:
            raise ValueError("too large")
        return self.report

    def set_stop(self, order: str, *, stopped: bool) -> None:
        self._fail("set_stop")
        self.stopped[order] = stopped

    def cleanup(self, order: str, *, work: bool = False) -> None:
        self._fail("cleanup")
        self.cleaned.append((order, work))


class Runs:
    """The word of the server on runs."""

    def __init__(self) -> None:
        self.owner = {RUN, "run-2"}
        self.down = False

    def confirm(self, run: str) -> OwnerRun | Refused:
        if self.down:
            raise OSError("down")
        return OwnerRun(run, "thread-1") if run in self.owner else Refused("not_owner_run")


class Inline:
    """An executor that does the work at once, in this thread."""

    def __init__(self) -> None:
        self.count = 0

    def submit(self, call: Callable[..., Any], *args: Any) -> Future[Any]:
        self.count += 1
        call(*args)
        return Future()


class Service:
    """Desk and loop over one state folder; `restart` is a new process.

    `real` makes the work repository from the configuration instead of the fake one.
    """

    def __init__(
        self,
        folder: Path,
        patch: pytest.MonkeyPatch,
        real: Callable[[ServiceConfig], Any] | None = None,
    ) -> None:
        self.folder = folder
        self.now = START
        self.skew = 0.0  # what somebody added to the wall clock
        self.killer = Killer()
        self.cloud = Cloud(lambda: self.now)
        self.accounts = Pool(folder)
        self.real, self.patch = real, patch
        self.work: Any = Work(folder)
        self.runs = Runs()
        self.wishes = Wishes()
        self.keys = 0
        source = folder / "source"
        source.mkdir()
        git = ["/usr/bin/git", "-C", str(source), "-c", "user.name=Alex"]
        git += ["-c", "user.email=alex@example.com"]
        for arguments in (
            ["init", "-q", "-b", "main"],
            ["commit", "-q", "--allow-empty", "-m", "x"],
        ):
            subprocess.run([*git, *arguments], check=True, env={"PATH": "/usr/bin:/bin"})
        self.config = ServiceConfig(
            client=folder / "client",
            state_dir=folder / "state",
            model="model-large",
            repositories={"example": source},
        )
        kill = self.killer.around
        for module in (conversation, engine, orders, outbox):
            patch.setattr(module, "write_private", kill("write", module.write_private))
        patch.setattr(conversation, "launch", kill("launch", self.cloud.launch))
        patch.setattr(conversation, "send", kill("send", self.cloud.send))
        patch.setattr(conversation, "read_transcript", kill("read", self.cloud.read))
        self._watch_work()
        self.restart()

    def _watch_work(self) -> None:
        for name in ("prepare", "publish", "renew", "import_result", "set_stop", "cleanup"):
            watched = self.killer.around(name, getattr(self.work, name))
            self.patch.setattr(self.work, name, watched)

    def limits(self, **more: Any) -> None:
        self.config = replace(self.config, limits=replace(self.config.limits, **more))
        self.restart()

    def restart(self, repositories: Repositories | None = None) -> None:
        clock = HostClock(lambda: self.now + self.skew, lambda: self.now)
        if self.real is not None:
            self.work = self.real(self.config)
            self._watch_work()
        self.orders = Orders(self.config.state_dir / "orders", clock.now)

        def wishes() -> Wishes:
            return self.wishes

        self.repositories = repositories or Repositories(self.config)
        self.engine = Engine(
            *(self.config, self.orders, self.accounts, self.work, clock),
            repositories=self.repositories,
            wishes=wishes,
        )
        self.desk = Desk(
            *(self.config, self.orders, self.runs, clock, self.engine.wake),
            repositories=self.repositories,
            wishes=wishes,
        )
        self.inline = Inline()

    def start(self, **more: Any) -> str:
        self.keys += 1
        self.now += 0.01  # no two orders at the same moment
        request = {
            "run": RUN,
            "key": f"key-{self.keys}",
            "text": "Audit the example.",
            "repository": "example",
            "base": "main",
            "want": "branch",
            "title": "Audit",
        }
        return str(self.desk.handle({"op": "start_agent"} | request | more)["order"])

    def send(self, order: str, text: str, key: str = "", run: str = RUN) -> dict[str, Any]:
        self.keys += 1
        key = key or f"key-{self.keys}"
        return self.desk.handle(
            {"op": "send", "order": order, "run": run, "key": key, "text": text}
        )

    def order(self, name: str) -> Order:
        found = self.orders.get(name)
        assert found is not None
        return found

    def state(self, name: str) -> str:
        return self.order(name).state

    def once(self) -> None:
        """Do what is due now, else move the time on to the next step."""
        done = self.inline.count
        pause = self.engine.dispatch(self.inline, self.inline)  # type: ignore[arg-type]
        if self.inline.count == done:
            self.now += max(pause, 0.5)

    def until(self, reached: Callable[[], bool], most: int = 2000) -> None:
        for _ in range(most):
            if reached():
                return
            self.once()
        raise AssertionError([(x.phase, x.state, x.detail) for x in self.orders.all()])

    def finish(self, *names: str) -> None:
        """Go on until these orders have ended and are tidied up."""
        self.until(lambda: all(self.order(name).cleaned for name in names))

    def answer(self, order: str, word: str) -> dict[str, Any]:
        """The owner's word on the message in doubt."""
        request = {"op": "send", "order": order, "run": RUN, "answer": word}
        return self.desk.handle(request | {"message": self.order(order).detail})

    def sign_in(self, label: str) -> Path:
        """A new login of the same account, in a new folder; the old one ends."""
        old = str(self.accounts.grant(label).login)
        self.accounts.logins[label] = new = self.folder / f"new-login-{label}"
        for session in self.cloud.sessions.values():
            if session.login == old:
                session.login = str(new)
        return new

    def session_of(self, name: str) -> Session:
        return self.cloud.sessions[str(self.order(name).session)]


def markers(session: Session) -> list[str]:
    return [one for text in session.texts() for one in markers_of(text)]


__all__ = [name for name in dir() if not name.startswith("_")]
DEFAULTS = Limits()
