# SPDX-License-Identifier: Apache-2.0
"""The pin follows the newest upstream release (D-HERMES-V1-1), proposed daily (D-HERMES-PIN-2)."""

from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
from pathlib import Path

import follow_release
import pytest
import yaml
from follow_release import (
    BOT_EMAIL,
    FOLLOW_RELEASE,
    FollowReleaseError,
    Release,
    bump_chapter_text,
    bump_pin_text,
    current_pin_sentence,
    decide,
    newest_in,
    newest_release,
)
from hermes_harness.pin import PIN_FILE, load_pin

REPO = Path(__file__).resolve().parents[4]
WORKFLOW = REPO / ".github" / "workflows" / "hermes-pin.yml"
OLD = "a8b0bc15053c1d71fb2bfea39007847c9e1c5673"
NEW = "0123456789abcdef0123456789abcdef01234567"
DAY = datetime.date(2026, 12, 9)
OLD_RELEASE = Release("v1.0.0", OLD)
NEW_RELEASE = Release("v1.0.1", NEW)

PIN = f"""\
# SPDX-License-Identifier: Apache-2.0
# Follows the newest upstream release ({FOLLOW_RELEASE}).
repository = "https://github.com/NousResearch/hermes-agent"
tag = "v1.0.0"
commit = "{OLD}"
python = "3.14"
install = "uv-lock"
extras = ["anthropic"]
recorded_on = 2026-12-08
"""

CHAPTER = f"""\
### 17.10 To check before building

Measured in M2-32 against Hermes Agent `v2026.9.24`.

{current_pin_sentence("v1.0.0", OLD, datetime.date(2026, 12, 8))}

| Item | Result | Evidence | Consequence |
|---|---|---|---|
| `x` | confirmed: `{OLD[:12]}` | `a.json` | none |

## 18. Next
"""

# The shape of `git ls-remote --tags` of Hermes Agent on 2026-12-08 (other commits shortened to
# placeholders): date tags, version tags, canaries and the annotated v1.0.0.
LS_REMOTE = "\n".join(
    [
        "1111111111111111111111111111111111111111\trefs/tags/v2026.9.24",
        "2222222222222222222222222222222222222222\trefs/tags/v0.23.6",
        "a6d60eda2aa6d0bf59189a79647ca8e35600a141\trefs/tags/v0.23.6^{}",
        "3333333333333333333333333333333333333333\trefs/tags/v0.23.6+canary.20261207T064456Z",
        "c53eb4ed1981d8343aa7f64dbdf2444b3628a7a1\trefs/tags/v1.0.0",
        "2e0157dd930767521e3f9ed1a7f61a7b59a0576d\trefs/tags/v1.0.0^{}",
        "4444444444444444444444444444444444444444\trefs/tags/rc.1-v1.0.1",
        "5555555555555555555555555555555555555555\trefs/tags/v1.0.1-rc.1",
    ]
)


def test_current_pin_sentence_names_tag_short_commit_day_and_ruling() -> None:
    assert current_pin_sentence("v1.0.1", NEW, DAY) == (
        f"Current pin: upstream release `v1.0.1` (commit `{NEW[:12]}`), recorded on 2026-12-09 "
        f"({FOLLOW_RELEASE})."
    )


def test_newest_release_skips_canaries_candidates_and_date_tags() -> None:
    assert newest_in(LS_REMOTE) == Release("v1.0.0", "2e0157dd930767521e3f9ed1a7f61a7b59a0576d")


@pytest.mark.parametrize(
    "out",
    [
        pytest.param("", id="none"),
        pytest.param("1111\trefs/tags/v1.0.0\n", id="short-commit"),
        pytest.param(f"{NEW}\trefs/heads/v1.0.0\n", id="branch"),
        pytest.param(f"{NEW}\trefs/tags/v1.0.0+canary.1\n", id="canary-only"),
    ],
)
def test_newest_release_fails_closed(out: str) -> None:
    with pytest.raises(FollowReleaseError):
        newest_in(out)


def test_bump_pin_sets_tag_commit_and_day() -> None:
    untagged = PIN.replace('tag = "v1.0.0"\n', "")
    for text in (PIN, untagged):
        bumped = bump_pin_text(text, NEW_RELEASE, DAY)
        assert 'tag = "v1.0.1"\ncommit = "' + NEW + '"\n' in bumped
        assert "recorded_on = 2026-12-09" in bumped
        assert OLD not in bumped
        assert bumped.count("tag =") == 1
        assert bumped.startswith("# SPDX-License-Identifier: Apache-2.0\n")


