# SPDX-License-Identifier: Apache-2.0
"""build-verify.yml runs every gate of the required CI for a push to build/**, without secrets.

docs/quality/push-discipline.md, "Build branches": build teams push to `build/<ticket>` and read
the result of the job build-verify-ok; the pre-push hook runs only the fast gates for such a push
(tools/hooks/build_push.py), so this workflow must cover every target of `make gates`. It does so
by calling ci.yml with `build-verify: true` (plan row V3-82, docs/decisions.d/V3-CI-MANIFESTS.md):
the jobs are those of ci.yml, so the copies that tests had to hold equal are gone, and these tests
hold the call, its parameters and what ci.yml does in that mode
(tools/ci/tests/test_ci_parallel_gates.py holds the target set of `make gates` in ci.yml).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import check_runners

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "build-verify.yml"
CI = REPO / ".github" / "workflows" / "ci.yml"
CALL = "./.github/workflows/ci.yml"


def _load(path: Path) -> dict[str, Any]:
    data = check_runners.load_yaml(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _workflow() -> dict[str, Any]:
    return _load(WORKFLOW)


def _jobs() -> dict[str, Any]:
    jobs = _workflow()["jobs"]
    assert isinstance(jobs, dict)
    return jobs


def _ci() -> dict[str, Any]:
    return _load(CI)


def _plan_step(step_id: str) -> dict[str, Any]:
    [step] = [s for s in _ci()["jobs"]["plan"]["steps"] if s.get("id") == step_id]
    assert isinstance(step, dict)
    return step


def test_runs_only_on_a_push_to_a_build_branch() -> None:
    assert _workflow()["on"] == {"push": {"branches": ["build/**"]}}


def test_uses_no_secret_and_no_environment() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets." not in text
    assert all("environment" not in job for job in _jobs().values())
    assert _workflow()["permissions"] == {"contents": "read"}


def test_a_newer_push_cancels_the_older_run_of_the_branch() -> None:
    concurrency = _workflow()["concurrency"]
    assert "github.ref" in concurrency["group"]
    assert concurrency["cancel-in-progress"] is True


def test_the_jobs_are_the_call_of_ci_and_the_sum() -> None:
    """The parity tests shrink to the parameters of the call (V3-82)."""
    jobs = _jobs()
    assert set(jobs) == {"ci", "build-verify-ok"}
    call = jobs["ci"]
    assert call["uses"] == CALL
    assert call["with"] == {"build-verify": True}
    # The called jobs may not ask for more than the call grants: plan and ci-ok of ci.yml ask
    # for checks: write, which they use only in a pull request, and plan for the reads of its
    # proof step.
    assert call["permissions"] == {
        "actions": "read",
        "checks": "write",
        "contents": "read",
        "pull-requests": "read",
    }
    assert "secrets" not in call


def test_ci_accepts_the_build_verify_input() -> None:
    inputs = _ci()["on"]["workflow_call"]["inputs"]
    assert inputs["build-verify"] == {
        "description": inputs["build-verify"]["description"],
        "type": "boolean",
        "default": False,
    }


def test_build_verify_ok_sums_up_the_call() -> None:
    ok = _jobs()["build-verify-ok"]
    assert ok["name"] == "build-verify-ok"
    assert ok["if"] == "always()"
    assert ok["needs"] == ["ci"]
    [step] = [s for s in ok["steps"] if "run" in s]
    assert step["env"] == {"RESULT": "${{ needs.ci.result }}"}
    assert 'test "$RESULT" = success' in step["run"]


def test_the_plan_measures_from_the_build_base() -> None:
    """In build-verify mode the plan takes its base from tools/ci/build_base.py and the branch."""
    step = _plan_step("jobs")
    assert step["env"]["BUILD_VERIFY"] == "${{ inputs.build-verify }}"
    assert step["env"]["BRANCH"] == "${{ github.ref_name }}"
    assert step["env"]["PUSH_SHA"] == "${{ github.sha }}"
    run = str(step["run"])
    mode = run[
        run.index('elif [ "$BUILD_VERIFY" = true ]') : run.index('elif [ "$EVENT" = merge_group ]')
    ]
    assert '--branch "$BRANCH" --head "$PUSH_SHA"' in mode
    assert "tools/ci/build_base.py" in mode
    assert 'ci-plan --base "$base" --head "$PUSH_SHA"' in mode
    assert "ci-plan --components all" in mode
    assert 'echo "base=$base" >> "$GITHUB_OUTPUT"' in mode
    assert _ci()["jobs"]["plan"]["outputs"]["base"] == "${{ steps.jobs.outputs.base }}"
    # Every branch and its history: the base ref is a remote branch of the checkout.
    uses = [
        s
        for s in _ci()["jobs"]["plan"]["steps"]
        if str(s.get("uses", "")).startswith("actions/checkout@")
    ]
    assert [s["with"]["fetch-depth"] for s in uses] == [0]


def test_a_build_branch_runs_without_the_private_checks() -> None:
    """pr_mode.py gets the input: generic deny rules and no sonar (test_pr_mode.py)."""
    step = _plan_step("plan")
    assert step["env"]["BUILD_VERIFY"] == "${{ inputs.build-verify }}"
    assert '--build-verify "${BUILD_VERIFY:-false}"' in step["run"]


def test_the_generic_deny_rules_scan_the_push_since_the_build_base() -> None:
    job = _ci()["jobs"]["denylist-fork"]
    [step] = [s for s in job["steps"] if "run" in s]
    assert step["run"] == "make denylist DENYLIST_FLAGS=--allow-missing"
    assert step["env"]["BOTHY_DENYLIST_NAMES"] == "${{ github.head_ref || github.ref_name }}"
    assert "needs.plan.outputs.base, github.sha" in step["env"]["DENYLIST_RANGE"]


def test_commitlint_covers_the_commits_since_the_build_base() -> None:
    [step] = [s for s in _ci()["jobs"]["gates"]["steps"] if "commitlint" in str(s.get("run", ""))]
    assert "needs.plan.outputs.base, github.sha" in step["env"]["COMMIT_RANGE"]
