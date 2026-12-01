# SPDX-License-Identifier: Apache-2.0
"""The Git revision of the running package, so a runner's state can be told apart (issue 1676).

Until the first release the component version stays ``0.0.0`` (`claude_code_runner.__version__`),
so two runners of different states report the same version. The runner therefore reads the
revision of its package once at the start: from a file ``REVISION`` in the package folder when an
installation wrote one, else with ``git rev-parse --short HEAD`` in the package folder when the
package runs from a Git checkout (the service guide installs it as an editable checkout). Without
both there is none. The start line ``runner_started`` names it, and the heartbeat reports it as
build metadata of ``details.adapter.version`` (``0.0.0+<revision>``), a form the closed schema of
``details`` already allows.

Examples:
    >>> adapter_version("0.0.0", "1a2b3c4")
    '0.0.0+1a2b3c4'
    >>> adapter_version("0.0.0", None)
    '0.0.0'
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - an argument list, never a shell
from collections.abc import Mapping
from pathlib import Path

__all__ = ["adapter_version", "read_revision"]

_PACKAGE = Path(__file__).resolve().parent
_FORM = re.compile(r"[0-9a-f]{7,40}")
_TIMEOUT = 5.0
"""Seconds ``git rev-parse`` may take at the start."""


def read_revision(
    git_bin: str | None, environ: Mapping[str, str], package: Path = _PACKAGE
) -> str | None:
    """The revision of the package: the file ``REVISION``, else ``git rev-parse --short HEAD``.

    Args:
        git_bin: The ``git`` found from ``runner.git_bin`` in the cleaned ``PATH``, or ``None``.
        environ: The environment of the ``git`` call (the allow list).
        package: The package folder (tests).

    Returns:
        A lowercase hexadecimal revision of 7 to 40 characters, or ``None``.
    """
    try:
        text = (package / "REVISION").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        text = None
    if text is not None:
        return text if _FORM.fullmatch(text) else None
    if git_bin is None:
        return None
    try:
        done = subprocess.run(  # noqa: S603 - an argument list with the found git  # nosec B603
            [git_bin, "-C", str(package), "rev-parse", "--short", "HEAD"],
            env={**environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = done.stdout.decode("ascii", errors="replace").strip()
    return out if done.returncode == 0 and _FORM.fullmatch(out) else None


def adapter_version(version: str, revision: str | None) -> str:
    """``details.adapter.version``: the component version with the revision as build metadata.

    Args:
        version: `claude_code_runner.__version__`.
        revision: The result of `read_revision`.

    Returns:
        ``<version>+<revision>``, or ``version`` without a revision.
    """
    return f"{version}+{revision}" if revision else version
