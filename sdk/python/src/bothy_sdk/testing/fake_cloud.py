# SPDX-License-Identifier: Apache-2.0
"""A fake of the local cloud service: its socket, its orders and its health file.

It answers like ``plugins/cloud-service`` (docs/spec/28-cloud-agents.md 20.2 and 20.3):
``tests/unit/test_cloud_contract.py`` of the Claude Code runner sends both the same requests and
compares every answer. No cloud session exists: an order works as soon as its answer is out, and a
test ends it with `FakeCloud.end`.
"""

from __future__ import annotations

import inspect
import json
import re
import socketserver
import threading
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

_ACCEPTED = (
    "Accepted. Nobody has looked for a place yet, so this does not say that the cloud is full."
)
"""What the answer to a new or woken order says instead of the sentence of its state."""
STATES = {
    "waiting_place": ("queued", "nobody", "Waits for a free place in the cloud."),
    "working": ("running", "nobody", "The cloud session works."),
    "finished": ("completed", "nobody", "The cloud session is finished."),
    "result_refused": (
        "failed",
        "owner",
        "The result did not pass the checks. Look at the session on claude.ai.",
    ),
    "stopping": ("cancelled", "nobody", "Stopped. The cloud session may still work for a moment."),
    "stopped": ("cancelled", "nobody", "Stopped."),
}
"""The states of the service that the fake knows: state of the run, who must act, sentence."""

_KEY = re.compile(r"[\x21-\x7e]{1,128}")
_MENDABLE = ("bad_key", "bad_request", "bad_text", "bad_title", "bad_want", "key_conflict")
_RESULT: dict[str, Any] = {"commit": None, "unchecked_commit": None, "ref": None, "review": []}
_RESULT |= {"session_links": [], "session_files": [], "report": None}
_FINDINGS: dict[str, Any] = {"explanation": "", "secrets": [], "unreported": None, "others": []}
"""Members of `status` and `result` alone."""


class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 64


