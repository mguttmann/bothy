# SPDX-License-Identifier: Apache-2.0
"""The hook that points a session's local agents to the cloud (docs/spec/28-cloud-agents.md 19.4).

A run that has the tool ``bothy_cloud`` carries this ``PreToolUse`` hook for ``Agent``, ``Task``,
``Workflow`` and ``Bash`` (there only for ``claude -p`` and ``claude --bg``). The stage is
``runner.cloud_guard``: ``log`` only writes down what would be refused, ``prefer`` refuses while
the service can take one more order, ``always`` refuses while the service answers.

A session must never starve, so the hook is the opposite of `claude_code_runner.sendguard`: every
doubt lets the call through. A service that does not answer, a health file that is old, an error
of the hook itself and a call from inside a subagent pass. Several agents can start at the same
moment, so the hooks share the times of the refusals that the health file cannot know of yet. The
owner's way around it is a line ``local: <reason>`` in the call; the reason goes into the log.
"""

from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import math
import os
import re
import shlex
import stat
import sys
import time
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from claude_code_runner.cloudsocket import SOCKET_NAME, RefusedError, SilentError, ask, readable

__all__ = [
    "CLAIMS_NAME",
    "MATCHER",
    "STAGES",
    "cannot_start",
    "decide",
    "free_places",
    "local_reason",
    "main",
    "starts_agent",
]

STAGES = ("log", "prefer", "always")
MATCHER = "Agent|Task|Workflow|Bash"
"""The tools the hook is asked about; ``Task`` is the older name of ``Agent``."""

ASK_SECONDS = 2.0
_HEALTH_AGE = 60.0
_LOG_BYTES = 1 << 20

CLAIMS_NAME = "guard-claims.json"
"""The file beside the health file with the times of the last refusals of all hooks."""
_LOCK_SECONDS = 0.5
_CLAIM_SECONDS = 30.0
"""A refusal counts at least so long: the session still has to write and place its order."""
_CLAIMS_BYTES = 1 << 16

# The blanks of one line only: over several lines every line start would read all of them again.
_LOCAL = re.compile(
    r"^[^\S\n]*(?:(?:#|//|\*)[^\S\n]*)?local:[ \t]*(\S.*)$", re.MULTILINE | re.IGNORECASE
)
_LOCAL_COMMENT = re.compile(r"\s(?:#|//)\s*local:[ \t]*(\S.*)$", re.MULTILINE | re.IGNORECASE)
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.DOTALL)
_WRAPPERS = frozenset(
    {"caffeinate", "command", "env", "exec", "nice", "nohup", "setsid", "time", "timeout"}
)
_SHELLS = frozenset({"bash", "dash", "sh", "zsh"})
_PUNCTUATION = frozenset("();<>|&\n")
_FLAGS = frozenset({"-p", "--print", "--bg", "--background"})

REFUSAL = (
    "Not started here: this work goes to the cloud. Order it with start_agent of the tool"
    " bothy_cloud (one call per agent, several at once); this run stays open and you get one line"
    " at the end of each order. If it needs this computer, call again with a line"
    " 'local: <reason>' in the description, the prompt or a comment of the command.\n"
)


