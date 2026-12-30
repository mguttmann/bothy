# SPDX-License-Identifier: Apache-2.0
"""The order on the cloud machine: claim, brake, unfinished work, result (28 section 18)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import entries
import pytest
from workrepo_world import ORDER, Machine, WorkWorld, git, transcript

from bothy_cloud_service import _session_order
from bothy_cloud_service.workrepo import (
    Finished,
    Imported,
    Other,
    WorkOrder,
    find_result,
    find_saved,
)

KIT = Path(__file__).resolve().parents[1] / "environment"


@pytest.fixture
def world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> WorkWorld:
    return WorkWorld(tmp_path, monkeypatch, capsys)


def saved_by(machine: Machine) -> Finished:
    """What the host reads from the transcript after `save`."""
    code, out = machine.run("save")
    assert code == 0, out
    found = find_saved(transcript("save", out), machine.world.prepared.order)
    assert found is not None, out
    return found


# CA-T24: claim


def test_start_claims_and_lays_out_the_code(world: WorkWorld) -> None:
    machine = world.machine()
    code, out = machine.run("start")
    assert code == 0
    assert "holds the order" in out
    assert git(machine.repo, "rev-parse", "HEAD") == world.base
    assert (machine.repo / "docs" / "a.txt").read_text(encoding="utf-8") == "first\n"
    assert git(machine.root, "status", "--porcelain") == ""
    assert machine.denied() is None
    before = world.branches()
    assert "holds the order" in machine.run("start")[1]
    assert world.branches() == before


def test_a_second_session_cannot_claim(world: WorkWorld) -> None:
    first = world.started()
    second = world.machine("second", "cse_second")
    code, out = second.run("start")
    assert code == 0
    assert "Another session" in out
    assert "Another session" in (second.denied() or "")
    assert second.run("finish")[0] == 1
    second.run("stop")
    assert not (second.repo / "docs").exists()
    assert set(world.branches()) == {f"base/{ORDER}", f"work/{ORDER}/claim"}
    assert first.denied() is None


def test_a_lost_answer_of_the_claim_is_looked_up(world: WorkWorld) -> None:
    machine = world.started()
    state = machine.state()
    path = machine.root / ".bothy/state.json"
    path.write_text(json.dumps({"claim_commit": state["claim_commit"]}), encoding="utf-8")
    assert "holds the order" in machine.run("start")[1]


def test_an_unreachable_work_repository_stops_the_tools_until_it_is_back(world: WorkWorld) -> None:
    away = world.folder / "away.git"
    world.remote.rename(away)
    machine = world.machine()
    assert "could not be started" in machine.run("start")[1]
    assert "not claimed" in (machine.denied() or "")
    machine.state(tried=0)
    assert machine.denied() is not None
    away.rename(world.remote)
    machine.state(tried=0)
    assert machine.denied() is None
    assert git(machine.repo, "rev-parse", "HEAD") == world.base


def test_the_same_session_on_a_rebuilt_machine_goes_on(world: WorkWorld) -> None:
    lost = world.started()
    commit = lost.commit({"a.txt": "1\n"})
    (lost.repo / "open.txt").write_text("open\n", encoding="utf-8")
    lost.run("stop")
    said = saved_by(lost)
    # Every session can write here, and a newer commit is nobody's proof.
    git(lost.repo, "commit", "--quiet", "--allow-empty", "-m", "foreign")
    foreign = git(lost.repo, "rev-parse", "HEAD")
    place = f"{foreign}:refs/heads/work/{ORDER}/wip/{foreign}"
    git(lost.repo, "push", "--quiet", str(world.remote), place)

    machine = world.machine("rebuilt")
    out = machine.run("start")[1]
    assert "holds the order" in out
    assert "not verified" in out
    assert foreign in out
    assert git(machine.repo, "rev-parse", "HEAD") == world.base
    assert git(machine.repo, "for-each-ref", "refs/bothy") == ""

    assert machine.run("restore", "main")[0] == 1
    assert machine.run("restore", "1" * 40)[0] == 1
    code, out = machine.run("restore", said.commit)
    assert code == 0, out
    assert git(machine.repo, "rev-parse", "HEAD") == commit
    assert git(machine.repo, "status", "--porcelain") == "?? open.txt"
    assert machine.run("restore", said.commit)[0] == 1


def test_input_files_are_laid_out(world: WorkWorld) -> None:
    file = world.folder / "plan.bin"
    file.write_bytes(b"\0plan")
    order = WorkOrder("order-0002", "Read the plan.", str(world.target))
    world.prepared = world.host.prepare(order, world.base, {"plan.bin": file})
    world.host.publish(world.prepared)
    machine = world.started()
    assert (machine.root / "input" / "plan.bin").read_bytes() == b"\0plan"


def test_nothing_happens_on_the_host(world: WorkWorld) -> None:
    machine = world.machine()
    world.patch.delenv("CLAUDE_CODE_REMOTE", raising=False)
    assert _session_order.main(["start"], machine.root) == 0
    assert _session_order.main(["guard"], machine.root) == 0
    assert not machine.repo.exists()
    assert set(world.branches()) == {f"base/{ORDER}"}
    assert _session_order.main(["other"], machine.root) == 2


# CA-T25: brake


def test_the_stop_branch_brakes_and_can_be_lifted(world: WorkWorld) -> None:
    machine = world.started()
    assert machine.denied() is None
    (machine.repo / "open.txt").write_text("open\n", encoding="utf-8")
    world.host.set_stop(ORDER, stopped=True)
    world.host.set_stop(ORDER, stopped=True)
    # At most one look per interval.
    assert machine.denied() is None
    machine.state(looked=0)
    reason = machine.denied() or ""
    assert "stopped" in reason
    assert "Your work is saved." in reason
    assert any(name.startswith(f"work/{ORDER}/wip/") for name in world.branches())
    assert "stopped" in (machine.denied("Read") or "")
    world.host.set_stop(ORDER, stopped=False)
    machine.state(looked=0)
    assert machine.denied() is None


def test_a_stopped_session_may_cancel_its_wake_up(world: WorkWorld) -> None:
    machine = world.started()
    world.host.set_stop(ORDER, stopped=True)
    machine.state(looked=0)
    assert "ScheduleWakeup" in (machine.denied() or "")
    assert machine.denied("ScheduleWakeup", stop=True) is None
    assert machine.denied("ScheduleWakeup", delaySeconds=60, prompt="x") is not None
    assert machine.denied("Bash", stop=True) is not None


def test_a_stop_says_when_the_work_is_not_saved(world: WorkWorld) -> None:
    machine = world.started()
    (machine.repo / "open.txt").write_text("open\n", encoding="utf-8")
    world.host.set_stop(ORDER, stopped=True)
    # The work repository answers but takes nothing.
    hook = world.remote / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    machine.state(looked=0)
    reason = machine.denied() or ""
    assert "not saved" in reason
    assert "is saved" not in reason
    hook.unlink()
    machine.state(looked=0)
    assert "Your work is saved." in (machine.denied() or "")


def test_an_unreadable_stop_branch_changes_nothing(world: WorkWorld) -> None:
    machine = world.started()
    world.remote.rename(world.folder / "away.git")
    machine.state(looked=0)
    assert machine.denied() is None
    machine.state(looked=0, stopped=True)
    assert "stopped" in (machine.denied() or "")


def test_the_server_of_the_provider_is_refused_by_the_guard_too(world: WorkWorld) -> None:
    machine = world.started()
    for tool in ("create_session", "add_repo", "send_message"):
        assert machine.denied(f"mcp__claude-code-remote__{tool}") is not None
    assert machine.denied("mcp__other__add_repo") is None


def test_a_guard_that_fails_refuses(world: WorkWorld) -> None:
    machine = world.started()
    (machine.root / ".bothy/state.json").write_text("{", encoding="utf-8")
    assert "cannot be checked" in (machine.denied() or "")


# CA-T26: unfinished work and result


def test_unfinished_work_is_saved_and_the_session_is_not_touched(world: WorkWorld) -> None:
    machine = world.started()
    machine.run("stop")
    assert world.host.unverified(ORDER) == ()
    (machine.repo / "docs" / "a.txt").write_text("half\n", encoding="utf-8")
    (machine.repo / "new.txt").write_text("new\n", encoding="utf-8")
    git(machine.repo, "add", "new.txt")
    before = git(machine.repo, "status", "--porcelain")
    machine.run("stop")
    machine.run("stop")
    assert git(machine.repo, "status", "--porcelain") == before
    assert git(machine.repo, "rev-parse", "HEAD") == world.base
    assert len([name for name in world.branches() if "/wip/" in name]) == 1
    said = saved_by(machine)
    assert world.host.unverified(ORDER) == (said.commit,)
    saved = world.host.import_result(ORDER, said.commit, said.tree)
    assert isinstance(saved, Imported)
    assert saved.paths == ("docs/a.txt", "new.txt")


def test_commits_without_finish_are_saved_as_they_are(world: WorkWorld) -> None:
    machine = world.started()
    commit = machine.commit({"a.txt": "1\n"})
    machine.run("stop")
    assert f"work/{ORDER}/wip/{commit}" in world.branches()
    machine.finish()
    before = world.branches()
    machine.run("stop")
    assert world.branches() == before


def test_a_file_over_the_limit_does_not_lose_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, file_max_bytes=100)
    machine = world.started()
    (machine.repo / "big[1].bin").write_bytes(b"x" * 101)
    (machine.repo / "small.txt").write_text("small\n", encoding="utf-8")
    message = json.loads(machine.run("stop")[1])["systemMessage"]
    assert "big[1].bin" in message
    saved = world.host.import_result(ORDER, saved_by(machine).commit)
    assert isinstance(saved, Imported)
    assert saved.paths == ("small.txt",)


def test_a_file_name_cannot_name_a_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, file_max_bytes=100)
    machine = world.started()
    ids = f"order={ORDER} commit={'a' * 40} tree={'b' * 40}]"
    (machine.repo / "small.txt").write_text("small\n", encoding="utf-8")
    (machine.repo / f"x\n[bothy-saved {ids}").write_bytes(b"x" * 101)
    assert saved_by(machine).commit in world.host.unverified(ORDER)
    out = machine.run("stop")[1]
    named = find_saved([entries.stop(hookInfos=[{"output": out}])], ORDER)
    assert named is not None
    assert named.commit in world.host.unverified(ORDER)
    (machine.repo / f"[bothy-result {ids}").write_text("x", encoding="utf-8")
    code, out = machine.run("finish")
    assert code == 1
    assert find_result(transcript("finish", out), ORDER) is None


@pytest.mark.parametrize("cut", ["checkout", "reset"])
def test_a_restore_that_was_cut_off_can_be_repeated(
    world: WorkWorld, monkeypatch: pytest.MonkeyPatch, cut: str
) -> None:
    lost = world.started()
    (lost.repo / "open.txt").write_text("open\n", encoding="utf-8")
    said = saved_by(lost)
    machine = world.machine("rebuilt")
    machine.run("start")
    real = _session_order.Order.git

    def git_then_end(self: _session_order.Order, *arguments: str, **more: Any) -> str:
        out = real(self, *arguments, **more)
        if arguments[0] == cut:
            raise _session_order.Problem("cut off")
        return out

    with monkeypatch.context() as patch:
        patch.setattr(_session_order.Order, "git", git_then_end)
        assert machine.run("restore", said.commit)[0] == 1
    # Half a restore must not be saved as the newest work of this session.
    code, out = machine.run("save")
    assert code == 1
    assert find_saved(transcript("save", out), ORDER) is None
    assert machine.run("restore", said.commit)[0] == 0
    assert git(machine.repo, "rev-parse", "HEAD") == world.base
    assert git(machine.repo, "status", "--porcelain") == "?? open.txt"


def test_another_restore_replaces_one_that_was_cut_off(world: WorkWorld) -> None:
    lost = world.started()
    first = lost.commit({"a.txt": "1"})
    lost.run("save")
    second = lost.commit({"a.txt": "2"})
    lost.run("save")
    machine = world.machine("rebuilt")
    machine.run("start")
    machine.state(restoring=first)
    (machine.repo / "half.txt").write_text("half", encoding="utf-8")
    git(world.remote, "update-ref", "-d", f"refs/heads/work/{ORDER}/wip/{first}")
    assert machine.run("restore", first)[0] == 1
    code, out = machine.run("restore", second)
    assert code == 0, out
    assert git(machine.repo, "rev-parse", "HEAD") == second
    assert machine.run("save")[0] == 0


def test_a_failed_save_is_said_and_repeated(world: WorkWorld) -> None:
    machine = world.started()
    (machine.repo / "a.txt").write_text("a\n", encoding="utf-8")
    world.remote.rename(world.folder / "away.git")
    assert "push failed" in machine.run("stop")[1]
    (world.folder / "away.git").rename(world.remote)
    message = json.loads(machine.run("stop")[1])["systemMessage"]
    assert message.startswith(f"[bothy-saved order={ORDER} commit=")
    assert len(world.host.unverified(ORDER)) == 1


def test_finish_names_order_commit_and_tree(world: WorkWorld) -> None:
    machine = world.started()
    code, out = machine.run("finish")
    assert (code, "no commit since the base" in out) == (1, True)
    commit = machine.commit({"a.txt": "1\n"})
    (machine.repo / "open.txt").write_text("open\n", encoding="utf-8")
    code, out = machine.run("finish")
    assert (code, "open.txt" in out) == (1, True)
    (machine.repo / "open.txt").unlink()
    tree = git(machine.repo, "rev-parse", "HEAD^{tree}")
    line = f"[bothy-result order={ORDER} commit={commit} tree={tree}]\n"
    assert machine.run("finish") == (0, line)
    # A result after a rebase is a branch of its own: nothing is ever overwritten.
    git(machine.repo, "reset", "--quiet", "--hard", world.base)
    machine.commit({"a.txt": "2\n"})
    machine.finish()
    assert len([name for name in world.branches() if "/result/" in name]) == 2


def test_hooks_of_the_code_do_not_run_with_the_token(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({"a.txt": "1\n"})
    hook = machine.repo / ".git" / "hooks" / "pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f'#!/bin/sh\ntouch "{world.folder}/ran"\n', encoding="utf-8")
    hook.chmod(0o755)
    machine.finish()
    assert not (world.folder / "ran").exists()


# CA-T28: the token and the environment


def _with_address(world: WorkWorld, url: str) -> Machine:
    machine = world.machine()
    path = machine.root / ".bothy/order.json"
    order = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**order, "work_url": url}), encoding="utf-8")
    return machine


def test_the_token_is_a_header_for_the_work_repository_only(world: WorkWorld) -> None:
    url = "https://git.example.com/alex/work.git"
    order = _session_order.Order(_with_address(world, url).root)
    world.patch.setenv(_session_order.TOKEN, "example")
    environment = order._environment(network=True)

    def header(address: str) -> str:
        command = ["git", "config", "--get-urlmatch", "http.extraHeader", address]
        ended = subprocess.run(
            command, env=environment, cwd=world.folder, capture_output=True, text=True, check=False
        )
        return ended.stdout.strip()

    # base64 of "x-access-token:example"
    expected = "Authorization: Basic eC1hY2Nlc3MtdG9rZW46ZXhhbXBsZQ=="
    assert header(f"{url}/info/refs") == expected
    assert header("https://git.example.com/alex/other.git/info/refs") == ""
    assert header("https://example.com/alex/work.git") == ""
    assert _session_order.TOKEN not in environment
    local = order._environment(network=False)
    assert not [name for name in local if name.startswith("GIT_CONFIG_KEY")]
    assert "example" not in local.values()


@pytest.mark.parametrize("token", ["", _session_order.PLACEHOLDER])
def test_a_missing_token_is_said(world: WorkWorld, token: str) -> None:
    machine = _with_address(world, "https://git.example.com/alex/work.git")
    world.patch.setenv(_session_order.TOKEN, token)
    assert _session_order.TOKEN in machine.run("start")[1]


def test_the_two_blocks_for_the_owner(world: WorkWorld) -> None:
    block = (KIT / "variables.env").read_text(encoding="utf-8")
    assert block == f"{_session_order.TOKEN}={_session_order.PLACEHOLDER}\n"
    root = world.folder / "machine-root"
    for _ in range(2):
        subprocess.run(
            ["/bin/bash", str(KIT / "setup.sh")],
            env={"PATH": os.environ["PATH"], "BOTHY_SETUP_ROOT": str(root)},
            check=True,
            capture_output=True,
        )
    managed = root / "etc" / "claude-code" / "managed-settings.d" / "50-bothy.json"
    launch = world.prepared.folder / ".claude" / "settings.json"
    denied = [
        json.loads(path.read_text(encoding="utf-8"))["permissions"]["deny"]
        for path in (managed, launch)
    ]
    # The script guards against the provider's server; the tool for repeated jobs is a rule of ours.
    assert denied[1] == [*denied[0], "CronCreate"]


def test_the_setup_refuses_an_old_git(world: WorkWorld) -> None:
    folder = world.folder / "old"
    folder.mkdir()
    (folder / "git").write_text("#!/bin/sh\necho git version 2.30.9\n", encoding="utf-8")
    (folder / "git").chmod(0o755)
    ended = subprocess.run(
        ["/bin/bash", str(KIT / "setup.sh")],
        env={"PATH": f"{folder}:{os.environ['PATH']}", "BOTHY_SETUP_ROOT": str(world.folder)},
        check=False,
        capture_output=True,
        text=True,
    )
    assert ended.returncode == 1
    assert "2.31" in ended.stderr


def test_the_hooks_run_as_the_client_starts_them(world: WorkWorld) -> None:
    machine = world.machine("a machine")
    settings = json.loads((machine.root / ".claude" / "settings.json").read_text(encoding="utf-8"))
    environment = {
        "PATH": os.environ["PATH"],
        "HOME": str(world.folder),
        "CLAUDE_CODE_REMOTE": "true",
        "CLAUDE_PROJECT_DIR": str(machine.root),
    }
    for event in ("SessionStart", "PreToolUse", "Stop"):
        command = settings["hooks"][event][0]["hooks"][0]["command"]
        ended = subprocess.run(
            ["/bin/sh", "-c", command],
            env=environment,
            cwd=world.folder,
            input='{"tool_name": "Bash"}',
            text=True,
            capture_output=True,
            check=True,
        )
        assert ended.stderr == ""
        assert ("holds the order" in ended.stdout) is (event == "SessionStart")


# CA-T150: further repositories


def second(world: WorkWorld) -> tuple[Path, str]:
    """Another repository with a commit on a branch that was never pushed."""
    folder = world.folder / "second"
    git(world.folder, "init", "--quiet", "--initial-branch=main", str(folder))
    (folder / "infra.txt").write_text("one\n", encoding="utf-8")
    git(folder, "add", "--all")
    git(folder, "commit", "--quiet", "-m", "infra")
    return folder, git(folder, "rev-parse", "HEAD")


def with_other(world: WorkWorld, order: str = "order-0002") -> tuple[Path, str]:
    source, base = second(world)
    work = WorkOrder(order, "Both.", str(world.target), (Other("infra", str(source), base),))
    world.prepared = world.host.prepare(work, world.base, {})
    world.host.publish(world.prepared)
    return source, base


def test_a_change_in_a_further_repository_comes_back_as_a_patch(world: WorkWorld) -> None:
    source, base = with_other(world)
    assert f"other/{world.prepared.order}/infra" in world.branches()
    assert "`others/infra/`" in (world.prepared.folder / "CLAUDE.md").read_text(encoding="utf-8")
    machine = world.started()
    other = machine.root / "others" / "infra"
    assert git(other, "rev-parse", "HEAD") == base
    (other / "infra.txt").write_text("two\n", encoding="utf-8")
    code, out = machine.run("finish")
    assert code == 1
    assert "others/infra" in out
    git(other, "commit", "--quiet", "--all", "-m", "second")
    (other / "data.bin").write_bytes(b"\0\r\n" * 9)
    git(other, "add", "--all")
    git(other, "commit", "--quiet", "-m", "third")
    said = machine.finish()
    assert machine.finish() == said  # a repeat makes no new commit
    result = world.host.import_result(world.prepared.order, said.commit, said.tree)
    assert isinstance(result, Imported)
    assert result.review == ("bothy-others/infra.patch",)
    patch = world.host.read_file(said.commit, "bothy-others/infra.patch", 1 << 20)
    assert patch is not None
    (world.folder / "infra.patch").write_bytes(patch)
    git(source, "switch", "--quiet", "-c", "cloud", base)
    git(source, "am", "--quiet", "--keep-cr", str(world.folder / "infra.patch"))
    assert git(source, "log", "--format=%s").splitlines() == ["third", "second", "infra"]
    assert (source / "data.bin").read_bytes() == b"\0\r\n" * 9
    world.host.cleanup(world.prepared.order)
    assert not any(name.startswith("other/") for name in world.branches())


# CA-T159
@pytest.mark.parametrize("rule", ["", "* text=auto eol=lf", "* text eol=lf", "* text eol=crlf"])
def test_a_patch_keeps_the_line_ends_of_the_further_repository(world: WorkWorld, rule: str) -> None:
    source, base = with_other(world)
    machine = world.started()
    (machine.root / "repo" / ".gitattributes").write_text(rule + "\n", encoding="utf-8")
    git(machine.root / "repo", "add", "--all")
    git(machine.root / "repo", "commit", "--quiet", "-m", "attributes")
    other = machine.root / "others" / "infra"
    text = b"one\r\ntwo\nthree\r\n"
    (other / "run.ps1").write_bytes(text)
    git(other, "add", "--all")
    git(other, "commit", "--quiet", "-m", "script")
    said = machine.finish()
    assert machine.finish() == said
    assert git(machine.root / "repo", "status", "--porcelain") == ""
    result = world.host.import_result(world.prepared.order, said.commit, said.tree)
    assert isinstance(result, Imported)
    patch = world.host.read_file(said.commit, "bothy-others/infra.patch", 1 << 20)
    assert patch is not None
    (world.folder / "infra.patch").write_bytes(patch)
    git(source, "switch", "--quiet", "-c", "cloud", base)
    git(source, "am", "--quiet", "--keep-cr", str(world.folder / "infra.patch"))
    assert (source / "run.ps1").read_bytes() == text
    rebuilt = world.machine("rebuilt")
    rebuilt.run("start")
    assert rebuilt.run("restore", said.commit) == (0, f"Restored {said.commit}.\n")
    assert (rebuilt.root / "others" / "infra" / "run.ps1").read_bytes() == text
    assert git(rebuilt.root / "repo", "status", "--porcelain") == ""


def test_a_rebuilt_machine_gets_the_patch_back(world: WorkWorld) -> None:
    _, base = with_other(world)
    machine = world.started()
    other = machine.root / "others" / "infra"
    (other / "infra.txt").write_text("two\n", encoding="utf-8")
    git(other, "commit", "--quiet", "--all", "-m", "second")
    said = machine.finish()
    rebuilt = world.machine("rebuilt")
    rebuilt.run("start")
    code, out = rebuilt.run("restore", said.commit)
    assert (code, out) == (0, f"Restored {said.commit}.\n")
    other = rebuilt.root / "others" / "infra"
    assert git(other, "log", "--format=%s").splitlines() == ["second", "infra"]
    assert git(other, "rev-parse", "HEAD~1") == base


def test_a_merge_in_a_further_repository_is_no_patch(world: WorkWorld) -> None:
    _, base = with_other(world)
    machine = world.started()
    other = machine.root / "others" / "infra"
    git(other, "commit", "--quiet", "--allow-empty", "-m", "a")
    git(other, "switch", "--quiet", "-c", "side", base)
    git(other, "commit", "--quiet", "--allow-empty", "-m", "b")
    git(other, "merge", "--quiet", "--no-edit", "work")
    code, out = machine.run("finish")
    assert code == 1
    assert "without a merge" in out


def test_files_in_folders_are_laid_out(world: WorkWorld) -> None:
    file = world.folder / "a.md"
    file.write_text("read me", encoding="utf-8")
    order = WorkOrder("order-0002", "Read.", str(world.target))
    world.prepared = world.host.prepare(order, world.base, {"skill/notes/a.md": file})
    world.host.publish(world.prepared)
    machine = world.started()
    assert (machine.root / "input/skill/notes/a.md").read_text(encoding="utf-8") == "read me"
