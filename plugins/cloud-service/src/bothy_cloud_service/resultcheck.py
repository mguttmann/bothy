# SPDX-License-Identifier: Apache-2.0
"""What a returned commit may hold (docs/spec/28-cloud-agents.md 16.5).

The commit is only read as objects: nothing is checked out, built or run. Every commit since the
base is looked at, not only the last one, because a pushed branch carries all of them.
"""

from __future__ import annotations

import posixpath
import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from bothy_cloud_service.gitrun import Git

__all__ = ["Changes", "Limits", "Refusal", "RefusedError", "check"]

_LINK, _SUBMODULE, _GONE = "120000", "160000", "000000"
_BATCH_BYTES = 67108864
_NAME_BYTES, _PATH_BYTES = 255, 1024

# Paths that steer agents, hooks or automation: shown for the review, not refused.
_REVIEW_FOLDERS = {".github", ".claude", ".githooks", ".husky", "hooks"}
_REVIEW_NAMES = {
    *("claude.md", "claude.local.md", "agents.md", ".mcp.json"),
    *(".gitmodules", ".gitattributes", ".pre-commit-config.yaml", "lefthook.yml"),
}

_SECRETS = {
    "private key": rb"-----BEGIN (?:[A-Z]+ ){0,3}PRIVATE KEY(?: BLOCK)?-----",
    "GitHub token": rb"\b(?:gh[pousr]_[0-9A-Za-z]{36,}|github_pat_[0-9A-Za-z_]{36,})",
    "GitLab token": rb"\bglpat-[0-9A-Za-z_-]{20,}",
    "Anthropic credential": rb"\bsk-ant-[a-z]{2,8}[0-9]{2}-[0-9A-Za-z_-]{20,}",
    "AWS access key": rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "Google API key": rb"\bAIza[0-9A-Za-z_-]{35}",
    "Slack token": rb"\bxox[abeoprs]-[0-9A-Za-z-]{20,}",
    "Stripe key": rb"\b[rs]k_live_[0-9A-Za-z]{20,}",
    "npm token": rb"\bnpm_[0-9A-Za-z]{36}\b",
    "API token of Bothy": rb"\bbothy_[a-z]{3}_[0-9A-Za-z]{43}_[0-9A-Za-z]{6}\b",
}
_ANY_SECRET = re.compile(
    b"|".join(b"(?P<k%d>%s)" % (number, rule) for number, rule in enumerate(_SECRETS.values()))
)
_SECRET_NAMES = tuple(_SECRETS)


class Refusal(StrEnum):
    """Why a returned commit is not taken."""

    BAD_ID = "bad_id"
    FOREIGN_COMMIT = "foreign_commit"
    EMPTY = "empty"
    MALFORMED = "malformed"
    TOO_MANY_COMMITS = "too_many_commits"
    BAD_NAME = "bad_name"
    SUBMODULE = "submodule"
    BAD_LINK = "bad_link"
    TOO_LARGE = "too_large"
    SECRET = "secret"  # noqa: S105  # nosec B105 - the name of a reason


class RefusedError(Exception):
    """A check refused the commit."""

    def __init__(self, reason: Refusal, detail: str) -> None:
        """Keep the reason and a detail that never holds the content of a secret."""
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class Limits:
    """Upper bounds of one result: bytes of a file, bytes of all new files, commits."""

    file_bytes: int
    total_bytes: int
    commits: int


@dataclass(frozen=True)
class Changes:
    """What a checked commit changes.

    Attributes:
        paths: paths that differ between base and commit.
        review: paths of any commit since the base that steer agents, hooks or automation.
    """

    paths: tuple[str, ...]
    review: tuple[str, ...]


@dataclass(frozen=True)
class _Change:
    """One changed path: its new mode, its old and its new object."""

    mode: str
    old: str
    new: str
    path: str


def check(git: Git, folder: Path, base: str, commit: str, limits: Limits) -> Changes:
    """Check everything between `base` and `commit` in the repository `folder`.

    Raises:
        RefusedError: with the first thing that is not allowed.
        GitError: git failed.
    """
    if git.ended(folder, ["merge-base", "--is-ancestor", base, commit]).code != 0:
        raise RefusedError(Refusal.FOREIGN_COMMIT, "it does not descend from the base of the order")
    count = int(git.line(folder, "rev-list", "--count", f"{base}..{commit}"))
    if count == 0:
        raise RefusedError(Refusal.EMPTY, "it is the base itself")
    if count > limits.commits:
        raise RefusedError(Refusal.TOO_MANY_COMMITS, f"{count}, allowed are {limits.commits}")
    commits = git.line(folder, "rev-list", f"{base}..{commit}").split()
    # The last commit against the base stands first, then every commit against the base.
    final = _changes(git, folder, [commit], base)
    changes = list(dict.fromkeys(final + _changes(git, folder, commits, base)))
    for change in changes:
        _check_name(change.path)
        if change.mode == _SUBMODULE:
            raise RefusedError(Refusal.SUBMODULE, change.path)
    files = {change.new: change for change in changes if change.mode != _GONE}
    _check_sizes(git, folder, files, limits)
    for change in changes:  # not `files`: a link and a plain file can share one object
        if change.mode == _LINK:
            _check_link(change.path, git.bytes(folder, "cat-file", "blob", change.new))
    _check_secrets(git, folder, commits, changes)
    return Changes(
        paths=tuple(sorted(change.path for change in final)),
        review=tuple(sorted({change.path for change in changes if _for_review(change.path)})),
    )


