# SPDX-License-Identifier: Apache-2.0
"""Git on the host for the work repository (docs/spec/28-cloud-agents.md section 18).

Every call has an upper bound, an environment built from nothing and no hook: what a cloud
session returns must not start a program here, and no setting of the user may change a result.
"""

from __future__ import annotations

import builtins
import os
import pwd
import shlex
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from bothy_cloud_service import process

__all__ = ["Git", "GitError", "OutputError", "TimeUpError"]

_T = TypeVar("_T")

_GROUP_BYTES = 2097152
"""Bytes of objects that are read at once. The memory allocator of macOS keeps larger blocks after
they are freed: with 64 MiB a scan of 268 MB held 370 MB, with this 60 MB."""

_FIXED = (
    *("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"),
    *("-c", "gc.auto=0", "-c", "maintenance.auto=false"),
)


class GitError(Exception):
    """A git call failed or reached its limit.

    Attributes:
        errors: the end of what git wrote on its standard error.
    """

    def __init__(self, what: str, errors: str) -> None:
        """Name the git command and what it said."""
        super().__init__(f"git {what}: {errors.strip()[-500:]}")
        self.errors = errors


class OutputError(GitError):
    """A git call wrote more than any call for an allowed commit does."""


class TimeUpError(GitError):
    """The deadline of several calls and of the work between them has passed."""


@dataclass(frozen=True)
class Git:
    """Runs one git program.

    Attributes:
        program: absolute path of git.
        ssh_key: private key for an ssh address, None when no address needs one.
        timeout: longest call in seconds.
        grace: wait for a killed git in seconds.
        output_max: bytes that one call may write.
        until: deadline on the monotonic clock for all calls and for `on_time`, None without one.
    """

    program: Path
    ssh_key: Path | None
    timeout: float
    grace: float
    output_max: int = process.OUTPUT_MAX
    until: float | None = None

    def on_time(self) -> None:
        """Say in the work between two calls that it still goes on.

        Raises:
            TimeUpError: the deadline has passed.
        """
        if self.until is not None and time.monotonic() >= self.until:
            raise TimeUpError("work", "it did not end in time")

    def timed(self, items: Iterable[_T]) -> Iterator[_T]:
        """Yield `items` until the deadline."""
        for item in items:
            self.on_time()
            yield item

    def environment(self) -> dict[str, str]:
        """The whole environment of a git process, without the settings of user and system."""
        account = pwd.getpwuid(os.getuid())
        environment = {
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": account.pw_dir,
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            # The user's lists of ignored files and attributes are read without any configuration.
            "XDG_CONFIG_HOME": "/dev/null",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "file:https:ssh",
        }
        if self.ssh_key is not None:
            key = shlex.quote(str(self.ssh_key))
            environment["GIT_SSH_COMMAND"] = (
                f"ssh -F /dev/null -i {key} -o IdentitiesOnly=yes -o BatchMode=yes"
            )
        return environment

    def ended(
        self,
        folder: Path,
        arguments: Sequence[str],
        *,
        text: str = "",
        extra: Mapping[str, str] | None = None,
    ) -> process.Ended:
        """Run git in `folder` and return how it ended.

        Raises:
            TimeUpError: the deadline has passed, before or during the call.
        """
        self.on_time()
        left = self.timeout if self.until is None else self.until - time.monotonic()
        ended = process.run(
            [str(self.program), *_FIXED, *arguments],
            {**self.environment(), **(extra or {})},
            folder,
            timeout=max(min(self.timeout, left), 0.0),
            grace=self.grace,
            text=text,
            limit=self.output_max,
        )
        if ended.timed_out:
            self.on_time()
        return ended

    def bytes(
        self,
        folder: Path,
        *arguments: str,
        text: str = "",
        extra: Mapping[str, str] | None = None,
    ) -> bytes:
        """Return the output of a git call that must succeed.

        Raises:
            GitError: it did not.
        """
        ended = self.ended(folder, arguments, text=text, extra=extra)
        if ended.too_large:
            raise OutputError(arguments[0], ended.errors)
        if ended.code != 0:
            raise GitError(arguments[0], ended.errors)
        return ended.output

    def line(
        self,
        folder: Path,
        *arguments: str,
        text: str = "",
        extra: Mapping[str, str] | None = None,
    ) -> str:
        """Return the output of a git call that must succeed, as text without the line end."""
        return self.bytes(folder, *arguments, text=text, extra=extra).decode().strip()

    def names(self, folder: Path, names: Sequence[str]) -> list[str]:
        """Return the object ID that each name stands for."""
        return [name for name, _ in self._described(folder, names)]

    def sizes(self, folder: Path, names: Iterable[str]) -> dict[str, int]:
        """Return the size of each object without reading it."""
        return dict(self._described(folder, list(names)))

    def kinds(self, folder: Path, names: Iterable[str]) -> dict[str, str]:
        """Return the type of each object, `missing` for one that is not there."""
        text = "".join(f"{name}\n" for name in names)
        form = "--batch-check=%(objectname) %(objecttype)"
        found = self.line(folder, "cat-file", form, text=text) if text else ""
        return dict(line.split(" ", 1) for line in found.splitlines())

    def contents(
        self, folder: Path, names: Iterable[str] | Mapping[str, int]
    ) -> Iterator[tuple[str, builtins.bytes]]:
        """Read each object, in groups so that the memory stays bounded.

        `names` may be the answer of `sizes`, which is then not asked for again.
        """
        group: list[str] = []
        held = 0
        sizes = names if isinstance(names, Mapping) else self.sizes(folder, names)
        for name, size in sizes.items():
            if group and held + size > _GROUP_BYTES:
                yield from self._group(folder, group)
                group, held = [], 0
            group.append(name)
            held += size
        if group:
            yield from self._group(folder, group)

    def _described(self, folder: Path, names: Sequence[str]) -> list[tuple[str, int]]:
        if not names:
            return []
        text = "".join(f"{name}\n" for name in names)
        form = "--batch-check=%(objectname) %(objectsize)"
        found = []
        for line in self.line(folder, "cat-file", form, text=text).splitlines():
            name, _, size = line.rpartition(" ")
            if not size.isdigit():
                raise GitError("cat-file", line)
            found.append((name, int(size)))
        return found

    def _group(self, folder: Path, names: Sequence[str]) -> Iterator[tuple[str, builtins.bytes]]:
        text = "".join(f"{name}\n" for name in names)
        data = self.bytes(folder, "cat-file", "--batch", text=text)
        at = 0
        while at < len(data):
            end = data.index(b"\n", at)
            name, _, size = data[at:end].decode().split(" ")
            start = end + 1
            yield name, data[start : start + int(size)]
            at = start + int(size) + 1
