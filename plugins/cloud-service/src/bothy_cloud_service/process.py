# SPDX-License-Identifier: Apache-2.0
"""The one place that starts a client and waits for it: no wait without an upper bound.

A client can hang, and one that was killed can stay in the process table for a long time
(docs/spec/28-cloud-agents.md 5.2). Every start goes through `_bounded_exec.py`, so the operating
system ends the client at its limit even when the service is gone; every end goes through `end`,
which gives up after a grace period and names the process it leaves behind.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import signal
import subprocess  # nosec B404 - argument lists, never a shell, absolute program paths
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = ["NEVER_STARTED", "Ended", "end", "run", "start"]

NEVER_STARTED = f"never-started-{secrets.token_hex(16)}"
"""What stands on the standard error of a client that was not started.

An exit code cannot tell: a client that ran and handed a message over can end with any code."""

_WRAPPER = Path(__file__).with_name("_bounded_exec.py")


@dataclass(frozen=True)
class Ended:
    """How one client process ended.

    Attributes:
        code: its exit code, None when it did not end by itself.
        output: its standard output, empty after a timeout.
        errors: the end of its standard error.
        timed_out: whether it reached its limit.
        left: process ID of a client that outlived its kill, else None.
        never_started: whether it is certain that no client ran.
    """

    code: int | None
    output: bytes
    errors: str
    timed_out: bool = False
    left: int | None = None
    never_started: bool = False


def start(  # noqa: PLR0913 - the streams are those of subprocess.Popen
    argv: Sequence[str],
    environment: Mapping[str, str],
    folder: Path,
    *,
    timeout: float,
    stdin: int = subprocess.DEVNULL,
    stdout: int = subprocess.DEVNULL,
    stderr: int = subprocess.DEVNULL,
    terminal: bool = False,
) -> subprocess.Popen[bytes]:
    """Start a client in a process group of its own that ends at `timeout` seconds at the latest.

    Args:
        argv: absolute program path and arguments.
        environment: the whole environment of the client.
        folder: its working folder.
        timeout: seconds from now.
        stdin: as in `subprocess.Popen`.
        stdout: as in `subprocess.Popen`.
        stderr: as in `subprocess.Popen`.
        terminal: whether `stdin` is a terminal that the client shall control.
    """
    wrapped = [
        *(sys.executable, "-I", "-S", str(_WRAPPER)),
        *(
            NEVER_STARTED,
            repr(time.time() + timeout),
            "terminal" if terminal else "pipe",
            ",".join(environment),
        ),
        *argv,
    ]
    return subprocess.Popen(  # noqa: S603  # nosec B603 - argument list, no shell
        wrapped,
        cwd=folder,
        env=dict(environment),
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        start_new_session=True,
    )


def end(process: subprocess.Popen[bytes], *, grace: float) -> int | None:
    """Kill the group of `process`, wait at most `grace` seconds; return its ID if it is left."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        return process.pid
    return None


def run(  # noqa: PLR0913 - limits and input are keyword only
    argv: Sequence[str],
    environment: Mapping[str, str],
    folder: Path,
    *,
    timeout: float,
    grace: float = 10.0,
    text: str = "",
) -> Ended:
    """Run a client to its end with `text` on its standard input."""
    try:
        process = start(
            argv,
            environment,
            folder,
            timeout=timeout,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as error:
        return Ended(None, b"", str(error), never_started=True)
    try:
        output, errors = process.communicate(text.encode(), timeout=timeout)
    except subprocess.TimeoutExpired:
        left = end(process, grace=grace)
        return Ended(None, b"", f"no end within {timeout:g} s", timed_out=True, left=left)
    finally:
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe is not None:
                with contextlib.suppress(OSError):
                    pipe.close()
    said = errors[-2000:].decode("utf-8", "replace")
    never = NEVER_STARTED in said
    said = said.replace(NEVER_STARTED, "").strip()
    return Ended(process.returncode, output, said, never_started=never)
