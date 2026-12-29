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
from typing import NamedTuple

from bothy_cloud_service.gitrun import Git

__all__ = ["NAME_BYTES", "PATH_BYTES", "TooLongError", "TooManyError", "TreeLimits", "count_trees"]

NAME_BYTES = 255
"""Longest name of one file or folder."""

PATH_BYTES = 1024
"""Longest path, its slashes counted."""

_FOLDER = b"40000"
_MAX_DEPTH = 100
"""Folders in each other. Every level costs three git calls, so the reading stops there too."""


class TooManyError(Exception):
    """A limit was reached; the text says which."""


class TooLongError(TooManyError):
    """A name or a path is too long."""


@dataclass(frozen=True)
class TreeLimits:
    """Upper bounds of the count.

    Attributes:
        entries: files and folders of one commit, which is what a checkout creates; also the
            entries of all distinct trees together, which is what is read.
        changes: files and folders that differ from the base, summed over all commits.
        trees: distinct trees that are read.
        tree_bytes: their size together.
        path_bytes: length of all paths of one commit together, and of all changed paths of all
            commits together: what git has to hold and to write when it walks them.
    """

    entries: int
    changes: int
    trees: int
    tree_bytes: int
    path_bytes: int


class _Entry(NamedTuple):
    name: bytes
    mode: bytes
    object: bytes


class _Below(NamedTuple):
    """What lies below one tree: files and folders, levels, longest path, length of all paths."""

    entries: int
    depth: int
    longest: int
    path_bytes: int


@dataclass
class _Trees:
    """All distinct trees below some roots, and what is known about them."""

    git: Git
    folder: Path
    limits: TreeLimits
    content: dict[bytes, list[_Entry]] = field(default_factory=dict)
    below: dict[bytes, _Below] = field(default_factory=dict)
    differ: dict[tuple[bytes, bytes], tuple[int, int]] = field(default_factory=dict)

    def load(self, roots: Sequence[bytes]) -> None:
        """Read and parse every distinct tree at or below `roots` once, level by level."""
        held = depth = entries = 0
        level = set(roots)
        while level:
            depth += 1
            _bound_depth(depth)
            if len(self.content) + len(level) > self.limits.trees:
                raise TooManyError(f"more than {self.limits.trees} different folders")
            sizes = self.git.sizes(self.folder, [name.hex() for name in level])
            held += sum(sizes.values())
            if held > self.limits.tree_bytes:
                raise TooManyError(f"its folders alone need more than {held} bytes")
            following = set()
            for name, data in self.git.timed(self.git.contents(self.folder, sizes)):
                parsed = _parsed(data)
                entries += len(parsed)
                if entries > self.limits.entries:
                    raise TooManyError(f"more than {self.limits.entries} entries in its folders")
                self.content[bytes.fromhex(name)] = parsed
                following |= {entry.object for entry in parsed if entry.mode == _FOLDER}
            level = following - self.content.keys()

    def count(self, root: bytes) -> _Below:
        """Count what lies below `root`; without recursion, since the depth is not known yet."""
        waiting = [root]
        while waiting:
            self.git.on_time()
            tree = waiting[-1]
            if tree in self.below:
                waiting.pop()
                continue
            folders = {entry.object for entry in self.content[tree] if entry.mode == _FOLDER}
            missing = folders - self.below.keys()
            if missing:
                waiting += missing
                continue
            self.below[tree] = self._sum(self.content[tree])
        return self.below[root]

    def _sum(self, content: list[_Entry]) -> _Below:
        entries = depth = longest = path_bytes = 0
        for entry in content:
            more, length = self._whole(entry)
            entries += more
            path_bytes += length
            path = len(entry.name)
            if entry.mode == _FOLDER:
                child = self.below[entry.object]
                depth = max(depth, child.depth)
                path += 1 + child.longest if child.entries else 0
            longest = max(longest, path)
        _bound_depth(depth + 1)
        if longest > PATH_BYTES:
            raise TooLongError(f"a path of {longest} bytes")
        if entries > self.limits.entries:
            raise TooManyError(f"more than {self.limits.entries} files and folders in one commit")
        if path_bytes > self.limits.path_bytes:
            raise TooManyError(f"paths of more than {self.limits.path_bytes} bytes in one commit")
        return _Below(entries, depth + 1, longest, path_bytes)

    def changes(self, old: bytes, new: bytes) -> tuple[int, int]:
        """Number and length of the paths that a comparison of two counted trees visits."""
        if old == new:
            return 0, 0
        if (old, new) not in self.differ:
            self.git.on_time()
            before = {entry.name: entry for entry in self.content[old]}
            total = length = 0
            for entry in self.content[new]:
                other = before.pop(entry.name, None)
                if other == entry:
                    continue
                if other is not None and other.mode == entry.mode == _FOLDER:
                    inner = self.changes(other.object, entry.object)
                    parts = [_under(entry.name, *inner)]
                else:
                    parts = [self._whole(one) for one in (entry, other) if one is not None]
                total += sum(part[0] for part in parts)
                length += sum(part[1] for part in parts)
                self.bound(total, length)
            for entry in before.values():
                more, longer = self._whole(entry)
                total += more
                length += longer
            self.bound(total, length)
            self.differ[old, new] = (total, length)
        return self.differ[old, new]

    def _whole(self, entry: _Entry) -> tuple[int, int]:
        """Number and length of the paths of one entry and of everything below it."""
        if entry.mode != _FOLDER:
            return 1, len(entry.name)
        child = self.below[entry.object]
        return _under(entry.name, child.entries, child.path_bytes)

    def bound(self, total: int, length: int) -> None:
        """Refuse more changed paths, or longer ones, than allowed."""
        if total > self.limits.changes:
            raise TooManyError(f"more than {self.limits.changes} changed paths in all commits")
        if length > self.limits.path_bytes:
            raise TooManyError(f"changed paths of more than {self.limits.path_bytes} bytes")


def count_trees(
    git: Git, folder: Path, base: str, commits: Sequence[str], limits: TreeLimits
) -> tuple[int, int]:
    """Count the paths of the largest commit and the changed paths of all `commits` together.

    Every distinct tree is read once and walked a fixed number of times.

    Raises:
        TooLongError: a name or a path is too long.
        TooManyError: a limit is reached; no more than the limits was read.
        GitError: git failed, or the deadline of `git` has passed.
    """
    names = git.names(folder, [f"{commit}^{{tree}}" for commit in (base, *commits)])
    old, *new = [bytes.fromhex(name) for name in names]
    trees = _Trees(git, folder, limits)
    trees.load([old, *new])
    trees.count(old)
    largest = max(trees.count(root).entries for root in new)
    changed = length = 0
    for root in new:
        more, longer = trees.changes(old, root)
        changed += more
        length += longer
        trees.bound(changed, length)
    return largest, changed


def _under(name: bytes, entries: int, path_bytes: int) -> tuple[int, int]:
    """Number and length of paths, after `name` was put in front of them and counted itself."""
    return 1 + entries, len(name) + entries * (len(name) + 1) + path_bytes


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
        if end - space - 1 > NAME_BYTES:
            raise TooLongError(f"a name of {end - space - 1} bytes")
        mode = data[at:space].lstrip(b"0")
        found.append(_Entry(data[space + 1 : end], mode, data[end + 1 : end + 21]))
        at = end + 21
    return found
