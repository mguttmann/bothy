# SPDX-License-Identifier: Apache-2.0
"""How many paths a commit has, counted without walking them (28-cloud-agents.md 18.5).

A tree that names the same subtree several times on every level is a few kilobytes and expands to
any number of paths. Git and every checkout walk all of them, so this count comes first: each
distinct tree is read once and its size is remembered.

The count is worth nothing when git reads a tree in another way than this module. So a returned tree
is only taken when it is written as git writes trees. A base may hold modes of old versions of git;
they are read as git reads them, by the bits of the type.
"""

from __future__ import annotations

import re
import stat
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from bothy_cloud_service.gitrun import Git

__all__ = [
    "NAME_BYTES",
    "PATH_BYTES",
    "MalformedError",
    "TooLongError",
    "TooManyError",
    "TreeLimits",
    "count_trees",
]

NAME_BYTES = 255
"""Longest name of one file or folder."""

PATH_BYTES = 1024
"""Longest path, its slashes counted."""

_FOLDER, _FILE, _PROGRAM, _LINK = b"40000", b"100644", b"100755", b"120000"
_SUBMODULE = b"160000"
_KINDS = {_FOLDER: "tree", _FILE: "blob", _PROGRAM: "blob", _LINK: "blob"}
"""The modes that git writes for objects of this repository, each with the type it must have."""

_OCTAL = re.compile(rb"[0-7]+")
_MAX_DEPTH = 100
"""Folders in each other. Every level costs three git calls, so the reading stops there too."""


class MalformedError(Exception):
    """A tree is not written as git writes it, so git may read it in another way."""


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
    held: int = 0
    entries: int = 0
    content: dict[bytes, list[_Entry]] = field(default_factory=dict)
    below: dict[bytes, _Below] = field(default_factory=dict)
    differ: dict[tuple[bytes, bytes], tuple[int, int]] = field(default_factory=dict)

    def load(self, roots: Sequence[bytes], *, returned: bool) -> None:
        """Read and parse every new tree at or below `roots` once, level by level.

        Args:
            roots: the trees to start from.
            returned: whether only what git writes is taken; else old modes are read as git does.
        """
        depth = 0
        level = set(roots) - self.content.keys()
        while level:
            depth += 1
            _bound_depth(depth)
            if len(self.content) + len(level) > self.limits.trees:
                raise TooManyError(f"more than {self.limits.trees} different folders")
            sizes = self.git.sizes(self.folder, [name.hex() for name in level])
            self.held += sum(sizes.values())
            if self.held > self.limits.tree_bytes:
                raise TooManyError(f"its folders alone need more than {self.held} bytes")
            following = set()
            named = set()
            for name, data in self.git.timed(self.git.contents(self.folder, sizes)):
                parsed = _parsed(data, name, returned=returned)
                self.entries += len(parsed)
                if self.entries > self.limits.entries:
                    raise TooManyError(f"more than {self.limits.entries} entries in its folders")
                self.content[bytes.fromhex(name)] = parsed
                following |= {entry.object for entry in parsed if entry.mode == _FOLDER}
                if returned:
                    named |= {
                        (entry.object.hex(), _KINDS[entry.mode])
                        for entry in parsed
                        if entry.mode != _SUBMODULE
                    }
            kinds = self.git.kinds(self.folder, {name for name, _ in named})
            for name, kind in self.git.timed(named):
                if kinds.get(name) != kind:
                    raise MalformedError(f"a mode for a {kind} names a {kinds.get(name)}")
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

    The trees of `base` may hold old modes, the other ones only what git writes.

    Raises:
        MalformedError: a tree is written in another way.
        TooLongError: a name or a path is too long.
        TooManyError: a limit is reached; no more than the limits was read.
        GitError: git failed, or the deadline of `git` has passed.
    """
    names = git.names(folder, [f"{commit}^{{tree}}" for commit in (base, *commits)])
    old, *new = [bytes.fromhex(name) for name in names]
    trees = _Trees(git, folder, limits)
    trees.load([old], returned=False)
    trees.load(new, returned=True)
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


def _parsed(data: bytes, tree: str, *, returned: bool) -> list[_Entry]:
    """The entries of a tree as git stores them: mode, name, NUL, 20 bytes of the object.

    Modes come back as git writes them. Names, their order and their number must be as git writes
    them in every tree: git compares two trees by walking them side by side.
    """
    found = []
    names = set()
    at, last = 0, b""
    while at < len(data):
        space, end = data.find(b" ", at), data.find(b"\0", at)
        if not at < space < end or end + 21 > len(data):
            raise MalformedError(f"the folder {tree[:12]} cannot be read")
        written, name = data[at:space], data[space + 1 : end]
        if len(name) > NAME_BYTES:
            raise TooLongError(f"a name of {len(name)} bytes")
        mode = written if written in _KINDS or written == _SUBMODULE else _read_as_git(written)
        if mode is None or (returned and mode != written):
            raise MalformedError(f"a mode in the folder {tree[:12]} that git does not write")
        # Git sorts a folder as if its name ended in a slash.
        place = name + b"/" if mode == _FOLDER else name
        if name in (b"", b".", b"..") or b"/" in name or name in names or place <= last:
            raise MalformedError(f"names in the folder {tree[:12]} that git does not write")
        names.add(name)
        found.append(_Entry(name, mode, data[end + 1 : end + 21]))
        at, last = end + 21, place
    return found


def _read_as_git(written: bytes) -> bytes | None:
    """The mode that git takes a written one for, None when it does not read it at all."""
    if not _OCTAL.fullmatch(written):
        return None
    mode = int(written, 8)
    kind = stat.S_IFMT(mode & 0o177777)
    if kind == stat.S_IFDIR:
        return _FOLDER
    if kind == stat.S_IFREG:
        return _PROGRAM if mode & 0o100 else _FILE
    return _LINK if kind == stat.S_IFLNK else _SUBMODULE
