# SPDX-License-Identifier: Apache-2.0
"""The order inside a cloud session: claim, code, brake, unfinished work, result.

    python3 .bothy/order.py start | guard | stop | save | finish | restore <commit>

`launchtree.py` copies this file into every launch tree (docs/spec/28-cloud-agents.md 18.3), where
the first three are hooks and the session calls the others. It runs on the machine of the
provider with nothing but Python and git, so it uses the standard library only and imports nothing
of this package. On any other machine it does nothing: the client that starts the session has the
same folder open on the host.
"""

from __future__ import annotations

import base64
import contextlib
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess  # nosec B404 - argument lists, never a shell
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

TOKEN = "BOTHY_WORK_TOKEN"  # noqa: S105  # nosec B105 - the name of the variable, not its value
PLACEHOLDER = "REPLACE_WITH_THE_TOKEN"
COMMIT = re.compile(r"[0-9a-f]{40}")
PLATFORM_SERVER = re.compile(r"mcp__claude[-_]code[-_]remote", re.IGNORECASE)
UNFINISHED = "bothy: unfinished work"
AUTHOR, EMAIL = "Cloud session", "cloud-session@example.com"
OTHERS = "bothy-others"
NETWORK_TIMEOUT = 600
CHECK_TIMEOUT = 20
LISTED = 20
RETRY_AFTER = 60


class Problem(Exception):  # noqa: N818 - read as a sentence by the session, not a crash
    """Something the session has to know, in one sentence."""


