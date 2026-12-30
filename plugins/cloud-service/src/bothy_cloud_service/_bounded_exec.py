# SPDX-License-Identifier: Apache-2.0
"""Become the client with a time limit that holds without the service.

    _bounded_exec.py <word> <end> <terminal|pipe> <names> <program> <argument>...

`<word>` is written to the standard error when the client was not started, whatever the reason.
The client never sees it, so nothing a client does can look like that. `<end>` is the wall clock
time at which the client is ended by the operating system (SIGALRM survives the exec), also when
the service died meanwhile. `<names>` lists the variables the client gets; whatever this Python
added to its own environment is left out. With `terminal` the standard input becomes the
controlling terminal. Run by path with `-I -S`: standard library only, no import of the package.
"""

from __future__ import annotations

import errno
import fcntl
import math
import os
import signal
import sys
import termios
import time
from typing import NoReturn


def main() -> int:
    """Start the client, or say that it was not started."""
    word, end, mode, names, program = sys.argv[1:6]
    try:
        _become(float(end), mode, names, program)
    except OSError as error:
        sys.stderr.write(f"{word} {program}: {error.strerror}\n")
        return 127


def _become(end: float, mode: str, names: str, program: str) -> NoReturn:
    """Set limit, terminal and signals, then replace this process by the client."""
    left = math.ceil(end - time.time())
    if left <= 0:
        raise TimeoutError(errno.ETIMEDOUT, "the limit was over before the start")
    if mode == "terminal":
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    # Python ignores SIGPIPE, and an ignored signal stays ignored after an exec.
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    # With a terminal this is how the client ends at once when the service dies.
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    signal.alarm(left)
    environment = {name: os.environ[name] for name in names.split(",") if name}
    # The service itself starts this file and gives the program and an argument list, no shell
    # reads them (D-CA-03-9).
    os.execve(program, sys.argv[5:], environment)  # noqa: S606  # nosec B606  # NOSONAR


if __name__ == "__main__":
    sys.exit(main())
