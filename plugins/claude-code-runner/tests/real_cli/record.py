# SPDX-License-Identifier: Apache-2.0
"""Record the fixtures of the pinned CLI again (a change of the pin, design notes 15 and 17).

From the directory of the runner, with the pinned CLI installed into a temporary folder (the npm
package of the platform at the pinned version, no login)::

    CLAUDE_CODE_RUNNER_CLAUDE_BIN=<pinned claude> \
        uv run --locked python tests/real_cli/record.py

``--only background`` records only the folder of background sessions.

Free: no login, no credential and no model call. The CLI runs against the local stand-in for
the API on loopback (``stand_in.py``) with an empty ``HOME`` and its own ``CLAUDE_CONFIG_DIR``,
in a temporary working folder that has no ``CLAUDE.md`` and no ``.claude`` above it. The program
refuses a CLI whose version is not `PINNED_CLAUDE_CODE_VERSION`: move the pin first, then record.
It also refuses a precompiled CLI (2.1.339 and later), whose file holds no message schema; the
contract tests hold such a CLI against the recordings of the pin by `precompiled_changes`.

What it writes (``<v>`` is the pinned version), and what reads it:

* ``tests/fixtures/recording/stream_fields_<v>.json``: the members of every stream message the
  runner reads, from the message schemas in the CLI's file, plus members the CLI wrote in the
  recorded turn that no schema names (``test_livebox_graph.py``; the level-one test compares it
  with the installed CLI).
* ``tests/fixtures/recording/agent_tree_<v>.jsonl``: one turn with a workflow of three agents, a
  background and a foreground shell command, the foreground commands of the workflow agents
  and an Agent tool subagent with its own tool calls (``test_livebox_tree.py``).
* ``tests/fixtures/recording/resumed_session_<v>/``: the transcript of a session after its first
  turn and the stream of its resumed second turn (``test_usage.py``, ``test_resume_cost.py``).
* ``tests/real_cli/captured/api_errors_<v>.jsonl``: the ``assistant`` and ``result`` lines of a
  prompt above the context window (400), a refused key (401, which the CLI retries for about
  three minutes) and a CLI below the model's minimum (400) (``test_failures.py``).
* ``tests/fixtures/recording/background_<v>/``: background sessions (``claude --bg``, 09 18.2
  "Background mode"), recorded by ``record_background.py``: what the launch command prints,
  the session list in each state, the outputs of ``stop``, ``rm`` and ``daemon status``, the
  transcript of each scenario with the print stream of the same scenario, and the members the
  CLI wrote per transcript record type (``test_bgsession.py``, ``test_bgtranscript.py``; the
  level-one test compares the member table with a fresh run).

The recordings of an earlier pin are removed by hand in the same change. Every answer of the
stand-in is written in this file, so a recording holds no text of a person; paths of the
temporary folder are replaced, and the program refuses to write a line that still names the
home folder or the user.
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from real_cli.record_background import record_background
from real_cli.stand_in import (
    Answer,
    ApiError,
    Script,
    cli_env,
    private_ancestors,
    stand_in,
    text,
    user_line,
)

from claude_code_runner.environment import clean_path, find_program
from claude_code_runner.heartbeat import PINNED_CLAUDE_CODE_VERSION, parse_version
from claude_code_runner.livebox import WORKFLOW_TASK_TYPE

TESTS = Path(__file__).resolve().parents[1]
RECORDING = TESTS / "fixtures" / "recording"
CAPTURED = TESTS / "real_cli" / "captured"
WAIT = 600.0
"""The bound of every wait (seconds); the refused key alone takes about three minutes."""
QUIET = 6.0
"""A turn with background work is over after this many seconds without a stream line."""
MODEL = "claude-sonnet-4-5"
SESSION = "0192d3a0-0000-4000-8000-0000000000b2"
"""The invented session reference of the recordings (the scenarios need a UUID)."""
USAGE = {
    "input_tokens": 1200,
    "output_tokens": 40,
    "cache_read_input_tokens": 500,
    "cache_creation_input_tokens": 300,
}
"""The usage of every answer of the stand-in (the values of RUNNER-RESUME-COST)."""
_WRAPPER_MAX_BYTES = 1 << 20  # a launcher script, not the program; read its package instead
_INIT_MEMBERS = (
    "type",
    "subtype",
    "cwd",
    "session_id",
    "model",
    "apiKeySource",
    "claude_code_version",
    "output_style",
    "permissionMode",
)
"""What a recording keeps of ``system/init``: the members the runner reads and the version; the
rest lists the tools, commands and folders of the recording host."""


# ---- the CLI's file: message schemas --------------------------------------------------------

SCHEMAS = (
    "system/init",
    "assistant",
    "user",
    "tool_progress",
    "system/task_started",
    "system/task_progress",
    "system/task_updated",
    "system/task_notification",
    "system/background_tasks_changed",
    "system/status",
    "system/api_retry",
    "command_lifecycle",
    "result/success",
)
"""The stream messages of 09 18.4, as ``<type>`` or ``<type>/<subtype>``."""
_ENVELOPE = frozenset({"type", "subtype", "uuid", "session_id"})
_IDENT = rb"[A-Za-z_$][\w$.]*"
_KEY = re.compile(rb'([A-Za-z_$][\w$]*|"[^"]+"):')
_QUOTES = (b'"', b"'", b"`")
_SCHEMA_MAX_BYTES = 1 << 18  # no message schema is longer; a match in other bytes ends here


def expected_version() -> str:
    """The version the contract tests expect of the installed CLI (FIX-RUNNER-TESTED-CLI).

    The pin, or ``CLAUDE_CODE_RUNNER_TESTED_VERSION`` when an update chain proves a newer CLI
    against the recordings of the pin; the version alone is no proof, the other checks are.
    """
    return os.environ.get("CLAUDE_CODE_RUNNER_TESTED_VERSION") or PINNED_CLAUDE_CODE_VERSION


def cli_bytes(program: Path) -> bytes:
    """Return the bytes of the CLI: the program, or the package of a launcher script."""
    if program.stat().st_size > _WRAPPER_MAX_BYTES:
        return program.read_bytes()
    package = program.parent.parent if program.parent.name == "bin" else program.parent
    return b"\n".join(p.read_bytes() for p in sorted(package.rglob("*")) if p.is_file())


def _object_at(data: bytes, start: int) -> bytes:
    """Return the object literal that opens at ``data[start]``, strings respected."""
    depth = 0
    quote: bytes | None = None
    index = start
    while index < min(len(data), start + _SCHEMA_MAX_BYTES):
        char = data[index : index + 1]
        if quote is not None:
            if char == b"\\":
                index += 1
            elif char == quote:
                quote = None
        elif char in _QUOTES:
            quote = char
        elif char in (b"{", b"(", b"["):
            depth += 1
        elif char in (b"}", b")", b"]"):
            depth -= 1
            if depth == 0:
                return data[start : index + 1]
        index += 1
    raise ValueError("unbalanced object literal")


def _members(obj: bytes) -> list[str]:
    """Return the member names of the top level of an object literal, in order."""
    names: list[str] = []
    depth = 0
    quote: bytes | None = None
    index = 0
    at_key = False
    while index < len(obj):
        char = obj[index : index + 1]
        key = _KEY.match(obj, index) if depth == 1 and at_key and quote is None else None
        if quote is not None:
            if char == b"\\":
                index += 1
            elif char == quote:
                quote = None
        elif key is not None:
            names.append(key.group(1).decode().strip('"'))
            at_key = False
            index = key.end() - 1
        elif char in _QUOTES:
            quote = char
        elif char in (b"{", b"(", b"["):
            depth += 1
            at_key = depth == 1
        elif char in (b"}", b")", b"]"):
            depth -= 1
        elif char == b"," and depth == 1:
            at_key = True
        index += 1
    return names


def _schema(data: bytes, name: str) -> bytes:
    """Return the schema object of one stream message from the CLI's file."""
    kind, _, subtype = name.partition("/")
    pattern = rb"\{type:" + _IDENT + rb'\("' + kind.encode() + rb'"\),'
    if subtype:
        pattern += rb"subtype:" + _IDENT + rb'\("' + subtype.encode() + rb'"\)'
    found = set()
    for match in re.finditer(pattern, data):
        with contextlib.suppress(ValueError):  # the same bytes outside a schema
            found.add(_object_at(data, match.start()))
    if not found:
        raise ValueError(f"no schema of {name} in the CLI's file")
    # A message type without a subtype has several objects (the stored and the stream form):
    # the stream form is the one with the most members.
    return max(found, key=lambda obj: len(_members(obj)))