class FakeCloud:
    """One service on ``<folder>/service.sock``."""

    def __init__(self, folder: Path, threads: Callable[[str], str | None]) -> None:
        """Serve ``<folder>/service.sock`` from `start` on; `threads` says whose a run is."""
        self.folder = folder
        self.threads = threads
        """The thread of a run of the owner, ``None`` for a run the server does not confirm."""
        self.orders: list[dict[str, Any]] = []
        self.keys: dict[tuple[str, str], tuple[str, Any]] = {}
        self.sent: list[tuple[str, str]] = []
        self.seen: list[dict[str, Any]] = []
        self.refuse: str | None = None
        """The code with which every new order is refused."""
        self.lose_answers = 0
        """So many answers are carried out and never sent."""
        self._refused: dict[str, str] = {}
        self._health: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._server: _Server | None = None
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def start(self) -> FakeCloud:
        """Listen, and write a health file with room for new orders."""
        fake = self

        class Link(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                line = self.rfile.readline()
                if not line:
                    return
                with fake._lock:
                    answer = fake.answer(json.loads(line))
                    if fake.lose_answers:
                        fake.lose_answers -= 1
                        return
                self.wfile.write(json.dumps(answer).encode() + b"\n")

        path = self.folder / "service.sock"
        path.unlink(missing_ok=True)
        self._server = _Server(str(path), Link)
        threading.Thread(target=self._server.serve_forever, args=(0.01,), daemon=True).start()
        self.health()
        return self

    def stop(self) -> None:
        """Go away, as a service that was stopped."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            (self.folder / "service.sock").unlink(missing_ok=True)
            self._server = None

    def health(self, **members: Any) -> None:
        """Write the health file; the members given replace those of the service."""
        self._health = members
        taken = Counter(o["account"] for o in self.orders if o["run_state"] == "running")
        document = {
            "at": time.time(),
            "running": True,
            "clock_trusted": True,
            "places_taken": dict(taken),
            "accounts": [
                {
                    **{"label": "one", "paused": False, "hold": None, "places": 5},
                    "free": max(0, 5 - taken["one"]),
                }
            ],
            "starts": {"blocked": None, "runs": dict(self._refused)},
            **members,
        }
        (self.folder / "health.json").write_text(json.dumps(document))

    # ---- what a test does -----------------------------------------------------------------------

    def view(self, order: str) -> dict[str, Any]:
        """The order with everything the service keeps of it."""
        return next(o for o in self.orders if o["order"] == order)

    def end(
        self, order: str, text: str = "All good.", *, report: str | None = None, **members: Any
    ) -> None:
        """End an order: `text` is the last text of the chat, `report` the committed report."""
        with self._lock:
            found = self.view(order)
            self._enter(found, members.pop("state", "finished"))
            found.update({"ended": True, "ended_at": time.time(), "text": text} | members)
            if report is not None:
                path = self.folder / "orders" / order / "report.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(report, "utf-8")
                found["report"] = str(path)

    def asked(self, op: str) -> list[dict[str, Any]]:
        """The requests with this operation, oldest first."""
        return [r for r in self.seen if r["op"] == op]

    # ---- the socket ----------------------------------------------------------------------------

    def answer(self, request: dict[str, Any]) -> dict[str, Any]:
        """Answer one request as the service does."""
        self.seen.append(dict(request))
        given = dict(request)
        name = given.pop("op")
        try:
            operation = getattr(self, f"op_{name}", None)
            if operation is None:
                raise _RefusedError("unknown_operation")
            try:
                inspect.signature(operation).bind(**given)
            except TypeError:
                raise _RefusedError("bad_request") from None
            return {"ok": True, **operation(**given)}
        except _RefusedError as error:
            if name == "start_agent" and error.args[0] not in _MENDABLE:
                self._refused[given["run"]] = error.args[0]
                self.health(**self._health)
            return {"ok": False, "error": {"code": error.args[0], "message": "No."}}

    def op_start_agent(  # noqa: PLR0913 - the members of the request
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
    ) -> dict[str, Any]:
        """Take an order; it works from the next look on."""
        if not _KEY.fullmatch(key):
            raise _RefusedError("bad_key")
        content = (text, repository, base, want, title, files or [], others or [])
        if (run, key) in self.keys:
            order, known = self.keys[run, key]
            if known != content:
                raise _RefusedError("key_conflict")
            return self._shown(self.view(order))
        if not text.strip():
            raise _RefusedError("bad_text")
        if want not in ("report", "branch"):
            raise _RefusedError("bad_want")
        if not title.strip() or len(title) > 120:
            raise _RefusedError("bad_title")
        if self.refuse is not None:
            raise _RefusedError(self.refuse)
        thread = self.threads(run)
        if thread is None:
            raise _RefusedError("run_not_owner")
        order = f"{len(self.orders) + 1:016x}"
        self.keys[run, key] = (order, content)
        found = {
            "order": order,
            "run": run,
            "fed_by": [run],
            "thread": thread,
            "title": title,
            "detail": "",
            "until": None,
            "since": None,
            "dropped": [],
            "in_doubt": [],
            "ended": False,
            "fetched": False,
            "account": None,
            "session_url": None,
            "pull_request": None,
            "accepted_at": time.time(),
            "ended_at": None,
            "text": "",
            **_RESULT,
            **_FINDINGS,
            "others": [dict(other) for other in others or []],
        }
        self._enter(found, "waiting_place")
        self.orders.append(found)
        self._refused.pop(run, None)
        shown = self._shown(found) | {"sentence": _ACCEPTED}
        self._work(found)
        return shown

    def op_status(self, *, order: str) -> dict[str, Any]:
        """One order with the end of its last text."""
        found = self._get(order)
        said = {name: found[name] for name in _FINDINGS}
        return self._shown(found) | said | {"text": found["text"][-2000:]}

    def op_list(self, *, run: str | None = None) -> dict[str, Any]:
        """The orders, newest first."""
        shown = [self._shown(o) for o in self.orders if run in (None, o["run"])]
        return {"orders": shown[::-1][:200]}

    def op_send(  # noqa: PLR0913 - the members of the request
        self,
        *,
        order: str,
        run: str,
        key: str = "",
        text: str = "",
        message: str = "",
        answer: str = "",
    ) -> dict[str, Any]:
        """Take a follow-up; an ended order works again."""
        found = self._get(order)
        if message or answer:
            if answer not in ("repeat", "drop") or text or key:
                raise _RefusedError("bad_request")
            raise _RefusedError("not_in_doubt")
        if not _KEY.fullmatch(key):
            raise _RefusedError("bad_key")
        if not text.strip():
            raise _RefusedError("bad_text")
        if (order, key) in self.keys:
            if self.keys[order, key] != (order, text):
                raise _RefusedError("key_conflict")
            return self._shown(found)
        if self.threads(run) is None:
            raise _RefusedError("run_not_owner")
        if found["state"] == "stopping":
            raise _RefusedError("stopping")
        self.keys[order, key] = (order, text)
        self.sent.append((order, text))
        found["fed_by"] = sorted({*found["fed_by"], run})
        said = {}
        if found["ended"]:
            found.update({"ended": False, "ended_at": None, "fetched": False, **_RESULT})
            self._enter(found, "waiting_place")
            said = {"sentence": _ACCEPTED}
        shown = self._shown(found) | said
        self._work(found)
        return shown

    def op_result(self, *, order: str) -> dict[str, Any]:
        """What an ended order left."""
        found = self._get(order)
        if not found["ended"]:
            raise _RefusedError("not_finished")
        found["fetched"] = True
        left = {name: found[name] for name in ("text", *_RESULT, *_FINDINGS)}
        if not left["ref"]:  # a commit without a reference was not taken over
            left["unchecked_commit"] = left["unchecked_commit"] or left["commit"]
            left["commit"] = None
        return self._shown(found) | left

    def op_cancel(self, *, order: str) -> dict[str, Any]:
        """Stop an order; the answer still shows it stopping."""
        found = self._get(order)
        if not found["ended"]:
            self._enter(found, "stopping")
        shown = self._shown(found)
        if not found["ended"]:  # the loop of the service ends it later
            self._enter(found, "stopped")
            found.update(ended=True, ended_at=time.time())
        return shown

    def _get(self, order: str) -> dict[str, Any]:
        for found in self.orders:
            if found["order"] == order:
                return found
        raise _RefusedError("unknown_order")

    @staticmethod
    def _enter(found: dict[str, Any], state: str) -> None:
        found["state"] = state
        found["run_state"], found["actor"], found["sentence"] = STATES[state]

    def _work(self, found: dict[str, Any]) -> None:
        """What the loop of the service does after the answer: a place, a session, the work."""
        self._enter(found, "working")
        found["account"] = "one"
        found["session_url"] = f"https://claude.ai/code/session_{found['order']}"

    @staticmethod
    def _shown(order: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in order.items() if k not in ("text", *_RESULT, *_FINDINGS)}


class _RefusedError(Exception):
    """The code of a refusal."""
