# SPDX-License-Identifier: Apache-2.0
"""The hook that points a session's local agents to the cloud (docs/spec/28-cloud-agents.md 19.4).

A run that has the tool ``bothy_cloud`` carries this ``PreToolUse`` hook for ``Agent``, ``Task``,
``Workflow`` and ``Bash`` (there only for ``claude -p`` and ``claude --bg``). The stage is
``runner.cloud_guard``: ``log`` only writes down what would be refused, ``prefer`` refuses while
the service has a free place, ``always`` refuses while the service answers.

A session must never starve, so the hook is the opposite of `claude_code_runner.sendguard`: every
doubt lets the call through. A service that does not answer, a health file that is old, an error
of the hook itself and a call from inside a subagent pass. The owner's way around it is a line
``local: <reason>`` in the call; the reason goes into the log.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import shlex
import sys
import time
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from claude_code_runner.cloudsocket import SOCKET_NAME, RefusedError, SilentError, ask, readable

__all__ = ["MATCHER", "STAGES", "decide", "free_places", "local_reason", "main", "starts_agent"]

STAGES = ("log", "prefer", "always")
MATCHER = "Agent|Task|Workflow|Bash"
"""The tools the hook is asked about; ``Task`` is the older name of ``Agent``."""

ASK_SECONDS = 2.0
_HEALTH_AGE = 60.0
_LOG_BYTES = 1 << 20

_LOCAL = re.compile(r"^\s*(?:(?:#|//|\*)\s*)?local:[ \t]*(\S.*)$", re.MULTILINE | re.IGNORECASE)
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
    """Whether a shell line starts Claude Code without a person in front of it.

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
        >>> starts_agent("grep -rn 'claude -p' docs"), starts_agent("claude --version")
        (False, False)
    """
    try:
        commands = list(_commands(line))
    except ValueError:  # an open quote: a here document, for example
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


def free_places(health: Mapping[str, Any], orders: Sequence[Any], places: int, now: float) -> int:
    """How many more sessions the accounts of the service could take now.

    Args:
        health: The health file of the service.
        orders: The orders of its answer to ``list``.
        places: The places of one account.
        now: The Unix time.

    Returns:
        The number; zero when the health file is old or says that nothing can start.
    """
    at = health.get("at")
    if not isinstance(at, (int, float)) or abs(now - at) > _HEALTH_AGE:
        return 0
    if health.get("running") is False or health.get("clock_trusted") is False:
        return 0
    accounts = [a for a in health.get("accounts") or [] if isinstance(a, Mapping)]
    # An idle service has no fresh usage: it reads it before the next start.
    usable = {
        str(a.get("label"))
        for a in accounts
        if a.get("paused") is not True and a.get("hold") in (None, "", "usage_unknown")
    }
    taken = health.get("places_taken")
    held: dict[str, Any] = dict(taken) if isinstance(taken, Mapping) else {}
    used = sum(int(v) for a, v in held.items() if a in usable)
    alive = [o for o in orders if isinstance(o, Mapping) and o.get("ended") is not True]
    alive = [o for o in alive if o.get("account") in usable or o.get("run_state") == "queued"]
    running: int = sum(o.get("run_state") == "running" for o in alive)
    waiting: int = sum(o.get("run_state") == "queued" for o in alive)
    return places * len(usable) - max(used, running) - waiting


def _room(state: Path, places: int) -> int | None:
    """The free places, or ``None`` when the service does not answer."""
    try:
        orders = ask(state / SOCKET_NAME, {"op": "list"}, ASK_SECONDS).get("orders")
    except (SilentError, RefusedError):
        return None
    try:
        health = json.loads((state / "health.json").read_text("utf-8"))
    except (OSError, ValueError):
        return 0
    known = orders if isinstance(orders, list) else []
    return free_places(health if isinstance(health, dict) else {}, known, places, time.time())


def _is_agent(tool: object, given: Mapping[str, Any]) -> bool:
    if tool == "Bash":
        command = given.get("command")
        return isinstance(command, str) and "claude" in command and starts_agent(command)
    return tool in ("Agent", "Task", "Workflow")


def decide(
    payload: Mapping[str, Any], *, stage: str, state: Path, places: int
) -> dict[str, Any] | None:
    """Judge one call.

    Args:
        payload: The hook input of the CLI.
        stage: ``runner.cloud_guard``.
        state: The state folder of the service.
        places: ``runner.cloud_guard_places``.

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
    room = _room(state, places)
    if room is None:
        return note | {"why": "service_silent"}
    note["free"] = room
    if room <= 0 and stage != "always":
        return note | {"why": "no_place"}
    return note | {"why": "cloud_has_room" if room > 0 else "always", "refused": stage != "log"}


def _write(path: Path, line: Mapping[str, Any]) -> None:
    """Append one line; a full file becomes ``<name>.1``."""
    if path.exists() and path.stat().st_size > _LOG_BYTES:
        path.replace(path.with_name(path.name + ".1"))
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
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
        parser.add_argument("--places", type=int, required=True)
        parser.add_argument("--log", type=Path, required=True)
        parser.add_argument("--run", required=True)
        given = parser.parse_args(argv)
        payload = json.loads(sys.stdin.read())
        note = decide(payload, stage=given.stage, state=given.state, places=given.places)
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