def test_bumped_pin_file_still_loads(tmp_path: Path) -> None:
    path = tmp_path / "pin.toml"
    path.write_text(bump_pin_text(PIN_FILE.read_text(encoding="utf-8"), NEW_RELEASE, DAY), "utf-8")
    pin = load_pin(path)
    assert (pin.tag, pin.commit, pin.recorded_on) == ("v1.0.1", NEW, DAY)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(PIN.replace(f'commit = "{OLD}"\n', ""), id="no-commit"),
        pytest.param(PIN.replace("recorded_on = 2026-12-08\n", ""), id="no-day"),
        pytest.param(PIN + f'commit = "{OLD}"\n', id="two-commits"),
        pytest.param(PIN + 'tag = "v0.1"\n', id="two-tags"),
    ],
)
def test_bump_pin_refuses_a_file_it_cannot_rewrite_exactly(text: str) -> None:
    with pytest.raises(FollowReleaseError):
        bump_pin_text(text, NEW_RELEASE, DAY)


@pytest.mark.parametrize(
    "release",
    [
        pytest.param(Release("v1.0.1", NEW[:12]), id="short-commit"),
        pytest.param(Release("main", NEW), id="branch"),
        pytest.param(Release("v1.0.1+canary.1", NEW), id="canary"),
    ],
)
def test_bump_pin_refuses_what_is_no_release(release: Release) -> None:
    with pytest.raises(FollowReleaseError):
        bump_pin_text(PIN, release, DAY)


def test_bump_chapter_rewrites_only_the_current_pin_sentence() -> None:
    bumped = bump_chapter_text(CHAPTER, NEW_RELEASE, DAY)
    assert current_pin_sentence("v1.0.1", NEW, DAY) in bumped
    # History and table rows keep the commit they name.
    assert f"confirmed: `{OLD[:12]}`" in bumped
    assert bumped.count("Current pin:") == 1


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(CHAPTER.replace("Current pin:", "Pin:"), id="missing"),
        pytest.param(
            CHAPTER.replace("| Item", current_pin_sentence("v1.0.0", OLD, DAY) + "\n\n| Item"),
            id="twice",
        ),
        pytest.param(CHAPTER.replace("### 17.10", "### 17.9"), id="no-section"),
    ],
)
def test_bump_chapter_refuses_a_chapter_without_exactly_one_sentence(text: str) -> None:
    with pytest.raises(FollowReleaseError):
        bump_chapter_text(text, NEW_RELEASE, DAY)


def test_the_real_chapter_carries_the_sentence_of_the_real_pin() -> None:
    pin = load_pin(PIN_FILE)
    assert pin.tag is not None
    chapter = (REPO / "docs" / "spec" / "09-agents.md").read_text(encoding="utf-8")
    release = Release(pin.tag, pin.commit)
    assert bump_chapter_text(chapter, release, pin.recorded_on) == chapter


def _fake_ls_remote(monkeypatch: pytest.MonkeyPatch, out: str, code: int = 0) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(args: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, code, out, "boom")

    monkeypatch.setattr(follow_release.subprocess, "run", run)
    return calls


