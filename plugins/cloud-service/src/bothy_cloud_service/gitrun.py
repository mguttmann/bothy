# SPDX-License-Identifier: Apache-2.0
"""Git on the host for the work repository (docs/spec/28-cloud-agents.md section 16).

Every call has an upper bound, an environment built from nothing and no hook: what a cloud
session returns must not start a program here, and no setting of the user may change a result.
"""

from __future__ import annotations

import os
import pwd
import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from bothy_cloud_service import process

__all__ = ["Git", "GitError"]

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


@dataclass(frozen=True)
class Git:
    """Runs one git program.

    Attributes:
        program: absolute path of git.
        ssh_key: private key for an ssh address, None when no address needs one.
        timeout: longest call in seconds.
        grace: wait for a killed git in seconds.
    """

    program: Path
    ssh_key: Path | None
    timeout: float
    grace: float

    def environment(self) -> dict[str, str]:
        """The whole environment of a git process, without the settings of user and system."""
        account = pwd.getpwuid(os.getuid())
        environment = {
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": account.pw_dir,
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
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
        """Run git in `folder` and return how it ended."""
        return process.run(
            [str(self.program), *_FIXED, *arguments],
            {**self.environment(), **(extra or {})},
            folder,
            timeout=self.timeout,
            grace=self.grace,
            text=text,
        )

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