def _nested(obj: bytes, member: str) -> list[str]:
    """Return the member names of the first object literal after ``<member>:``."""
    at = obj.index(member.encode() + b":")
    return _members(_object_at(obj, obj.index(b"{", at)))


def _enum(obj: bytes, member: str) -> list[str]:
    """Return the values of the string list after ``<member>:``."""
    found = re.search(member.encode() + rb":" + _IDENT + rb"\(\[([^\]]*)\]", obj)
    if found is None:
        raise ValueError(f"no value list of {member}")
    return [v.decode() for v in re.findall(rb'"([^"]+)"', found.group(1))]


def read_fields(data: bytes) -> dict[str, Any]:
    """Read the stream field table from the bytes of the CLI.

    Args:
        data: The bytes of the CLI (`cli_bytes`).

    Returns:
        The member names per message without the envelope (``type``, ``subtype``, ``uuid``,
        ``session_id``), the members of a background task entry and of a task's ``usage``,
        the value lists of the task status and the command state, and the task types.
    """
    schemas = {name: _schema(data, name) for name in SCHEMAS}
    # The table of one-letter id prefixes per task type, found by the workflow type the runner
    # maps, not by a type a newer CLI may drop (CONTRACT-TOLERANT-3).
    workflow = re.escape(WORKFLOW_TASK_TYPE.encode())
    prefixes = re.search(rb'\{(?:[a-z_]+:"\w",)*' + workflow + rb':"\w"(?:,[a-z_]+:"\w")*\}', data)
    if prefixes is None:
        raise ValueError("no task type table in the CLI's file")
    task_types = sorted(_members(prefixes.group(0)))
    if WORKFLOW_TASK_TYPE not in task_types:
        raise ValueError(f"the CLI names no task type {WORKFLOW_TASK_TYPE}")
    return {
        "messages": {
            name: [m for m in _members(obj) if m not in _ENVELOPE] for name, obj in schemas.items()
        },
        "background_task": _nested(schemas["system/background_tasks_changed"], "tasks"),
        "usage": _nested(schemas["system/task_progress"], "usage"),
        "task_status": _enum(schemas["system/task_notification"], "status"),
        "command_states": _enum(schemas["command_lifecycle"], "state"),
        "task_types": task_types,
        "workflow_task_type": WORKFLOW_TASK_TYPE,
    }


