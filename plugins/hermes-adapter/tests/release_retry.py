# SPDX-License-Identifier: Apache-2.0
"""Provision the pinned Hermes again after a broken download of a GitHub release asset.

``uv sync`` of the provisioning installs the direct URLs of Hermes' own ``uv.lock``; the wheel of
``kittentts`` is a GitHub release asset, which uv downloads itself, without the retry of
``tools/bin/fetch_tools.py``. The release CDN now and then answers with an error body instead of
the file or refuses an expired signed link: runs 46534400873 and 46633635857 failed with
"Encountered an unexpected header (actual: 0x783f3c0a, ...)", a newline and ``<?x``, the start of
an XML error page (ruling RED-RUNS-2026-12-01/8). A new request gets a fresh signature, so the
callers of the provisioning (the recording and the Fake-Hermes world) provision again in a fresh
root after a pause when the error shows exactly that; every other failure is raised at once.

The module lives outside ``hermes_harness`` on purpose: the recording fixtures pin a digest of the
harness modules, and this retry changes nothing a recording observes.
"""

from __future__ import annotations

import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from hermes_harness.integrity import restore_writable
from hermes_harness.provision import ProvisionError

T = TypeVar("T")

#: Pauses before the next attempt; their count bounds the attempts.
RELEASE_RETRY_PAUSES_S = (10.0, 30.0)
_RELEASE_ASSET = "/releases/download/"
_BROKEN = ("unexpected header", "jwt:expired", "(618", "401 Unauthorized", "403 Forbidden")

_sleep = time.sleep


def broken_release_download(message: str) -> bool:
    """Whether ``message`` names a GitHub release asset that came back broken or refused."""
    return _RELEASE_ASSET in message and any(mark in message for mark in _BROKEN)


def discard(root: Path) -> None:
    """Remove a provisioning root, also its read-only checkout below ``i/checkout``."""
    checkout = root / "i" / "checkout"
    if checkout.exists():
        restore_writable(checkout)
    shutil.rmtree(root, ignore_errors=True)


def with_release_retry(
    attempt: Callable[[Path], T], root: Path, make_root: Callable[[], Path]
) -> tuple[T, Path]:
    """Run ``attempt(root)``; after a broken release download try again in a fresh root.

    Returns the result and the root it was made in, which the caller removes as before. The
    root of an attempt that is tried again is removed here; when the last attempt fails, with any
    exception, its root is removed here too unless it is ``root``, which the caller's cleanup
    removes.
    """
    pauses = list(RELEASE_RETRY_PAUSES_S)
    current = root
    while True:
        try:
            return attempt(current), current
        except ProvisionError as exc:
            if not pauses or not broken_release_download(str(exc)):
                if current != root:
                    discard(current)
                raise
            pause = pauses.pop(0)
            print(
                f"provisioning: a GitHub release asset came back broken or refused; "
                f"provisioning again in {pause:g}s: {exc}",
                file=sys.stderr,
            )
            discard(current)
            _sleep(pause)
            current = make_root()
        except BaseException:
            # Any other error (a scenario error, OSError, an interrupt) ends the attempts; a root
            # made here goes with it, the caller's own root stays for the caller's cleanup.
            if current != root:
                discard(current)
            raise