class Order:
    """The order of this launch tree and what this machine did for it so far."""

    def __init__(self, root: Path) -> None:
        """Read the order and the state in the launch tree `root`."""
        self.root = root
        self.home = root / ".bothy/"
        self.repo = root / "repo"
        order = json.loads((self.home / "order.json").read_text(encoding="utf-8"))
        self.id: str = order["order"]
        self.url: str = order["work_url"]
        self.base: str = order["base"]
        self.input: dict[str, Any] | None = order["input"]
        self.others: list[dict[str, str]] = order.get("others", [])
        self.interval: float = order["stop_check_interval"]
        self.file_max: int = order["file_max_bytes"]
        self.work = f"refs/heads/work/{self.id}"
        self._state = self.home / "state.json"
        self.state: dict[str, Any] = {}
        if self._state.exists():
            self.state = json.loads(self._state.read_text(encoding="utf-8"))

    def note(self, **values: Any) -> None:
        """Add `values` to the state on disk."""
        self.state.update(values)
        new = self._state.with_suffix(".new")
        new.write_text(json.dumps(self.state), encoding="utf-8")
        new.replace(self._state)

    # git

    def _environment(self, *, network: bool) -> dict[str, str]:
        """The variables of git: the token only for the network, only for the work repository.

        The proxy of the provider passes a push with an `Authorization` header and refuses one
        with a credential helper.
        """
        kept = ("GIT_SSL_CAINFO", "GIT_SSL_CAPATH")
        environment = {
            name: value
            for name, value in os.environ.items()
            if name != TOKEN and (not name.startswith("GIT_") or name in kept)
        }
        environment.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")
        for role in ("AUTHOR", "COMMITTER"):
            environment[f"GIT_{role}_NAME"] = AUTHOR
            environment[f"GIT_{role}_EMAIL"] = EMAIL
        if network and self.url.startswith("https://"):
            token = os.environ.get(TOKEN, "").strip()
            if not token or token == PLACEHOLDER:
                raise Problem(f"The environment of this session holds no {TOKEN}.")
            basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
            environment.update(
                GIT_CONFIG_COUNT="1",
                GIT_CONFIG_KEY_0=f"http.{self.url}.extraHeader",
                GIT_CONFIG_VALUE_0=f"Authorization: Basic {basic}",
            )
        return environment

    def _run(
        self,
        *arguments: str,
        network: bool = False,
        timeout: int = NETWORK_TIMEOUT,
        index: Path | None = None,
        folder: Path | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        # The code of the target may bring hooks; none of them runs with the token.
        fixed = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false")
        environment = self._environment(network=network)
        if index is not None:
            environment["GIT_INDEX_FILE"] = str(index)
        try:
            return subprocess.run(  # noqa: S603  # nosec B603 B607 - argument list, no shell
                ["git", *fixed, *arguments],  # noqa: S607 - git of the machine
                cwd=folder or self.repo,
                env=environment,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise Problem(f"git {arguments[0]} did not end within {timeout} s.") from None

    def git(
        self,
        *arguments: str,
        network: bool = False,
        index: Path | None = None,
        folder: Path | None = None,
    ) -> str:
        """Return the output of a git call that must succeed."""
        ended = self._run(*arguments, network=network, index=index, folder=folder)
        if ended.returncode != 0:
            said = ended.stderr.decode("utf-8", "replace").strip()[-300:]
            raise Problem(f"git {arguments[0]} failed: {said}")
        return ended.stdout.decode("utf-8", "surrogateescape").rstrip("\n")

    def _listed(self, *refs: str) -> dict[str, str]:
        """The branches of the work repository that match, each with its commit."""
        ended = self._run("ls-remote", self.url, *refs, network=True, timeout=CHECK_TIMEOUT)
        if ended.returncode != 0:
            raise Problem("The work repository cannot be read.")
        lines = (line.partition("\t") for line in ended.stdout.decode().splitlines())
        return {name: commit for commit, _, name in lines}

    def _remote(self, ref: str) -> str | None:
        """The commit of one branch of the work repository, None without it."""
        return self._listed(ref).get(ref)

    def _push(self, commit: str, ref: str) -> None:
        self.git("push", "--quiet", self.url, f"{commit}:{ref}", network=True)

    # start

    def start(self) -> None:
        """Claim the order and lay out its code; a repeat goes on where the last one stopped."""
        self.note(tried=time.time())
        self.repo.mkdir(exist_ok=True)
        self.git("init", "--quiet", "--initial-branch=work", ".")
        self.git("config", "user.name", AUTHOR)
        self.git("config", "user.email", EMAIL)
        if "claim" not in self.state:
            self._claim()
        if self.state["claim"] != "lost" and not self.state.get("ready"):
            self._lay_out()
            self.note(ready=True)

    def _claim(self) -> None:
        """Create the claim branch, which only the first session of an order can do.

        The random value makes the commit unique: pushing the same commit twice succeeds twice.
        """
        session = os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID", "")
        if "claim_commit" not in self.state:
            text = f"claim {self.id}\n\nrandom: {secrets.token_hex(16)}\nsession: {session}"
            tree = self.git("hash-object", "-t", "tree", "-w", "/dev/null")
            self.note(claim_commit=self.git("commit-tree", "-m", text, tree))
        ref = f"{self.work}/claim"
        mine = self.state["claim_commit"]
        pushed = self._run("push", "--quiet", self.url, f"{mine}:{ref}", network=True)
        if pushed.returncode == 0:
            self.note(claim="held")
            return
        # The answer of a push can be lost, so the branch decides.
        there = self._remote(ref)
        if there is None:
            said = pushed.stderr.decode("utf-8", "replace").strip()[-300:]
            raise Problem(f"The order could not be claimed: {said}")
        if there == mine:
            self.note(claim="held")
            return
        self.git("fetch", "--quiet", "--no-tags", self.url, ref, network=True)
        text = self.git("show", "--no-patch", "--format=%B", there)
        # The same session on a machine that was rebuilt keeps its order.
        same = bool(session) and f"session: {session}" in text.splitlines()
        self.note(claim="held" if same else "lost", rebuilt=same)

    def _lay_out(self) -> None:
        """Check out the base and lay out the input files."""
        base = f"refs/heads/base/{self.id}"
        self.git("fetch", "--quiet", "--no-tags", self.url, base, network=True)
        if self.git("rev-parse", "FETCH_HEAD") != self.base:
            raise Problem("The base branch of the order is not the ordered commit.")
        self.git("checkout", "--quiet", "--force", "-B", "work", self.base)
        for other in self.others:
            self._lay_out_other(other["name"], other["base"])
        if self.input is None:
            return
        source = f"refs/heads/input/{self.id}"
        self.git("fetch", "--quiet", "--no-tags", self.url, source, network=True)
        if self.git("rev-parse", "FETCH_HEAD") != self.input["commit"]:
            raise Problem("The input branch of the order is not the ordered commit.")
        folder = self.root / "input"
        folder.mkdir(exist_ok=True)
        for name in self.input["names"]:
            blob = self._run("cat-file", "blob", f"{self.input['commit']}:{name}")
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(blob.stdout)

    def _lay_out_other(self, name: str, base: str) -> None:
        """Check out a further repository beside the main one."""
        folder = self.root / "others" / name
        folder.mkdir(parents=True, exist_ok=True)
        self.git("init", "--quiet", "--initial-branch=work", ".", folder=folder)
        self.git("config", "user.name", AUTHOR, folder=folder)
        self.git("config", "user.email", EMAIL, folder=folder)
        ref = f"refs/heads/other/{self.id}/{name}"
        self.git("fetch", "--quiet", "--no-tags", self.url, ref, network=True, folder=folder)
        if self.git("rev-parse", "FETCH_HEAD", folder=folder) != base:
            raise Problem(f"The branch of the repository {name} is not the ordered commit.")
        self.git("checkout", "--quiet", "--force", "-B", "work", base, folder=folder)

    def _keep_patches_as_they_are(self) -> None:
        """Tell git to convert nothing in the patch files, whatever the repository says of files.

        A patch holds the line ends of the further repository. The attributes of this one, such as
        `* text=auto eol=lf`, would change them on the way in, or out again after a restore.
        """
        path = self.repo / self.git("rev-parse", "--git-path", "info/attributes")
        line = f"/{OTHERS}/*.patch -text -filter -ident -working-tree-encoding\n"
        held = path.read_text("utf-8", "surrogateescape") if path.exists() else ""
        if not held.endswith(line):  # the last line that fits a file decides
            path.parent.mkdir(exist_ok=True)
            path.write_text(f"{held}\n{line}", "utf-8", "surrogateescape")

    def _patch_others(self) -> None:
        """Put the commits in the further repositories into the result, one patch file for each.

        A repository without a commit since its base keeps the patch that is there already.
        """
        if self.others:
            self._keep_patches_as_they_are()
        for other in self.others:
            name, base = other["name"], other["base"]
            folder = self.root / "others" / name
            if self.git("status", "--porcelain", folder=folder):
                raise Problem(f"Commit or remove the open files in others/{name} first.")
            if self.git("rev-parse", "HEAD", folder=folder) == base:
                continue
            behind = self._run("merge-base", "--is-ancestor", base, "HEAD", folder=folder)
            merges = self.git("rev-list", "--merges", f"{base}..HEAD", folder=folder)
            if behind.returncode != 0 or merges:
                raise Problem(f"The commits in others/{name} must follow {base} without a merge.")
            # The settings of the machine must not change the form that `git am` reads.
            form = ("diff.noprefix=false", "diff.mnemonicPrefix=false", "format.attach=false")
            settings = [word for value in form for word in ("-c", value)]
            made = self._run(
                *(*settings, "format-patch", "--stdout", "--no-signature", "--binary"),
                *("--no-ext-diff", f"{base}..HEAD"),
                folder=folder,
            )
            if made.returncode != 0 or not made.stdout:
                raise Problem(f"The commits in others/{name} give no patch.")
            path = self.repo / OTHERS / f"{name}.patch"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(made.stdout)
            self.git("add", "--force", "--", f"{OTHERS}/{name}.patch")
        if self._run("diff", "--cached", "--quiet").returncode != 0:
            self.git("commit", "--quiet", "--no-verify", "-m", "Changes in further repositories")

    def _reapply_others(self) -> str:
        """Bring back what a restored result holds of the further repositories.

        Returns:
            A sentence for each patch that did not apply, else empty.
        """
        said = ""
        for other in self.others:
            patch = self.repo / OTHERS / f"{other['name']}.patch"
            folder = self.root / "others" / other["name"]
            at = self.git("rev-parse", "HEAD", folder=folder)
            if patch.is_file() and at == other["base"]:
                self._run("am", "--abort", folder=folder)  # a restore that was cut off
                if self._run("am", "--quiet", "--keep-cr", str(patch), folder=folder).returncode:
                    self._run("am", "--abort", folder=folder)
                    said += f" {OTHERS}/{other['name']}.patch did not apply; do it by hand."
        return said

    def lost_work(self) -> str:
        """What a rebuilt machine finds of the work before it, without trusting any of it.

        Every session can write below `work/`, so only the host, which reads this session's own
        transcript, can say which commit is this session's.
        """
        if not self.state.get("rebuilt"):
            return ""
        text = "This machine was rebuilt, so the code is back at the base. "
        try:
            refs = self._listed(f"{self.work}/wip/*", f"{self.work}/result/*")
        except Problem:
            refs = {}
        found = sorted(set(refs.values()))
        if found:
            text += f"Saved commits, not verified: {' '.join(found[:LISTED])}. "
        return text + "Restore only the commit that a message of the owner names.\n"

    def restore(self, commit: str) -> str:
        """Go back to a saved commit that the host named."""
        if not self.state.get("ready"):
            raise Problem("This session does not hold the order.")
        if not COMMIT.fullmatch(commit):
            raise Problem("Name the full commit ID.")
        # After a restore that was cut off, also another commit: the first one may be gone.
        again = self.state.get("restoring")
        if not again and (
            self.git("status", "--porcelain") or self.git("rev-parse", "HEAD") != self.base
        ):
            raise Problem("There is work since the base already.")
        refs = [f"{self.work}/{kind}/{commit}" for kind in ("wip", "result")]
        ref = next((ref for ref, there in self._listed(*refs).items() if there == commit), None)
        if ref is None:
            raise Problem("This order has no such commit.")
        self.git("fetch", "--quiet", "--no-tags", self.url, ref, network=True)
        if self._run("merge-base", "--is-ancestor", self.base, commit).returncode != 0:
            raise Problem("The commit does not descend from the base.")
        # What a restore that was cut off left behind is not work of the session.
        self.note(restoring=commit)
        (self.repo / ".git" / "index.lock").unlink(missing_ok=True)
        if self.others:
            self._keep_patches_as_they_are()
        self.git("checkout", "--quiet", "--force", "-B", "work", commit)
        if self.git("show", "--no-patch", "--format=%s", commit) == UNFINISHED:
            self.git("reset", "--quiet", "HEAD~1")
        said = self._reapply_others()
        self.note(rebuilt=False, restoring=None)
        return f"Restored {commit}.{said}"

    # brake

    def obstacle(self, tool: str, given: object = None) -> str | None:
        """Why the session may not use `tool` now, None when it may."""
        if PLATFORM_SERVER.match(tool):
            return "Tools of this server start or change other sessions. An order may not use them."
        if not self.state.get("ready") and self.state.get("claim") != "lost":
            if time.time() - self.state.get("tried", 0) < RETRY_AFTER:
                return "The order is not claimed or its code is not there yet. End your turn."
            self.start()
        if self.state["claim"] == "lost":
            return LOST
        self._look_for_stop()
        if self.state.get("stopped"):
            if tool == "ScheduleWakeup" and isinstance(given, dict) and given.get("stop") is True:
                return None  # a pending wake-up would start the next turn
            return f"{STOPPED} {self.state.get('kept', NOT_SAVED)}"
        return None

    def _look_for_stop(self) -> None:
        """Look at the stop branch, at most once per interval; unreadable changes nothing."""
        if abs(time.time() - self.state.get("looked", 0)) < self.interval:
            return
        with contextlib.suppress(Problem):
            stopped = self._remote(f"refs/heads/stop/{self.id}") is not None
            if stopped != self.state.get("stopped", False):
                self.note(stopped=stopped, kept=NOT_SAVED)
        self.note(looked=time.time())
        if self.state.get("stopped") and self.state.get("kept", NOT_SAVED).startswith(NOT_SAVED):
            try:
                line, large = self.save()
            except Problem as problem:
                self.note(kept=f"{NOT_SAVED} {_plain(problem)}")
            else:
                saved = f"Your work is saved. {line}" if line else "There was nothing to save."
                self.note(
                    kept=f"Your work is saved in part. {_plain(large)} {line}" if large else saved
                )

    # results

    def _whole(self) -> None:
        """Refuse to hand over what is not there or only half there."""
        if not self.state.get("ready"):
            raise Problem("This session does not hold the order.")
        if self.state.get("restoring"):
            raise Problem(f"Run this again first: restore {self.state['restoring']}")

    def save(self) -> tuple[str, str]:
        """Push what is not finished, without touching branch, index or files of the session.

        Returns:
            The line that names the saved commit, empty when there is nothing to save, and what
            could not be saved, else empty.
        """
        self._whole()
        index = self.repo / ".git" / "bothy-index"
        shutil.copyfile(self.repo / ".git" / "index", index)
        listed = self.git("ls-files", "-z", "-m", "-o", "--exclude-standard", index=index)
        # One file over the limit of the work repository would lose the whole push.
        large = [
            name
            for name in dict.fromkeys(filter(None, listed.split("\0")))
            if (path := self.repo / name).is_file()
            and not path.is_symlink()
            and path.stat().st_size > self.file_max
        ]
        excluded = [f":(exclude,literal,top){name}" for name in large]
        self.git("add", "--all", "--", ".", *excluded, index=index)
        tree = self.git("write-tree", index=index)
        head = self.git("rev-parse", "HEAD")
        seen = [head, tree]
        clean = tree == self.git("rev-parse", "HEAD^{tree}")
        left = f"Too large to be saved: {', '.join(map(ascii, large))[:300]}" if large else ""
        if clean and head in (self.base, self.state.get("finished")):
            return "", left
        if self.state.get("saved") != seen:
            commit = head if clean else self.git("commit-tree", "-p", head, "-m", UNFINISHED, tree)
            self._push(commit, f"{self.work}/wip/{commit}")
            line = f"[bothy-saved order={self.id} commit={commit} tree={tree}]"
            self.note(saved=seen, saved_line=line)
        return self.state["saved_line"], left

    def finish(self) -> str:
        """Push the last commit as the result and return the line that names it."""
        self._whole()
        left = self.git("status", "--porcelain")
        if left:
            raise Problem(f"Commit or remove these files first, then finish again:\n{left[:2000]}")
        self._patch_others()
        head = self.git("rev-parse", "HEAD")
        if head == self.base:
            raise Problem("There is no commit since the base. Commit the result first.")
        if self._run("merge-base", "--is-ancestor", self.base, head).returncode != 0:
            raise Problem(f"The result must descend from the base {self.base}.")
        # A branch per commit: the session may only create, and a repeat after a rebase is new.
        self._push(head, f"{self.work}/result/{head}")
        self.note(finished=head)
        tree = self.git("rev-parse", "HEAD^{tree}")
        return f"[bothy-result order={self.id} commit={head} tree={tree}]"


LOST = "Another session holds this order. Do nothing and end your turn now."
STOPPED = (
    "The owner stopped this order. Cancel a pending wake-up (ScheduleWakeup with `stop: true`), "
    "do nothing more and end your turn."
)
NOT_SAVED = "Your work is not saved yet."


def _plain(text: object) -> str:
    """A text that may quote file names, which could look like the line that names a commit."""
    return str(text).replace("[bothy-", "(bothy-")


def _saved(line: str, large: str) -> str:
    """What the session and the host read after a save; the line of the commit stands last."""
    return "\n".join(filter(None, (_plain(large), line)))


@contextlib.contextmanager
def _alone(root: Path) -> Iterator[Order]:
    """The order, held by one process at a time: tools and their hooks run in parallel."""
    with (root / ".bothy/state.lock").open("w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield Order(root)


def _start(root: Path) -> int:
    """Hook of the session start; what it prints is read by the session."""
    with _alone(root) as order:
        try:
            order.start()
        except Problem as problem:
            sys.stdout.write(f"The order could not be started: {problem}\nEnd your turn.\n")
            return 0
        if order.state["claim"] == "lost":
            sys.stdout.write(f"{LOST}\n")
            return 0
        tool = root / ".bothy/order.py"
        sys.stdout.write(
            f"This session holds the order {order.id}. Its code is in {order.repo}, "
            f'at the base {order.base}.\nWhen the work is committed, run: python3 "{tool}" finish\n'
            f"{order.lost_work()}"
        )
    return 0


def _guard(root: Path) -> int:
    """Hook before every tool: silence allows, any failure refuses."""
    try:
        call = json.load(sys.stdin)
        with _alone(root) as order:
            reason = order.obstacle(call.get("tool_name", ""), call.get("tool_input"))
    except Exception as error:  # a brake that fails must hold
        reason = f"The order cannot be checked ({error}). End your turn."
    if reason:
        answer = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        sys.stdout.write(json.dumps({"hookSpecificOutput": answer}) + "\n")
    return 0


def _stop(root: Path) -> int:
    """Hook at the end of a turn: the machine stops soon, and its files can be lost."""
    with _alone(root) as order:
        if order.state.get("ready"):
            try:
                text = _saved(*order.save())
            except Problem as problem:
                text = f"{NOT_SAVED} {_plain(problem)}"
            if text:
                sys.stdout.write(json.dumps({"systemMessage": text}) + "\n")
    return 0


def _finish(root: Path) -> int:
    """Command of the session: hand over the result."""
    with _alone(root) as order:
        try:
            sys.stdout.write(order.finish() + "\n")
        except Problem as problem:
            sys.stdout.write(f"Not finished. {_plain(problem)}\n")
            return 1
    return 0


def _save(root: Path) -> int:
    """Command of the session: save the work and name it."""
    with _alone(root) as order:
        try:
            line, large = order.save()
        except Problem as problem:
            sys.stdout.write(f"{NOT_SAVED} {_plain(problem)}\n")
            return 1
    sys.stdout.write(f"{_saved(line, large) or 'There is nothing to save.'}\n")
    return 0


def _restore(root: Path, commit: str) -> int:
    """Command of the session: go back to the commit that the host named."""
    with _alone(root) as order:
        try:
            sys.stdout.write(order.restore(commit) + "\n")
        except Problem as problem:
            sys.stdout.write(f"Not restored. {problem}\n")
            return 1
    return 0


def main(arguments: list[str], root: Path) -> int:
    """Run one command for the launch tree `root`."""
    commands = {
        "start": _start,
        "guard": _guard,
        "stop": _stop,
        "save": _save,
        "finish": _finish,
    }
    name, *more = arguments or [""]
    restoring = name == "restore" and len(more) == 1
    if not restoring and (name not in commands or more):
        sys.stderr.write(
            "usage: order.py start | guard | stop | save | finish | restore <commit>\n"
        )
        return 2
    if os.environ.get("CLAUDE_CODE_REMOTE") != "true":
        return 0
    return _restore(root, more[0]) if restoring else commands[name](root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Path(__file__).resolve().parents[1]))
