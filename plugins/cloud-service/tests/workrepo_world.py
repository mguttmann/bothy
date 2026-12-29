# SPDX-License-Identifier: Apache-2.0
"""A target repository, a work repository and cloud machines, all of them local folders."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import entries
import pytest

from bothy_cloud_service import _session_order
from bothy_cloud_service.workrepo import (
    Finished,
    Prepared,
    WorkOrder,
    WorkRepoSettings,
    WorkRepository,
    find_result,
)

ORDER = "order-0001"


def git(folder: Path, *arguments: str, text: str | None = None) -> str:
    """Run git as a developer would, without the settings of the machine that runs the test."""
    environment = {name: value for name, value in os.environ.items() if name[:4] != "GIT_"}
    environment.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    environment["XDG_CONFIG_HOME"] = "/dev/null"  # holds a list of ignored files
    for role in ("AUTHOR", "COMMITTER"):
        environment[f"GIT_{role}_NAME"] = "Alex"
        environment[f"GIT_{role}_EMAIL"] = "alex@example.com"
    return subprocess.run(
        ["git", *arguments],  # noqa: S607 - git of the machine
        cwd=folder,
        env=environment,
        input=text,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()


def nested(folder: Path, levels: int, width: int = 10) -> str:
    """Write a tree that holds the same subtree `width` times per level; return its ID.

    It is written by one git call that reads no tree back. Expanding it gives `width ** levels`
    files, so only a small one may ever reach a git call that walks it.
    """
    child = git(folder, "hash-object", "-w", "--stdin", text="x")
    kind, mode, texts = "blob", "100644", []
    for _ in range(levels):
        names = [f"{number:02d}" for number in range(width)]
        texts.append("".join(f"{mode} {kind} {child}\t{name}\n" for name in names))
        stored = b"".join(
            f"{mode.lstrip('0')} {name}\0".encode() + bytes.fromhex(child) for name in names
        )
        head = f"tree {len(stored)}\0".encode()
        child = hashlib.sha1(head + stored, usedforsecurity=False).hexdigest()
        kind, mode = "tree", "040000"
    assert git(folder, "mktree", "--missing", "--batch", text="\n".join(texts)).endswith(child)
    return child


def raw_tree(folder: Path, *parts: tuple[bytes, bytes, str]) -> str:
    """Write a tree with exactly these modes, names and objects, as no git would."""
    data = b"".join(mode + b" " + name + b"\0" + bytes.fromhex(of) for mode, name, of in parts)
    made = subprocess.run(
        ["git", "hash-object", "-t", "tree", "-w", "--stdin", "--literally"],  # noqa: S607 - git
        cwd=folder,
        input=data,
        capture_output=True,
        check=True,
    )
    return made.stdout.decode().strip()


class Machine:
    """One cloud machine: a clone of the launch folder and the session on it."""

    def __init__(self, world: WorkWorld, name: str, session: str) -> None:
        self.world, self.session = world, session
        self.root = world.folder / name
        git(world.folder, "clone", "--quiet", str(world.prepared.folder), str(self.root))
        self.repo = self.root / "repo"

    def run(self, *command: str, given: dict[str, Any] | None = None) -> tuple[int, str]:
        """Run one command of the session's tool; return its exit code and output."""
        patch, capture = self.world.patch, self.world.capture
        patch.setenv("CLAUDE_CODE_REMOTE", "true")
        patch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", self.session)
        patch.setattr("sys.stdin", io.StringIO(json.dumps(given or {})))
        capture.readouterr()
        code = _session_order.main([*command], self.root)
        return code, capture.readouterr().out

    def denied(self, tool: str = "Bash", **given: Any) -> str | None:
        """Why the guard refuses `tool`, None when it lets it pass."""
        code, out = self.run("guard", given={"tool_name": tool, "tool_input": given})
        assert code == 0
        if not out:
            return None
        answer = json.loads(out)["hookSpecificOutput"]
        assert (answer["hookEventName"], answer["permissionDecision"]) == ("PreToolUse", "deny")
        return str(answer["permissionDecisionReason"])

    def state(self, **values: Any) -> dict[str, Any]:
        """The state file, after changing `values` in it."""
        path = self.root / ".bothy" / "state.json"
        state = {**json.loads(path.read_text(encoding="utf-8")), **values}
        path.write_text(json.dumps(state), encoding="utf-8")
        return state

    def commit(self, files: dict[str, str | bytes], text: str = "work") -> str:
        """Commit `files` in the code as the session would; return the commit."""
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode() if isinstance(content, str) else content)
        git(self.repo, "add", "--all")
        git(self.repo, "commit", "--quiet", "-m", text)
        return git(self.repo, "rev-parse", "HEAD")

    def finish(self) -> Finished:
        """Finish the order; return what the host reads from the transcript."""
        code, out = self.run("finish")
        assert code == 0, out
        found = find_result(transcript("finish", out), self.world.prepared.order)
        assert found is not None
        return found


def transcript(command: str, out: str) -> list[dict[str, Any]]:
    """The entries of one call of the session's tool."""
    return [
        entries.calls("Bash", "t1", command=f"python3 .bothy/order.py {command}"),
        entries.returns("t1", out),
    ]


class WorkWorld:
    """All repositories of one test, with one prepared and published order."""

    def __init__(
        self,
        folder: Path,
        patch: pytest.MonkeyPatch,
        capture: pytest.CaptureFixture[str],
        **limits: Any,
    ) -> None:
        self.folder, self.patch, self.capture = folder, patch, capture
        self.remote = folder / "work.git"
        self.target = folder / "target"
        self.target.mkdir()
        git(folder, "init", "--quiet", "--bare", str(self.remote))
        git(self.target, "init", "--quiet", "--initial-branch=main")
        (self.target / "docs").mkdir()
        (self.target / "docs" / "a.txt").write_text("first\n", encoding="utf-8")
        (self.target / "CLAUDE.md").write_text("Rules of the target.\n", encoding="utf-8")
        git(self.target, "add", "--all")
        git(self.target, "commit", "--quiet", "-m", "first")
        self.base = git(self.target, "rev-parse", "HEAD")
        rules = folder / "rules.md"
        rules.write_text("Always test first.\n", encoding="utf-8")
        self.settings = WorkRepoSettings(
            host_url=str(self.remote),
            session_url=str(self.remote),
            repository=folder / "bare.git",
            folder=folder / "orders",
            rules_file=rules,
            git_timeout=30.0,
            **limits,
        )
        self.host = WorkRepository(self.settings)
        self.order = WorkOrder(ORDER, "Change the text.", str(self.target))
        self.prepared: Prepared = self.host.prepare(self.order, self.base, {})
        self.host.publish(self.prepared)

    def machine(self, name: str = "machine", session: str = "cse_first") -> Machine:
        """A new machine whose session has not started yet."""
        return Machine(self, name, session)

    def started(self) -> Machine:
        """A machine whose session holds the order."""
        machine = self.machine()
        assert machine.run("start")[0] == 0
        return machine

    def branches(self) -> dict[str, str]:
        """The branches of the work repository."""
        form = "--format=%(refname:lstrip=2) %(objectname)"
        lines = git(self.remote, "for-each-ref", form, "refs/heads").splitlines()
        return dict(line.split(" ", 1) for line in lines)