def written_members(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Return what the CLI wrote in a recorded turn: members per message and per agent entry."""
    by_message: dict[str, set[str]] = {}
    agent: set[str] = set()
    for message in messages:
        name = str(message.get("type"))
        if isinstance(message.get("subtype"), str):
            name += "/" + message["subtype"]
        by_message.setdefault(name, set()).update(set(message) - _ENVELOPE)
        for entry in message.get("workflow_progress") or []:
            if isinstance(entry, dict) and entry.get("type") == "workflow_agent":
                agent.update(entry)
    return {"messages": by_message, "workflow_agent": sorted(agent)}


GROWING_LISTS = ("background_task", "usage", "task_types")
"""The member and type lists of the field table besides the messages that a newer CLI may extend.
The value lists ``task_status`` and ``command_states`` and the workflow type stay equal: the
runner maps each value, and a new one would end no step (09 18.4)."""
READ_TASK_TYPES = ("local_agent", WORKFLOW_TASK_TYPE)
"""The task types the runner maps to a step kind of their own (``LiveBox``, held by
``test_livebox.py``); every other type becomes a ``background_job`` step, so a newer CLI may
drop it (CONTRACT-TOLERANT-3). Named here, not imported from the runner: the update chain runs
these tests on the code of an older runner."""
UNREAD_GONE = {"assistant": ("batch_tool_uses",)}
"""Recorded schema members a newer CLI no longer has and the runner never reads, per message
(FIX-RUNNER-PRECOMPILED-CLI-3): such a member is dropped, not lost. Each entry is a ruling read
against the runner's code; ``tests/unit/test_record.py`` holds that the runner names none."""


def field_changes(
    recorded: Mapping[str, Any], fresh: Mapping[str, Any]
) -> tuple[list[str], list[str], list[str]]:
    """Compare the field table of a CLI with the recording of the pin (CONTRACT-TOLERANT).

    A recorded schema member that the CLI no longer names is lost: that covers every member the
    runner reads, and a renamed member is a loss and an addition. Members only the recorded turn
    wrote (``written_only``) are not part of a schema and are held by the token tests instead.
    A member the recording does not know is an addition, which the stream reader ignores. A
    recorded task type the CLI no longer names is lost only when the runner maps it
    (`READ_TASK_TYPES`); any other is dropped, since it only no longer occurs.

    Args:
        recorded: ``stream_fields_<pin>.json``.
        fresh: `read_fields` of the CLI under test.

    Returns:
        The losses, the additions and the dropped names (task types the runner does not map,
        `UNREAD_GONE`), each as
        ``"<table>: <member>"``; only losses fail.
    """
    lost: list[str] = []
    added: list[str] = []
    dropped: list[str] = []
    written_only = recorded.get("written_only", {})
    for name, known in recorded["messages"].items():
        now = fresh["messages"].get(name)
        if now is None:
            lost.append(f"{name}: the message schema")
            continue
        skip = set(written_only.get(name, ()))
        for m in known:
            if m not in now and m not in skip:
                gone = m in UNREAD_GONE.get(name, ())
                (dropped if gone else lost).append(f"{name}: {m}")
        added += [f"{name}: {m}" for m in now if m not in known]
    for key, value in fresh.items():
        if key == "messages":
            continue
        was = recorded.get(key)
        if key in GROWING_LISTS and isinstance(was, list):
            for m in was:
                if m in value:
                    continue
                unread = key == "task_types" and m not in READ_TASK_TYPES
                (dropped if unread else lost).append(f"{key}: {m}")
            added += [f"{key}: {m}" for m in value if m not in was]
        elif was != value:
            lost.append(f"{key}: {was!r} became {value!r}")
    return lost, added, dropped


def fields_document(data: bytes, tree: list[dict[str, Any]], today: str) -> dict[str, Any]:
    """Build ``stream_fields_<v>.json`` from the CLI's file and the recorded turn."""
    fields = read_fields(data)
    written = written_members(tree)
    written_only: dict[str, list[str]] = {}
    for name, members in fields["messages"].items():
        beyond = sorted(written["messages"].get(name, set()) - set(members))
        members.extend(beyond)
        if beyond:
            written_only[name] = beyond
    return {
        "cli_version": PINNED_CLAUDE_CODE_VERSION,
        "origin": (
            "read from the file of the pinned CLI (the npm package of the platform; no session, "
            "no login, no model call) and from the recorded turn "
            f"agent_tree_{PINNED_CLAUDE_CODE_VERSION}.jsonl by tests/real_cli/record.py on {today}"
        ),
        "note": (
            "Message types, subtypes and member names only, no content. Each list of messages "
            "names the members of the message schema in the CLI's file without the envelope "
            "(type, subtype, uuid, session_id), then the members the CLI wrote in the recorded "
            "turn that the schema does not name. workflow_agent lists what the CLI wrote in the "
            "agent entries of workflow_progress. written_only names, per message, the members "
            "of its list that only the recorded turn wrote."
        ),
        **fields,
        "workflow_agent": written["workflow_agent"],
        "written_only": written_only,
    }


# ---- one CLI process against the stand-in ---------------------------------------------------


class Cli:
    """One ``claude -p`` process with stream-json on both sides, as the runner starts it."""

    def __init__(self, program: Path, root: Path, url: str, flags: list[str]) -> None:
        self.root = root
        self.work = root / "work"
        self.work.mkdir(parents=True, exist_ok=True)
        self.out = root / f"stream-{uuid.uuid4().hex[:8]}.jsonl"
        self.err = self.out.with_suffix(".stderr")
        argv = [
            str(program),
            "-p",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--replay-user-messages",
            "--model",
            MODEL,
            *flags,
            "--permission-prompts",
            "none",
        ]
        with self.out.open("wb") as stdout, self.err.open("wb") as stderr:
            self.process = subprocess.Popen(
                argv,
                cwd=self.work,
                env=cli_env(root, url),
                stdin=subprocess.PIPE,
                stdout=stdout,
                stderr=stderr,
            )

    def write(self, value: str) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(user_line(value)[1])
        self.process.stdin.flush()

    def lines(self) -> list[str]:
        return [x for x in self.out.read_text("utf-8").splitlines() if x.startswith("{")]

    def messages(self) -> list[dict[str, Any]]:
        return [json.loads(x) for x in self.lines()]

    def until(self, done: Callable[[list[dict[str, Any]]], bool]) -> None:
        """Wait until ``done`` holds for the messages so far, or the process has ended."""
        deadline = time.monotonic() + WAIT
        while time.monotonic() < deadline:
            if done(self.messages()) or self.process.poll() is not None:
                return
            time.sleep(0.2)
        raise TimeoutError(f"the CLI did not get there; stream: {self.out.read_text()[-2000:]}")

    def until_quiet(
        self,
        done: Callable[[list[dict[str, Any]]], bool],
        quiet: float = QUIET,
        wait: float = WAIT,
    ) -> None:
        """Wait until ``done`` holds and no line came for ``quiet`` seconds.

        The CLI starts a turn of its own for the last notification, so a turn with background
        work is over only once the stream is quiet. The wait is bound, and a CLI that ended
        before ``done`` held is an error: the recording would never be complete.

        Args:
            done: Tells for the messages so far whether the turn and its work are over.
            quiet: The seconds without a new line that count as quiet.
            wait: The bound of the whole wait in seconds.

        Raises:
            RuntimeError: The process ended before ``done`` held.
            TimeoutError: The stream did not come to rest within ``wait``.
        """
        deadline = time.monotonic() + wait
        seen = -1
        while seen != len(self.lines()) or not done(self.messages()):
            if self.process.poll() is not None and not done(self.messages()):
                raise RuntimeError("the CLI ended before the recorded turn was over")
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"the stream did not come to rest; stream: {self.out.read_text()[-2000:]}"
                )
            seen = len(self.lines())
            time.sleep(quiet)

    def close(self) -> int:
        """End the input and return the exit code."""
        assert self.process.stdin is not None
        with contextlib.suppress(BrokenPipeError):
            self.process.stdin.close()
        return self.process.wait(timeout=WAIT)


