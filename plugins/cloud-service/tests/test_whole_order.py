# SPDX-License-Identifier: Apache-2.0
"""Whole orders through the real work repository: local bare repositories, a constructed cloud.

The cloud runs the tool of the launch folder on "machines" that are clones of that folder, so
everything but the provider is real: launch folder, branches, claim, result, checks and clean-up.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import entries as e
import pytest
from fakes import KilledError, Service, markers
from test_engine import own_texts
from test_workrepo import FAKE
from workrepo_world import git, raw_tree

from bothy_cloud_service import engine
from bothy_cloud_service.config import ServiceConfig
from bothy_cloud_service.launchtree import is_guarded
from bothy_cloud_service.workrepo import WorkRepository

LOG = "work.txt"


class Machines:
    """The machines of the cloud, one per session; `gone` is a machine that was rebuilt."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.service = folder, None
        self.uploads: dict[str, Path] = {}
        self.roots: dict[str, Path] = {}
        self.said: list[str] = []
        self.finishes = True
        self.count = 0

    def gone(self) -> None:
        """Rebuild every machine before its next message."""
        self.roots.clear()

    def reply(self, session: str, text: str) -> list[dict[str, Any]]:
        """What the session does with one message: restore if told and needed, work, finish."""
        rows: list[dict[str, Any]] = []
        started = ""
        if session not in self.roots:
            started = self._new_machine(session)
        denied = self._tool(session, "guard")
        if denied:
            reason = json.loads(denied)["hookSpecificOutput"]["permissionDecisionReason"]
            return [e.says(reason), e.stop()]
        named = re.search(r"order\.py restore ([0-9a-f]{40})`", text)
        if "machine was rebuilt" in started and named is not None:
            rows += self._command(session, "restore", named.group(1))
        repo = self.roots[session] / "repo"
        self.count += 1
        with (repo / LOG).open("a", encoding="utf-8") as log:
            log.write(f"piece {self.count}\n")
        if self.finishes:
            (repo / "bothy-report.md").write_text(f"# Report {self.count}\n", encoding="utf-8")
            git(repo, "add", "--all")
            git(repo, "commit", "--quiet", "-m", f"piece {self.count}")
            rows += self._command(session, "finish")
        saved = self._tool(session, "stop")
        return [*rows, e.says("All done."), e.stop(hookInfos=[{"output": saved}])]

    def _new_machine(self, session: str) -> str:
        assert self.service is not None
        if session not in self.uploads:
            self.uploads[session] = self.folder / f"upload-{session}"
            shutil.copytree(self.service.cloud.launched_from, self.uploads[session])
        self.roots[session] = self.folder / f"machine-{len(list(self.folder.iterdir()))}"
        git(self.folder, "clone", "-q", str(self.uploads[session]), str(self.roots[session]))
        started = self._tool(session, "start")
        self.said.append(started)
        return started

    def _command(self, session: str, *command: str) -> list[dict[str, Any]]:
        self.count += 1
        call = f"call-{self.count}"
        said = self._tool(session, *command)
        line = f"python3 .bothy/order.py {' '.join(command)}"
        return [e.calls("Bash", call, command=line), e.returns(call, said)]

    def _tool(self, session: str, *command: str) -> str:
        environment = {name: value for name, value in os.environ.items() if name[:4] != "GIT_"}
        remote = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_REMOTE_SESSION_ID": session}
        return subprocess.run(
            [sys.executable, ".bothy/order.py", *command],
            cwd=self.roots[session],
            env=environment | remote,
            input='{"tool_name": "Bash"}',
            text=True,
            capture_output=True,
            check=False,
        ).stdout


