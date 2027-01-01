# SPDX-License-Identifier: Apache-2.0
"""The repositories an order can name (docs/spec/28-cloud-agents.md 20.3).

Those of the configuration, and with `cloud.repository_command` every other one that this command of
the operator finds and lets pass. The command can work for minutes: it runs in a thread of its own,
and a request waits for it only for a moment.
"""

from __future__ import annotations

import json
import os
import pwd
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

from bothy_cloud_service import process
from bothy_cloud_service.config import REPOSITORY_NAME, ServiceConfig
from bothy_cloud_service.journal import failure, note
from bothy_cloud_service.secretscan import secrets_in
from bothy_cloud_service.store import write_private

__all__ = ["Repositories", "RepositoryError"]

_WAIT_SECONDS = 10.0
"""A request waits so long in all; its callers give up after 30 (Hermes) and 60 seconds (runner)."""
_LIMIT_SECONDS = 900.0
_KEPT_SECONDS = 600.0
"""So long the outcome of a search waits for the call that is told of it."""
_NAME_MOST = 200
_PATH_MOST = 1024
_OUTPUT_BYTES = 65536
_SENTENCE_MOST = 300
_REFUSED_CODE = 3

_CHECKING = (
    "This repository is being taken. Nothing is ordered yet, and it needs no permission: make the"
    " same call again in about a minute. Do not do the work on this computer meanwhile."
)
_FAILED = (
    "The search for this repository failed, which says nothing about the repository. Make the same"
    " call again; if it fails again, tell the owner."
)
_NO_NAME = (
    "A repository is named by its project folder, its GitHub repository or the absolute path of"
    " its clone."
)
_NAME_TAKEN = "The name {} already belongs to another repository of the service."
_WITHHELD = "This repository is refused. The reason is not shown, because it holds a secret."


class RepositoryError(Exception):
    """A repository that an order cannot have now; `code` is the name of the reason."""

    def __init__(self, code: str, message: str) -> None:
        """Name the reason and say it in a sentence."""
        super().__init__(message)
        self.code = code


class _CommandError(Exception):
    """The command did not keep to its contract; the argument is a short code for the log."""


_Mark = tuple[int, int, int]
"""Device and inode of a git folder, and when git wrote its description (once, at the clone)."""


class _Clone(NamedTuple):
    """A clone at its path, and the mark by which another one in its place is told apart."""

    path: Path
    mark: _Mark | None
    """None for a clone of the configuration, which counts whatever it is."""

    def there(self) -> bool:
        return self.mark is None or _mark(self.path) == self.mark


@dataclass
class _Search:
    """One run of the command, and what came of it once `done` is set."""

    done: threading.Event = field(default_factory=threading.Event)
    ended: float = 0.0
    asked: _Mark | None = None
    """The mark of a path that was asked for, when the search began."""
    name: str = ""
    clone: _Clone | None = None
    code: str = ""
    sentence: str = ""