def _results(messages: list[dict[str, Any]]) -> int:
    return sum(1 for m in messages if m.get("type") == "result")


def _one_turn(program: Path, root: Path, script: Script, flags: list[str], prompt: str) -> Cli:
    with stand_in(script, USAGE) as (url, _):
        cli = Cli(program, root, url, flags)
        try:
            cli.write(prompt)
            cli.until(lambda messages: _results(messages) >= 1)
        finally:
            cli.close()
    return cli


# ---- the recordings -------------------------------------------------------------------------


def api_error_cases(version: str) -> list[tuple[str, ApiError]]:
    """The answers of the API the runner recognises (09 18.9), as the stand-in sends them."""
    major, minor, patch = parse_version(version) or (0, 0, 0)
    too_old = (
        f"Claude Code {version} does not support this model; "
        f"version {major}.{minor}.{patch + 1} or newer is required"
    )
    return [
        (
            "a prompt above the context window",
            ApiError(
                400,
                "invalid_request_error",
                "prompt is too long: 250000 tokens > 200000 maximum",
            ),
        ),
        ("a refused key", ApiError(401, "authentication_error", "invalid x-api-key")),
        (
            "a CLI below the model's minimum",
            ApiError(
                400,
                "invalid_request_error",
                too_old,
                {"error_code": "claude_code_version_too_old"},
            ),
        ),
    ]


def record_api_errors(program: Path, root: Path) -> list[str]:
    """Return the ``assistant`` and ``result`` lines the CLI wrote for each refused request."""
    flags = ["--permission-mode", "dontAsk", "--tools", ""]
    lines: list[str] = []
    for index, (label, error) in enumerate(api_error_cases(PINNED_CLAUDE_CODE_VERSION)):
        session = ["--session-id", str(uuid.uuid4())]
        cli = _one_turn(
            program, root / f"error{index}", lambda _, e=error: e, session + flags, "Hello."
        )
        kept = [x for x in cli.lines() if json.loads(x).get("type") in ("assistant", "result")]
        if len(kept) != 2:
            raise RuntimeError(f"{label}: expected one assistant and one result line")
        lines += kept
        print(f"  {label}: {json.loads(kept[1]).get('result')!r}"[:160])
    return lines


def record_resumed_session(program: Path, root: Path) -> tuple[list[str], list[str]]:
    """Return the transcript after turn one and the stream of the resumed turn two."""
    flags = ["--permission-mode", "dontAsk", "--tools", ""]
    session = str(uuid.uuid4())

    def answer(_: Mapping[str, Any]) -> Answer:
        return [text("Done.")]

    _one_turn(program, root, answer, ["--session-id", session, *flags], "first")
    (path,) = (root / "config" / "projects").glob(f"*/{session}.jsonl")
    kept = ("user", "assistant", "last-prompt", "cost-state")
    transcript = [
        x for x in path.read_text("utf-8").splitlines() if json.loads(x).get("type") in kept
    ]
    resumed = _one_turn(program, root, answer, ["--resume", session, *flags], "second")
    return (
        [x.replace(session, SESSION) for x in transcript],
        [x.replace(session, SESSION) for x in resumed.lines()],
    )


