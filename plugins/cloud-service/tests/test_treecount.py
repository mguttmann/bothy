# SPDX-License-Identifier: Apache-2.0
"""CA-T29: the size of a tree is counted without expanding it (28 section 16.5).

The deep trees here would fill any machine when git walked them, so only the counting code sees
them, and a git call other than `cat-file` fails the test.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from workrepo_world import git, nested

from bothy_cloud_service import treecount
from bothy_cloud_service.gitrun import Git
from bothy_cloud_service.process import Ended
from bothy_cloud_service.treecount import TooManyError, TreeLimits, count_trees

LIMITS = TreeLimits(entries=10**6, changes=10**6, trees=1000, tree_bytes=10**6, path_bytes=10**6)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    git(tmp_path, "init", "--quiet")
    real = Git.ended

    def ended(self: Git, folder: Path, arguments: list[str], **more: Any) -> Ended:
        assert arguments[0] == "cat-file"
        return real(self, folder, arguments, **more)

    monkeypatch.setattr(Git, "ended", ended)
    return tmp_path


def runner() -> Git:
    return Git(Path("/usr/bin/git"), None, 30.0, 5.0)


def commit(repo: Path, tree: str) -> str:
    return git(repo, "commit-tree", "-m", "x", tree)


def test_small_trees_are_counted_exactly(repo: Path) -> None:
    base, new = commit(repo, nested(repo, 1, 3)), commit(repo, nested(repo, 3, 3))
    # 3 + 9 folders and 27 files.
    assert count_trees(runner(), repo, base, [new], LIMITS) == (39, 42)
    assert count_trees(runner(), repo, new, [new, new], LIMITS) == (39, 0)


@pytest.mark.parametrize(
    "limits",
    [
        LIMITS,
        TreeLimits(entries=10**40, changes=1000, trees=1000, tree_bytes=10**6, path_bytes=10**45),
        TreeLimits(entries=10**40, changes=10**40, trees=10, tree_bytes=10**6, path_bytes=10**45),
        TreeLimits(entries=10**40, changes=10**40, trees=1000, tree_bytes=1000, path_bytes=10**45),
    ],
)
def test_a_deep_tree_is_over_each_limit(repo: Path, limits: TreeLimits) -> None:
    base, new = commit(repo, nested(repo, 1)), commit(repo, nested(repo, 12))
    with pytest.raises(TooManyError):
        count_trees(runner(), repo, base, [new], limits)


def test_a_chain_of_folders_ends_the_reading(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, new = commit(repo, nested(repo, 1)), commit(repo, nested(repo, 2000, 1))
    wide = TreeLimits(
        entries=10**6, changes=10**6, trees=10**4, tree_bytes=10**6, path_bytes=10**45
    )
    calls: list[str] = []
    counted = Git.ended

    def ended(self: Git, folder: Path, arguments: list[str], **more: Any) -> Ended:
        calls.append(arguments[0])
        return counted(self, folder, arguments, **more)

    monkeypatch.setattr(Git, "ended", ended)
    monkeypatch.setattr(treecount, "_MAX_DEPTH", 5)
    with pytest.raises(TooManyError, match="deep"):
        count_trees(runner(), repo, base, [new], wide)
    # Two calls per level that was read and one for the names.
    assert len(calls) <= 11


def test_a_long_way_beside_a_short_one_counts_as_deep(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The reading meets every folder at once, because the top names each of them.
    chain = [nested(repo, levels, 1) for levels in range(1, 8)]
    lines = "".join(f"040000 tree {name}\t{number}\n" for number, name in enumerate(chain))
    base, new = commit(repo, chain[0]), commit(repo, git(repo, "mktree", text=lines))
    monkeypatch.setattr(treecount, "_MAX_DEPTH", 5)
    with pytest.raises(TooManyError, match="deep"):
        count_trees(runner(), repo, base, [new], LIMITS)


def test_the_sum_over_all_commits_counts(repo: Path) -> None:
    base = commit(repo, nested(repo, 1, 2))
    new = [commit(repo, nested(repo, 2, width)) for width in range(3, 9)]
    limits = TreeLimits(entries=100, changes=150, trees=1000, tree_bytes=10**6, path_bytes=10**45)
    for one in new:
        count_trees(runner(), repo, base, [one], limits)
    with pytest.raises(TooManyError):
        count_trees(runner(), repo, base, new, limits)


def folder_of(repo: Path, names: list[str], child: str | None = None) -> str:
    """Write one folder: `names` are files, or all of them the folder `child`."""
    kind = f"040000 tree {child}"
    if child is None:
        kind = "100644 blob " + git(repo, "hash-object", "-w", "--stdin", text="x")
    return git(repo, "mktree", text="".join(f"{kind}\t{name}\n" for name in names))


def path_of(repo: Path, *lengths: int) -> str:
    """Write one file below folders whose names have these lengths; return the commit."""
    *folders, last = lengths
    tree = folder_of(repo, ["f" * last])
    for length in reversed(folders):
        tree = folder_of(repo, ["d" * length], tree)
    return commit(repo, tree)


def test_long_names_and_paths_are_refused(repo: Path) -> None:
    base = commit(repo, nested(repo, 1, 1))
    # 255 bytes for a name and 1024 for a path, its slashes counted.
    count_trees(runner(), repo, base, [path_of(repo, 255, 255, 255, 200, 55)], LIMITS)
    with pytest.raises(TooManyError, match="name"):
        count_trees(runner(), repo, base, [path_of(repo, 256)], LIMITS)
    with pytest.raises(TooManyError, match="path"):
        count_trees(runner(), repo, base, [path_of(repo, 255, 255, 255, 200, 56)], LIMITS)


def test_each_folder_is_walked_a_fixed_number_of_times(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    walks: list[int] = []

    class Counted(list[Any]):
        def __iter__(self) -> Any:
            walks.append(len(self))
            return super().__iter__()

    real = treecount._parsed
    monkeypatch.setattr(treecount, "_parsed", lambda *given: Counted(real(*given)))
    names = [f"{number:03d}" for number in range(200)]
    base = commit(repo, nested(repo, 1, 1))
    new = commit(repo, folder_of(repo, names, folder_of(repo, names)))
    assert count_trees(runner(), repo, base, [new], LIMITS)[0] == 200 + 200 * 200
    assert len(walks) < 20


def test_the_length_of_all_paths_is_bounded(repo: Path) -> None:
    names = [f"{number:03d}" for number in range(10)]
    base = commit(repo, nested(repo, 1, 1))
    new = commit(repo, folder_of(repo, ["d" * 100], folder_of(repo, names)))
    # The folder itself, and ten paths of 100 + 1 + 3 bytes; the old file "00" is gone.
    whole, changed = 100 + 10 * 104, 100 + 10 * 104 + 2

    def limits(path_bytes: int) -> TreeLimits:
        return TreeLimits(10**6, 10**6, 1000, 10**6, path_bytes)

    count_trees(runner(), repo, base, [new], limits(changed))
    with pytest.raises(TooManyError, match="changed paths"):
        count_trees(runner(), repo, base, [new], limits(changed - 1))
    with pytest.raises(TooManyError, match="in one commit"):
        count_trees(runner(), repo, base, [new], limits(whole - 1))
    # The sum over all commits counts.
    count_trees(runner(), repo, base, [new, new], limits(2 * changed))
    with pytest.raises(TooManyError, match="changed paths"):
        count_trees(runner(), repo, base, [new, new], limits(2 * changed - 1))


def test_the_entries_of_all_folders_are_bounded(repo: Path) -> None:
    base = commit(repo, nested(repo, 1, 1))
    new = [commit(repo, folder_of(repo, [f"{one}{two}" for two in range(40)])) for one in "abc"]
    with pytest.raises(TooManyError, match="entries"):
        count_trees(runner(), repo, base, new, TreeLimits(100, 10**6, 1000, 10**6, 10**6))
