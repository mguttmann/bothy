# SPDX-License-Identifier: Apache-2.0
"""Tests for the pre-push review evidence gate (docs/quality/red-team-gate.md)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import review_gate
from git_fixtures import commit, init_repo

ENV_NAMES = (
    "PRE_COMMIT_TO_REF",
    "PRE_COMMIT_LOCAL_BRANCH",
    "PRE_COMMIT_REMOTE_BRANCH",
    "REVIEW_SKIP",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    init_repo(tmp_path)
    commit(tmp_path, "docs: start")
    return tmp_path


def head(repo: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


def write_report(repo: Path, sha: str, verdict: str) -> None:
    """Write a report in the form of an older reviewer: findings first, the verdict last."""
    write_raw(repo, sha, f"# Review\n\nFindings: none.\n\n{verdict}\n")


def write_raw(repo: Path, sha: str, text: str) -> None:
    (repo / ".review").mkdir(exist_ok=True)
    (repo / ".review" / f"{sha}.md").write_text(text, encoding="utf-8")


def red_team_report(verdict: str) -> str:
    """A report as the red team writes it: the verdict first, then the findings."""
    return f"{verdict}\n\nKernziele:\n- gate fixed: met\n\nFindings:\n- Minor: wording, file.py:3\n"


def test_push_without_report_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert review_gate.main(["--repo", str(repo)]) == 1
    assert f".review/{head(repo)}.md" in capsys.readouterr().out


def test_report_with_yes_passes(repo: Path) -> None:
    write_report(repo, head(repo), "Urteil: JA")
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_red_team_report_with_yes_as_first_line_passes(repo: Path) -> None:
    write_raw(repo, head(repo), red_team_report("Urteil: JA"))
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_leading_blank_lines_before_the_verdict_pass(repo: Path) -> None:
    write_raw(repo, head(repo), "\n\n  Urteil: JA  \n\nFindings: none.\n")
    assert review_gate.main(["--repo", str(repo)]) == 0


VERDICTS_NOT_YES = ["Urteil: NEIN open permission gap", "Urteil: ja", "JA", "Urteil: JA, but"]


@pytest.mark.parametrize("verdict", VERDICTS_NOT_YES)
def test_report_without_yes_as_its_last_line_fails(repo: Path, verdict: str) -> None:
    write_report(repo, head(repo), verdict)
    assert review_gate.main(["--repo", str(repo)]) == 1


@pytest.mark.parametrize("verdict", VERDICTS_NOT_YES)
def test_red_team_report_without_first_yes_fails(repo: Path, verdict: str) -> None:
    write_raw(repo, head(repo), red_team_report(verdict))
    assert review_gate.main(["--repo", str(repo)]) == 1


def test_old_report_with_a_later_no_fails(repo: Path) -> None:
    write_report(repo, head(repo), "Urteil: JA\n\nAddendum: Urteil: NEIN")
    assert review_gate.main(["--repo", str(repo)]) == 1


@pytest.mark.parametrize(
    "text",
    [
        "Urteil: JA\n\nFindings: none.\n\nUrteil: NEIN missing test\n",
        "Urteil: JA\n\nAddendum: urteil: nein after the fix\n",
        "# Review\n\nUrteil: NEIN first round\n\nUrteil: JA\n",
        "Urteil: JA\n\n**Urteil**: NEIN gap\n",
        "Urteil: JA\n\nUrteil (Runde 2): NEIN\n",
        "Urteil: JA\n\nUrteil\uff1a NEIN\n",
        "Urteil: JA\n\n## Urteil: JA (Runde 2)\n",
    ],
)
def test_a_contradicting_verdict_line_fails(
    repo: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    # One clear yes is not enough when another line of the report states a different verdict.
    write_raw(repo, head(repo), text)
    assert review_gate.main(["--repo", str(repo)]) == 1
    assert "contradicts" in capsys.readouterr().out


def test_a_finding_may_quote_the_tokens_as_code(repo: Path) -> None:
    write_raw(
        repo,
        head(repo),
        "Urteil: JA\n\n- Minor: docs say `Urteil: JA` last line, not `Urteil: NEIN <reason>`\n",
    )
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_a_finding_may_quote_the_tokens_in_a_double_backtick_span(repo: Path) -> None:
    write_report(repo, head(repo), "- Minor: docs quote ``Urteil: NEIN``.\n\nUrteil: JA")
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_escaped_backticks_open_no_code_span(repo: Path) -> None:
    # \` is a literal backtick in Markdown: the addendum states NEIN outside any code span.
    write_raw(repo, head(repo), "Urteil: JA\n\nAddendum: \\`Urteil: NEIN\\`\n")
    assert review_gate.main(["--repo", str(repo)]) == 1


def test_a_repeated_yes_passes(repo: Path) -> None:
    write_raw(repo, head(repo), "Urteil: JA\n\nFindings: none.\n\nUrteil: JA\n")
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_empty_report_fails(repo: Path) -> None:
    write_raw(repo, head(repo), "\n  \n")
    assert review_gate.main(["--repo", str(repo)]) == 1


def test_pushed_sha_comes_from_pre_commit(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = head(repo)
    commit(repo, "docs: next")
    write_report(repo, head(repo), "Urteil: JA")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", old)
    assert review_gate.main(["--repo", str(repo)]) == 1


def test_local_branch_is_used_without_to_ref(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_report(repo, head(repo), "Urteil: JA")
    monkeypatch.setenv("PRE_COMMIT_LOCAL_BRANCH", "refs/heads/main")
    assert review_gate.main(["--repo", str(repo)]) == 0


def test_tag_push_needs_no_report(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_REMOTE_BRANCH", "refs/tags/v1.0.0")
    assert review_gate.main(["--repo", str(repo)]) == 0


@pytest.mark.parametrize("ref", ["refs/heads/build/M2-44", "refs/heads/build-base/M2-44"])
def test_build_branch_push_needs_no_report(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], ref: str
) -> None:
    # A build branch and its base ref are verification only (build-verify.yml); the pull request
    # push needs one.
    monkeypatch.setenv("PRE_COMMIT_REMOTE_BRANCH", ref)
    assert review_gate.main(["--repo", str(repo)]) == 0
    assert "build branch" in capsys.readouterr().out


@pytest.mark.parametrize("ref", ["refs/heads/feat/build-x", "refs/heads/rebuild/M2-44"])
def test_other_branches_still_need_a_report(
    repo: Path, monkeypatch: pytest.MonkeyPatch, ref: str
) -> None:
    monkeypatch.setenv("PRE_COMMIT_REMOTE_BRANCH", ref)
    assert review_gate.main(["--repo", str(repo)]) == 1


def test_fork_switch_is_explicit_and_visible(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("REVIEW_SKIP", "1")
    assert review_gate.main(["--repo", str(repo)]) == 0
    assert "WARNING" in capsys.readouterr().out