WORKFLOW = """export const meta = {
  name: 'record-tree',
  description: 'Three agents of one phase',
  phases: [{ title: 'Build' }],
}
const labels = ['writer', 'checker', 'review']
const reports = await parallel(labels.map(label => () =>
  agent('WORKFLOW-AGENT ' + label + ': run one command and report.', { label, phase: 'Build' })
))
return { reports }
"""
"""The workflow of the recorded turn: three agents of one phase, each with one command."""


def tree_script(work: Path) -> Script:
    """Return the answers of the recorded turn: the main thread, a subagent, three agents."""
    count = iter(range(1, 1000))

    def tool(name: str, **tool_input: Any) -> dict[str, Any]:
        return {
            "type": "tool_use",
            "id": f"toolu_{next(count):02d}",
            "name": name,
            "input": tool_input,
        }

    def shell(command: str, description: str, **more: Any) -> dict[str, Any]:
        return tool("Bash", command=command, description=description, **more)

    def main_thread(step: int) -> Answer:
        plan: list[Callable[[], Answer]] = [
            lambda: [text("Starting."), shell("echo one", "Print one")],
            lambda: [shell("sleep 8; echo late", "Background job", run_in_background=True)],
            lambda: [shell("sleep 4; echo slow", "Slow foreground command")],
            lambda: [
                tool(
                    "Agent",
                    description="Read the note",
                    prompt="SUBAGENT: run one command, read the note and report.",
                    subagent_type="general-purpose",
                    run_in_background=False,
                )
            ],
            lambda: [tool("Workflow", script=WORKFLOW)],
            lambda: [text("The workflow runs in the background.")],
        ]
        return plan[step]() if step < len(plan) else [text("Noted.")]

    def subagent(step: int) -> Answer:
        plan: list[Callable[[], Answer]] = [
            lambda: [shell("echo sub", "Subagent command")],
            lambda: [tool("Read", file_path=str(work / "note.txt"))],
        ]
        return plan[step]() if step < len(plan) else [text("Subagent report.")]

    def script(body: Mapping[str, Any]) -> Answer:
        messages = body.get("messages") or []
        step = sum(1 for m in messages if m.get("role") == "assistant")
        prompt = json.dumps(messages[:1])
        if "WORKFLOW-AGENT" in prompt:
            return [shell("sleep 3; echo agent", "Agent command")] if step == 0 else [text("Ok.")]
        if "SUBAGENT" in prompt:
            return subagent(step)
        if not body.get("tools"):
            return [text("Ok.")]  # a request of the CLI itself, not of the conversation
        return main_thread(step)

    return script


def _tree_over(messages: list[dict[str, Any]]) -> bool:
    """The turn and its background work are over: no task runs and no turn is open."""
    lists = [m for m in messages if m.get("subtype") == "background_tasks_changed"]
    inits = sum(1 for m in messages if m.get("subtype") == "init")
    workflow_ended = any(
        m.get("subtype") == "task_notification" and str(m.get("task_id", "")).startswith("w")
        for m in messages
    )
    idle = bool(lists) and not lists[-1].get("tasks") and _results(messages) >= inits > 0
    return idle and workflow_ended


def record_agent_tree(program: Path, root: Path) -> list[str]:
    """Return the stream of one turn with a workflow, a subagent and shell tasks."""
    flags = ["--session-id", str(uuid.uuid4()), "--permission-mode", "bypassPermissions"]
    (root / "work").mkdir()
    (root / "work" / "note.txt").write_text("A note.\n", encoding="utf-8")
    with stand_in(tree_script(root / "work"), USAGE) as (url, _):
        cli = Cli(program, root, url, flags)
        try:
            cli.write("Use a workflow: run the plan of the recording.")
            cli.until(_tree_over)
            # The CLI starts a turn of its own for the last notification: wait until it is quiet.
            cli.until_quiet(_tree_over)
        finally:
            code = cli.close()
    if code != 0:
        raise RuntimeError(f"the recorded turn ended with exit code {code}")
    return [x.replace(flags[1], SESSION) for x in cli.lines()]


# ---- a precompiled CLI: no message schema in its file ---------------------------------------

_DISCRIMINATORS = (
    "task_started",
    "task_progress",
    "task_updated",
    "task_notification",
    "background_tasks_changed",
    "api_retry",
    "command_lifecycle",
    "tool_progress",
)
"""The type and subtype values of `SCHEMAS` that no other code of the CLI's file spells."""


def named(data: bytes, name: str) -> bool:
    """Tell whether the CLI's file names ``name``, as UTF-8 or as UTF-16.

    A precompiled build keeps a string with a character beyond Latin-1 (a dash, a quote mark)
    only in its UTF-16 form, where a source build also has it in the UTF-8 text of its source.
    """
    return name.encode() in data or name.encode("utf-16-le") in data


def precompiled(data: bytes) -> bool:
    """Tell whether the CLI's file is a precompiled build (Claude Code 2.1.339 and later).

    Such a build holds the CLI's code compiled, with a table of its strings, but no JavaScript
    source: it names every discriminator of the stream messages, never as a string literal of
    source, so `read_fields` finds no message schema in it.
    """
    return all(named(data, n) for n in _DISCRIMINATORS) and not any(
        b'"' + n.encode() + b'"' in data for n in _DISCRIMINATORS
    )


