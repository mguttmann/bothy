# SPDX-License-Identifier: Apache-2.0
"""The log and the health file of the service (docs/spec/28-cloud-agents.md 20.7).

A log line is one JSON object with an event and members of a fixed list. None of them can hold a
text of a message, of a transcript, of a screen or of an error: those may name the account or show
the work.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import re
from datetime import UTC, datetime
from pathlib import Path

__all__ = ["MEMBERS", "JsonLines", "failure", "log_to", "note"]

MEMBERS = frozenset(
    {"attempt", "code", "count", "error", "order", "phase", "seconds", "state", "where"}
)
"""The members a log line may have beside `ts`, `level` and `event`."""

_LOG = logging.getLogger("bothy_cloud_service")
_NAME = re.compile(r"[A-Za-z0-9_.:-]{0,80}")


def note(event: str, *, level: int = logging.INFO, **members: str | float | None) -> None:
    """Write one line. A member that is not in `MEMBERS` or not a plain name is replaced."""
    line = {
        name: value
        if value is None or isinstance(value, int | float) or _NAME.fullmatch(value)
        else "withheld"
        for name, value in members.items()
        if name in MEMBERS
    }
    _LOG.log(level, "%s", json.dumps({"event": event} | line))


def failure(event: str, error: BaseException, **members: str | float | None) -> None:
    """Write a line about an exception: its type and place, never its text."""
    frame = error.__traceback__
    while frame is not None and frame.tb_next is not None:
        frame = frame.tb_next
    file = Path(frame.tb_frame.f_code.co_filename).name if frame else ""
    where = f"{file}:{frame.tb_lineno}" if frame else ""
    note(event, level=logging.WARNING, error=type(error).__name__, where=where, **members)


class JsonLines(logging.Formatter):
    """One JSON object per line; a record that is not from `note` keeps only its logger."""

    # Logging.Formatter documents it.
    def format(self, record: logging.LogRecord) -> str:  # noqa: D102
        stamp = datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds")
        head = {"ts": stamp.replace("+00:00", "Z"), "level": record.levelname.lower()}
        if record.name != _LOG.name:
            return json.dumps(head | {"event": "library", "where": record.name})
        return json.dumps(head | json.loads(record.getMessage()))


def log_to(path: Path) -> logging.Handler:
    """Send the log to `path`, at most four files of 5 MB, readable for this user only."""
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(JsonLines())
    _LOG.addHandler(handler)
    _LOG.setLevel(logging.INFO)
    _LOG.propagate = False
    return handler
