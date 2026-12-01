# SPDX-License-Identifier: Apache-2.0
"""The revision of the running package in the start line and the heartbeat (issue 1676)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from bothy_sdk.heartbeat import VERSION_FORM

from claude_code_runner.revision import adapter_version, read_revision

GIT = shutil.which("git")
ENV = {"PATH": os.environ.get("PATH", ""), "HOME": "/nonexistent"}


def test_a_revision_file_next_to_the_package_wins(tmp_path: Path) -> None:
    (tmp_path / "REVISION").write_text("1a2b3c4d\n")
    assert read_revision(GIT, ENV, tmp_path) == "1a2b3c4d"
    (tmp_path / "REVISION").write_text("not a revision; rm -rf\n")
    assert read_revision(GIT, ENV, tmp_path) is None


@pytest.mark.skipif(GIT is None, reason="git is not installed")
def test_a_git_checkout_gives_its_short_head(tmp_path: Path) -> None:
    env = {
        **ENV,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "A",
        "GIT_AUTHOR_EMAIL": "a@example.com",
        "GIT_COMMITTER_NAME": "A",
        "GIT_COMMITTER_EMAIL": "a@example.com",
    }
    package = tmp_path / "src" / "pkg"
    package.mkdir(parents=True)

    def git(*argv: str) -> str:
        return subprocess.run(
            [str(GIT), *argv], cwd=tmp_path, env=env, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "--quiet")
    (package / "x.py").write_text("")
    git("add", ".")
    git("commit", "--quiet", "-m", "x")
    assert read_revision(GIT, env, package) == git("rev-parse", "--short", "HEAD")


def test_no_git_or_no_checkout_gives_none(tmp_path: Path) -> None:
    assert read_revision(None, ENV, tmp_path) is None
    if GIT is not None:
        assert (
            read_revision(GIT, {**ENV, "GIT_CEILING_DIRECTORIES": str(tmp_path)}, tmp_path) is None
        )


def test_the_heartbeat_version_carries_the_revision_in_the_schema_form() -> None:
    assert adapter_version("0.0.0", "1a2b3c4") == "0.0.0+1a2b3c4"
    assert adapter_version("0.0.0", None) == "0.0.0"
    assert re.fullmatch(VERSION_FORM, adapter_version("0.0.0", "1a2b3c4"))
