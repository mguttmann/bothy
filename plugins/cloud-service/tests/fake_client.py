# SPDX-License-Identifier: Apache-2.0
"""A stand-in of the client and of the service behind it: no network, no model, no login.

Everything here is CONSTRUCTED. The argument forms, the control request and the shape of the
entries follow what docs/spec/28-cloud-agents.md section 5 says about the client; none of it is a
recording of client 2.1.358 or of any other version. The live proof (CA-07) replaces the
constructed screens and transcripts by recorded ones.

    fake_client.py <world folder> <arguments of the client>

The world folder holds `plan.json` (how the fake behaves), `entries.jsonl` (the transcript of the
one session) and gets `calls.jsonl` (one line per start of the fake, with argv, env and cwd).
"""

from __future__ import annotations

import json
import os
import sys
import termios
import time
import tty
import uuid
from datetime import UTC, datetime
from pathlib import Path

HANG_SECONDS = 60
USAGE = {
    "five_hour": {"utilization": 12.5, "resets_at": "2026-12-29T18:00:00Z"},
    "seven_day": {"utilization": 40, "resets_at": None},
    "extra_usage": {"is_enabled": False},
}


def main() -> int:
    """Behave like the client start that the arguments ask for."""
    world, argv = Path(sys.argv[1]), sys.argv[2:]
    plan = json.loads((world / "plan.json").read_text(encoding="utf-8"))
    call = {"argv": argv, "env": dict(os.environ), "cwd": str(Path.cwd()), "pid": os.getpid()}
    if "--input-format" in argv:
        _log(world, call | {"kind": "read", "files": [path.name for path in Path().iterdir()]})
        return _read(world, plan.get("read", {}))
    if "-p" in argv:
        text = sys.stdin.read()
        _log(world, call | {"kind": "send", "text": text})
        return _send(world, plan, argv, text)
    _log(world, call | {"kind": "launch", "terminal": os.isatty(0)})
    return _launch(world, plan.get("launch", {}), argv)


def _log(world: Path, call: dict[str, object]) -> None:
    with (world / "calls.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(call) + "\n")


def _take(world: Path, text: str, queued: bool) -> None:
    """The service takes a message: an own prompt, or a queued one while a turn runs."""
    entry: dict[str, object] = {
        "uuid": str(uuid.uuid4()),
        "isSidechain": False,
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }
    if queued:
        entry |= {
            "type": "attachment",
            "attachment": {"type": "queued_command", "prompt": text, "commandMode": "prompt"},
        }
    else:
        entry |= {"type": "user", "message": {"role": "user", "content": text}}
    with (world / "entries.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(entry) + "\n")


def _send(world: Path, plan: dict[str, object], argv: list[str], text: str) -> int:
    session = argv[argv.index("--cloud") + 1]
    steps = plan.get("send", [])
    assert isinstance(steps, list)
    starts = (world / "calls.jsonl").read_text(encoding="utf-8").count('"kind": "send"')
    step = steps[starts - 1] if starts <= len(steps) else "take"
    if step == "late":  # it waits in the queue of the busy session; World.release shows it
        with (world / "late.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps(text) + "\n")
        return 0
    if step.startswith("take"):
        _take(world, text, step == "take-queued")
        (world / "taken").touch()
    if step.startswith("take-exit-"):
        return int(step.rpartition("-")[2])
    if step in ("hang", "take-hang"):
        time.sleep(HANG_SECONDS)
    if step == "refuse":
        sys.stderr.write("Error: failed to send message to cloud session\n")
        return 1
    if step == "other-session":
        session = "session_" + "Z" * 24
    if step != "take-silent":
        sys.stdout.write(json.dumps({"ok": True, "session_id": session}))
    return 0


def _read(world: Path, plan: dict[str, object]) -> int:
    if plan.get("mode") == "exit":
        return 2
    path = world / "entries.jsonl"
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    size = int(str(plan.get("page", 1000)))
    for line in sys.stdin:
        message = json.loads(line)
        with (world / "requests.jsonl").open("a", encoding="utf-8") as out:
            out.write(line)
        if plan.get("mode") == "hang":
            time.sleep(HANG_SECONDS)
        _say({"type": "system", "subtype": "init"})
        _say({"type": "control_response", "response": {"subtype": "success", "request_id": "?"}})
        answer: dict[str, object] = {"subtype": "success", "request_id": message["request_id"]}
        if message["request"]["subtype"] == "get_usage":
            usage = plan.get("usage", {"rate_limits": USAGE})
            _say({"type": "control_response", "response": answer | {"response": usage}})
            continue
        start = int(str(message["request"].get("cursor", "c0"))[1:])
        page: dict[str, object] = {"status": "ok", "entries": entries[start : start + size]}
        if start + size < len(entries):
            page["next_cursor"] = f"c{start + size}"
        if plan.get("mode") == "error" or (plan.get("mode") == "second-page" and start):
            answer = {"subtype": "error", "request_id": message["request_id"], "error": "invented"}
        elif plan.get("mode") == "status":
            answer["response"] = {"status": "unavailable", "reason": "invented"}
        elif plan.get("mode") == "form":
            answer["response"] = {"status": "ok", "entries": ["no object"]}
        elif plan.get("mode") == "loop":
            answer["response"] = page | {"next_cursor": "c0"}
        else:
            answer["response"] = page
        _say({"type": "control_response", "response": answer})
    return 0


def _say(message: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def _launch(world: Path, plan: dict[str, object], argv: list[str]) -> int:
    """Draw the screens of the plan; with `key`, wait for that key between them."""
    with Path("/dev/tty").open("rb"):  # the client has a controlling terminal
        pass
    tty.setraw(0, termios.TCSANOW)
    for step in plan.get("steps", []):  # type: ignore[attr-defined]
        if step.get("take"):  # the service has the message before the client names the session
            _take(world, argv[argv.index("--cloud") + 1], queued=False)
        if "draw" in step:
            data = (
                Path(step["draw"]).read_bytes().replace(b"\n", b"\r\n")
                if step.get("file")
                else step["draw"].encode()
            )
            for start in range(0, len(data), int(step.get("chunk", 4096))):
                os.write(1, data[start : start + int(step.get("chunk", 4096))])
                time.sleep(float(step.get("pause", 0)))
        if "key" in step:
            got = os.read(0, 64)
            with (world / "keys").open("ab") as out:
                out.write(got)
            if got != step["key"].encode():
                return 3
        if step.get("listen"):  # anything typed from here on is a fault of the caller
            with (world / "keys").open("ab") as out:
                out.write(os.read(0, 64))
    if plan.get("end") == "exit":
        return 0
    time.sleep(HANG_SECONDS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
