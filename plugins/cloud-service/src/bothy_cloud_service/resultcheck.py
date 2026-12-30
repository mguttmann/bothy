# SPDX-License-Identifier: Apache-2.0
"""What a returned commit may hold (docs/spec/28-cloud-agents.md 18.5).

The commit is only read as objects: nothing is checked out, built or run. Every commit since the
base is looked at, not only the last one, because a pushed branch carries all of them.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from bothy_cloud_service.gitrun import Git, GitError, OutputError, TimeUpError
from bothy_cloud_service.launchtree import OTHERS_FOLDER, PATCH_FILE
from bothy_cloud_service.secretscan import SECRETS_MAX, Finding, secrets_in
from bothy_cloud_service.treecount import (
    NAME_BYTES,
    PATH_BYTES,
    MalformedError,
    TooLongError,
    TooManyError,
    TreeLimits,
    count_trees,
)

__all__ = ["Changes", "Limits", "Refusal", "RefusedError", "check", "scan_tip"]

_LINK, _SUBMODULE, _GONE = "120000", "160000", "000000"
_COMMIT_BYTES = 1048576
_NAME = "a file name"
# What file systems of other machines read as `.git`.
_GIT_FOLDER = re.compile(r"\.git|git~[0-9]+")

_SESSION_LINK = re.compile(rb"(?mi)(?:^\s*Claude-Session:)|(?:claude\.ai/code/session_)")
"""What the client adds to a commit message when its setting `attribution.sessionUrl` is on."""

_SESSION_URL = re.compile(rb"claude\.ai/code/session_[A-Za-z0-9]")

# Paths that steer agents, hooks or automation: shown for the review, not refused.
_REVIEW_FOLDERS = (
    *(".github/", ".bothy/", ".claude/", ".githooks/", ".husky/", "hooks/"),
    f"{OTHERS_FOLDER}/",
)
_REVIEW_NAMES = {
    *("claude.md", "claude.local.md", "agents.md", ".mcp.json"),
    *(".gitmodules", ".gitattributes", ".pre-commit-config.yaml", "lefthook.yml"),
    PATCH_FILE,
}


class Refusal(StrEnum):
    """Why a returned commit is not taken."""

    BAD_ID = "bad_id"
    FOREIGN_COMMIT = "foreign_commit"
    EMPTY = "empty"
    MALFORMED = "malformed"
    WRONG_TREE = "wrong_tree"
    TOO_MANY_COMMITS = "too_many_commits"
    TOO_MANY_PATHS = "too_many_paths"
    BAD_NAME = "bad_name"
    SUBMODULE = "submodule"
    BAD_LINK = "bad_link"
    TOO_LARGE = "too_large"
    TOO_SLOW = "too_slow"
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
    """Upper bounds of one result: bytes of a file, bytes of all new files, commits, paths."""

    file_bytes: int
    total_bytes: int
    commits: int
    trees: TreeLimits


@dataclass(frozen=True)
class Changes:
    """What a checked commit changes.

    Attributes:
        paths: paths that differ between base and commit.
        review: paths of any commit since the base that steer agents, hooks or automation.
        known_secrets: secrets in changed files that the same file already held in the base.
        session_links: commits whose text links a cloud session, the newest first.
        session_files: changed files that hold such a link in any commit since the base.
    """

    paths: tuple[str, ...]
    review: tuple[str, ...]
    known_secrets: tuple[Finding, ...]
    session_links: tuple[str, ...] = ()
    session_files: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Change:
    """One changed path: its old and new mode, its old and new object."""

    before: str
    mode: str
    old: str
    new: str
    path: str


def check(git: Git, folder: Path, base: str, commit: str, limits: Limits) -> Changes:
    """Check everything between `base` and `commit` in the repository `folder`.

    The deadline of `git` holds for the whole check, not only for the calls of git.

    Raises:
        RefusedError: with the first thing that is not allowed.
        GitError: git failed.
    """
    try:
        return _check(git, folder, base, commit, limits)
    except TimeUpError as error:
        raise RefusedError(Refusal.TOO_SLOW, "the check did not end in time") from error


def _check(git: Git, folder: Path, base: str, commit: str, limits: Limits) -> Changes:
    ancestor = git.ended(folder, ["merge-base", "--is-ancestor", base, commit])
    if ancestor.code not in (0, 1):
        raise GitError("merge-base", ancestor.errors)
    if ancestor.code == 1:
        raise RefusedError(Refusal.FOREIGN_COMMIT, "it does not descend from the base of the order")
    count = int(git.line(folder, "rev-list", "--count", f"{base}..{commit}"))
    if count == 0:
        raise RefusedError(Refusal.EMPTY, "it is the base itself")
    if count > limits.commits:
        raise RefusedError(Refusal.TOO_MANY_COMMITS, f"{count}, allowed are {limits.commits}")
    commits = git.line(folder, "rev-list", f"{base}..{commit}").split()
    links = _check_commits(git, folder, commits)
    try:
        # Everything below walks the paths, so their number is bounded first.
        count_trees(git, folder, base, commits, limits.trees)
        changes = _check_paths(git, folder, base, commits, limits)
        return replace(changes, session_links=links)
    except MalformedError as error:
        raise RefusedError(Refusal.MALFORMED, str(error)) from error
    except TooLongError as error:
        raise RefusedError(Refusal.BAD_NAME, str(error)) from error
    except TooManyError as error:
        raise RefusedError(Refusal.TOO_MANY_PATHS, str(error)) from error
    except OutputError as error:
        raise RefusedError(Refusal.TOO_MANY_PATHS, "their list is too long") from error


def scan_tip(git: Git, folder: Path, commit: str, limits: Limits) -> tuple[Finding, ...]:
    """Find the secrets in the files, paths and text of one commit, not in its history.

    A file over `limits.file_bytes` is named as not scanned.

    Raises:
        TooManyError: the commit has more paths than a result may have.
        MalformedError: git may read one of its folders in another way than this check.
        GitError: git failed.
    """
    count_trees(git, folder, commit, [commit], limits.trees)
    listed = git.bytes(folder, "ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0")[:-1]
    places: dict[str, list[str]] = {commit: ["the text of the commit"]}
    found = set()
    for line in git.timed(listed):
        meta, _, name = line.partition(b"\t")
        path = name.decode("utf-8", "replace")
        in_path = secrets_in(name)
        found |= {Finding(_NAME, kind) for kind in in_path.values()}
        mode, _, blob = meta.decode().split(" ")
        if mode != _SUBMODULE:
            places.setdefault(blob, []).append(_NAME if in_path else path)
    sizes = git.sizes(folder, places)
    large = {blob for blob, size in sizes.items() if size > limits.file_bytes}
    found |= {Finding(path, "not scanned, too large") for blob in large for path in places[blob]}
    for blob, data in git.timed(git.contents(folder, places.keys() - large)):
        for kind in secrets_in(data).values():
            found |= {Finding(path, kind) for path in places[blob]}
    return tuple(sorted(found))


def _check_commits(git: Git, folder: Path, commits: list[str]) -> tuple[str, ...]:
    """Refuse a commit text that is no text, or that holds a secret; return those with a link."""
    for commit, size in git.sizes(folder, commits).items():
        if size > _COMMIT_BYTES:
            raise RefusedError(Refusal.TOO_LARGE, f"the text of commit {commit[:12]}")
    linked = set()
    for commit, data in git.timed(git.contents(folder, commits)):
        for kind in secrets_in(data).values():
            raise RefusedError(Refusal.SECRET, f"{kind} in the text of commit {commit[:12]}")
        if _SESSION_LINK.search(data):
            linked.add(commit)
    return tuple(commit for commit in commits if commit in linked)


def _check_paths(git: Git, folder: Path, base: str, commits: list[str], limits: Limits) -> Changes:
    """Check every path that a commit changes against the base; the newest commit stands first."""
    final = _changes(git, folder, commits[:1], base)
    changes = list(dict.fromkeys(final + _changes(git, folder, commits, base)))
    there = [change for change in changes if change.mode != _GONE]
    for change in there:
        # First, because every other refusal names the path.
        git.on_time()
        for kind in secrets_in(change.path.encode()).values():
            if change.before == _GONE:
                raise RefusedError(Refusal.SECRET, f"{kind} in {_NAME}")
    for change in git.timed(there):
        _check_name(change.path)
        if change.mode == _SUBMODULE:
            raise RefusedError(Refusal.SUBMODULE, _shown(change.path))
    sizes = _check_sizes(git, folder, there, limits)
    # A checkout writes one object at every path that names it.
    written = sum(sizes[change.new] for change in final if change.mode != _GONE)
    if written > limits.total_bytes:
        raise RefusedError(Refusal.TOO_LARGE, f"all new files: {written} bytes")
    _check_links(git, folder, [change for change in there if change.mode == _LINK], sizes)
    linking: set[str] = set()
    known = _check_secrets(git, folder, there, linking)
    linked = {change.path for change in there if change.new in linking}
    return Changes(
        paths=tuple(sorted(change.path for change in final)),
        review=tuple(sorted({change.path for change in changes if _for_review(change.path)})),
        known_secrets=known,
        session_files=tuple(
            sorted({_NAME if secrets_in(path.encode()) else path for path in linked})
        ),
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
    for meta, name in git.timed(zip(fields[::2], fields[1::2], strict=True)):
        before, mode, old, new, _ = meta.decode().split(" ")
        try:
            path = name.decode()
        except UnicodeDecodeError:
            raise RefusedError(
                Refusal.BAD_NAME, f"not UTF-8: {_NAME if secrets_in(name) else repr(name)}"
            ) from None
        found.append(_Change(before.lstrip(":"), mode, old, new, path))
    return found


def _shown(path: str) -> str:
    """A path as a refusal may name it."""
    return _NAME if secrets_in(path.encode()) else ascii(path)[1:-1][:300]


def _hidden(text: str) -> bool:
    """Whether a reader cannot see every sign of `text`."""
    return any(unicodedata.category(sign) in ("Cc", "Cf") for sign in text)


def _check_name(path: str) -> None:
    """Refuse a name that a file system or a reader could take for another one.

    Names like `.git` and `..` are refused before, by git's own check of the objects.
    """
    long = len(path.encode()) > PATH_BYTES or any(
        len(part.encode()) > NAME_BYTES for part in path.split("/")
    )
    if _hidden(path) or long or "\\" in path:
        raise RefusedError(Refusal.BAD_NAME, _shown(path))


def _check_links(git: Git, folder: Path, links: list[_Change], sizes: dict[str, int]) -> None:
    """Refuse a link with a bad target; every target is read once."""
    paths: dict[str, list[str]] = {}
    for link in links:
        if sizes[link.new] > PATH_BYTES:
            raise RefusedError(Refusal.BAD_LINK, _shown(link.path))
        paths.setdefault(link.new, []).append(link.path)
    for name, target in git.contents(folder, {name: sizes[name] for name in paths}):
        for path in git.timed(paths[name]):
            _check_link(path, target)


def _check_link(path: str, target: bytes) -> None:
    """Refuse a link that can lead out of the tree or into the repository's own data.

    `..` is only allowed in front: behind another link it would count from an unknown folder.
    Git checks the names of files itself, but not the target of a link.
    """
    text = target.decode("utf-8", "replace")
    parts = text.split("/")
    ups = 0
    while ups < len(parts) and parts[ups] == "..":
        ups += 1
    depth = path.count("/")
    # Some file systems drop dots and spaces at the end and read a colon as the end of the name.
    rest = [part.casefold().split(":")[0].rstrip(". ") for part in parts[ups:]]
    leads_out = text.startswith("/") or ups > depth or ".." in parts[ups:]
    unreadable = not text or _hidden(text) or "\\" in text or "\ufffd" in text
    if leads_out or unreadable or any(_GIT_FOLDER.fullmatch(part) for part in rest):
        raise RefusedError(Refusal.BAD_LINK, _shown(path))


def _check_sizes(git: Git, folder: Path, there: list[_Change], limits: Limits) -> dict[str, int]:
    """Refuse a file or a sum of new files over its limit; return the size of each object."""
    paths = {change.new: change.path for change in there}
    sizes = git.sizes(folder, paths)
    for name, size in sizes.items():
        if size > limits.file_bytes:
            raise RefusedError(Refusal.TOO_LARGE, f"{_shown(paths[name])}: {size} bytes")
    if sum(sizes.values()) > limits.total_bytes:
        raise RefusedError(Refusal.TOO_LARGE, f"all new files: {sum(sizes.values())} bytes")
    return sizes


def _check_secrets(
    git: Git, folder: Path, there: list[_Change], linking: set[str]
) -> tuple[Finding, ...]:
    """Refuse a secret that the same file did not hold in the base; return those it did.

    The files are read only once, so the objects that link a session are added to `linking`.
    """
    hits = _secrets_of(git, folder, {change.new for change in there}, linking)
    suspects = [change for change in there if change.new in hits]
    olds = {change.old for change in suspects if change.before not in (_GONE, _SUBMODULE)}
    before = _secrets_of(git, folder, olds)
    kinds: dict[tuple[str, str], set[str]] = {}
    known = set()
    for change in git.timed(suspects):
        pair = (change.old, change.new)
        if pair not in kinds:
            held = before.get(change.old, {})
            for secret, kind in hits[change.new].items():
                if secret not in held:
                    raise RefusedError(Refusal.SECRET, f"{kind} in {_shown(change.path)}")
            kinds[pair] = set(hits[change.new].values())
        place = _NAME if secrets_in(change.path.encode()) else change.path
        known |= {Finding(place, kind) for kind in kinds[pair]}
    return tuple(sorted(known))


def _secrets_of(
    git: Git, folder: Path, names: set[str], linking: set[str] | None = None
) -> dict[str, dict[bytes, str]]:
    """The secrets of each object that holds one; those with a link to a session go to `linking`."""
    hits = {}
    count = 0
    for name, data in git.timed(git.contents(folder, names)):
        if linking is not None and _SESSION_URL.search(data):
            linking.add(name)
        if found := secrets_in(data):
            hits[name] = found
            count += len(found)
            if count > SECRETS_MAX:
                raise RefusedError(Refusal.SECRET, f"more than {SECRETS_MAX} in changed files")
    return hits


def _for_review(path: str) -> bool:
    path = f"/{path.casefold()}/"
    return path.split("/")[-2] in _REVIEW_NAMES or any(
        f"/{name}" in path for name in _REVIEW_FOLDERS
    )
