# SPDX-License-Identifier: Apache-2.0
"""How many paths a commit has, counted without walking them (28-cloud-agents.md 16.5).

A tree that names the same subtree several times on every level is a few kilobytes and expands to
any number of paths. Git and every checkout walk all of them, so this count comes first: each
distinct tree is read once and its size is remembered.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from bothy_cloud_service.gitrun import Git

__all__ = ["TooManyError", "TreeLimits", "count_trees"]

_FOLDER = "40000"
_MAX_DEPTH = 100
"""Folders in each other. Every level costs two git calls, so the reading stops there too."""


class TooManyError(Exception):
    """A limit was reached; the text says which."""


@dataclass(frozen=True)
class TreeLimits:
    """Upper bounds of the count.

    Attributes:
        entries: files and folders of one commit, which is what a checkout creates.
        changes: files and folders that differ from the base, summed over all commits.
        trees: distinct trees that are read.
        tree_bytes: their size together.
    """

    entries: int
    changes: int
    trees: int
    tree_bytes: int


@dataclass(frozen=True)
class _Entry:
    name: bytes
    mode: str
    object: str


@dataclass
class _Trees:
    """All distinct trees below some roots, and what is known about them."""

    limits: TreeLimits
    content: dict[str, list[_Entry]] = field(default_factory=dict)
    size: dict[str, int] = field(default_factory=dict)
    depth: dict[str, int] = field(default_factory=dict)
    differ: dict[tuple[str, str], int] = field(default_factory=dict)

    def load(self, git: Git, folder: Path, roots: Sequence[str]) -> None:
        """Read every distinct tree at or below `roots`, level by level."""
        held = 0
        depth = 0
        level = set(roots)
        while level:
            depth += 1
            _bound_depth(depth)
            if len(self.content) + len(level) > self.limits.trees:
                raise TooManyError(f"more than {self.limits.trees} different folders")
            sizes = git.sizes(folder, level)
            held += sum(sizes.values())
            if held > self.limits.tree_bytes:
                raise TooManyError(f"its folders alone need more than {held} bytes")
            for name, data in git.contents(folder, sizes):
                self.content[name] = _parsed(data)
            level = {
                entry.object
                for name in level
                for entry in self.content[name]
                if entry.mode == _FOLDER and entry.object not in self.content
            }

    def count(self, root: str) -> int:
        """Files and folders below `root`; without recursion, since the depth is not known yet."""
        waiting = [root]
        while waiting:
            tree = waiting[-1]
            below = [entry.object for entry in self.content[tree] if entry.mode == _FOLDER]
            missing = [name for name in below if name not in self.size]
            if missing and tree not in self.size:
                waiting += missing
                continue
            waiting.pop()
            total = len(self.content[tree]) + sum(self.size[name] for name in below)
            self.size[tree] = min(total, self.limits.entries + 1)
            self.depth[tree] = 1 + max((self.depth[name] for name in below), default=0)
            _bound_depth(self.depth[tree])
        return self.size[root]

    def changes(self, old: str, new: str) -> int:
        """Files and folders that a comparison of two counted trees visits."""
        if old == new:
            return 0
        if (old, new) not in self.differ:
            before = {entry.name: entry for entry in self.content[old]}
            total = 0
            for entry in self.content[new]:
                other = before.pop(entry.name, None)
                if other is not None and (other.mode, other.object) == (entry.mode, entry.object):
                    continue
                if other is not None and other.mode == entry.mode == _FOLDER:
                    total += 1 + self.changes(other.object, entry.object)
                else:
                    total += self._whole(entry) + (self._whole(other) if other else 0)
                self._bound(total)
            total += sum(self._whole(entry) for entry in before.values())
            self._bound(total)
            self.differ[old, new] = total
        return self.differ[old, new]

    def _whole(self, entry: _Entry) -> int:
        return 1 + (self.size[entry.object] if entry.mode == _FOLDER else 0)

    def _bound(self, total: int) -> None:
        if total > self.limits.changes:
            raise TooManyError(f"more than {self.limits.changes} changed paths")


def count_trees(
    git: Git, folder: Path, base: str, commits: Sequence[str], limits: TreeLimits
) -> tuple[int, int]:
    """Count the paths of the largest commit and the changed paths of all `commits` together.

    Raises:
        TooManyError: a limit is reached; no more than the limits was read.
        GitError: git failed.
    """
    old, *new = git.names(folder, [f"{commit}^{{tree}}" for commit in (base, *commits)])
    trees = _Trees(limits)
    trees.load(git, folder, [old, *new])
    largest = 0
    trees.count(old)
    for root in new:
        largest = max(largest, trees.count(root))
        if largest > limits.entries:
            raise TooManyError(f"more than {limits.entries} files and folders in one commit")
    changed = 0
    for root in new:
        changed += trees.changes(old, root)
        if changed > limits.changes:
            raise TooManyError(f"more than {limits.changes} changed paths in all commits")
    return largest, changed


def _bound_depth(depth: int) -> None:
    if depth > _MAX_DEPTH:
        raise TooManyError(f"folders more than {_MAX_DEPTH} deep")


def _parsed(data: bytes) -> list[_Entry]:
    """The entries of a tree as git stores them: mode, name, NUL, 20 bytes of the object."""
    found = []
    at = 0
    while at < len(data):
        space = data.index(b" ", at)
        end = data.index(b"\0", space)
        mode = data[at:space].decode().lstrip("0")
        found.append(_Entry(data[space + 1 : end], mode, data[end + 1 : end + 21].hex()))
        at = end + 21
    return found
