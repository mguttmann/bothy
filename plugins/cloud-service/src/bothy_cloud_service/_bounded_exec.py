# SPDX-License-Identifier: Apache-2.0
"""Become the client with a time limit that holds without the service.

    _bounded_exec.py <end> <terminal|pipe> <names> <program> <argument>...

`<end>` is the wall clock time at which the client is ended by the operating system (SIGALRM
survives the exec), also when the service died meanwhile. `<names>` lists the variables the
client gets; whatever this Python added to its own environment is left out. With `terminal`
the standard input becomes the controlling terminal. Run by path with `-I -S`: standard library
only, no import of the package.
"""

from __future__ import annotations

import fcntl
import math
import os
import signal
import sys
import termios
import time


def main() -> int:
    """Set limit, terminal and signals, then replace this process by the client."""
    end, mode, names, program = sys.argv[1:5]
    left = math.ceil(float(end) - time.time())
    if left <= 0:
        return 124
    if mode == "terminal":
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    # Python ignores SIGPIPE, and an ignored signal stays ignored after an exec.
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(left)
    environment = {name: os.environ[name] for name in names.split(",") if name}
    try:
        os.execve(program, sys.argv[4:], environment)  # noqa: S606  # nosec B606 - argument list, no shell
    except OSError as error:
        sys.stderr.write(f"{program}: {error.strerror}\n")
        return 127


if __name__ == "__main__":
    sys.exit(main())