def _texts(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _texts(item)


def local_reason(tool_input: Mapping[str, Any]) -> str | None:
    r"""Return the reason of a ``local:`` line of a call.

    Args:
        tool_input: The input of the tool.

    Returns:
        The reason, or ``None`` without one.

    Examples:
        >>> local_reason({"prompt": "Look at the screen.\nlocal: needs the simulator"})
        'needs the simulator'
        >>> local_reason({"command": "claude -p hi # local: a probe of the CLI"})
        'a probe of the CLI'
        >>> local_reason({"prompt": "Use the local: address"}) is None
        True
    """
    for text in _texts(tool_input):
        found = _LOCAL.search(text) or _LOCAL_COMMENT.search(text)
        if found is not None:
            return readable(found.group(1), 200).strip()
    return None


_HERE = re.compile(r"(?<!<)<<(-?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")


def _without_here(line: str, depth: int) -> tuple[str, bool]:
    """A shell line without its here documents, and whether one of them is a script with an agent.

    The text of a here document is input of its command, and only a shell runs it.
    """
    kept: list[str] = []
    lines = line.split("\n")
    at, agent = 0, False
    while at < len(lines):
        first = lines[at]
        at += 1
        kept.append(first)
        for found in _HERE.finditer(first):
            tabs, word = found.group(1), found.group(3)
            after = [text.lstrip("\t") if tabs else text for text in lines[at:]]
            if word not in after:
                break  # no here document: a text in quotes, for example
            size = after.index(word)
            command = re.split(r"[;&|(]", first[: found.start()])[-1].split()
            if command and Path(command[0]).name in _SHELLS and depth < 3:
                agent = agent or starts_agent("\n".join(after[:size]), depth + 1)
            at += size + 1
    return "\n".join(kept), agent


def _commands(line: str) -> Iterator[list[str]]:
    """The simple commands of a shell line, as words."""
    lexer = shlex.shlex(line.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    words: list[str] = []
    for word in lexer:
        if word and set(word) <= _PUNCTUATION:
            yield words
            words = []
        else:
            words.append(word)
    yield words


def starts_agent(line: str, depth: int = 0) -> bool:
    r"""Whether a shell line starts Claude Code without a person in front of it.

    Args:
        line: The command of a ``Bash`` call.
        depth: How many shells the line is already inside of.

    Returns:
        True for ``claude -p``, ``claude --print`` and ``claude --bg`` as a command.

    Examples:
        >>> starts_agent("cd /x && timeout 60 claude --model m -p 'hello'")
        True
        >>> starts_agent("bash -c 'claude --bg x'")
        True
        >>> starts_agent("cat > note <<'E'\nclaude -p x\nE")
        False
        >>> starts_agent("grep -rn 'claude -p' docs"), starts_agent("claude --version")
        (False, False)
    """
    line, agent = _without_here(line, depth)
    if agent:
        return True
    try:
        commands = list(_commands(line))
    except ValueError:  # an open quote
        found = re.search(r"(?:^|[;&|(]\s*)claude\s[^;&|\n]*(?:-p|--print|--bg)\b", line, re.M)
        return found is not None
    for words in commands:
        rest = list(words)
        wrapped = False
        while rest and (
            _ASSIGNMENT.fullmatch(rest[0])
            or Path(rest[0]).name in _WRAPPERS
            or (wrapped and re.fullmatch(r"-.*|[0-9.]+[smhd]?", rest[0]))
        ):
            wrapped = wrapped or Path(rest[0]).name in _WRAPPERS
            rest.pop(0)
        if not rest:
            continue
        name = Path(rest[0]).name
        if name == "claude" and any(word.split("=")[0] in _FLAGS for word in rest[1:]):
            return True
        if name in _SHELLS and depth < 3:
            inner = [
                after for flag, after in itertools.pairwise(rest) if re.fullmatch(r"-[a-z]*c", flag)
            ]
            if any(starts_agent(text, depth + 1) for text in inner):
                return True
    return False


def free_places(health: Mapping[str, Any], orders: Sequence[Any], now: float) -> int:
    """How many more sessions the accounts of the service could take now.

    Args:
        health: The health file of the service.
        orders: The orders of its answer to ``list``.
        now: The Unix time.

    Returns:
        The number; zero when the health file is old, says that nothing can start or does not say
        what is free. Which account takes a new session is decided by the service alone.
    """
    at = health.get("at")
    if not isinstance(at, (int, float)) or not math.isfinite(at) or abs(now - at) > _HEALTH_AGE:
        return 0
    if health.get("running") is False or health.get("clock_trusted") is False:
        return 0
    taken = health.get("places_taken")
    held: dict[str, Any] = dict(taken) if isinstance(taken, Mapping) else {}
    alive = [o for o in orders if isinstance(o, Mapping) and o.get("ended") is not True]
    waiting: int = sum(o.get("run_state") == "queued" for o in alive)
    running = Counter(str(o.get("account")) for o in alive if o.get("run_state") != "queued")
    free = 0
    for account in health.get("accounts") or []:
        count = account.get("free") if isinstance(account, Mapping) else None
        if type(count) is int:  # else the service cannot say it
            label = str(account.get("label"))
            # The file is some seconds old, the orders are not.
            free += max(0, count - max(0, running[label] - int(held.get(label, 0))))
    left = health.get("places_left")
    if type(left) is int:  # a limit over all accounts, which an order on any of them uses up
        begun = sum(max(0, n - int(held.get(label, 0))) for label, n in running.items())
        free = min(free, max(0, left - begun))
    return free - waiting


def _claim(state: Path, free: int, at: float) -> int | None:
    """Note one refusal, if a place is free for it beside those that others noted.

    Args:
        state: The state folder of the service: its places are shared by all runs.
        free: The places that are free by the health file.
        at: The time of that file. It knows what came of refusals before it, once these are old
            enough for their orders to exist.

    Returns:
        The places that were left for this call; ``None`` when nobody can tell.
    """
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        handle = os.open(state / CLAIMS_NAME, flags, 0o600)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode) or not _locked(handle):
            return None
        now = time.time()
        try:
            known = json.loads(os.read(handle, _CLAIMS_BYTES) or b"[]")
            claims = [float(one) for one in known if abs(now - one) <= _HEALTH_AGE]
        except (ValueError, TypeError, OverflowError, RecursionError):
            os.ftruncate(handle, 0)  # the next call counts anew
            return None
        left = free - sum(one >= at or now - one < _CLAIM_SECONDS for one in claims)
        if left > 0:
            text = json.dumps([*claims, now]).encode()
            if len(text) > _CLAIMS_BYTES:
                return None
            os.ftruncate(handle, 0)
            os.pwrite(handle, text, 0)
        return left
    except OSError:
        return None
    finally:
        os.close(handle)  # which gives the lock back, as the end of the process does


def _locked(handle: int) -> bool:
    """Take the lock of the file; a call waits only a moment for the others."""
    end = time.monotonic() + _LOCK_SECONDS
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if time.monotonic() >= end:
                return False
            time.sleep(0.01)
        else:
            return True


def cannot_start(health: Mapping[str, Any], run: str) -> str:
    """Why a new order of a run would not start, whatever places are free.

    Args:
        health: The health file of the service.
        run: The run of the session.

    Returns:
        The code of the service, such as ``starts_paused`` or ``run_limit``; empty without one.
    """
    starts = health.get("starts")
    starts = starts if isinstance(starts, Mapping) else {}
    runs = starts.get("runs")
    own = runs.get(run) if isinstance(runs, Mapping) else None
    return readable(starts.get("blocked") or own, 60)


def _room(state: Path, run: str) -> tuple[int, str, float] | None:
    """The free places, why none is of use and as of when; ``None`` without an answer."""
    try:
        orders = ask(state / SOCKET_NAME, {"op": "list"}, ASK_SECONDS).get("orders")
    except (SilentError, RefusedError):
        return None
    try:
        health = json.loads((state / "health.json").read_text("utf-8"))
    except (OSError, ValueError):
        return 0, "", 0.0
    known = orders if isinstance(orders, list) else []
    health = health if isinstance(health, dict) else {}
    free = free_places(health, known, time.time())
    return free, cannot_start(health, run), float(health["at"]) if free > 0 else 0.0


def _is_agent(tool: object, given: Mapping[str, Any]) -> bool:
    if tool == "Bash":
        command = given.get("command")
        return isinstance(command, str) and "claude" in command and starts_agent(command)
    return tool in ("Agent", "Task", "Workflow")


def decide(
    payload: Mapping[str, Any], *, stage: str, state: Path, run: str
) -> dict[str, Any] | None:
    """Judge one call.

    Args:
        payload: The hook input of the CLI.
        stage: ``runner.cloud_guard``.
        state: The state folder of the service.
        run: The run of the session.

    Returns:
        The line for the log, with ``refused``; ``None`` for a call that starts no agent.
    """
    tool = payload.get("tool_name")
    given = payload.get("tool_input")
    given = given if isinstance(given, Mapping) else {}
    if not _is_agent(tool, given):
        return None
    note: dict[str, Any] = {"tool": tool, "stage": stage, "refused": False}
    if payload.get("agent_id"):
        return note | {"why": "subagent"}
    reason = local_reason(given)
    if reason is not None:
        return note | {"why": "local", "reason": reason}
    return note | _judge(stage, state, run)


def _judge(stage: str, state: Path, run: str) -> dict[str, Any]:
    """What the service says to one more agent: the members of the log line."""
    note: dict[str, Any] = {}
    room = _room(state, run)
    if room is None:
        return note | {"why": "service_silent"}
    free, cause, at = room
    note["free"] = free
    if cause:
        note["cause"] = cause
    open_way = free > 0 and not cause
    if not open_way and stage != "always":
        return note | {"why": "cannot_start" if cause else "no_place"}
    if stage == "prefer":
        left = _claim(state, free, at)
        if left is None:
            return note | {"why": "not_counted"}
        note["free"] = max(0, left)
        if left <= 0:
            return note | {"why": "no_place"}
    return note | {"why": "cloud_has_room" if open_way else "always", "refused": stage != "log"}


def _write(path: Path, line: Mapping[str, Any]) -> None:
    """Append one line; a full file becomes ``<name>.1``."""
    # The path stands in the hook command the runner writes, never in what a model says
    # (suppressed below, D-CA-10-15).
    if path.exists() and path.stat().st_size > _LOG_BYTES:  # NOSONAR
        path.replace(path.with_name(path.name + ".1"))  # NOSONAR
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)  # NOSONAR
    try:
        os.write(handle, json.dumps(dict(line)).encode() + b"\n")
    finally:
        os.close(handle)


def main(argv: Sequence[str] | None = None) -> int:
    """Read the hook input and decide; only the exit status 2 refuses the call."""
    refused = False
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--stage", choices=STAGES, required=True)
        parser.add_argument("--state", type=Path, required=True)
        parser.add_argument("--log", type=Path, required=True)
        parser.add_argument("--run", required=True)
        given = parser.parse_args(argv)
        payload = json.loads(sys.stdin.read())
        note = decide(payload, stage=given.stage, state=given.state, run=given.run)
        if note is not None:
            _write(given.log, {"at": round(time.time(), 3), "run": given.run, **note})
            refused = note["refused"] is True
    except (Exception, SystemExit):  # a broken hook must not stop the work of a session
        return 0
    if refused:
        sys.stderr.write(REFUSAL)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
