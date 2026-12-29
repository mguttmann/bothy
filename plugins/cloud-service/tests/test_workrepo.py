# SPDX-License-Identifier: Apache-2.0
"""The work repository from the host: launch folder, import of results, clean-up (28 section 16)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import entries
import pytest
from workrepo_world import ORDER, Machine, WorkWorld, git, nested

from bothy_cloud_service import gitrun, resultcheck, workrepo
from bothy_cloud_service.gitrun import Git, TimeUpError
from bothy_cloud_service.process import Ended
from bothy_cloud_service.workrepo import (
    Finding,
    Finished,
    Imported,
    Refusal,
    Refused,
    SecretFoundError,
    WorkOrder,
    WorkRepoError,
    WorkRepository,
    find_result,
    find_saved,
)

FAKE = "ghp_" + "c3" * 18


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
        ("link", ".g\u200cit/config"),
        ("link", "docs/git~1/config"),
        ("link", ".GIT./config"),
        ("link", ".git::$INDEX_ALLOCATION/config"),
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


def with_base(world: WorkWorld, files: dict[str, str]) -> Machine:
    """A machine that holds the order `order-0004`, whose base has `files`."""
    for name, content in files.items():
        (world.target / name).write_text(content, encoding="utf-8")
    git(world.target, "add", "--all")
    git(world.target, "commit", "--quiet", "-m", "fixture")
    order = WorkOrder("order-0004", "Change it.", str(world.target))
    world.prepared = world.host.prepare(order, git(world.target, "rev-parse", "HEAD"), {})
    world.host.publish(world.prepared)
    return world.started()


def test_a_secret_of_the_base_is_reported_and_new_anywhere_else(world: WorkWorld) -> None:
    machine = with_base(world, {"fixture.txt": f"{FAKE}\n", "plain.txt": "p\n"})
    known = (Finding("fixture.txt", "GitHub token"),)
    assert world.prepared.secrets == known
    assert FAKE not in repr(world.prepared)
    commit = machine.commit({"fixture.txt": f"{FAKE}\nmore\n"})
    result = world.host.import_result("order-0004", machine.finish().commit)
    assert isinstance(result, Imported)
    assert (result.commit, result.known_secrets) == (commit, known)
    # The very same file under a second name is a new place.
    machine.commit({"copy.txt": f"{FAKE}\nmore\n"})
    refusal = world.host.import_result("order-0004", machine.finish().commit)
    assert isinstance(refusal, Refused)
    assert (refusal.reason, refusal.detail) == (Refusal.SECRET, "GitHub token in copy.txt")


def test_another_private_key_in_the_same_file_is_new(world: WorkWorld) -> None:
    head, foot = "-----BEGIN " + "PRIVATE KEY-----", "-----END " + "PRIVATE KEY-----"
    machine = with_base(world, {"test.pem": f"{head}\nAAAA\n{foot}\n"})
    machine.commit({"test.pem": f"{head}\nBBBB\n{foot}\n"})
    refusal = world.host.import_result("order-0004", machine.finish().commit)
    assert isinstance(refusal, Refused)
    assert (refusal.reason, refusal.detail) == (Refusal.SECRET, "private key in test.pem")


def test_a_secret_in_a_path_is_refused_without_naming_it(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({f"docs/{FAKE}/a.txt": "a"})
    result = refused(world, machine.finish().commit)
    assert (result.reason, result.detail) == (Refusal.SECRET, "GitHub token in a file name")


# CA-T30: an order with a secret is not published; its base is scanned above


@pytest.mark.parametrize("place", ["text", "rules", "file", "name"])
def test_a_secret_is_not_published(world: WorkWorld, place: str) -> None:
    file = world.folder / "input.txt"
    file.write_text(FAKE if place == "file" else "plain", encoding="utf-8")
    if place == "rules":
        world.settings.rules_file.write_text(f"Use {FAKE}.\n", encoding="utf-8")
    order = WorkOrder("order-0005", FAKE if place == "text" else "Do it.", str(world.target))
    with pytest.raises(SecretFoundError, match="GitHub token") as error:
        world.host.prepare(order, world.base, {FAKE if place == "name" else "input.txt": file})
    assert FAKE not in str(error.value)
    assert not (world.settings.folder / "order-0005").exists()


# CA-T29: a small repository that expands without end


def bomb(world: WorkWorld, machine: Machine, levels: int) -> str:
    """Push a commit whose top folder expands to ten to the power of `levels` files."""
    tree = git(machine.repo, "mktree", text=f"040000 tree {nested(machine.repo, levels)}\tdeep\n")
    commit = git(machine.repo, "commit-tree", "-p", world.base, "-m", "bomb", tree)
    git(machine.repo, "push", "--quiet", str(world.remote), _result(commit))
    return commit


@pytest.mark.parametrize("limit", ["result_max_entries", "result_max_changes"])
def test_a_tree_that_repeats_itself_is_refused_before_it_is_walked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    limit: str,
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, **{limit: 5000})
    commit = bomb(world, world.started(), 4)
    real, called = Git.ended, []

    def ended(self: Git, folder: Path, arguments: list[str], **more: Any) -> Ended:
        called.append(arguments[0])
        return real(self, folder, arguments, **more)

    monkeypatch.setattr(Git, "ended", ended)
    assert refused(world, commit).reason is Refusal.TOO_MANY_PATHS
    assert not {"diff-tree", "ls-tree"} & set(called)


def test_one_file_many_times_counts_for_every_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    world = WorkWorld(tmp_path, monkeypatch, capsys, result_max_bytes=1000)
    machine = world.started()
    machine.commit(dict.fromkeys("abcd", "x" * 300))
    assert refused(world, machine.finish().commit).detail == "all new files: 1200 bytes"


def test_the_deadline_covers_the_work_between_the_calls(
    world: WorkWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    machine = world.started()
    machine.commit({f"{number}.txt": str(number) for number in range(20)})
    commit = machine.finish().commit
    clock, scans = [0.0], []
    monkeypatch.setattr(gitrun, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    def slow(data: bytes) -> dict[bytes, str]:
        scans.append(data)
        clock[0] += world.settings.result_check_timeout / 5
        return {}

    monkeypatch.setattr(resultcheck, "secrets_in", slow)
    monkeypatch.setattr(workrepo, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    assert refused(world, commit).reason is Refusal.TOO_SLOW
    assert len(scans) == 5


def test_a_hanging_git_ends_at_the_deadline(world: WorkWorld) -> None:
    slow = world.folder / "slow"
    slow.write_text("#!/bin/sh\nexec /bin/sleep 30\n", encoding="utf-8")
    slow.chmod(0o755)
    runner = Git(slow, None, 60.0, 5.0, until=time.monotonic() + 1)
    with pytest.raises(TimeUpError):
        runner.ended(world.folder, ["x"])


def test_a_wrong_tree(world: WorkWorld) -> None:
    machine = world.started()
    machine.commit({"a": "1"})
    said = machine.finish()
    assert isinstance(world.host.import_result(ORDER, said.commit, said.tree), Imported)
    result = world.host.import_result(ORDER, said.commit, "1" * 40)
    assert isinstance(result, Refused)
    assert result.reason is Refusal.WRONG_TREE


def test_a_badly_named_old_file_can_be_deleted(world: WorkWorld) -> None:
    machine = with_base(world, {"a\u202eb.txt": "x"})
    git(machine.repo, "rm", "--quiet", "a\u202eb.txt")
    machine.commit({"a.txt": "x"})
    assert isinstance(world.host.import_result("order-0004", machine.finish().commit), Imported)


def test_a_folder_of_a_broken_import_is_removed(world: WorkWorld) -> None:
    left = world.settings.folder / ".import-old"
    (left / "objects").mkdir(parents=True)
    WorkRepository(world.settings)
    assert not left.exists()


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


def test_a_name_with_a_secret_is_never_shown(world: WorkWorld) -> None:
    machine = world.started()
    blob = git(machine.repo, "hash-object", "-w", "--stdin", text="x")
    name = b"\xff" + FAKE.encode()
    entry = b"100644 blob " + blob.encode() + b"\t" + name + b"\0"
    made = subprocess.run(
        ["git", "mktree", "-z"],  # noqa: S607 - git of the machine
        cwd=machine.repo,
        input=entry,
        capture_output=True,
        check=True,
    )
    tree = made.stdout.decode().strip()
    commit = git(machine.repo, "commit-tree", "-p", world.base, "-m", "bad", tree)
    git(machine.repo, "push", "--quiet", str(world.remote), _result(commit))
    result = refused(world, commit)
    assert result.reason in (Refusal.SECRET, Refusal.BAD_NAME)
    assert FAKE not in result.detail


def test_links_are_read_in_one_call(world: WorkWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    machine = world.started()
    for number in range(30):
        (machine.repo / f"link{number}").symlink_to(f"docs/{number}")
    machine.commit({"a": "1"})
    commit = machine.finish().commit
    real, called = Git.ended, []

    def ended(self: Git, folder: Path, arguments: list[str], **more: Any) -> Ended:
        called.append(arguments[0])
        return real(self, folder, arguments, **more)

    monkeypatch.setattr(Git, "ended", ended)
    assert isinstance(world.host.import_result(ORDER, commit), Imported)
    assert len(called) < 40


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


LINE = "[bothy-{} order={} commit={} tree={}]"


@pytest.mark.parametrize(
    ("command", "counts"),
    [
        ("python3 .bothy/order.py finish", True),
        ('cd .. && python3 "/home/user/a repo/.bothy/order.py" finish', True),
        ("cat docs/log.txt", False),
        ("cat docs/log.txt # .bothy/order.py finish", False),
        ("python3 .bothy/order.py finish; cat docs/log.txt", False),
        ("python3 .bothy/order.py save", False),
    ],
)
def test_only_the_output_of_finish_names_a_result(command: str, counts: bool) -> None:
    line = LINE.format("result", ORDER, "a" * 40, "b" * 40)
    call = [entries.calls("Bash", "t1", command=command), entries.returns("t1", f"{line}\n")]
    found = Finished(ORDER, "a" * 40, "b" * 40)
    assert find_result(call, ORDER) == (found if counts else None)
    assert find_result(call, "order-0002") is None
    assert find_result([entries.says(line), entries.user(line)], ORDER) is None
    call[1]["message"]["content"][0]["is_error"] = True
    assert find_result(call, ORDER) is None


def test_saved_work_is_named_by_save_or_a_hook() -> None:
    first = LINE.format("saved", ORDER, "a" * 40, "b" * 40)
    second = LINE.format("saved", ORDER, "c" * 40, "d" * 40)
    seen = [
        entries.calls("Bash", "t1", command="python3 .bothy/order.py save"),
        entries.returns("t1", first),
        entries.calls("Bash", "t2", command="cat notes"),
        entries.returns("t2", second),
    ]
    assert find_saved(seen, ORDER) == Finished(ORDER, "a" * 40, "b" * 40)
    seen.append(entries.stop(hookInfos=[{"output": json.dumps({"systemMessage": second})}]))
    assert find_saved(seen, ORDER) == Finished(ORDER, "c" * 40, "d" * 40)
