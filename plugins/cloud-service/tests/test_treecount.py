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

LIMITS = TreeLimits(entries=10**6, changes=10**6, trees=1000, tree_bytes=10**6)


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
        TreeLimits(entries=10**40, changes=1000, trees=1000, tree_bytes=10**6),
        TreeLimits(entries=10**40, changes=10**40, trees=10, tree_bytes=10**6),
        TreeLimits(entries=10**40, changes=10**40, trees=1000, tree_bytes=1000),
    ],
)
def test_a_deep_tree_is_over_each_limit(repo: Path, limits: TreeLimits) -> None:
    base, new = commit(repo, nested(repo, 1)), commit(repo, nested(repo, 12))
    with pytest.raises(TooManyError):
        count_trees(runner(), repo, base, [new], limits)


def test_a_chain_of_folders_ends_the_reading(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, new = commit(repo, nested(repo, 1)), commit(repo, nested(repo, 2000, 1))
    wide = TreeLimits(entries=10**6, changes=10**6, trees=10**4, tree_bytes=10**6)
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
    limits = TreeLimits(entries=100, changes=150, trees=1000, tree_bytes=10**6)
    for one in new:
        count_trees(runner(), repo, base, [one], limits)
    with pytest.raises(TooManyError):
        count_trees(runner(), repo, base, new, limits)
