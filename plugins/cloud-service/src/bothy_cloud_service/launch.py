# SPDX-License-Identifier: Apache-2.0
"""Start a cloud session with the client in a pseudo terminal (28-cloud-agents.md 5.3).

The client creates a session only in a terminal. This module reads what it draws, answers the one
dialog it knows (the trust in the launch folder), and takes the session ID from the line `View:`.
Any other dialog ends the launch without a key: an answer that nobody chose could upload, buy or
allow something.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import select
import signal
import struct
import subprocess  # nosec B404 - only its exception; clients start in process.py
import termios
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from bothy_cloud_service import process
from bothy_cloud_service.clientenv import client_environment
from bothy_cloud_service.settings import ClientSettings

__all__ = [
    "SESSION_ID",
    "LaunchOrder",
    "LaunchProblem",
    "LaunchResult",
    "launch",
    "launch_arguments",
]

SESSION_ID = re.compile(r"session_[0-9A-Za-z]{16,64}")

# An ID counts only with the character after it: the output arrives in pieces.
_VIEW = re.compile(rf"View:\s*(https://claude\.ai/code/({SESSION_ID.pattern}))(?=[^0-9A-Za-z])")
_RESUME = re.compile(rf"--teleport\s*({SESSION_ID.pattern})(?=[^0-9A-Za-z])")
# Control sequences of a terminal: CSI, OSC, character sets, single functions.
_CONTROL = re.compile(
    rb"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()*+][0-9A-Za-z]"
    rb"|\x1b[0-Z\\^-~]"
)
# Marks of a dialog, compared without spaces and case: the client draws spaces as cursor moves.
_DIALOG = ("entertoconfirm", "entertocontinue", "esctocancel", "(y/n)", "[y/n]")
_TRUST = "yes,itrustthisfolder"
# How the client closes that dialog.
_TRUST_END = "entertoconfirm\u00b7esctocancel"
# How the cloud may say that the account has no room for one more session. The wording is not
# recorded yet (CA-07); a text that is not matched ends as a failed launch.
_NO_PLACE = re.compile(
    r"toomany(?:active|concurrent|cloud|running|open|parallel)*sessions"
    r"|(?:concurrent|active|cloud|parallel|running)sessions?limit|sessionlimit"
    r"|maximumnumberof(?:active|concurrent|cloud|running|open|parallel)*sessions"
)
# How the client says that the usage of the account is used up (09 section 18: built from parts).
_LIMIT = re.compile(r"hityour[a-z]{0,20}limit|usagelimitreached")
_ARROW_DOWN, _ENTER = b"\x1b[B", b"\r"
# The client can draw the dialog anew with the old choice after a key.
_ARROW_LIMIT = 10
# It can also lose a key without drawing anything.
_KEY_WAIT = 1.0
# It erased the dialog about 0.01 s after Enter; one that still stands this long later did not
# get the key. Longer than for the arrow: a key too many could answer the next dialog.
_ENTER_WAIT = 3.0
# A pause of this length ends a drawing; a key in the middle of one would answer half a screen.
_QUIET = 0.1
_ROWS, _COLUMNS = 50, 200
_SCREEN_BYTES = 262144
_URL_WAIT = 2.0


@dataclass(frozen=True)
class LaunchOrder:
    """What the session shall do and as what it runs.

    Attributes:
        text: the first message, with its marker.
        title: name of the session on the page of the provider.
        model: model name.
        effort: effort level.
        environment: ID of the cloud environment of the account.
        permission_mode: permission mode of the session.
    """

    text: str
    title: str
    model: str
    effort: str
    environment: str
    permission_mode: str = "auto"


class LaunchProblem(StrEnum):
    """Why a launch gave no session ID."""

    TIMEOUT = "timeout"
    CLIENT_ENDED = "client_ended"
    UNKNOWN_DIALOG = "unknown_dialog"
    NOT_STARTED = "not_started"
    NO_PLACE = "no_place"
    """The cloud refused one more session; wait and launch again."""
    LIMIT = "limit"
    """The usage of the account is used up; no session was created."""


@dataclass(frozen=True)
class LaunchResult:
    """The outcome of one launch.

    Attributes:
        session: ID of the created session, None with a `problem`.
        url: its page.
        problem: why there is no ID.
        screen: the end of what the client drew, without control sequences.
        left: process ID of a client that outlived its kill, else None.
    """

    session: str | None
    url: str | None
    problem: LaunchProblem | None
    screen: str
    left: int | None = None

    @property
    def may_exist(self) -> bool:
        """Whether a session may exist: a client that had the order may have created one."""
        none = (LaunchProblem.NOT_STARTED, LaunchProblem.NO_PLACE, LaunchProblem.LIMIT)
        return self.problem not in none


def launch_arguments(order: LaunchOrder) -> list[str]:
    """Return the arguments of the client for `order`.

    Raises:
        ValueError: a value is empty, holds a NUL byte or looks like an option.
    """
    for name in ("text", "title", "model", "effort", "environment", "permission_mode"):
        value = getattr(order, name)
        if not value.strip() or value.startswith("-") or "\0" in value:
            raise ValueError(f"launch order: {name} is empty or not usable as an argument")
    remote = {"remote": {"defaultEnvironmentId": order.environment}}
    return [
        *("--setting-sources", "user", "--forward-home-settings", "false"),
        *("--settings", json.dumps(remote, separators=(",", ":"))),
        *("--model", order.model, "--effort", order.effort, "--name", order.title),
        *("--permission-mode", order.permission_mode, "--cloud", order.text),
    ]


def launch(settings: ClientSettings, order: LaunchOrder, folder: Path) -> LaunchResult:
    """Start one session from the launch folder `folder`; returns within the launch limit."""
    arguments = launch_arguments(order)
    environment = client_environment(settings.config_dir, terminal=True)
    ours, theirs = os.openpty()
    try:
        fcntl.ioctl(theirs, termios.TIOCSWINSZ, struct.pack("HHHH", _ROWS, _COLUMNS, 0, 0))
        client = process.start(
            [str(settings.client), *arguments],
            environment,
            folder,
            timeout=settings.launch_timeout,
            stdin=theirs,
            stdout=theirs,
            stderr=theirs,
            terminal=True,
        )
    except BaseException:
        os.close(ours)
        raise
    finally:
        os.close(theirs)
    screen = _Screen(ours, time.monotonic() + settings.launch_timeout)
    left: int | None = None
    try:
        problem = _drive(screen)
    finally:
        # The terminal goes first, so that the client never waits for somebody to read its output.
        os.close(ours)
        with contextlib.suppress(subprocess.TimeoutExpired):
            client.wait(timeout=0.5)  # its own exit code, if it is about to end anyway
        left = process.end(client, grace=settings.kill_grace)
    session, url = screen.session()
    if session is not None:
        problem = None
    elif process.NEVER_STARTED in screen.text():
        problem = LaunchProblem.NOT_STARTED
    elif refused := _refused(screen.text(), order):
        problem = refused
    elif client.returncode == -signal.SIGALRM:
        problem = LaunchProblem.TIMEOUT
    return LaunchResult(
        session, url, problem, screen.text().replace(process.NEVER_STARTED, "")[-20000:], left
    )


class _Screen:
    """What the client drew so far, and what is new since the last key."""

    def __init__(self, terminal: int, end: float) -> None:
        self._terminal = terminal
        self._end = end
        self._raw = bytearray()
        self._new = 0
        self._pressed = 0.0

    def read(self, wait: float) -> bool:
        """Wait at most `wait` seconds for output; False once the client closed the terminal."""
        if not select.select([self._terminal], [], [], max(0.0, wait))[0]:
            return True
        try:
            data = os.read(self._terminal, 65536)
        except OSError:  # how Linux reports that the other side is gone
            data = b""
        if not data:
            self._raw += b"\n"  # nothing follows any more, so the last word is whole
            return False
        self._raw += data
        over = len(self._raw) - _SCREEN_BYTES
        if over > 0:
            del self._raw[:over]
            self._new = max(0, self._new - over)
        return True

    def draw(self) -> bool:
        """Read one drawing to its end; False once the client closed the terminal."""
        end = time.monotonic() + 1.0  # a screen that keeps moving never pauses
        alive = self.read(0.5)
        while (
            alive and time.monotonic() < end and select.select([self._terminal], [], [], _QUIET)[0]
        ):
            alive = self.read(0.0)
        return alive

    def expired(self) -> bool:
        """Whether the launch limit is reached."""
        return time.monotonic() >= self._end

    def press(self, key: bytes) -> None:
        """Send one key; from now on only what is drawn later says what is selected."""
        self._new = len(self._raw)
        self._pressed = time.monotonic()
        with contextlib.suppress(OSError):  # a client that is gone shows in the next read
            os.write(self._terminal, key)

    def silent(self, wait: float) -> bool:
        """Whether the client drew nothing at all in the `wait` seconds since the last key."""
        return self._new == len(self._raw) and time.monotonic() - self._pressed >= wait

    def text(self) -> str:
        """All output without control sequences, decoded at once so that no cut shows."""
        return _CONTROL.sub(b"", bytes(self._raw)).decode("utf-8", "replace")

    def dialog(self) -> str:
        """The new output, without spaces and case."""
        new = _CONTROL.sub(b"", bytes(self._raw[self._new :])).decode("utf-8", "replace")
        return "".join(new.split()).casefold()

    def session(self) -> tuple[str | None, str | None]:
        """Session ID and page from the last `View:` line, else the ID of the resume line.

        The title of the session stands above both lines and may name any other session.
        """
        text = self.text()
        if views := _VIEW.findall(text):
            return views[-1][1], views[-1][0]
        if resumes := _RESUME.findall(text):
            return resumes[-1], None
        return None, None


def _drive(screen: _Screen) -> LaunchProblem | None:
    """Read and answer until a session is named; None then, else the problem."""
    arrows, confirmed, repeated = 0, False, False
    while not screen.expired():
        if not screen.draw():
            return LaunchProblem.CLIENT_ENDED
        if SESSION_ID.search(screen.text()) and _named(screen):
            return None
        dialog = screen.dialog()
        first = _TRUST in dialog and not arrows and not confirmed
        if not first and any(mark in _after_trust(dialog) for mark in _DIALOG):
            return LaunchProblem.UNKNOWN_DIALOG
        chosen = _chosen(dialog)
        if arrows and not confirmed and screen.silent(_KEY_WAIT):
            chosen = False
        elif confirmed and not repeated and screen.silent(_ENTER_WAIT):
            confirmed, repeated, chosen = False, True, True
        if chosen and not confirmed:
            screen.press(_ENTER)
            confirmed = True
        elif chosen is False and (not first or "entertoconfirm" in dialog):
            if arrows == _ARROW_LIMIT:
                return LaunchProblem.UNKNOWN_DIALOG
            screen.press(_ARROW_DOWN)
            arrows, confirmed = arrows + 1, False
    return LaunchProblem.TIMEOUT


def _refused(text: str, order: LaunchOrder) -> LaunchProblem | None:
    """Whether the client names a limit or no room; what the order itself says does not count."""
    drawn = "".join(text.split()).casefold()
    for own in (order.text, order.title):
        drawn = drawn.replace("".join(own.split()).casefold(), "")
    if _LIMIT.search(drawn):
        return LaunchProblem.LIMIT
    return LaunchProblem.NO_PLACE if _NO_PLACE.search(drawn) else None


def _after_trust(dialog: str) -> str:
    """What stands behind the newest drawing of the trust dialog, without the end of that one."""
    rest = dialog.rpartition(_TRUST)[2]
    if _TRUST_END.startswith(rest.partition("\x1b")[0]):  # the end itself is still arriving
        return ""
    return rest.removeprefix(_TRUST_END)


def _chosen(dialog: str) -> bool | None:
    """Whether "Yes, I trust this folder" is selected; None while no whole drawing shows it."""
    selected = dialog.rpartition("\u276f")[2] if "\u276f" in dialog else ""
    if selected.startswith(_TRUST):
        return True
    return False if _TRUST in selected else None


def _named(screen: _Screen) -> bool:
    """Wait shortly for the whole `View:` line; False while only a title names a session."""
    end = time.monotonic() + _URL_WAIT
    while screen.session()[1] is None and time.monotonic() < end:
        if not screen.read(0.2):
            break
    return screen.session()[0] is not None
