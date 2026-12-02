# SPDX-License-Identifier: Apache-2.0
"""Pre-push gate: a pushed branch head needs an independent review with verdict JA.

Owner requirement 23 asks for a local AI review before every push. The review itself runs
outside this tool (an independent, read-only reviewer as in docs/quality/red-team-gate.md);
this gate checks its evidence: the file `.review/<sha>.md` for the pushed commit. The report
is stored as the reviewer wrote it; its verdict is its first non-empty line (the red team's
form) or its last non-empty line (older reports), and that line is exactly `Urteil: JA`. The
gate refuses a report that contradicts it (REVIEW-GATE-FIRST-LINE/1): a line that starts with
`Urteil` (after Markdown markers, in any case) and is not that exact line, or a line that
names `Urteil` and then `NEIN`. Inline code spans do not count, so a finding may quote the
tokens. The folder is
git-ignored and the report stays local; the pull request names the reviewed commit and the
verdict in fresh words (section "Review" of the template), never the raw report, because the
body becomes the squash commit.

The pushed commit comes from pre-commit (`PRE_COMMIT_TO_REF`, else
`PRE_COMMIT_LOCAL_BRANCH`), else HEAD. Tag pushes need no report: a tag points to a
commit that was reviewed before its merge. A push to a build branch (`build/**`) needs no
report either: it only starts the verification of build-verify.yml, and the pull request
branch is pushed with a report. `REVIEW_SKIP=1` is the explicit switch for
contributors from forks; it prints a warning, and a maintainer reviews before the merge
(R-QA-02).
Exit codes: 0 passed or skipped, 1 report missing or verdict not JA.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import build_push

REVIEW_DIR = ".review"
VERDICT_YES = "Urteil: JA"
# A line that starts with the verdict word after Markdown markers, or names it and then NEIN.
VERDICT_START = re.compile(r"^[\s#*_>-]*urteil", re.IGNORECASE)
VERDICT_NO = re.compile(r"urteil.*\bnein\b", re.IGNORECASE)
# An inline code span: a run of backticks not escaped by a backslash, up to the next run of
# the same length (CommonMark).
CODE_SPAN = re.compile(r"(?<![\\`])(`+)(?!`)(.+?)(?<!`)\1(?!`)")


def pushed_sha(repo: Path) -> str:
    """Return the full SHA of the commit being pushed."""
    ref = os.environ.get("PRE_COMMIT_TO_REF") or os.environ.get("PRE_COMMIT_LOCAL_BRANCH") or "HEAD"
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _states_verdict(line: str) -> bool:
    """Return whether `line`, outside its inline code spans, states a verdict."""
    text = CODE_SPAN.sub("", line)
    return bool(VERDICT_START.search(text) or VERDICT_NO.search(text))


def verdict_problem(report: Path) -> str | None:
    """Return why `report` is no valid approval, or None if it states the JA verdict."""
    if not report.is_file():
        return "missing"
    lines = [ln.strip() for ln in report.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines or VERDICT_YES not in (lines[0], lines[-1]):
        return f"neither its first nor its last line is '{VERDICT_YES}'"
    other = next((ln for ln in lines if ln != VERDICT_YES and _states_verdict(ln)), None)
    if other is not None:
        return f"has the line '{other}', which contradicts '{VERDICT_YES}'"
    return None


def main(argv: list[str] | None = None) -> int:
    """Check the review evidence of the pushed commit; returns the process exit code."""
    parser = argparse.ArgumentParser(description="Require review evidence before a push.")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    remote = os.environ.get("PRE_COMMIT_REMOTE_BRANCH", "")
    if remote.startswith("refs/tags/"):
        return 0
    if build_push.is_build_ref(remote):
        print(f"review: {remote} is a build branch (verification only); no report needed")
        return 0
    if os.environ.get("REVIEW_SKIP") == "1":
        print(
            "review: WARNING REVIEW_SKIP=1 (fork contribution); a maintainer reviews before merge"
        )
        return 0
    sha = pushed_sha(args.repo)
    rel = f"{REVIEW_DIR}/{sha}.md"
    problem = verdict_problem(args.repo / rel)
    if problem is None:
        print(f"review: {rel} approves {sha[:12]}")
        return 0
    print(
        f"review: {rel} {problem}; run the independent review over the pushed diff first "
        "(docs/quality/red-team-gate.md)"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