class Kit:
    """A service with its work repository, a target repository and machines."""

    def __init__(self, folder: Path, patch: pytest.MonkeyPatch, **files: str) -> None:
        self.remote, self.source = folder / "work.git", folder / "source"
        git(folder, "init", "--quiet", "--bare", str(self.remote))
        rules = folder / "rules.md"
        rules.write_text("Always test first.\n", encoding="utf-8")
        (folder / "machines").mkdir()
        self.machines = Machines(folder / "machines")
        self.service = Service(folder, patch, self._work)
        self.machines.service = self.service
        for name, text in {"code.txt": "code\n", **files}.items():
            (self.source / name).write_text(text, encoding="utf-8")
        git(self.source, "add", "--all")
        git(self.source, "commit", "--quiet", "-m", "code")
        self.service.cloud.reply = self.machines.reply

    def _work(self, config: ServiceConfig) -> WorkRepository:
        rules = config.state_dir.parent / "rules.md"
        config = dataclasses.replace(
            config,
            work_host_url=str(self.remote),
            work_session_url=str(self.remote),
            work_rules_file=str(rules),
        )
        self.bare = config.state_dir / "results.git"
        return WorkRepository(config.work_settings())

    def result(self, order: str) -> dict[str, Any]:
        return self.service.desk.handle({"op": "result", "order": order})

    def branches(self) -> set[str]:
        names = git(self.remote, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads")
        return set(names.split())

    def log(self, commit: str) -> str:
        return git(self.bare, "show", f"{commit}:{LOG}")


Make = Callable[..., Kit]


@pytest.fixture
def make(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Make:
    return lambda **files: Kit(tmp_path, monkeypatch, **files)


# CA-T55
def test_an_order_and_a_follow_up_from_start_to_clean_up(make: Make, tmp_path: Path) -> None:
    kit = make(**{"old-test.txt": f"key = {FAKE}\n"})
    service = kit.service
    notes = tmp_path / "notes.txt"
    notes.write_text("read me", encoding="utf-8")
    order = service.start(files=[str(notes)])
    service.finish(order)
    first = kit.result(order)
    assert (first["state"], first["explanation"]) == ("finished", "")
    assert kit.log(first["commit"]) == "piece 1"
    assert Path(first["report"]).read_text(encoding="utf-8") == "# Report 1\n"
    assert first["secrets"] == [
        {"origin": "base", "path": "old-test.txt", "kind": "GitHub token"},
    ]
    assert FAKE not in json.dumps(first)
    left = {f"work/{order}/claim", f"work/{order}/result/{first['commit']}"}
    assert kit.branches() == left

    service.send(order, "And the tests?")
    service.finish(order)
    second = kit.result(order)
    assert second["state"] == "finished"
    assert kit.log(second["commit"]).splitlines()[0] == "piece 1"
    assert git(kit.bare, "rev-parse", f"{second['commit']}^") == first["commit"]
    assert git(kit.bare, "for-each-ref", "--format=%(objectname)", second["ref"]) != ""
    assert kit.branches() == left | {f"work/{order}/result/{second['commit']}"}

    service.now += 31 * 24 * 3600
    service.until(lambda: service.orders.get(order) is None)
    assert kit.branches() == set()
    assert git(kit.bare, "for-each-ref") == ""


# CA-T56
def test_a_follow_up_on_a_rebuilt_machine_goes_on_from_the_result(make: Make) -> None:
    kit = make()
    service = kit.service
    order = service.start()
    service.finish(order)
    first = kit.result(order)["commit"]
    kit.machines.gone()
    service.send(order, "And the tests?")
    service.finish(order)
    second = kit.result(order)
    assert second["state"] == "finished"
    assert "machine was rebuilt" in kit.machines.said[-1]
    assert git(kit.bare, "rev-parse", f"{second['commit']}^") == first


def test_work_that_was_only_saved_survives_a_rebuilt_machine(make: Make) -> None:
    kit = make()
    service = kit.service
    kit.machines.finishes = False
    order = service.start()
    service.finish(order)
    left = kit.result(order)
    assert (left["state"], left["commit"]) == ("finished_without_marker", None)
    assert f"work/{order}/wip/{left['unchecked_commit']}" in kit.branches()
    kit.machines.gone()
    kit.machines.finishes = True
    service.send(order, "Finish it.")
    service.finish(order)
    done = kit.result(order)
    assert done["state"] == "finished"
    assert kit.log(done["commit"]).splitlines()[:2] == ["piece 1", "piece 2"]


# CA-T57
STEPS = [
    f"{when} {call}"
    for call in ("prepare", "publish", "launch", "import_result", "cleanup", "renew", "send")
    for when in ("before", "after")
]


@pytest.mark.parametrize("step", STEPS)
def test_killed_at_a_step_the_order_still_ends_right(make: Make, step: str) -> None:
    kit = make()
    service = kit.service
    order = service.start()
    follow_up = step.split()[1] in ("renew", "send")
    if follow_up:
        service.finish(order)
        service.send(order, "And the tests?", key="more")
    service.killer.on = step
    with pytest.raises(KilledError):
        service.finish(order)
    service.restart()
    if not follow_up:
        service.finish(order)
        if step == "after launch":
            # The session that holds the order is unknown to the service, and a second one may
            # do nothing: one session worked, and the owner reads why there is no result.
            assert service.state(order) == "finished_without_marker"
            assert "Another session holds this order" in kit.result(order)["text"]
            assert kit.machines.count <= 2
            return
        service.send(order, "And the tests?", key="more")
    service.until(lambda: service.order(order).cleaned or service.state(order) == "message_unclear")
    if service.state(order) == "message_unclear":  # lost on its way to an idle session (6.2)
        service.answer(order, "repeat")
        service.finish(order)
    done = kit.result(order)
    assert done["state"] == "finished"
    assert len(kit.log(done["commit"]).splitlines()) == 2
    assert own_texts(service, order) == ["And the tests?"]
    sent = markers(service.session_of(order))
    assert len(set(sent)) == len(sent) == 2
    assert f"base/{order}" not in kit.branches()


# CA-T58
def test_rules_with_a_secret_are_not_published(make: Make) -> None:
    """The desk refuses what a caller gives; the rules of the host are read when preparing."""
    kit = make()
    (kit.service.folder / "rules.md").write_text(f"Use {FAKE}.\n", encoding="utf-8")
    order = kit.service.start()
    kit.service.finish(order)
    result = kit.result(order)
    assert (result["state"], result["detail"]) == ("not_prepared", "secret_in_order")
    assert result["explanation"] == "GitHub token in the working rules"
    assert kit.branches() == set()


def test_a_base_that_git_did_not_write_so_is_refused_with_its_reason(make: Make) -> None:
    kit = make()
    blob = git(kit.source, "hash-object", "-w", "--stdin", text="x")
    tree = raw_tree(kit.source, (b"100644", b"b", blob), (b"100644", b"a", blob))
    order = kit.service.start(base=git(kit.source, "commit-tree", "-m", "odd", tree))
    kit.service.finish(order)
    result = kit.result(order)
    assert (result["state"], result["detail"]) == ("not_prepared", "unusable_base")
    assert result["explanation"].startswith("the base is not usable: names in the folder ")
    assert kit.branches() == set()


def test_a_result_with_a_secret_is_refused_with_its_place(make: Make) -> None:
    kit = make()
    reply = kit.machines.reply

    def leaks(session: str, text: str) -> list[dict[str, Any]]:
        kit.machines._new_machine(session)
        (kit.machines.roots[session] / "repo" / "new.txt").write_text(FAKE, encoding="utf-8")
        return reply(session, text)

    kit.service.cloud.reply = leaks
    order = kit.service.start()
    kit.service.finish(order)
    result = kit.result(order)
    assert (result["state"], result["detail"], result["commit"]) == (
        "result_refused",
        "secret",
        None,
    )
    assert result["explanation"] == "GitHub token in new.txt"
    assert FAKE not in json.dumps(result)


# CA-T116
def test_no_launch_from_a_folder_without_deny_rule_and_guard(make: Make) -> None:
    kit = make()
    service = kit.service
    order = service.start()
    service.until(lambda: service.order(order).folder != "")
    folder = Path(service.order(order).folder)
    assert is_guarded(folder)
    settings = folder / ".claude" / "settings.json"
    whole = json.loads(settings.read_text(encoding="utf-8"))
    for part in ("permissions", "hooks"):
        settings.write_text(json.dumps({k: v for k, v in whole.items() if k != part}))
        assert not is_guarded(folder)
    # As after an update of the service: the folder is made anew and nothing else is lost.
    service.until(lambda: service.order(order).session is not None)
    assert is_guarded(folder)
    assert len(service.cloud.launches) == 1


# CA-T116
def test_a_folder_that_never_gets_the_rules_ends_the_order(
    make: Make, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = make().service
    monkeypatch.setattr(engine, "is_guarded", lambda _: False)
    order = service.start()
    service.finish(order)
    found = service.order(order)
    assert (found.state, found.detail) == ("not_prepared", "unguarded_folder")
    assert service.cloud.launches == []
