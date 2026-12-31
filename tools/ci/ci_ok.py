# SPDX-License-Identifier: Apache-2.0
"""The result job ci-ok of ci.yml, also when build-verify.yml calls ci.yml (V3-82).

It is the last job of its run: it needs every other job and runs with `always()`, so it
starts only when the others have ended, holds no runner while the others run, and reports on every
run, also after a failed, skipped or cancelled job. `ci_ok.py needs` reads the results of the
`needs` (RESULTS, `toJSON(needs)`), the plan of the run (CI_JOBS, the `planned` output of the job
plan) and the jobs an earlier run proved (CI_PROVEN, its `proven` output) and fails when a job
did not pass:

- the plan must succeed, and the plan and every conditional job (components.CONDITIONAL_JOBS)
  must be among the results;
- a conditional job may end skipped only when the plan did not list it (test-tools too: every
  plan lists it but the lane of the Hermes adapter); a job that ran must pass,
  listed or not; a job that follows a conditional job (FOLLOWS: test-server-coverage merges the
  shards of test-server, test-server-contract runs the contract tests beside them,
  test-hermes-adapter-coverage merges the shards of test-hermes-adapter) is needed exactly when
  the plan lists that job;
- a job the plan lists, and `sonar`, may end skipped too when CI_PROVEN names the earlier run that
  passed it on the same tree (tools/ci/ci_proof.py); the job summary links that run. A proven job
  that ran must pass, and a proof of a job the plan does not list or without a run fails;
- `sonar` (MAY_SKIP) may end skipped: without the secrets, on main without SONAR_MAIN_ANALYSIS,
  in the merge queue, and after a failed or cancelled test job, which fails through that job. In a
  pull request with the private checks (SONAR_EXPECTED `true`, set by ci-ok of ci.yml) only the
  last case remains, so a wrong condition of the job cannot drop the scan unnoticed;
- of the deny-list pair (ONE_OF) exactly the one that ran must pass; both skipped fails;
- every other job must succeed;
- a missing, empty or unknown plan fails (docs/quality/gates.md, "Jobs a change needs").

A job with `needs` gets its check run only when the jobs it needs have ended, so after an edit of
the pull request title or body the older green ci-ok of the same head commit would stay the latest
result for the whole new run. The first step of the plan job of ci.yml therefore creates a check
run `ci-ok` with status `in_progress` for the head commit, and ci-ok completes it with its own
conclusion (docs/quality/push-discipline.md, "Pull request title and body").

Exit codes: 0 every job passed as the plan requires, 1 otherwise.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import components

# Jobs that may end skipped whatever the plan says.
MAY_SKIP = frozenset({"sonar"})
# The `needs` of sonar in ci.yml: when it must run, only a failed or cancelled one of them skips it.
SONAR_NEEDS = frozenset(
    {
        "plan",
        "test-server",
        "test-server-coverage",
        "test-apps",
        "test-sdk-plugins",
        "test-hermes-adapter",
        "test-hermes-adapter-coverage",
    }
)
SONAR_SKIPPED = "sonar: skipped, but a pull request with the private checks needs it"
# Groups of jobs of which exactly one runs; that one must pass.
ONE_OF: tuple[frozenset[str], ...] = (frozenset({"denylist", "denylist-fork"}),)
# Jobs that run after a conditional job and only when the plan lists it (job -> that job).
FOLLOWS = {
    "test-server-coverage": "test-server",
    "test-server-contract": "test-server",
    "test-hermes-adapter-coverage": "test-hermes-adapter",
}
# Jobs that must be among the results of every run.
REQUIRED = ("plan", *components.CONDITIONAL_JOBS, *FOLLOWS)

_RUN_URL = re.compile(r"^https://github\.com/[A-Za-z0-9_./-]+/actions/runs/[0-9]+$")


def parse_jobs(value: str) -> frozenset[str]:
    """Return the job ids of a plan's `jobs` output (`none` for no conditional job).

    Raises:
        ValueError: the value is empty or names an unknown job, so a missing plan fails.
    """
    names = value.split()
    if names == ["none"]:
        return frozenset()
    if not names:
        raise ValueError("CI_JOBS is empty: the plan of this run is missing")
    unknown = sorted(set(names) - set(components.CONDITIONAL_JOBS))
    if unknown:
        raise ValueError(f"CI_JOBS names unknown jobs: {', '.join(unknown)}")
    return frozenset(names)


def parse_proven(value: str, planned: frozenset[str]) -> dict[str, str]:
    """Return the plan's `proven` output (JSON, job id -> page of the run that proves it).

    Raises:
        ValueError: no such object, a job the plan does not list (but `sonar`), or no run page.
    """
    try:
        proven = json.loads(value)
    except ValueError as exc:
        raise ValueError("CI_PROVEN is no JSON") from exc
    if not isinstance(proven, dict):
        raise ValueError("CI_PROVEN is no JSON object")
    for job, url in proven.items():
        if job not in planned and job != "sonar":
            raise ValueError(f"CI_PROVEN names a job the plan does not list: {job}")
        if not isinstance(url, str) or not _RUN_URL.match(url):
            raise ValueError(f"CI_PROVEN names no run for {job}")
    return proven


def proven_table(proven: dict[str, str]) -> str:
    """Return the Markdown table of the jobs left out and the runs that prove them."""
    rows = "".join(f"| {job} | {url} |\n" for job, url in sorted(proven.items()))
    return f"\n| left out, same tree | passed in |\n|---|---|\n{rows}\n"


def _needed(job: str, needed: frozenset[str]) -> bool:
    return job in needed or FOLLOWS.get(job) in needed


def _skip_allowed(
    job: str, results: dict[str, str], needed: frozenset[str], sonar_expected: bool
) -> bool:
    if job in FOLLOWS:
        return not _needed(job, needed)
    if job in components.CONDITIONAL_JOBS:
        return job not in needed
    if job == "sonar" and sonar_expected:
        return any(results.get(n) in ("failure", "cancelled") for n in SONAR_NEEDS)
    if job in MAY_SKIP:
        return True
    return any(
        job in group and any(results.get(other) == "success" for other in group - {job})
        for group in ONE_OF
    )


def check_needs(
    results: dict[str, str],
    needed: frozenset[str],
    *,
    sonar_expected: bool = False,
    proven: frozenset[str] = frozenset(),
) -> list[str]:
    """Return the problems of a run from `needs` results (job id -> result), empty when green.

    Args:
        results: job id -> result of the `needs` of the result job.
        needed: the conditional jobs the plan lists.
        sonar_expected: a pull request with the private checks, where sonar must run.
        proven: the jobs an earlier run passed on the same tree (`parse_proven`).
    """
    needed -= proven
    sonar_expected = sonar_expected and "sonar" not in proven
    problems = [f"{job}: missing" for job in REQUIRED if job not in results]
    for job, result in sorted(results.items()):
        if result == "success":
            continue
        if result == "skipped" and _skip_allowed(job, results, needed, sonar_expected):
            continue
        if result == "skipped" and job == "sonar":
            problems.append(SONAR_SKIPPED)
        elif result == "skipped" and _needed(job, needed):
            problems.append(f"{job}: skipped, but the plan needs it")
        else:
            problems.append(f"{job}: {result}")
    return problems


def main(argv: list[str] | None = None) -> int:
    """Entry point of ci-ok (`ci_ok.py needs`); returns the exit code."""
    args = sys.argv[1:] if argv is None else argv
    if args != ["needs"]:
        raise SystemExit("usage: ci_ok.py needs")
    label = os.environ.get("GITHUB_JOB") or "ci-ok"
    results = {
        job: str(value["result"]) for job, value in json.loads(os.environ["RESULTS"]).items()
    }
    try:
        needed = parse_jobs(os.environ.get("CI_JOBS", ""))
        proven = parse_proven(os.environ.get("CI_PROVEN", ""), needed)
    except ValueError as exc:
        print(f"{label}: {exc}")
        # Name the failed jobs too, as if the plan had needed every job.
        for problem in check_needs(results, frozenset(components.CONDITIONAL_JOBS)):
            print(f"{label}: {problem}")
        return 1
    sonar_expected = os.environ.get("SONAR_EXPECTED") == "true"
    problems = check_needs(results, needed, sonar_expected=sonar_expected, proven=frozenset(proven))
    if proven:
        print(proven_table(proven))
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with Path(summary).open("a", encoding="utf-8") as fh:
                fh.write(proven_table(proven))
    for problem in problems:
        print(f"{label}: {problem}")
    if problems:
        return 1
    print(
        f"{label}: every job the plan needs passed or is proven, the others passed or were skipped"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
