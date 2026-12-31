# SPDX-License-Identifier: Apache-2.0
"""Tests for ci-ok of ci.yml (tools/ci/ci_ok.py), which build-verify.yml calls for build branches.

Both are the last job of their run: they need every other job, run with `always()` and decide
from the results of their `needs` and the plan of the run. So the required check always reports,
also after a failed, skipped or cancelled job, and holds no runner while the others run. The
plan job of ci.yml marks ci-ok pending for the head commit at the start of a pull request run,
so an older green ci-ok of the same commit never stands while the run after an edit of title or
body is still going; ci-ok completes that check run with its own conclusion.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import ci_ok
import components
import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CI = REPO / ".github" / "workflows" / "ci.yml"
RELEASE = REPO / ".github" / "workflows" / "release.yml"
# Every conditional job needed: a push to main, or a change of a shared input.
ALL = frozenset(components.CONDITIONAL_JOBS)

# The results of the `needs` of ci-ok in a green run with the secrets.
GREEN = {
    "plan": "success",
    "gates": "success",
    "gates-docs": "success",
    "gates-security": "success",
    "test-tools": "success",
    "denylist": "success",
    "denylist-fork": "skipped",
    "sonar": "success",
    **dict.fromkeys(components.CONDITIONAL_JOBS, "success"),
    **dict.fromkeys(ci_ok.FOLLOWS, "success"),
}

# The results of the `needs` of ci-ok in a green run of a build branch (build-verify.yml calls
# ci.yml without secrets): the generic deny rules ran, the private list and sonar were skipped.
GREEN_BUILD = {**GREEN, "denylist": "skipped", "denylist-fork": "success", "sonar": "skipped"}


@pytest.fixture(autouse=True)
def _no_proof(monkeypatch: pytest.MonkeyPatch) -> None:
    """Runs without a proof write `{}`; the summary of a real run stays untouched."""
    monkeypatch.setenv("CI_PROVEN", "{}")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _load(path: Path) -> dict[Any, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


# --- the evaluation -----------------------------------------------------------------


@pytest.mark.parametrize("green", [GREEN, GREEN_BUILD])
def test_a_green_run_passes(green: dict[str, str]) -> None:
    assert ci_ok.check_needs(green, ALL) == []


@pytest.mark.parametrize("green", [GREEN, GREEN_BUILD])
@pytest.mark.parametrize("job", sorted(components.CONDITIONAL_JOBS))
def test_a_skipped_job_passes_only_when_the_plan_left_it_out(
    green: dict[str, str], job: str
) -> None:
    """A skip never hides a failure: a needed job must succeed, an unneeded one must not fail."""
    skipped = {**green, job: "skipped"}
    assert ci_ok.check_needs(skipped, ALL - {job}) == []
    assert ci_ok.check_needs(skipped, ALL) == [f"{job}: skipped, but the plan needs it"]
    for result in ("failure", "cancelled"):
        ran = {**green, job: result}
        assert ci_ok.check_needs(ran, ALL - {job}) == [f"{job}: {result}"]
        assert ci_ok.check_needs(ran, ALL) == [f"{job}: {result}"]


@pytest.mark.parametrize("green", [GREEN, GREEN_BUILD])
def test_a_follower_is_needed_exactly_when_the_plan_needs_its_job(green: dict[str, str]) -> None:
    """test-server-coverage merges the shards of test-server and test-server-contract runs the
    contract tests beside them, test-hermes-adapter-coverage merges the shards of
    test-hermes-adapter: the plan decides each group together."""
    assert ci_ok.FOLLOWS == {
        "test-server-coverage": "test-server",
        "test-server-contract": "test-server",
        "test-hermes-adapter-coverage": "test-hermes-adapter",
    }
    for job, planned in ci_ok.FOLLOWS.items():
        group = [planned, *(j for j, p in ci_ok.FOLLOWS.items() if p == planned)]
        assert (
            ci_ok.check_needs({**green, **dict.fromkeys(group, "skipped")}, ALL - {planned}) == []
        )
        alone = {**green, job: "skipped"}
        assert ci_ok.check_needs(alone, ALL) == [f"{job}: skipped, but the plan needs it"]
        for result in ("failure", "cancelled"):
            ran = {**green, job: result}
            assert ci_ok.check_needs(ran, ALL - {planned}) == [f"{job}: {result}"]
        missing = {k: v for k, v in green.items() if k != job}
        assert ci_ok.check_needs(missing, ALL) == [f"{job}: missing"]
    # A failed shard skips the merge; both fail the run.
    failed = {**green, "test-server": "failure", "test-server-coverage": "skipped"}
    assert ci_ok.check_needs(failed, ALL) == [
        "test-server: failure",
        "test-server-coverage: skipped, but the plan needs it",
    ]


def test_a_plan_without_conditional_jobs_accepts_their_skips() -> None:
    results = {**GREEN, **dict.fromkeys(ALL, "skipped")}
    assert ci_ok.check_needs(results, frozenset()) == []
    assert ci_ok.check_needs(results, frozenset({"test-server"})) == [
        "test-server: skipped, but the plan needs it"
    ]


@pytest.mark.parametrize(
    ("job", "result"),
    [
        ("plan", "failure"),
        ("plan", "skipped"),
        ("plan", "cancelled"),
        ("gates", "failure"),
        ("gates", "cancelled"),
        ("gates", "skipped"),
        ("gates-docs", "skipped"),
        ("gates-security", "failure"),
        ("test-tools", "failure"),
        ("sonar", "failure"),
        ("sonar", "cancelled"),
        ("denylist", "failure"),
        ("denylist", "cancelled"),
    ],
)
def test_every_other_job_must_pass(job: str, result: str) -> None:
    problems = ci_ok.check_needs({**GREEN, job: result}, ALL)
    assert f"{job}: {result}" in problems


def test_sonar_may_be_skipped() -> None:
    """Without the secrets, on main without SONAR_MAIN_ANALYSIS, and after a failed test job,
    which fails its own rule."""
    assert ci_ok.check_needs({**GREEN, "sonar": "skipped"}, ALL) == []
    failed = {**GREEN, "test-server": "failure", "sonar": "skipped"}
    assert ci_ok.check_needs(failed, ALL) == ["test-server: failure"]


@pytest.mark.parametrize("failed", ["test-server", "test-apps", "test-server-coverage"])
def test_sonar_of_a_pull_request_with_the_secrets_must_run(failed: str) -> None:
    """In a pull request of the repository itself (the plan's private_checks), sonar is skipped
    only after a failed or cancelled job it needs, which fails through that job (ci-gates-11)."""
    skipped = {**GREEN, "sonar": "skipped"}
    assert ci_ok.check_needs(skipped, ALL, sonar_expected=True) == [
        "sonar: skipped, but a pull request with the private checks needs it"
    ]
    assert ci_ok.check_needs({**GREEN}, ALL, sonar_expected=True) == []
    for result in ("failure", "cancelled"):
        broken = {**skipped, failed: result}
        assert ci_ok.check_needs(broken, ALL, sonar_expected=True) == [f"{failed}: {result}"]


def test_sonar_needs_match_the_workflow() -> None:
    assert set(_load(CI)["jobs"]["sonar"]["needs"]) == ci_ok.SONAR_NEEDS


def test_ci_ok_tells_whether_sonar_must_run() -> None:
    [check] = [
        s for s in _load(CI)["jobs"]["ci-ok"]["steps"] if "ci_ok.py needs" in str(s.get("run", ""))
    ]
    assert check["env"]["SONAR_EXPECTED"] == (
        "${{ github.event_name == 'pull_request' && needs.plan.outputs.private_checks == 'true' }}"
    )


def test_cli_requires_sonar_when_expected(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_JOB", "ci-ok")
    monkeypatch.setenv("RESULTS", _needs({**GREEN, "sonar": "skipped"}))
    monkeypatch.setenv("CI_JOBS", " ".join(sorted(ALL)))
    monkeypatch.setenv("SONAR_EXPECTED", "false")
    assert ci_ok.main(["needs"]) == 0
    monkeypatch.setenv("SONAR_EXPECTED", "true")
    assert ci_ok.main(["needs"]) == 1
    assert "ci-ok: sonar: skipped, but a pull request" in capsys.readouterr().out


def test_fork_path_passes() -> None:
    fork = {**GREEN, "denylist": "skipped", "denylist-fork": "success", "sonar": "skipped"}
    assert ci_ok.check_needs(fork, ALL) == []


def test_exactly_one_deny_list_job_must_pass() -> None:
    both_skipped = {**GREEN, "denylist": "skipped"}
    assert ci_ok.check_needs(both_skipped, ALL) == [
        "denylist: skipped",
        "denylist-fork: skipped",
    ]
    fork_failed = {**GREEN, "denylist": "skipped", "denylist-fork": "failure"}
    assert ci_ok.check_needs(fork_failed, ALL) == [
        "denylist: skipped",
        "denylist-fork: failure",
    ]
    private_failed = {**GREEN, "denylist": "failure"}
    assert ci_ok.check_needs(private_failed, ALL) == [
        "denylist: failure",
        "denylist-fork: skipped",
    ]


# --- jobs an earlier run proved (tools/ci/ci_proof.py) ----------------------------------------

RUN = "https://github.com/octo/bothy/actions/runs/100"


def test_a_planned_job_may_be_skipped_only_with_a_proof() -> None:
    skipped = {**GREEN, "apps-ios": "skipped", "apps-macos": "skipped"}
    assert ci_ok.check_needs(skipped, ALL, proven=frozenset({"apps-ios"})) == [
        "apps-macos: skipped, but the plan needs it"
    ]
    assert ci_ok.check_needs(skipped, ALL, proven=frozenset({"apps-ios", "apps-macos"})) == []
    # A proof excuses a skip, never a failure.
    for result in ("failure", "cancelled"):
        failed = {**GREEN, "apps-ios": result}
        assert ci_ok.check_needs(failed, ALL, proven=frozenset({"apps-ios"})) == [
            f"apps-ios: {result}"
        ]


def test_a_proof_covers_the_followers_and_sonar() -> None:
    followers = [j for j, parent in ci_ok.FOLLOWS.items() if parent == "test-server"]
    skipped = {**GREEN, **dict.fromkeys(["test-server", *followers, "sonar"], "skipped")}
    both = frozenset({"test-server", "sonar"})
    assert ci_ok.check_needs(skipped, ALL, sonar_expected=True, proven=both) == []
    assert ci_ok.check_needs(
        skipped, ALL, sonar_expected=True, proven=frozenset({"test-server"})
    ) == [ci_ok.SONAR_SKIPPED]


def test_a_proof_never_excuses_the_other_jobs() -> None:
    for job in ("gates", "gates-docs", "gates-security", "denylist"):
        with pytest.raises(ValueError, match="CI_PROVEN"):
            ci_ok.parse_proven(json.dumps({job: RUN}), ALL)


@pytest.mark.parametrize(
    "value",
    ["", "x", "[]", '{"apps-ios": ""}', '{"apps-ios": 1}', '{"apps-ios": "https://example.com"}'],
)
def test_a_broken_proof_fails_closed(value: str) -> None:
    with pytest.raises(ValueError, match="CI_PROVEN"):
        ci_ok.parse_proven(value, ALL)
    with pytest.raises(ValueError, match="does not list"):
        ci_ok.parse_proven(json.dumps({"apps-ios": RUN}), ALL - {"apps-ios"})


def test_cli_links_the_run_that_proves_a_job(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("RESULTS", _needs({**GREEN, "apps-ios": "skipped"}))
    monkeypatch.setenv("CI_JOBS", " ".join(sorted(ALL)))
    monkeypatch.setenv("CI_PROVEN", json.dumps({"apps-ios": RUN}))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    assert ci_ok.main(["needs"]) == 0
    assert f"| apps-ios | {RUN} |" in (tmp_path / "summary").read_text(encoding="utf-8")
    monkeypatch.setenv("CI_PROVEN", "")
    assert ci_ok.main(["needs"]) == 1


# --- the lane of the Hermes adapter (docs/decisions.d/HERMES-FAST-UPDATE-CI.md) ----------------

ADAPTER = "plugins/hermes-adapter/src/bothy_hermes_adapter/handler.py"


def _ran(plan: components.CIPlan, base: dict[str, str]) -> dict[str, str]:
    """The results of a run that started exactly the conditional jobs of `plan`."""
    planned = set(plan.jobs)
    results = {**base, **{j: "success" if j in planned else "skipped" for j in ALL}}
    results.update({j: results[p] for j, p in ci_ok.FOLLOWS.items()})
    return results


@pytest.mark.parametrize("stage", ["full", "pr"])
@pytest.mark.parametrize("green", [GREEN, GREEN_BUILD])
def test_a_lane_run_passes_without_the_tools_tests(stage: str, green: dict[str, str]) -> None:
    plan = components.ci_plan(files=[ADAPTER], public=True, stage=stage)
    assert plan.jobs == ["test-hermes-adapter"]
    results = _ran(plan, green)
    assert results["test-tools"] == "skipped"
    needed = ci_ok.parse_jobs(" ".join(plan.jobs))
    assert ci_ok.check_needs(results, needed) == []
    expected = green is GREEN
    assert ci_ok.check_needs(results, needed, sonar_expected=expected) == []
    # The adapter's suite is the one test job the lane needs.
    for result in ("skipped", "failure", "cancelled"):
        broken = {**results, "test-hermes-adapter": result}
        want = "skipped, but the plan needs it" if result == "skipped" else result
        assert ci_ok.check_needs(broken, needed) == [f"test-hermes-adapter: {want}"]
        # The merge of the shards' coverage is needed with them.
        broken = {**results, "test-hermes-adapter-coverage": result}
        assert ci_ok.check_needs(broken, needed) == [f"test-hermes-adapter-coverage: {want}"]
    # One red shard makes the matrix red and skips the merge and sonar.
    for result in ("failure", "cancelled"):
        skipped = dict.fromkeys(("test-hermes-adapter-coverage", "sonar"), "skipped")
        failed = {**results, "test-hermes-adapter": result, **skipped}
        assert ci_ok.check_needs(failed, needed, sonar_expected=True) == [
            f"test-hermes-adapter: {result}",
            "test-hermes-adapter-coverage: skipped, but the plan needs it",
        ]


@pytest.mark.parametrize(
    "files",
    [
        [ADAPTER, "sdk/python/src/x.py"],
        [ADAPTER, "docs/spec/09-agents.md"],
        ["services/server/internal/chat/x.go"],
        ["docs/decisions.d/M2-48.md"],
        [],
    ],
)
@pytest.mark.parametrize("stage", ["full", "pr", "queue"])
def test_a_run_outside_the_lane_needs_the_tools_tests(files: list[str], stage: str) -> None:
    plan = components.ci_plan(files=files, public=True, stage=stage)
    assert "test-tools" in plan.jobs
    needed = ci_ok.parse_jobs(" ".join(plan.jobs))
    results = _ran(plan, GREEN)
    assert ci_ok.check_needs(results, needed) == []
    skipped = {**results, "test-tools": "skipped"}
    assert ci_ok.check_needs(skipped, needed) == ["test-tools: skipped, but the plan needs it"]


def test_sonar_waits_for_the_adapter_lane() -> None:
    assert {"test-hermes-adapter", "test-hermes-adapter-coverage"} <= ci_ok.SONAR_NEEDS


@pytest.mark.parametrize("job", ["plan", *sorted(components.CONDITIONAL_JOBS)])
def test_a_missing_plan_or_conditional_job_fails(job: str) -> None:
    results = {k: v for k, v in GREEN.items() if k != job}
    assert ci_ok.check_needs(results, ALL - {job}) == [f"{job}: missing"]


def test_an_unknown_result_fails() -> None:
    assert ci_ok.check_needs({**GREEN, "gates": "neutral"}, ALL) == ["gates: neutral"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("none", frozenset()),
        ("test-server test-apps", frozenset({"test-server", "test-apps"})),
        (" test-apps ", frozenset({"test-apps"})),
    ],
)
def test_needed_jobs_are_read_from_the_plan(value: str, expected: frozenset[str]) -> None:
    assert ci_ok.parse_jobs(value) == expected


@pytest.mark.parametrize("value", ["", "  ", "test-server nope", "none test-server"])
def test_a_missing_or_unknown_plan_fails_closed(value: str) -> None:
    with pytest.raises(ValueError, match="CI_JOBS"):
        ci_ok.parse_jobs(value)


def _needs(results: dict[str, str]) -> str:
    return json.dumps({k: {"result": v, "outputs": {}} for k, v in results.items()})


def test_cli(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("GITHUB_JOB", "ci-ok")
    monkeypatch.setenv("RESULTS", _needs(GREEN))
    monkeypatch.setenv("CI_JOBS", " ".join(sorted(ALL)))
    assert ci_ok.main(["needs"]) == 0
    assert "ci-ok: every job the plan needs passed" in capsys.readouterr().out
    monkeypatch.setenv("RESULTS", _needs({**GREEN, "test-apps": "skipped"}))
    assert ci_ok.main(["needs"]) == 1
    assert "ci-ok: test-apps: skipped, but the plan needs it" in capsys.readouterr().out


def test_cli_names_the_job(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_JOB", "ci-ok")
    monkeypatch.setenv("RESULTS", _needs({**GREEN, "gates-docs": "failure"}))
    monkeypatch.setenv("CI_JOBS", "none")
    assert ci_ok.main(["needs"]) == 1
    assert "ci-ok: gates-docs: failure" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["", "nope"])
def test_cli_fails_without_a_plan(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    """A failed plan job leaves its output empty; the check fails and names the plan."""
    monkeypatch.setenv("GITHUB_JOB", "ci-ok")
    monkeypatch.setenv("RESULTS", _needs({**GREEN, "plan": "failure"}))
    monkeypatch.setenv("CI_JOBS", value)
    assert ci_ok.main(["needs"]) == 1
    out = capsys.readouterr().out
    assert "ci-ok: CI_JOBS" in out
    assert "ci-ok: plan: failure" in out


def test_cli_rejects_other_arguments() -> None:
    with pytest.raises(SystemExit):
        ci_ok.main([])


# --- the real workflows -----------------------------------------------------------------


def _ok_job(path: Path) -> tuple[str, dict[str, Any], dict[str, Any]]:
    jobs = _load(path)["jobs"]
    return "ci-ok", jobs["ci-ok"], jobs


@pytest.mark.parametrize("path", [CI])
def test_the_result_job_is_last_and_always_reports(path: Path) -> None:
    """It needs every other job, so it cannot start before they end, and runs with always(), so
    it reports after a failure, a skip or a cancellation too: the check never stays missing."""
    name, job, jobs = _ok_job(path)
    assert job["name"] == name
    assert job["if"] == "always()"
    assert isinstance(job["needs"], list)
    assert set(job["needs"]) == set(jobs) - {name}
    assert len(job["needs"]) == len(set(job["needs"]))
    assert int(job["timeout-minutes"]) <= 10


@pytest.mark.parametrize("path", [CI])
def test_the_result_job_checks_the_needs_against_the_plan(path: Path) -> None:
    _, job, _ = _ok_job(path)
    [check] = [s for s in job["steps"] if "ci_ok.py needs" in str(s.get("run", ""))]
    assert check["env"]["RESULTS"] == "${{ toJSON(needs) }}"
    assert check["env"]["CI_JOBS"] == "${{ needs.plan.outputs.planned }}"
    assert check["env"]["CI_PROVEN"] == "${{ needs.plan.outputs.proven }}"
    assert str(check["run"]).rstrip().endswith("tools/ci/ci_ok.py needs")


def test_every_job_of_ci_yml_without_a_fixed_rule_must_succeed() -> None:
    """Only the conditional jobs, sonar and the deny-list pair may end skipped."""
    jobs = set(_load(CI)["jobs"]) - {"ci-ok"}
    lenient = ALL | ci_ok.MAY_SKIP | {j for group in ci_ok.ONE_OF for j in group}
    lenient |= set(ci_ok.FOLLOWS)
    assert lenient <= jobs
    assert {"sonar"} == ci_ok.MAY_SKIP
    assert (frozenset({"denylist", "denylist-fork"}),) == ci_ok.ONE_OF
    for job in jobs - lenient:
        assert ci_ok.check_needs({**GREEN, job: "skipped"}, ALL) == [f"{job}: skipped"], job


def _plan_step(job: dict[str, Any], step_id: str) -> dict[str, Any]:
    found: list[dict[str, Any]] = [s for s in job["steps"] if s.get("id") == step_id]
    [step] = found
    return step


MARK_IF = (
    "github.event_name == 'pull_request'"
    " && github.event.pull_request.head.repo.full_name == github.repository"
    " && github.actor != 'dependabot[bot]' && github.actor != 'renovate[bot]'"
)


def test_the_plan_job_marks_ci_ok_pending_first() -> None:
    """Before anything else the plan job creates a pending check run `ci-ok` for the head commit
    of a pull request; the latest ci-ok of that commit is then pending until ci-ok ends."""
    plan = _load(CI)["jobs"]["plan"]
    assert plan["permissions"] == {
        "actions": "read",
        "checks": "write",
        "contents": "read",
        "pull-requests": "read",
    }
    first = plan["steps"][0]
    assert first["id"] == "mark"
    assert first["if"] == MARK_IF
    assert first["env"]["HEAD_SHA"] == "${{ github.event.pull_request.head.sha }}"
    assert first["env"]["GH_TOKEN"] == "${{ github.token }}"
    run = str(first["run"])
    assert "-X POST" in run
    assert "check-runs" in run
    assert "name=ci-ok" in run
    assert "status=in_progress" in run
    assert plan["outputs"]["marker"] == "${{ steps.mark.outputs.marker }}"
    assert plan["outputs"]["marker_attempt"] == "${{ steps.mark.outputs.attempt }}"
    assert 'echo "attempt=$GITHUB_RUN_ATTEMPT" >> "$GITHUB_OUTPUT"' in run


def test_ci_ok_completes_the_pending_check_run_with_its_conclusion() -> None:
    job = _load(CI)["jobs"]["ci-ok"]
    assert job["permissions"] == {"checks": "write", "contents": "read"}
    steps = job["steps"]
    check = _plan_step(job, "check")
    done = steps[-1]
    assert steps.index(check) < len(steps) - 1
    assert done["if"] == "always() && needs.plan.outputs.marker != ''"
    assert done["env"]["MARKER"] == "${{ needs.plan.outputs.marker }}"
    conclusion = "${{ steps.check.outcome == 'success' && 'success' || 'failure' }}"
    assert done["env"]["CONCLUSION"] == conclusion
    assert done["env"]["MARKER_ATTEMPT"] == "${{ needs.plan.outputs.marker_attempt }}"
    assert done["env"]["RUN_ATTEMPT"] == "${{ github.run_attempt }}"
    assert done["env"]["HEAD_SHA"] == "${{ github.event.pull_request.head.sha }}"


def _complete(tmp_path: Path, marker_attempt: str, run_attempt: str) -> list[str]:
    """Run the script of the step that completes ci-ok, with a `gh` that records its arguments."""
    done = _load(CI)["jobs"]["ci-ok"]["steps"][-1]
    log = tmp_path / "gh.log"
    gh = tmp_path / "bin" / "gh"
    gh.parent.mkdir()
    gh.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$GH_LOG"\n', encoding="utf-8")
    gh.chmod(0o755)
    env = {
        "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}",
        "GH_LOG": str(log),
        "REPO": "owner/repo",
        "MARKER": "138401268843",
        "MARKER_ATTEMPT": marker_attempt,
        "RUN_ATTEMPT": run_attempt,
        "HEAD_SHA": "dc2c000fc48903822bd6cd7f21624c946b745007",
        "DETAILS_URL": "https://github.com/owner/repo/actions/runs/1/attempts/" + run_attempt,
        "CONCLUSION": "success",
    }
    subprocess.run(["bash", "-e", "-c", str(done["run"])], env=env, check=True)
    return log.read_text(encoding="utf-8").splitlines()


def test_ci_ok_of_the_attempt_that_marked_completes_the_mark(tmp_path: Path) -> None:
    calls = _complete(tmp_path, marker_attempt="1", run_attempt="1")
    assert len(calls) == 1
    assert calls[0].startswith("api -X PATCH repos/owner/repo/check-runs/138401268843 ")
    assert "status=completed" in calls[0]
    assert "conclusion=success" in calls[0]


def test_ci_ok_of_a_rerun_of_failed_jobs_creates_its_own_check_run(tmp_path: Path) -> None:
    """A rerun of the failed jobs keeps plan and the mark of the first attempt. Updating that
    check run from attempt 3 of run 45380914447 left its previous "failure" behind as a newer
    check run ci-ok (138505634360), so the required check stayed red under a green ci-ok. A
    later attempt leaves the mark alone and creates a new, completed ci-ok for the head commit."""
    calls = _complete(tmp_path, marker_attempt="1", run_attempt="3")
    assert len(calls) == 1
    assert "PATCH" not in calls[0]
    assert calls[0].startswith("api -X POST repos/owner/repo/check-runs ")
    assert "name=ci-ok" in calls[0]
    assert "head_sha=dc2c000fc48903822bd6cd7f21624c946b745007" in calls[0]
    assert "status=completed" in calls[0]
    assert "conclusion=success" in calls[0]


def test_release_grants_the_called_workflow_its_check_permission() -> None:
    assert _load(RELEASE)["jobs"]["gates"]["permissions"] == {
        "actions": "read",
        "checks": "write",
        "contents": "read",
        "pull-requests": "read",
    }


# --- the plan of ci.yml (also of build branches) -------------------------------------------------


def _condition(job: str) -> str:
    return f"contains(format(' {{0}} ', needs.plan.outputs.jobs), ' {job} ')"


@pytest.mark.parametrize("path", [CI])
def test_each_conditional_job_runs_exactly_when_the_plan_lists_it(path: Path) -> None:
    """The only reason a conditional job is skipped is the plan; other jobs run always."""
    workflow = _load(path)["jobs"]
    for job in components.CONDITIONAL_JOBS:
        assert workflow[job]["if"] == _condition(job), job
        assert workflow[job]["needs"] == "plan", job
    for job, parent in ci_ok.FOLLOWS.items():
        assert workflow[job]["if"] == _condition(parent), job
    # The merge needs the shards; the contract tests run beside them.
    assert workflow["test-server-coverage"]["needs"] == ["plan", "test-server"]
    assert workflow["test-server-contract"]["needs"] == "plan"
    others = {job for job, spec in workflow.items() if "if" in spec} - ALL - set(ci_ok.FOLLOWS)
    assert others == {"denylist", "denylist-fork", "sonar", "ci-ok"}


def test_the_plan_writes_the_jobs_output() -> None:
    plan = _load(CI)["jobs"]["plan"]
    assert "components.py ci-plan" in _plan_step(plan, "jobs")["run"]
    assert plan["outputs"]["planned"] == "${{ steps.jobs.outputs.jobs }}"
    assert plan["outputs"]["components"] == "${{ steps.jobs.outputs.components }}"


# --- concurrency --------------------------------------------------------------------

_EXPRESSION = re.compile(r"\$\{\{(.*?)\}\}")


def _term(text: str, github: dict[str, Any]) -> Any:
    """A string literal or a path into the `github` context; a missing property is empty."""
    text = text.strip()
    if text.startswith("'"):
        assert text.endswith("'"), text
        return text[1:-1]
    root, *path = text.split(".")
    assert root == "github", text
    value: Any = github
    for key in path:
        value = value.get(key, "") if isinstance(value, dict) else ""
    return value


def _evaluate(expression: str, github: dict[str, Any]) -> Any:
    """The value of an expression of `concurrency`: terms joined by `==`, `!=` and `||`."""
    value: Any = ""
    for operand in expression.split("||"):
        if "==" in operand:
            left, right = operand.split("==")
            value = _term(left, github) == _term(right, github)
        elif "!=" in operand:
            left, right = operand.split("!=")
            value = _term(left, github) != _term(right, github)
        else:
            value = _term(operand, github)
        if value:
            return value
    return value


def _run(event: str, ref: str, pull_request: int | None = None) -> dict[str, Any]:
    payload = {} if pull_request is None else {"pull_request": {"number": pull_request}}
    return {"workflow": "ci", "event_name": event, "ref": ref, "event": payload}


def _cancels(later: dict[str, Any], earlier: dict[str, Any]) -> bool:
    """Whether the start of `later` cancels `earlier` while it is in progress.

    GitHub cancels the run in progress of a concurrency group when the run that joins the group
    has a true `cancel-in-progress`; the expression is the one of the joining run.
    """
    concurrency = _load(CI)["concurrency"]

    def group(run: dict[str, Any]) -> str:
        return _EXPRESSION.sub(lambda m: str(_evaluate(m.group(1), run)), concurrency["group"])

    [cancel] = _EXPRESSION.fullmatch(concurrency["cancel-in-progress"]).groups()
    return group(later) == group(earlier) and _evaluate(cancel, later) is True


PUSH_TO_MAIN = _run("push", "refs/heads/main")
MANUAL_ON_MAIN = _run("workflow_dispatch", "refs/heads/main")
MERGE_GROUP = _run("merge_group", "refs/heads/gh-readonly-queue/main/pr-7-0123456789abcdef")


def test_superseded_pull_request_runs_are_cancelled() -> None:
    older = _run("pull_request", "refs/pull/7/merge", 7)
    assert _cancels(_run("pull_request", "refs/pull/7/merge", 7), older)
    assert not _cancels(_run("pull_request", "refs/pull/8/merge", 8), older)


@pytest.mark.parametrize("later", [PUSH_TO_MAIN, MANUAL_ON_MAIN])
@pytest.mark.parametrize("earlier", [PUSH_TO_MAIN, MANUAL_ON_MAIN])
def test_a_run_of_main_in_progress_is_never_cancelled(
    later: dict[str, Any], earlier: dict[str, Any]
) -> None:
    """Neither the next push nor a manual run of main cancels a run of main (AUD-CG1/1).

    Before, a manual run joined the group of the push run with a true `cancel-in-progress`
    and cancelled it, and SonarQube lost the analysis of that commit.
    """
    assert not _cancels(later, earlier)


@pytest.mark.parametrize("other", [_run("pull_request", "refs/pull/7/merge", 7), MERGE_GROUP])
@pytest.mark.parametrize("main", [PUSH_TO_MAIN, MANUAL_ON_MAIN])
def test_no_other_run_shares_the_group_of_main(other: dict[str, Any], main: dict[str, Any]) -> None:
    assert not _cancels(other, main)