def name_changes(recorded: Mapping[str, Any], data: bytes) -> tuple[list[str], list[str]]:
    """Return the names of the recorded field table that a precompiled CLI's file no longer has.

    Without a schema in the file this is the check of every recorded member and value, also of
    those the recorded turn does not write: a name that left the file left the CLI.

    Args:
        recorded: ``stream_fields_<pin>.json``.
        data: The bytes of the CLI under test.

    Returns:
        The losses and the dropped names (task types the runner does not map, `UNREAD_GONE`),
        each as ``"<table>: <name>"``.
    """
    lost: list[str] = []
    dropped: list[str] = []
    for name, members in recorded["messages"].items():
        for m in members:
            if not named(data, m):
                gone = m in UNREAD_GONE.get(name, ())
                (dropped if gone else lost).append(f"{name}: {m}")
    for key in ("background_task", "usage", "task_status", "command_states", "workflow_agent"):
        lost += [f"{key}: {m}" for m in recorded[key] if not named(data, m)]
    for task_type in recorded["task_types"]:
        if not named(data, task_type):
            unread = task_type not in READ_TASK_TYPES
            (dropped if unread else lost).append(f"task_types: {task_type}")
    if not named(data, recorded["workflow_task_type"]):
        lost.append(f"workflow_task_type: {recorded['workflow_task_type']}")
    return lost, dropped


def _turn_values(messages: list[dict[str, Any]]) -> dict[str, set[str]]:
    """Return what a turn wrote besides the message members: nested members and values."""
    found: dict[str, set[str]] = {
        "background_task": set(),
        "usage": set(),
        "task_status": set(),
        "command_states": set(),
        "task_types": set(),
    }
    for message in messages:
        subtype = message.get("subtype")
        if subtype == "background_tasks_changed":
            for entry in message.get("tasks") or []:
                if isinstance(entry, dict):
                    found["background_task"].update(entry)
        if subtype in ("task_progress", "task_notification") and isinstance(
            message.get("usage"), dict
        ):
            found["usage"].update(message["usage"])
        if subtype == "task_notification" and isinstance(message.get("status"), str):
            found["task_status"].add(message["status"])
        if message.get("type") == "command_lifecycle" and isinstance(message.get("state"), str):
            found["command_states"].add(message["state"])
        if subtype == "task_started" and isinstance(message.get("task_type"), str):
            found["task_types"].add(message["task_type"])
    return found


def turn_changes(
    recorded: Mapping[str, Any],
    recorded_turn: list[dict[str, Any]],
    fresh_turn: list[dict[str, Any]],
) -> tuple[list[str], list[str], list[str]]:
    """Compare the recorded turn of the pin with the same turn of a precompiled CLI.

    The turn is the scenario of `record_agent_tree`, run against the stand-in. Every message
    the recorded turn wrote must come again with every member it had there, and so must every
    member of a workflow agent entry, of a background task entry and of a task's ``usage``. A
    task status or command state the field table does not list fails (the runner maps each
    value, 09 18.4); a task type the recorded turn started that the fresh one does not is lost
    when the runner maps it (`READ_TASK_TYPES`) and dropped otherwise.

    Args:
        recorded: ``stream_fields_<pin>.json``.
        recorded_turn: The messages of ``agent_tree_<pin>.jsonl``.
        fresh_turn: The messages of the same turn of the CLI under test.

    Returns:
        The losses, the additions and the dropped task types, each as ``"<table>: <member>"``;
        only losses fail.
    """
    lost: list[str] = []
    added: list[str] = []
    dropped: list[str] = []
    old, new = written_members(recorded_turn), written_members(fresh_turn)
    for name, members in sorted(old["messages"].items()):
        now = new["messages"].get(name)
        if now is None:
            lost.append(f"{name}: the message")
            continue
        lost += [f"{name}: {m}" for m in sorted(members - now)]
        added += [f"{name}: {m}" for m in sorted(now - members)]
    added += [
        f"{name}: the message" for name in sorted(set(new["messages"]) - set(old["messages"]))
    ]
    lost += [
        f"workflow_agent: {m}" for m in old["workflow_agent"] if m not in new["workflow_agent"]
    ]
    added += [
        f"workflow_agent: {m}" for m in new["workflow_agent"] if m not in old["workflow_agent"]
    ]
    was, now_values = _turn_values(recorded_turn), _turn_values(fresh_turn)
    for key in ("background_task", "usage"):
        lost += [f"{key}: {m}" for m in sorted(was[key] - now_values[key])]
        added += [f"{key}: {m}" for m in sorted(now_values[key] - was[key])]
    for key in ("task_status", "command_states"):
        lost += [
            f"{key}: {v!r} is not recorded" for v in sorted(now_values[key] - set(recorded[key]))
        ]
    for task_type in sorted(was["task_types"] - now_values["task_types"]):
        (lost if task_type in READ_TASK_TYPES else dropped).append(f"task_types: {task_type}")
    added += [
        f"task_types: {t}" for t in sorted(now_values["task_types"] - set(recorded["task_types"]))
    ]
    return lost, added, dropped


def _as_recorded(message: dict[str, Any]) -> dict[str, Any]:
    """Return a message of a fresh turn as the recording keeps it (`Cleaner`: ``system/init``)."""
    if message.get("type") == "system" and message.get("subtype") == "init":
        return {k: message[k] for k in _INIT_MEMBERS if k in message}
    return message


