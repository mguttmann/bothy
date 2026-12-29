# SPDX-License-Identifier: Apache-2.0
"""A fake of the local cloud service: its socket, its orders and its health file.

It answers like ``plugins/cloud-service`` (docs/spec/28-cloud-agents.md 20.2 and 20.3), which
``tests/unit/test_cloud_contract.py`` holds against the real one. No cloud session exists: a test
ends an order with `FakeCloud.end`.
"""

from __future__ import annotations

import json
import socketserver
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 64


class FakeCloud:
    """One service on ``<folder>/service.sock``."""

    def __init__(self, folder: Path, threads: Callable[[str], str | None]) -> None:
        self.folder = folder
        self.threads = threads
        """The thread of a run of the owner, ``None`` for a run the server does not confirm."""
        self.orders: list[dict[str, Any]] = []
        self.keys: dict[tuple[str, str], str] = {}
        self.sent: list[tuple[str, str]] = []
        self.seen: list[dict[str, Any]] = []
        self.lose_answers = 0
        """So many answers are carried out and never sent."""
        self._lock = threading.Lock()
        self._server: _Server | None = None
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def start(self) -> FakeCloud:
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
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            (self.folder / "service.sock").unlink(missing_ok=True)
            self._server = None

    def health(self, **members: Any) -> None:
        account = {"label": "one", "paused": False, "hold": None}
        document = {
            "at": time.time(),
            "running": True,
            "clock_trusted": True,
            "places_taken": {},
            "accounts": [account],
            **members,
        }
        (self.folder / "health.json").write_text(json.dumps(document))

    # ---- what a test does -----------------------------------------------------------------------

    def view(self, order: str) -> dict[str, Any]:
        return next(o for o in self.orders if o["order"] == order)

    def end(self, order: str, text: str = "All good.", **members: Any) -> None:
        with self._lock:
            self.view(order).update(
                {"state": "finished", "run_state": "completed", "ended": True, "text": text}
                | {"ended_at": time.time(), "sentence": "The cloud session is finished."}
                | members
            )

    def asked(self, op: str) -> list[dict[str, Any]]:
        return [r for r in self.seen if r["op"] == op]

    # ---- the socket ----------------------------------------------------------------------------

    def answer(self, request: dict[str, Any]) -> dict[str, Any]:
        self.seen.append(dict(request))
        given = dict(request)
        try:
            return {"ok": True, **getattr(self, "op_" + given.pop("op"))(**given)}
        except _RefusedError as error:
            return {"ok": False, "error": {"code": error.args[0], "message": "No."}}

    def op_start_agent(self, run: str, key: str, **given: Any) -> dict[str, Any]:
        thread = self.threads(run)
        if thread is None:
            raise _RefusedError("run_not_owner")
        if (run, key) in self.keys:
            return self._shown(self.view(self.keys[run, key]))
        order = f"{len(self.orders) + 1:016x}"
        self.keys[run, key] = order
        self.orders.append(
            {
                "order": order,
                "run": run,
                "thread": thread,
                "title": given["title"],
                "state": "working",
                "run_state": "running",
                "actor": "nobody",
                "sentence": "The cloud session works.",
                "detail": "",
                "ended": False,
                "fetched": False,
                "account": "one",
                "session_url": f"https://claude.ai/code/session_{order}",
                "accepted_at": time.time(),
                "ended_at": None,
                "text": "",
                "want": given["want"],
            }
        )
        return self._shown(self.orders[-1])

    def op_status(self, order: str) -> dict[str, Any]:
        found = self._get(order)
        return self._shown(found) | {"text": found["text"][-2000:]}

    def op_list(self, run: str | None = None) -> dict[str, Any]:
        shown = [self._shown(o) for o in self.orders if run in (None, o["run"])]
        return {"orders": shown[::-1][:200]}

    def op_send(self, order: str, run: str, key: str = "", text: str = "") -> dict[str, Any]:
        found = self._get(order)
        if self.threads(run) is None:
            raise _RefusedError("run_not_owner")
        if (order, key) not in self.keys:
            self.keys[order, key] = order
            self.sent.append((order, text))
            found.update(state="sending", run_state="running", ended=False, fetched=False)
            found["ended_at"] = None
        return self._shown(found)

    def op_result(self, order: str) -> dict[str, Any]:
        found = self._get(order)
        if not found["ended"]:
            raise _RefusedError("not_finished")
        found["fetched"] = True
        extra = {
            "commit": None,
            "unchecked_commit": None,
            "ref": None,
            "review": [],
            "report": None,
        }
        return self._shown(found) | extra | {k: found[k] for k in (*extra, "text") if k in found}

    def op_cancel(self, order: str) -> dict[str, Any]:
        found = self._get(order)
        if not found["ended"]:
            found.update(state="stopped", run_state="cancelled", ended=True, ended_at=time.time())
        return self._shown(found)

    def _get(self, order: str) -> dict[str, Any]:
        for found in self.orders:
            if found["order"] == order:
                return found
        raise _RefusedError("unknown_order")

    @staticmethod
    def _shown(order: dict[str, Any]) -> dict[str, Any]:
        hidden = ("text", "want", "commit", "unchecked_commit", "ref", "review", "report")
        return {k: v for k, v in order.items() if k not in hidden}


class _RefusedError(Exception):
    """The code of a refusal."""
