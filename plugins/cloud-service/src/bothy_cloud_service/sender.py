# SPDX-License-Identifier: Apache-2.0
"""Hand one message to an existing session (docs/spec/28-cloud-agents.md 5.4)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from bothy_cloud_service import process
from bothy_cloud_service.clientenv import ConfigFolderError, client_environment
from bothy_cloud_service.settings import ClientSettings

__all__ = ["NeverStartedError", "send"]


class NeverStartedError(Exception):
    """No client ran, so nothing was handed over; the message says why."""


def send(settings: ClientSettings, session: str, text: str) -> str | None:
    """Send `text` on the standard input of one client; None when the service took it.

    Any other outcome is returned as a reason and proves nothing: the service may have taken the
    message although the client failed, hung or was killed.

    Raises:
        NeverStartedError: it is certain that no client ran.
    """
    try:
        settings.work_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        environment = client_environment(settings.config_dir, terminal=False)
        empty = tempfile.TemporaryDirectory(dir=settings.work_dir, ignore_cleanup_errors=True)
    except (OSError, ConfigFolderError) as error:
        raise NeverStartedError(str(error)) from error
    argv = [str(settings.client), "-p", "--cloud", session, "--output-format", "json"]
    with empty as folder:
        ended = process.run(
            argv,
            environment,
            Path(folder),
            timeout=settings.send_timeout,
            grace=settings.kill_grace,
            text=text,
        )
    if ended.never_started:
        raise NeverStartedError(ended.errors)
    try:
        answer = json.loads(ended.output)
    except (ValueError, RecursionError):
        answer = None
    if (
        ended.code == 0
        and isinstance(answer, dict)
        and answer.get("ok") is True
        and answer.get("session_id") == session
    ):
        return None
    return f"not confirmed (exit {ended.code}): {ended.errors.strip()[-500:]}"