def precompiled_changes(
    program: Path, data: bytes, recorded: Mapping[str, Any]
) -> tuple[list[str], list[str], list[str]]:
    """Hold a precompiled CLI against the recordings of the pin (FIX-RUNNER-PRECOMPILED-CLI).

    Its file holds no message schema, so the field table is held in two parts: every recorded
    name must still be in the file (`name_changes`), and the recorded turn run again against the
    stand-in must write what it wrote at the pin (`turn_changes`). Free like the recording: no
    login, no credential and no model call.

    Returns:
        The losses, the additions and the dropped task types, as `field_changes` does.
    """
    turn = RECORDING / f"agent_tree_{PINNED_CLAUDE_CODE_VERSION}.jsonl"
    recorded_turn = [json.loads(x) for x in turn.read_text("utf-8").splitlines()]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "tree"
        if found := private_ancestors(root / "work"):
            raise RuntimeError(f"the temporary folder lies below {found[0].parent}")
        root.mkdir()
        fresh_turn = [_as_recorded(json.loads(x)) for x in record_agent_tree(program, root)]
    lost, dropped = name_changes(recorded, data)
    turn_lost, added, turn_dropped = turn_changes(recorded, recorded_turn, fresh_turn)
    return lost + turn_lost, added, dropped + turn_dropped


# ---- cleaning and writing -------------------------------------------------------------------


class Cleaner:
    """Replaces what names the recording host: the temporary folder and the CLI's task folder."""

    def __init__(self, root: Path) -> None:
        forms = {str(root), str(root.resolve())}
        self._forms = sorted(forms, key=len, reverse=True)
        self._flat = sorted({re.sub(r"[^A-Za-z0-9]", "-", f) for f in forms}, key=len, reverse=True)
        self._forbidden = [str(Path.home()), getpass.getuser()]

    def line(self, raw: str) -> str:
        """Return one recorded line without the paths of the recording host."""
        doc = json.loads(raw)
        if doc.get("type") == "system" and doc.get("subtype") == "init":
            doc = {k: doc[k] for k in _INIT_MEMBERS if k in doc}
        out = json.dumps(doc, separators=(",", ":"))
        for form in self._forms:
            out = re.sub(re.escape(form) + r"(?:/[0-9a-z]+)?/work", "/work", out)
            out = out.replace(form, "/record")
        for flat in self._flat:
            out = re.sub(re.escape(flat) + r"(?:-[0-9a-z]+)?-work", "-work", out)
        out = re.sub(r"/(?:private/)?tmp/claude-\d+/", "/tmp/claude/", out)
        for word in self._forbidden:
            if word and word in out:
                raise RuntimeError("a recorded line names the home folder or the user")
        return out


def _write(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    print(f"wrote {path.relative_to(TESTS.parent)} ({len(lines)} lines)")


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(TESTS.parent)}")


def resumed_meta(today: str) -> dict[str, Any]:
    """Return ``meta.json`` of the resumed session recording."""
    return {
        "cli_version": PINNED_CLAUDE_CODE_VERSION,
        "origin": (
            f"recorded {today} by tests/real_cli/record.py: the pinned CLI against a local "
            "stand-in of the Messages API on loopback (fixed answer, 1200 input, 40 output, 500 "
            "cache read and 300 cache write tokens per request), its own CLAUDE_CONFIG_DIR, no "
            "credential and no model call; turn 1 with --session-id, turn 2 with --resume of the "
            "same session"
        ),
        "files": {
            "transcript.jsonl": (
                "the session transcript after turn 1 (projects/<folder>/<session>.jsonl), "
                "reduced to its user, assistant, last-prompt and cost-state lines; the "
                "cost-state line is what turn 2 restored"
            ),
            "stream_resumed.jsonl": (
                "the stream-json output of turn 2 (--resume); the init message reduced to the "
                "fields the runner reads"
            ),
        },
        "note": (
            "Paths replaced by /work; the session reference is invented. The result of the "
            "resumed turn counts modelUsage and total_cost_usd for the whole session (turn 1 "
            "plus turn 2), while its usage counts turn 2 only."
        ),
    }


# ---- background sessions ---------------------------------------------------------------------

_DAEMON_DIR = re.compile(r"/(?:private/)?tmp/cc-daemon-\d+/[0-9a-f]+")
_REQUEST_MEMBERS = ("type", "sessionId", "timestamp", "version", "querySource")


def reduced_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return a transcript record as a recording keeps it.

    An ``api-request`` record keeps its envelope and, of ``params``, the model and the betas:
    the rest describes the request of the recording host's CLI and is not read.
    """
    if record.get("type") != "api-request":
        return dict(record)
    params = record.get("params")
    kept: dict[str, Any] = {k: record[k] for k in _REQUEST_MEMBERS if k in record}
    if isinstance(params, Mapping):
        kept["params"] = {k: params[k] for k in ("model", "betas") if k in params}
    return kept


def background_meta(today: str, after_turn: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``meta.json`` of the background recording."""
    return {
        "cli_version": PINNED_CLAUDE_CODE_VERSION,
        "origin": (
            f"recorded {today} by tests/real_cli/record.py: background sessions of the pinned "
            "CLI (claude --bg) against a local stand-in of the Messages API on loopback, with "
            "a configuration folder of its own, a key helper that prints a dummy key and a "
            "trust entry for the working folder; no login and no model call"
        ),
        "files": {
            "launch.json": "what the launch command printed per case, with its exit code",
            "sessions.json": "one entry of claude agents --json --all per state",
            "commands.json": "what stop, rm and daemon status printed, with their exit codes",
            "transcript_<scenario>.jsonl": (
                "the session transcript of a scenario, reduced to the record types the runner "
                "reads (of the attachments only queued_command); every other type is dropped, "
                "among them session-owner and the attachments session_context and "
                "credential_org, which hold account identifiers"
            ),
            "transcript_login.jsonl": (
                "one turn of a session that got a dummy token in the place of the key helper, "
                "so its request record lists the beta of a request on a stored login; the "
                "token is no credential, and a proxy on loopback that refuses every request "
                "was the only way out of the CLI but the stand-in"
            ),
            "stream_<scenario>.jsonl": (
                "the stream-json output of the same scenario as a print turn (claude -p); the "
                "init message reduced to the fields the runner reads"
            ),
            "transcript_fields.json": (
                "the members the CLI wrote per transcript record type and in an entry of the "
                "session list (names only)"
            ),
        },
        "after_turn": dict(after_turn),
        "note": (
            "Paths replaced by /work and /record. after_turn lists, per scenario, the status "
            "the session list showed after each turn end. Every answer comes from the "
            "stand-in, so no recording holds a text of a person."
        ),
    }


