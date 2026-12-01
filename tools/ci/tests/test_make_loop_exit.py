# SPDX-License-Identifier: Apache-2.0
"""Every loop of the root Makefile stops on the first failing command (audit finding
infra-release-18).

The head of the Makefile asks each recipe step to end with `|| exit 1`, so a recipe stops on its
own also in a shell without errexit (docs/DECISIONS.md M1-01/8). Loop bodies were the gap: a
command before `; done` that runs a tool ends with `|| exit 1`; only the forms below, which run
no tool, may end a loop without it. The shared step `git_base` stands once.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MAKEFILE = REPO / "Makefile"

# Endings of a loop body that run no tool, or that stop by themselves.
_ALLOWED_END = re.compile(
    r"(\|\| exit 1|exit 1; \}|exit 1 \} \}' \|\| exit 1|\bfi|\besac|\bdone|sleep 1"
    r"|\w+=\"[^\"]*\"|\w+\+=\([^)]*\))\s*$"
)


def _logical_lines() -> list[str]:
    return MAKEFILE.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()


def _loop_ends() -> list[str]:
    """The text before each `; done` of the Makefile, one entry per loop.

    The outer loop of `...; done; done` has no text of its own and is left out.
    """
    ends: list[str] = []
    for line in _logical_lines():
        parts = (part.rstrip() for part in re.split(r";\s*done", line)[:-1])
        ends.extend(part for part in parts if part)
    return ends


def test_every_loop_body_ends_with_exit_or_runs_no_tool() -> None:
    ends = _loop_ends()
    assert len(ends) > 20
    bad = [end[-90:] for end in ends if not _ALLOWED_END.search(end)]
    assert bad == []


def test_a_loop_without_exit_is_found() -> None:
    planted = "else for p in $(TS_PROJECTS); do npm --prefix $$p test"
    assert not _ALLOWED_END.search(planted)
    assert _ALLOWED_END.search(planted + " || exit 1")


def test_the_base_of_the_range_is_one_shared_step() -> None:
    text = MAKEFILE.read_text(encoding="utf-8")
    assert text.count("git rev-parse --abbrev-ref '@{upstream}'") == 1
    users = [line for line in _logical_lines() if "$(git_base)" in line]
    assert len(users) == 3