class Repositories:
    """The repositories of the configuration and those that were taken, in one view."""

    def __init__(
        self, config: ServiceConfig, *, wait: float = _WAIT_SECONDS, limit: float = _LIMIT_SECONDS
    ) -> None:
        """Read what was taken before.

        Args:
            config: the configuration; without `repository_command` only its repositories count.
            wait: seconds that one request may wait for searches.
            limit: seconds after which the command is ended.
        """
        self.wait, self._limit = wait, limit
        self._configured, self._command = config.repositories, config.repository_command
        self._file = config.state_dir / "repositories.json"
        self._lock = threading.Lock()
        self._searches: dict[str, _Search] = {}
        self._taken: dict[str, _Clone] = {}
        self._aliases: dict[str, _Clone] = {}  # of names only: a path can lead elsewhere later
        if self._command:
            self._load()

    def known(self) -> dict[str, Path]:
        """Every repository by its name; the configuration wins.

        One that was taken and has another clone in its place is not among them.
        """
        taken = {
            name: clone.path
            for name, clone in self._taken.items()
            if _mark(clone.path) in (None, clone.mark)
        }
        return {**taken, **self._configured}

    def none(self) -> bool:
        """Whether no order can name any repository."""
        return not self._command and not self._configured

    def find(self, asked: str, until: float) -> str:
        """Return the name of the repository that `asked` means, and take it if it is new.

        Args:
            asked: a name, or the absolute path of a clone.
            until: the time of `time.monotonic` at which the wait for a search ends.

        Raises:
            RepositoryError: it is refused, its search failed or is not over yet.
        """
        if not self._command:
            if asked in self._configured:
                return asked
            raise RepositoryError(
                "unknown_repository",
                f"This repository is not configured. Configured are: {self._names()}.",
            )
        if not _askable(asked) or not _askable(key := _key(asked)):
            raise self._unknown(_NO_NAME)
        with self._lock:
            name = self._name_of(key)
            if name is not None:
                return name
            search = self._searches.get(key)
            if search is None or self._forgotten(search, key):
                search = self._searches[key] = _Search(asked=_asked_mark(key))
                # A path goes along as it was resolved here, whatever a link in it does meanwhile.
                given = key if key[0] == "/" else asked
                threading.Thread(
                    target=self._search, args=(search, given), name="repository", daemon=True
                ).start()
        if not search.done.wait(max(0.0, until - time.monotonic())):
            raise RepositoryError("repository_checking", _CHECKING)
        with self._lock:
            # A refusal is told once, then the next call searches anew. What was found stays for the
            # call that is made again because of another repository in it.
            if search.code and self._searches.get(key) is search:
                del self._searches[key]
        if search.code == "unknown_repository":
            raise self._unknown(search.sentence)
        if search.code:
            raise RepositoryError(search.code, search.sentence)
        return search.name

    def _unknown(self, sentence: str) -> RepositoryError:
        return RepositoryError("unknown_repository", f"{sentence} Known are: {self._names()}.")

    def _names(self) -> str:
        return ", ".join(sorted(self.known())) or "none"

    def _there(self) -> dict[str, _Clone]:
        """As `known`, without those taken whose clone is gone: they are searched again."""
        taken = {name: clone for name, clone in self._taken.items() if clone.there()}
        return {**taken, **{name: _Clone(path, None) for name, path in self._configured.items()}}

    def _name_of(self, key: str) -> str | None:
        """The known repository that a name or a path means."""
        known = self._there()
        if key in known:
            return key
        if key[0] != "/":
            alias = self._aliases.get(key)
            if alias is None or not alias.there():
                return None
            key = str(alias.path)
        return next((name for name, clone in known.items() if _same(key, clone.path)), None)

    def _forgotten(self, search: _Search, key: str) -> bool:
        """Whether an outcome that nobody was told of is too old, or no longer true."""
        if not search.done.is_set():
            return False
        if time.monotonic() - search.ended > _KEPT_SECONDS or _asked_mark(key) != search.asked:
            return True
        return not search.code and self._there().get(search.name) != search.clone

    # ---- the search -----------------------------------------------------------------------------

    def _search(self, search: _Search, asked: str) -> None:
        """Run the command and keep what it found, also when nobody waits any more."""
        try:
            found = self._run(asked)
            if _asked_mark(asked) != search.asked:
                raise _CommandError("replaced")
            if isinstance(found, str):
                search.code, search.sentence = "unknown_repository", found
            else:
                search.name, search.clone = self._take(asked, *found)
        except RepositoryError as error:
            search.code, search.sentence = error.code, str(error)
        except _CommandError as error:
            note("repository_check_failed", code=str(error))
            search.code, search.sentence = "repository_check_failed", _FAILED
        except Exception as error:
            failure("repository_check_failed", error)
            search.code, search.sentence = "repository_check_failed", _FAILED
        finally:
            search.ended = time.monotonic()
            search.done.set()

    def _run(self, asked: str) -> tuple[str, _Clone] | str:
        """Name and path that the command found, or the sentence with which it refuses."""
        ended = process.run(
            [self._command, asked],
            _environment(),
            Path("/"),
            timeout=self._limit,
            limit=_OUTPUT_BYTES,
        )
        if ended.timed_out:
            raise _CommandError("timeout")
        if ended.never_started:
            raise _CommandError("not_started")
        if ended.too_large:
            raise _CommandError("output")
        if ended.code not in (0, _REFUSED_CODE):
            raise _CommandError("exit")
        try:
            said = json.loads(ended.output)
        except (ValueError, RecursionError):
            said = None
        if not isinstance(said, dict):
            raise _CommandError("output")
        return _sentence(said) if ended.code == _REFUSED_CODE else _place(said)

    def _take(self, asked: str, name: str, clone: _Clone) -> tuple[str, _Clone]:
        """Keep a repository that passed, or only another name of a known one."""
        with self._lock:
            known = self._name_of(str(clone.path))
            taken, aliases = dict(self._taken), dict(self._aliases)
            if known is None:
                if name in self._there():
                    # Never an order on another repository than the one that was asked for.
                    raise RepositoryError("unknown_repository", _NAME_TAKEN.format(name))
                known, taken[name] = name, clone
            if asked[0] != "/":
                aliases[_key(asked)] = clone
            kept = {
                "taken": {one: _kept(place) for one, place in taken.items()},
                "aliases": {one: _kept(place) for one, place in aliases.items()},
            }
            write_private(self._file, kept)
            self._taken, self._aliases = taken, aliases
            return known, self._there().get(known, clone)

    def _load(self) -> None:
        """Read the file; a broken one, or an entry without a mark, costs new searches only."""
        try:
            data = json.loads(self._file.read_bytes())
            taken, aliases = (
                {
                    str(one): _Clone(Path(place["path"]), _read_mark(place))
                    for one, place in data[part].items()
                    if not isinstance(place, str)  # without a mark, by an earlier version
                }
                for part in ("taken", "aliases")
            )
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
            failure("repositories_broken", error)
            return
        self._taken, self._aliases = taken, aliases