def write_background(recorded: Mapping[str, Any], clean: Cleaner, today: str) -> None:
    """Write the folder ``background_<v>`` from what `record_background` returned."""
    folder = RECORDING / f"background_{PINNED_CLAUDE_CODE_VERSION}"

    def document(value: Any) -> Any:
        return json.loads(_DAEMON_DIR.sub("/tmp/cc-daemon/dir", clean.line(json.dumps(value))))

    for name, records in recorded["transcripts"].items():
        lines = [clean.line(json.dumps(reduced_record(r))) for r in records]
        _write(folder / f"transcript_{name}.jsonl", lines)
    for name, stream in recorded["streams"].items():
        _write(folder / f"stream_{name}.jsonl", [clean.line(x) for x in stream])
    for name in ("launch", "sessions", "commands"):
        _write_json(folder / f"{name}.json", document({"cases": recorded[name]})["cases"])
    _write_json(folder / "transcript_fields.json", dict(recorded["fields"]))
    _write_json(folder / "meta.json", background_meta(today, recorded["after_turn"]))


def _roots(base: Path, names: tuple[str, ...]) -> Iterator[Path]:
    for name in names:
        root = base / name
        root.mkdir()
        yield root


def _program(name: str) -> Path:
    found = find_program(name, clean_path(os.environ.get("PATH", "")))
    if found is None:
        raise SystemExit(f"record: {name} is not installed")
    return Path(found).resolve()


def main(argv: list[str] | None = None) -> int:
    """Record every fixture of the pinned CLI; see the module docstring."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--claude-bin",
        default=os.environ.get("CLAUDE_CODE_RUNNER_CLAUDE_BIN", "claude"),
        help="the pinned CLI (default: CLAUDE_CODE_RUNNER_CLAUDE_BIN, else claude in PATH)",
    )
    parser.add_argument(
        "--only",
        choices=("background",),
        help="record only this part: background (the folder background_<v>)",
    )
    args = parser.parse_args(argv)
    program = _program(args.claude_bin)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        if found := private_ancestors(base / "work"):
            raise SystemExit(f"record: the temporary folder lies below {found[0].parent}")
        probe = subprocess.run(
            [str(program), "--version"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
            cwd=base,
            env={"HOME": str(base), "PATH": os.environ.get("PATH", "/usr/bin:/bin")},
        )
        version = ".".join(map(str, parse_version(probe.stdout) or ()))
        if version != PINNED_CLAUDE_CODE_VERSION:
            raise SystemExit(
                f"record: the CLI is {version or 'unreadable'}, the pin is "
                f"{PINNED_CLAUDE_CODE_VERSION}; move the pin first"
            )
        if precompiled(cli_bytes(program)):
            raise SystemExit(
                f"record: Claude Code {version} is a precompiled build; its file holds no message "
                "schema, so stream_fields_<v>.json cannot be recorded from it "
                "(FIX-RUNNER-PRECOMPILED-CLI)"
            )
        today = datetime.now(UTC).date().isoformat()
        pin = PINNED_CLAUDE_CODE_VERSION
        print(f"recording Claude Code {pin} against the local stand-in (no login, no model call)")
        tree_root, resume_root, error_root, bg_root = _roots(
            base, ("tree", "resume", "errors", "bg")
        )
        print("recording background sessions (about two minutes)")
        write_background(record_background(program, bg_root), Cleaner(bg_root), today)
        if args.only == "background":
            return 0
        tree = [Cleaner(tree_root).line(x) for x in record_agent_tree(program, tree_root)]
        _write(RECORDING / f"agent_tree_{pin}.jsonl", tree)
        fields = fields_document(cli_bytes(program), [json.loads(x) for x in tree], today)
        _write_json(RECORDING / f"stream_fields_{pin}.json", fields)
        transcript, stream = record_resumed_session(program, resume_root)
        clean = Cleaner(resume_root)
        folder = RECORDING / f"resumed_session_{pin}"
        _write(folder / "transcript.jsonl", [clean.line(x) for x in transcript])
        _write(folder / "stream_resumed.jsonl", [clean.line(x) for x in stream])
        _write_json(folder / "meta.json", resumed_meta(today))
        print("capturing the API errors (the refused key takes about three minutes)")
        errors = [Cleaner(error_root).line(x) for x in record_api_errors(program, error_root)]
        _write(CAPTURED / f"api_errors_{pin}.jsonl", errors)
    return 0


if __name__ == "__main__":
    sys.exit(main())
