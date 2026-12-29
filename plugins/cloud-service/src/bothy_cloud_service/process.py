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
import selectors
import signal
import subprocess  # nosec B404 - argument lists, never a shell, absolute program paths
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = ["NEVER_STARTED", "OUTPUT_MAX", "Ended", "end", "run", "start"]

NEVER_STARTED = f"never-started-{secrets.token_hex(16)}"
"""What stands on the standard error of a client that was not started.

An exit code cannot tell: a client that ran and handed a message over can end with any code."""

OUTPUT_MAX = 134217728
"""Bytes of standard output that a program may write, so that it cannot fill the memory."""

_ERRORS_KEPT = 2000
_PIECE = 65536
_WRAPPER = Path(__file__).with_name("_bounded_exec.py")


@dataclass(frozen=True)
class Ended:
    """How one client process ended.

    Attributes:
        code: its exit code, None when it did not end by itself.
        output: its standard output, empty after a timeout or with `too_large`.
        errors: the end of its standard error.
        timed_out: whether it reached its limit.
        left: process ID of a client that outlived its kill, else None.
        never_started: whether it is certain that no client ran.
        too_large: whether it was ended because it wrote more than its limit.
    """

    code: int | None
    output: bytes
    errors: str
    timed_out: bool = False
    left: int | None = None
    never_started: bool = False
    too_large: bool = False


class _TooLargeError(Exception):
    """The output reached its limit."""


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
    limit: int = OUTPUT_MAX,
) -> Ended:
    """Run a program to its end with `text` on its standard input.

    At `timeout` seconds or `limit` bytes of output its whole process group is killed. The group is
    killed after an orderly end too: a child it left behind has nobody to report to.
    """
    until = time.monotonic() + timeout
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
        output, errors = _exchange(process, text.encode(), until, limit)
    except subprocess.TimeoutExpired:
        left = end(process, grace=grace)
        return Ended(None, b"", f"no end within {timeout:g} s", timed_out=True, left=left)
    except _TooLargeError:
        left = end(process, grace=grace)
        return Ended(None, b"", f"more than {limit} bytes of output", left=left, too_large=True)
    finally:
        end(process, grace=0)
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe is not None:
                with contextlib.suppress(OSError):
                    pipe.close()
    if process.returncode == -signal.SIGALRM:  # its own alarm was faster
        return Ended(None, b"", f"no end within {timeout:g} s", timed_out=True)
    said = errors.decode("utf-8", "replace")
    never = NEVER_STARTED in said
    said = said.replace(NEVER_STARTED, "").strip()
    return Ended(process.returncode, output, said, never_started=never)


def _exchange(
    process: subprocess.Popen[bytes], data: bytes, until: float, limit: int
) -> tuple[bytes, bytes]:
    """Write `data`, read both outputs, wait for the end; return output and end of the errors."""
    if process.stdin is None or process.stdout is None or process.stderr is None:
        raise ValueError("the program was started without pipes")
    output, errors = bytearray(), bytearray()
    rest = memoryview(data)
    with selectors.DefaultSelector() as open_pipes:
        open_pipes.register(process.stdout, selectors.EVENT_READ)
        open_pipes.register(process.stderr, selectors.EVENT_READ)
        if data:
            os.set_blocking(process.stdin.fileno(), False)
            open_pipes.register(process.stdin, selectors.EVENT_WRITE)
        else:
            process.stdin.close()
        while open_pipes.get_map():
            left = until - time.monotonic()
            if left <= 0:
                raise subprocess.TimeoutExpired(process.args, 0)
            for key, _ in open_pipes.select(left):
                if key.fileobj is process.stdin:
                    rest = _written(key.fd, rest)
                    if not rest:
                        open_pipes.unregister(process.stdin)
                        process.stdin.close()
                    continue
                piece = os.read(key.fd, _PIECE)
                if not piece:
                    open_pipes.unregister(key.fileobj)
                elif key.fileobj is process.stdout:
                    output += piece
                    if len(output) > limit:
                        raise _TooLargeError
                else:
                    errors = (errors + piece)[-_ERRORS_KEPT:]
    process.wait(timeout=max(until - time.monotonic(), 0.0))
    return bytes(output), bytes(errors)


def _written(pipe: int, rest: memoryview) -> memoryview:
    """Write what fits; nothing is left when the program no longer reads."""
    try:
        return rest[os.write(pipe, rest[:_PIECE]) :]
    except BlockingIOError:
        return rest
    except BrokenPipeError:
        return rest[:0]