def _askable(asked: str) -> bool:
    if not asked.isprintable() or not asked or asked[0] == "-":
        return False
    return len(asked) <= (_PATH_MOST if asked[0] == "/" else _NAME_MOST) and (
        asked[0] == "/" or "/" not in asked
    )


def _key(asked: str) -> str:
    """The place that a path leads to now; capitals do not count in a name, they may in a path."""
    return os.path.realpath(asked) if asked[0] == "/" else asked.lower()


def _mark(path: Path) -> _Mark | None:
    """The mark of the git folder, or of the folder itself (a bare clone); None if gone."""
    for place in (path / ".git", path):
        try:
            found = place.stat()
        except OSError:
            continue
        try:  # some file systems give a new folder the inode of a removed one
            written = (place / "description").stat().st_mtime_ns
        except OSError:
            written = 0
        return found.st_dev, found.st_ino, written
    return None


def _read_mark(place: Mapping[str, Any]) -> _Mark:
    return place["device"], place["inode"], place["written"]


def _asked_mark(asked: str) -> _Mark | None:
    """The mark of a path that was asked for; a name has none."""
    return _mark(Path(asked)) if asked[0] == "/" else None


def _same(one: str, other: Path) -> bool:
    try:
        return other.samefile(one)
    except OSError:
        return False


def _kept(clone: _Clone) -> dict[str, Any]:
    device, inode, written = clone.mark or (0, 0, 0)
    return {"path": str(clone.path), "device": device, "inode": inode, "written": written}


def _environment() -> dict[str, str]:
    """The whole environment of the command; nothing of the service's own goes along."""
    account = pwd.getpwuid(os.getuid())
    return {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": account.pw_dir,
        "USER": account.pw_name,
        "LOGNAME": account.pw_name,
        "LANG": "en_US.UTF-8",
    }


def _place(said: Mapping[str, Any]) -> tuple[str, _Clone]:
    name, path = said.get("name"), said.get("path")
    if not isinstance(name, str) or not REPOSITORY_NAME.fullmatch(name):
        raise _CommandError("output")
    if not isinstance(path, str) or path[:1] != "/" or not _askable(path):
        raise _CommandError("output")
    mark = _mark(Path(path))
    if mark is None or not Path(path).is_dir():
        raise _CommandError("output")
    return name, _Clone(Path(path), mark)


def _sentence(said: Mapping[str, Any]) -> str:
    """The reason of a refusal as one line, without a known form of a secret."""
    text = said.get("refused")
    line = " ".join(text.split()) if isinstance(text, str) else ""
    line = "".join(c for c in line if c.isprintable())
    if not line:
        raise _CommandError("output")
    return _WITHHELD if secrets_in(line.encode()) else line[:_SENTENCE_MOST]