def test_newest_release_reads_the_tags(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_ls_remote(monkeypatch, LS_REMOTE + "\n")
    assert newest_release("https://example.invalid/hermes").tag == "v1.0.0"
    assert calls[0][-3:] == ["--tags", "--", "https://example.invalid/hermes"]


def test_newest_release_fails_closed_when_git_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_ls_remote(monkeypatch, LS_REMOTE, 2)
    with pytest.raises(FollowReleaseError):
        newest_release("https://example.invalid/hermes")


@pytest.mark.parametrize(
    ("newest", "pinned", "proposal", "authors", "propose", "reason"),
    [
        pytest.param(OLD_RELEASE, OLD_RELEASE, None, [], False, "already", id="pin-is-newest"),
        pytest.param(NEW_RELEASE, OLD_RELEASE, None, [], True, "", id="no-proposal"),
        pytest.param(OLD_RELEASE, NEW_RELEASE, None, [], False, "already", id="never-back"),
        pytest.param(NEW_RELEASE, Release("", OLD), None, [], True, "", id="from-main-era"),
        pytest.param(
            NEW_RELEASE, OLD_RELEASE, OLD_RELEASE, [BOT_EMAIL], True, "", id="older-proposal"
        ),
        pytest.param(
            NEW_RELEASE,
            OLD_RELEASE,
            NEW_RELEASE,
            [BOT_EMAIL],
            False,
            "proposal",
            id="proposal-newest",
        ),
        pytest.param(Release("v1.0.1", OLD), OLD_RELEASE, None, [], True, "", id="retagged-commit"),
        pytest.param(
            Release("v1.0.2", NEW),
            OLD_RELEASE,
            NEW_RELEASE,
            [BOT_EMAIL],
            True,
            "",
            id="retagged-proposal",
        ),
        pytest.param(
            NEW_RELEASE,
            OLD_RELEASE,
            OLD_RELEASE,
            [BOT_EMAIL, "a@example.org"],
            False,
            "maintainer",
            id="hands-on",
        ),
    ],
)
def test_decide_proposes_only_a_newer_release_and_keeps_maintainer_work(
    newest: Release,
    pinned: Release,
    proposal: Release | None,
    authors: list[str],
    propose: bool,
    reason: str,
) -> None:
    decision = decide(newest=newest, pinned=pinned, proposal=proposal, proposal_authors=authors)
    assert decision.propose is propose
    assert reason in decision.reason


def _git(cwd: Path, *args: str) -> str:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(cwd),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


def _repo(tmp_path: Path, upstream: Path) -> Path:
    root = tmp_path / "repo"
    pin = root / follow_release.PIN_PATH
    chapter = root / follow_release.CHAPTER_PATH
    pin.parent.mkdir(parents=True)
    chapter.parent.mkdir(parents=True)
    pin.write_text(PIN.replace("https://github.com/NousResearch/hermes-agent", upstream.as_uri()))
    chapter.write_text(CHAPTER)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", ".")
    ident = ["-c", "user.name=Dev", "-c", "user.email=dev@example.org"]
    _git(root, *ident, "commit", "-q", "-m", "init")
    return root


def _upstream(tmp_path: Path) -> tuple[Path, str]:
    """An upstream with the release v1.0.1 (annotated), a canary above it and a newer main."""
    up = tmp_path / "up"
    up.mkdir()
    _git(up, "init", "-q", "-b", "main")
    ident = ["-c", "user.name=Up", "-c", "user.email=up@example.org"]
    _git(up, *ident, "commit", "-q", "--allow-empty", "-m", "one")
    released = _git(up, "rev-parse", "HEAD")
    _git(up, *ident, "tag", "-a", "-m", "release", "v1.0.1")
    _git(up, *ident, "commit", "-q", "--allow-empty", "-m", "two")
    _git(up, "tag", "v1.0.1+canary.20261209T000000Z")
    return up, released


def _run_cli(root: Path, tmp_path: Path, *extra: str) -> dict[str, str]:
    output = tmp_path / "out.txt"
    output.write_text("")
    code = follow_release.main(
        [
            "bump",
            "--root",
            str(root),
            "--today",
            "2026-12-09",
            "--github-output",
            str(output),
            *list(extra),
        ]
    )
    assert code == 0
    return dict(line.split("=", 1) for line in output.read_text().splitlines())


def test_cli_bumps_pin_and_chapter_to_the_newest_upstream_release(tmp_path: Path) -> None:
    up, head = _upstream(tmp_path)
    root = _repo(tmp_path, up)
    out = _run_cli(root, tmp_path)
    assert out == {
        "propose": "true",
        "tag": "v1.0.1",
        "commit": head,
        "short": head[:12],
        "reason": out["reason"],
    }
    pin = (root / follow_release.PIN_PATH).read_text()
    assert f'tag = "v1.0.1"\ncommit = "{head}"' in pin
    assert "recorded_on = 2026-12-09" in pin
    chapter = (root / follow_release.CHAPTER_PATH).read_text()
    assert current_pin_sentence("v1.0.1", head, DAY) in chapter


def test_cli_changes_nothing_when_the_release_is_already_pinned(tmp_path: Path) -> None:
    up, _head = _upstream(tmp_path)
    root = _repo(tmp_path, up)
    before = (root / follow_release.PIN_PATH).read_text()
    out = _run_cli(root, tmp_path, "--tag", "v1.0.0", "--commit", OLD)
    assert out["propose"] == "false"
    assert (root / follow_release.PIN_PATH).read_text() == before


def test_cli_wants_tag_and_commit_together(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        follow_release.main(["bump", "--root", str(tmp_path), "--commit", NEW])


def test_cli_reads_pin_and_authors_of_the_open_proposal(tmp_path: Path) -> None:
    up, head = _upstream(tmp_path)
    root = _repo(tmp_path, up)
    # An open proposal of the bot that already names the head: nothing to do.
    _git(root, "checkout", "-q", "-b", "proposal")
    pin = root / follow_release.PIN_PATH
    pin.write_text(bump_pin_text(pin.read_text(), Release("v1.0.1", head), DAY))
    bot = ["-c", "user.name=github-actions[bot]", "-c", f"user.email={BOT_EMAIL}"]
    _git(root, *bot, "commit", "-q", "-am", "bump")
    _git(root, "checkout", "-q", "main")
    out = _run_cli(root, tmp_path, "--proposal", "proposal")
    assert (out["propose"], "proposal" in out["reason"]) == ("false", True)
    # A maintainer's commit on the proposal: never replaced.
    _git(root, "checkout", "-q", "proposal")
    (root / "note.txt").write_text("fix")
    _git(root, "add", "note.txt")
    _git(root, "-c", "user.name=Dev", "-c", "user.email=dev@example.org", "commit", "-qm", "fix")
    _git(root, "checkout", "-q", "main")
    out = _run_cli(root, tmp_path, "--proposal", "proposal", "--tag", "v1.0.2", "--commit", NEW)
    assert (out["propose"], "maintainer" in out["reason"]) == ("false", True)
    assert OLD in (root / follow_release.PIN_PATH).read_text()


def _runs(job: dict[str, object]) -> str:
    steps = job["steps"]
    assert isinstance(steps, list)
    runs = "\n".join(str(step.get("run", "")) for step in steps)
    return re.sub(r"\\\n\s*", "", runs)  # join continued shell lines


def _workflow() -> tuple[dict[object, object], str]:
    text = WORKFLOW.read_text(encoding="utf-8")
    return yaml.safe_load(text), text


def test_workflow_proposes_daily_on_a_free_runner_and_runs_the_recording_and_tests() -> None:
    flow, text = _workflow()
    triggers = flow[True]  # YAML 1.1 reads the key "on" as True
    [cron] = [entry["cron"] for entry in triggers["schedule"]]
    minute, hour, day, month, weekday = cron.split()
    assert (day, month, weekday) == ("*", "*", "*")  # once per day
    assert minute.isdigit()
    assert hour.isdigit()
    assert "workflow_dispatch" in triggers
    assert flow["permissions"] == {"contents": "read"}
    jobs = flow["jobs"]
    assert all(job["runs-on"] == "ubuntu-24.04" for job in jobs.values())
    assert all("actions" not in job.get("permissions", {}) for job in jobs.values())
    runs = "\n".join(_runs(job) for job in jobs.values())
    assert "follow_release.py bump" in runs
    assert "make -C plugins/hermes-adapter record" in runs
    assert "make -C plugins/hermes-adapter test" in runs
    assert follow_release.BRANCH in text
    assert "--force-with-lease" in runs
    assert re.search(r"gh pr (create|edit)", runs)


def test_proposal_text_names_no_repository_url() -> None:
    """Title and body become the squash commit on main, and the deny list of ci-ok scans both.

    A run URL carries the owner's account name, so a maintainer's edit (D-HERMES-PIN-4) would
    turn ci-ok red; the body names the run by its number only.
    """
    flow, _ = _workflow()
    for job in flow["jobs"].values():
        for step in job["steps"]:
            env = " ".join(str(v) for v in (step.get("env") or {}).values())
            if "gh pr" in str(step.get("run", "")):
                assert "github.server_url" not in env
                assert "github.repository }}/" not in env


def test_upstream_code_never_runs_in_a_job_with_a_write_token() -> None:
    """The recording runs upstream release code without a cooldown (D-HERMES-V1-1).

    It runs in a job that may only read; the job that pushes runs no upstream code, takes only
    fixture files from it and commits without the repository's hooks (D-HERMES-PIN-2).
    """
    flow, _ = _workflow()
    jobs = flow["jobs"]
    writers = {
        name: job
        for name, job in jobs.items()
        if any(v == "write" for v in (job.get("permissions") or {}).values())
    }
    readers = {name: job for name, job in jobs.items() if name not in writers}
    assert writers
    assert readers
    for job in readers.values():
        assert job.get("permissions") == {"contents": "read"}
        assert "secrets." not in str(job)
        assert "github.token" not in str(job)
    # A command (line start or after ; & |), not the PR body that names the steps.
    upstream = re.compile(
        r"(?m)(^|[;&|])\s*(make|pytest|uv sync|uv run(?! --no-project --python 3\.14 "
        r"plugins/hermes-adapter/tests/follow_release\.py))\b"
    )
    for name, job in writers.items():
        runs = _runs(job)
        assert not upstream.search(runs), name
        assert "needs" in job
        for commit in re.findall(r"git\b.*\bcommit\b", runs):
            assert "core.hooksPath=/dev/null" in commit, commit
        for step in job["steps"]:
            if "GH_TOKEN" in (step.get("env") or {}):
                assert "upload-artifact" not in str(step.get("uses", ""))
        # Only fixture JSON files cross from the reading job, by name pattern, regular files.
        assert "download-artifact" in str(job["steps"])
        assert r"[a-z0-9_]+\.json" in runs


def test_renovate_leaves_the_pin_to_the_daily_workflow() -> None:
    renovate = (REPO / "renovate.json").read_text(encoding="utf-8")
    assert "hermes_pin" not in renovate
    assert "hermes-agent" not in json.dumps(json.loads(renovate))