def _changes(git: Git, folder: Path, commits: Iterable[str], base: str) -> list[_Change]:
    """The changed paths of each commit against `base`."""
    pairs = "".join(f"{commit} {base}\n" for commit in commits)
    raw = git.bytes(
        folder,
        *("diff-tree", "--stdin", "--no-commit-id", "-r", "-z", "--raw", "--no-abbrev"),
        *("--no-renames", "--no-ext-diff", "--no-textconv"),
        text=pairs,
    )
    fields = raw.split(b"\0")[:-1]
    found = []
    for meta, name in zip(fields[::2], fields[1::2], strict=True):
        _, mode, old, new, _ = meta.decode().split(" ")
        try:
            path = name.decode()
        except UnicodeDecodeError:
            raise RefusedError(Refusal.BAD_NAME, f"not UTF-8: {name!r}") from None
        found.append(_Change(mode, old, new, path))
    return found


def _check_name(path: str) -> None:
    """Refuse a name that a file system or a reader could take for another one.

    Names like `.git` and `..` are refused before, by git's own check of the objects.
    """
    hidden = any(unicodedata.category(sign) in ("Cc", "Cf") for sign in path)
    long = len(path.encode()) > _PATH_BYTES or any(
        len(part.encode()) > _NAME_BYTES for part in path.split("/")
    )
    if hidden or long or "\\" in path:
        raise RefusedError(Refusal.BAD_NAME, ascii(path)[:300])


def _check_link(path: str, target: bytes) -> None:
    """Refuse a link that can lead out of the tree or into the repository's own data.

    `..` is only allowed in front: behind another link it would count from an unknown folder.
    """
    parts = target.decode("utf-8", "replace").split("/")
    ups = 0
    while ups < len(parts) and parts[ups] == "..":
        ups += 1
    depth = len([part for part in posixpath.dirname(path).split("/") if part])
    rest = [part.casefold() for part in parts[ups:]]
    if target.startswith(b"/") or not target or ups > depth or ".." in rest or ".git" in rest:
        raise RefusedError(Refusal.BAD_LINK, path)


def _check_sizes(git: Git, folder: Path, files: dict[str, _Change], limits: Limits) -> None:
    """Refuse a file or a sum of new files over its limit; read sizes only."""
    total = 0
    for name, size in _sizes(git, folder, files).items():
        total += size
        if size > limits.file_bytes:
            raise RefusedError(Refusal.TOO_LARGE, f"{files[name].path}: {size} bytes")
    if total > limits.total_bytes:
        raise RefusedError(Refusal.TOO_LARGE, f"all new files: {total} bytes")


def _sizes(git: Git, folder: Path, names: Iterable[str]) -> dict[str, int]:
    """The size of each object."""
    text = "".join(f"{name}\n" for name in names)
    if not text:
        return {}
    form = "--batch-check=%(objectname) %(objectsize)"
    lines = git.line(folder, "cat-file", form, text=text).splitlines()
    return {name: int(size) for name, size in (line.split(" ") for line in lines)}


def _contents(git: Git, folder: Path, names: Iterable[str]) -> Iterator[tuple[str, bytes]]:
    """The content of each object, read in groups so that memory stays bounded."""
    group: list[str] = []
    held = 0
    for name, size in _sizes(git, folder, names).items():
        if group and held + size > _BATCH_BYTES:
            yield from _group(git, folder, group)
            group, held = [], 0
        group.append(name)
        held += size
    if group:
        yield from _group(git, folder, group)


def _group(git: Git, folder: Path, names: list[str]) -> Iterator[tuple[str, bytes]]:
    data = git.bytes(folder, "cat-file", "--batch", text="".join(f"{name}\n" for name in names))
    at = 0
    while at < len(data):
        end = data.index(b"\n", at)
        name, _, size = data[at:end].decode().split(" ")
        start = end + 1
        yield name, data[start : start + int(size)]
        at = start + int(size) + 1


def _secrets(data: bytes) -> dict[bytes, str]:
    """The secrets in `data` with the name of their kind."""
    return {
        found.group(): _SECRET_NAMES[int((found.lastgroup or "k0")[1:])]
        for found in _ANY_SECRET.finditer(data)
    }


def _check_secrets(git: Git, folder: Path, commits: list[str], changes: list[_Change]) -> None:
    """Refuse a secret in a new file or a commit text; what the base already held is not new."""
    where = {change.new: change.path for change in changes if change.mode != _GONE}
    where.update({commit: f"the text of commit {commit[:12]}" for commit in commits})
    hits = {
        name: found for name, data in _contents(git, folder, where) if (found := _secrets(data))
    }
    if not hits:
        return
    before = {change.old for change in changes if set(change.old) != {"0"}}
    known = {secret for _, data in _contents(git, folder, before) for secret in _secrets(data)}
    for name, found in hits.items():
        for secret, kind in found.items():
            if secret not in known:
                raise RefusedError(Refusal.SECRET, f"{kind} in {where[name]}")


def _for_review(path: str) -> bool:
    parts = path.casefold().split("/")
    return parts[-1] in _REVIEW_NAMES or not _REVIEW_FOLDERS.isdisjoint(parts)
