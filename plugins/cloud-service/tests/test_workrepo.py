# SPDX-License-Identifier: Apache-2.0
"""The work repository from the host: launch folder, import of results, clean-up (28 section 16)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from workrepo_world import ORDER, Machine, WorkWorld, git

from bothy_cloud_service.workrepo import (
    Imported,
    Refusal,
    Refused,
    WorkOrder,
    WorkRepoError,
    WorkRepository,
    find_result,
)


@pytest.fixture
def world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> WorkWorld:
    return WorkWorld(tmp_path, monkeypatch, capsys)


def refused(world: WorkWorld, commit: str) -> Refused:
    """The refusal of `commit`, which then must not lie in the local bare repository."""
    result = world.host.import_result(ORDER, commit)
    assert isinstance(result, Refused), result
    listed = git(world.settings.repository, "cat-file", "--batch-check", text=f"{commit}\n")
    assert listed.endswith("missing")
    return result


def handed_over(world: WorkWorld, machine: Machine) -> Imported:
    result = world.host.import_result(ORDER, machine.finish().commit)
    assert isinstance(result, Imported), result
    return result


# CA-T21: the launch folder


def test_launch_folder_holds_only_the_launch_commit(world: WorkWorld) -> None:
    folder = world.prepared.folder
    assert git(folder, "rev-list", "--all") == world.prepared.launch_commit
    assert git(folder, "remote") == ""
    assert git(folder, "status", "--porcelain") == ""
    assert set(git(folder, "ls-files").splitlines()) == {
        *(".bothy/order.json", ".bothy/order.md", ".bothy/order.py"),
        *(".claude/settings.json", ".gitignore", "CLAUDE.md"),
    }
    rules = (folder / "CLAUDE.md").read_text(encoding="utf-8")
    assert "Always test first." in rules
    assert world.base in rules
    assert "input/" not in rules
    assert (folder / ".bothy" / "order.md").read_text(encoding="utf-8") == "Change the text.\n"


def test_settings_deny_the_whole_server_and_wire_the_hooks(world: WorkWorld) -> None:
    settings = json.loads(
        (world.prepared.folder / ".claude" / "settings.json").read_text(encoding="utf-8")
    )
    assert "mcp__claude-code-remote__*" in settings["permissions"]["deny"]
    commands = {
        event: entries[0]["hooks"][0]["command"].rsplit(" ", 1)[1]
        for event, entries in settings["hooks"].items()
    }
    assert commands == {"SessionStart": "start", "PreToolUse": "guard", "Stop": "stop"}
    assert settings["hooks"]["PreToolUse"][0]["hooks"][0]["onFailure"] == "block"


def test_only_base_and_input_are_pushed(world: WorkWorld) -> None:
    assert world.branches() == {f"base/{ORDER}": world.base}
    file = world.folder / "plan.txt"
    file.write_text("plan\n", encoding="utf-8")
    order = WorkOrder("order-0002", "Read the plan.", str(world.target))
    prepared = world.host.prepare(order, world.base, {"plan.txt": file})
    world.host.publish(prepared)
    world.host.publish(prepared)
    assert [branch.name for branch in prepared.branches] == ["base/order-0002", "input/order-0002"]
    assert git(world.remote, "show", "input/order-0002:plan.txt") == "plan"
    assert "input/" in (prepared.folder / "CLAUDE.md").read_text(encoding="utf-8")


def test_the_same_order_is_prepared_once(world: WorkWorld) -> None:
    world.settings.rules_file.write_text("Other rules.\n", encoding="utf-8")
    again = WorkRepository(world.settings).prepare(world.order, world.base, {})
    assert again == world.prepared
    with pytest.raises(WorkRepoError, match="other content"):
        world.host.prepare(WorkOrder(ORDER, "Else.", str(world.target)), world.base, {})


def test_a_crash_while_preparing_is_repeated(world: WorkWorld) -> None:
    (world.settings.folder / ORDER / "prepared.json").unlink()
    assert world.host.prepare(world.order, world.base, {}) == world.prepared


@pytest.mark.parametrize(
    ("order", "base", "name"),
    [
        ("../escape", None, "a.txt"),
        ("order-0003", "main", "a.txt"),
        ("order-0003", None, "../a.txt"),
        ("order-0003", None, ".git"),
    ],
)
def test_unusable_names_are_errors(
    world: WorkWorld, order: str, base: str | None, name: str
) -> None:
    file = world.folder / "a.txt"
    file.write_text("a", encoding="utf-8")
    with pytest.raises(ValueError, match=r"usable|full commit"):
        world.host.prepare(
            WorkOrder(order, "Do it.", str(world.target)), base or world.base, {name: file}
        )


# CA-T22: a result is taken


def test_result_lands_checked_in_the_bare_repository(world: WorkWorld) -> None:
    machine = world.started()
    commit = machine.commit({"docs/a.txt": "second\n", "b.txt": "new\n"})
    said = machine.finish()
    result = world.host.import_result(ORDER, said.commit)
    assert isinstance(result, Imported)
    assert (result.commit, result.tree) == (commit, said.tree)
    assert result.paths == ("b.txt", "docs/a.txt")
    assert (result.review, result.workflows) == ((), ())
    bare = world.settings.repository
    assert git(bare, "rev-parse", result.ref) == commit
    assert git(bare, "show", f"{commit}:docs/a.txt") == "second"
    assert git(bare, "rev-parse", "--is-bare-repository") == "true"
    # Neither the launch files nor a left-over folder of the import.
    assert ".bothy" not in git(bare, "ls-tree", "-r", "--name-only", commit)
    assert [path.name for path in world.settings.folder.iterdir()] == [ORDER]
    assert world.host.import_result(ORDER, commit) == result


def test_changes_that_steer_agents_are_reported_not_refused(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({".github/workflows/x.yml": "on: push\n", "sub/.claude/settings.json": "{}\n"})
    machine.commit({"CLAUDE.md": "Other.\n", ".mcp.json": "{}\n", "docs/claude.txt": "plain\n"})
    git(machine.repo, "rm", "--quiet", ".mcp.json")
    git(machine.repo, "commit", "--quiet", "-m", "gone again")
    result = handed_over(world, machine)
    assert result.review == (
        *(".github/workflows/x.yml", ".mcp.json", "CLAUDE.md", "sub/.claude/settings.json"),
    )
    assert result.workflows == (".github/workflows/x.yml",)
    assert ".mcp.json" not in result.paths


def test_links_inside_the_tree_are_allowed(world: WorkWorld) -> None:
    machine = world.started()
    (machine.repo / "docs" / "up").symlink_to("../CLAUDE.md")
    (machine.repo / "down").symlink_to("docs/a.txt")
    machine.commit({})
    assert handed_over(world, machine).paths == ("docs/up", "down")


# CA-T23: a result is refused


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ("link", "/etc/passwd"),
        ("link", "../outside"),
        ("docs/link", "../../outside"),
        ("link", "docs/../../outside"),
        ("link", ".git/config"),
    ],
)
def test_bad_link(world: WorkWorld, path: str, target: str) -> None:
    machine = world.started()
    (machine.repo / path).symlink_to(target)
    # A plain file with the same content is the same object and must not hide the link.
    machine.commit({"zz.txt": target})
    result = refused(world, machine.finish().commit)
    assert (result.reason, result.detail) == (Refusal.BAD_LINK, path)


def test_oversized_file_and_sum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, file_max_bytes=1000, result_max_bytes=1500)
    machine = world.started()
    machine.commit({"big.bin": b"x" * 1001})
    # Gone in the last commit, but still in the branch.
    git(machine.repo, "rm", "--quiet", "big.bin")
    machine.commit({"c.txt": "c"})
    result = refused(world, machine.finish().commit)
    assert (result.reason, result.detail) == (Refusal.TOO_LARGE, "big.bin: 1001 bytes")
    git(machine.repo, "reset", "--quiet", "--hard", world.base)
    machine.commit({"one": b"1" * 800, "two": b"2" * 800})
    assert refused(world, machine.finish().commit).detail == "all new files: 1600 bytes"


def test_too_many_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, result_max_commits=1)
    machine = world.started()
    machine.commit({"a": "1"})
    machine.commit({"a": "2"})
    assert refused(world, machine.finish().commit).reason is Refusal.TOO_MANY_COMMITS


@pytest.mark.parametrize(
    ("secret", "kind"),
    [
        ("ghp_" + "a1" * 18, "GitHub token"),
        ("github_pat_" + "B2" * 30, "GitHub token"),
        ("-----BEGIN OPENSSH " + "PRIVATE KEY-----", "private key"),
        ("AKIA" + "ABCDEFGH23456789", "AWS access key"),
    ],
)
def test_secret(world: WorkWorld, secret: str, kind: str) -> None:
    machine = world.started()
    machine.commit({"docs/key.txt": f"key: {secret}\n"})
    result = refused(world, machine.finish().commit)
    assert (result.reason, result.detail) == (Refusal.SECRET, f"{kind} in docs/key.txt")
    assert secret not in repr(result)


def test_secret_in_a_commit_text(world: WorkWorld) -> None:
    machine = world.started()
    commit = machine.commit({"a": "1"}, "used ghp_" + "a1" * 18)
    assert commit[:12] in refused(world, machine.finish().commit).detail


def test_what_the_base_already_held_is_no_new_secret(world: WorkWorld) -> None:
    fake = "ghp_" + "c3" * 18
    (world.target / "fixture.txt").write_text(f"{fake}\n", encoding="utf-8")
    git(world.target, "add", "--all")
    git(world.target, "commit", "--quiet", "-m", "fixture")
    base = git(world.target, "rev-parse", "HEAD")
    order = WorkOrder("order-0004", "Move it.", str(world.target))
    world.prepared = world.host.prepare(order, base, {})
    world.host.publish(world.prepared)
    machine = world.started()
    (machine.repo / "fixture.txt").rename(machine.repo / "moved.txt")
    machine.commit({"moved.txt": f"{fake}\nmore\n"})
    assert isinstance(world.host.import_result(order.id, machine.finish().commit), Imported)


def test_submodule(world: WorkWorld) -> None:
    machine = world.started()
    entry = f"160000,{world.base},vendor/lib"
    git(machine.repo, "update-index", "--add", "--cacheinfo", entry)
    git(machine.repo, "commit", "--quiet", "-m", "submodule")
    (machine.repo / "vendor" / "lib").mkdir(parents=True)
    result = refused(world, machine.finish().commit)
    assert (result.reason, result.detail) == (Refusal.SUBMODULE, "vendor/lib")


def test_names_that_deceive(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({"docs/a\u202etxt.exe": "x"})
    assert refused(world, machine.finish().commit).reason is Refusal.BAD_NAME


def test_tree_with_a_git_folder(world: WorkWorld) -> None:
    machine = world.started()
    blob = git(machine.repo, "hash-object", "-w", "--stdin", text="[core]\n")
    inner = git(machine.repo, "mktree", text=f"100644 blob {blob}\tconfig\n")
    tree = git(machine.repo, "mktree", text=f"040000 tree {inner}\t.GIT\n")
    commit = git(machine.repo, "commit-tree", "-p", world.base, "-m", "bad", tree)
    git(machine.repo, "push", "--quiet", str(world.remote), _result(commit))
    result = refused(world, commit)
    assert result.reason is Refusal.MALFORMED
    assert "hasDotgit" in result.detail


def _result(commit: str, order: str = ORDER) -> str:
    return f"{commit}:refs/heads/work/{order}/result/{commit}"


def test_foreign_commits(world: WorkWorld) -> None:
    machine = world.started()
    # On no branch of this order: another order's result, or one nobody pushed.
    other = machine.commit({"a": "1"})
    git(machine.repo, "push", "--quiet", str(world.remote), _result(other, "order-0009"))
    assert refused(world, other).reason is Refusal.FOREIGN_COMMIT
    # On a branch that names another commit.
    named = f"{other}:refs/heads/work/{ORDER}/result/{'1' * 40}"
    git(machine.repo, "push", "--quiet", str(world.remote), named)
    assert refused(world, "1" * 40).reason is Refusal.FOREIGN_COMMIT
    # On the right branch, but not built on the base.
    tree = git(machine.repo, "rev-parse", "HEAD^{tree}")
    root = git(machine.repo, "commit-tree", "-m", "root", tree)
    git(machine.repo, "push", "--quiet", str(world.remote), _result(root))
    assert "descend" in refused(world, root).detail
    assert refused(world, "--upload-pack=x").reason is Refusal.BAD_ID


def test_the_base_is_no_result(world: WorkWorld) -> None:
    git(world.target, "push", "--quiet", str(world.remote), _result(world.base))
    result = world.host.import_result(ORDER, world.base)
    assert isinstance(result, Refused)
    assert result.reason is Refusal.EMPTY


def test_an_unreachable_work_repository_decides_nothing(world: WorkWorld) -> None:
    commit = world.started().commit({"a": "1"})
    world.remote.rename(world.folder / "away.git")
    with pytest.raises(WorkRepoError, match="ls-remote"):
        world.host.import_result(ORDER, commit)
    with pytest.raises(ValueError, match="not prepared"):
        world.host.import_result("order-0099", commit)


# CA-T27: clean-up


def test_cleanup_in_two_steps(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({"a": "1"})
    result = handed_over(world, machine)
    world.host.set_stop(ORDER, stopped=True)
    world.host.cleanup(ORDER)
    world.host.cleanup(ORDER)
    kept = {f"stop/{ORDER}", f"work/{ORDER}/claim", f"work/{ORDER}/result/{result.commit}"}
    assert set(world.branches()) == kept
    assert not world.prepared.folder.exists()
    # A result can still be imported after the first step.
    assert world.host.import_result(ORDER, result.commit) == result
    world.host.cleanup(ORDER, work=True)
    world.host.cleanup(ORDER, work=True)
    assert world.branches() == {}
    assert git(world.settings.repository, "for-each-ref") == ""
    assert list(world.settings.folder.iterdir()) == []


def test_cleanup_leaves_other_orders_alone(world: WorkWorld) -> None:
    order = WorkOrder(f"{ORDER}-b", "Else.", str(world.target))
    world.host.publish(world.host.prepare(order, world.base, {}))
    world.host.cleanup(ORDER, work=True)
    assert set(world.branches()) == {f"base/{ORDER}-b"}
    refs = git(world.settings.repository, "for-each-ref", "--format=%(refname)")
    assert refs == f"refs/bothy/orders/{ORDER}-b/base"


def test_the_result_line_of_another_order_does_not_count() -> None:
    line = "[bothy-result order={} commit={} tree={}]"
    mine = line.format(ORDER, "a" * 40, "b" * 40)
    text = f"text\n{mine}\n{line.format('order-0002', 'c' * 40, 'd' * 40)}\nend"
    found = find_result(text, ORDER)
    assert found is not None
    assert found.commit == "a" * 40
    assert find_result(f"quoted: {mine}", ORDER) is None
