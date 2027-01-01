# SPDX-License-Identifier: Apache-2.0
"""Leave out the jobs of ci.yml that an earlier run already passed on the same git tree.

The plan job of ci.yml calls it for a push to main and for an edit of a pull request's title or
body (docs/quality/gates.md, "Jobs already proven"; docs/decisions.d/CI-PROVEN-TREE.md). A job is
left out only when a finished, successful pull request run of ci.yml in this repository passed the
same job on a merge commit with the same tree. Everything else, also any error, keeps the plan.

- push: the platform jobs (PLATFORM_JOBS); everything else runs, also the tests whose coverage
  the analysis of main needs.
- edited: every conditional job and sonar. When sonar has to scan, the test jobs that write its
  coverage reports run too.

What the proof rests on, none of which the author of a branch can write:
- the pull request: GitHub recorded the pushed commit as its merge commit (push), or it is the
  one of the event; its head is a branch of this repository;
- every pull request of that branch always had the base main (base branch and issue events), so
  a run of the head commit executed a merge of main and that head: the workflow of another base
  never ran for it;
- a run: event, workflow file, head commit, conclusion and jobs come from the Actions API;
- the tested commit: the name of the plan job holds `github.sha`, which GitHub fills in. Tests
  cannot change it, and a workflow that lies there is part of the tree that is compared.

The newest execution of a job decides: a failed, cancelled or running one ends the search.

Usage:
  ci_proof.py --event push|edited --repo OWNER/NAME --sha SHA --run-id ID --planned "JOBS"
              --private-checks true|false [--pr N --head-sha SHA]
              [--github-output PATH] [--summary PATH]

Writes `jobs=` (the planned jobs to start) and `proven=` (JSON, job id -> page of the run that
proves it) to --github-output. Exit code 0, also without a proof.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import ci_ok
import components

WORKFLOW = "ci.yml"
BRANCH = "main"
# A pass older than this proves nothing: runner images and downloads are not part of the tree.
MAX_AGE = dt.timedelta(days=7)
# Seconds one `gh api` call may take.
GH_TIMEOUT = 30
PLATFORM_JOBS = frozenset({*components.DESKTOP_JOBS, *components.ANDROID_JOBS})
# Job id -> every job name it has in a run, with its followers (ci_ok.FOLLOWS). A test holds the
# names equal to ci.yml.
JOB_NAMES: dict[str, tuple[str, ...]] = {
    "test-tools": ("test (tools)",),
    "test-server": (
        *(f"test (server, shard {i} of 6)" for i in range(1, 7)),
        "test (server coverage)",
        "test (server contract)",
    ),
    "test-apps": ("test (apps, client)", "test (apps, others)"),
    "test-sdk-plugins": (
        "test (SDKs and plugins, claude-code-runner)",
        "test (SDKs and plugins, others)",
    ),
    "test-hermes-adapter": (
        *(f"test (Hermes adapter, shard {i} of 4)" for i in range(1, 5)),
        "test (Hermes adapter coverage)",
    ),
    "test-adapters-e2e": ("test (adapters end to end)",),
    "apps-macos": ("apps (macOS)",),
    "apps-ios": ("apps (iOS, others)", "apps (iOS, share)"),
    "apps-ios-minimum": ("apps (iOS minimum)",),
    "apps-windows": ("apps (Windows)",),
    "apps-android-26": ("apps (Android API 26)",),
    "apps-android-36": ("apps (Android API 36)",),
    "postgres-image-amd64": ("postgres-image (amd64)",),
    "postgres-image-arm64": ("postgres-image (arm64)",),
    "console-e2e": ("console-e2e",),
    "desktop-trial-macos": ("desktop trial (macOS)",),
    "desktop-trial-windows": ("desktop trial (Windows)",),
    "mobile-trial-ios": ("mobile trial (iOS)",),
    "mobile-trial-android": ("mobile trial (Android)",),
    "host-trial-macos": ("host trial (macOS)",),
    "host-trial-windows": ("host trial (Windows)",),
    "sonar": ("sonar",),
}
# Issue events of a pull request whose base branch was another one before.
BASE_CHANGED = frozenset({"base_ref_changed", "automatic_base_change_succeeded"})
RUN_FIELDS = (
    ".workflow_runs[] | {id, event, path, status, conclusion, head_sha, head_branch, html_url,"
    " head_repo: .head_repository.full_name}"
)
JOB_FIELDS = ".jobs[] | {name, conclusion, started_at, completed_at, steps}"
_PLAN_NAME = re.compile(r"^plan \(([0-9a-f]{40})\)$")
_PR_NUMBER = re.compile(r"\(#([0-9]+)\)$")

# `gh api` for a path: the JSON values it prints, one per line with a jq filter.
Api = Callable[..., list[Any]]


class ProofError(Exception):
    """There is no proof; the message says why."""


def gh_api(path: str, jq: str = ".") -> list[Any]:
    """Return the JSON values `gh api` prints for `path` through the filter `jq`, every page.

    Raises:
        ProofError: the call failed, took too long or printed no JSON.
    """
    args = ["gh", "api", "--paginate", path, "--jq", jq]
    try:
        done = subprocess.run(  # nosec B603 B607 - the GitHub CLI with fixed arguments
            args, capture_output=True, text=True, check=False, timeout=GH_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProofError(f"{path}: {exc}") from exc
    if done.returncode != 0:
        raise ProofError(f"{path}: {done.stderr.strip()}")
    try:
        return [json.loads(line) for line in done.stdout.splitlines() if line.strip()]
    except ValueError as exc:
        raise ProofError(f"{path}: no JSON") from exc


def merged_pull_request(repo: str, sha: str, subject: str, api: Api) -> dict[str, Any]:
    """Return the pull request that GitHub merged as the commit `sha` of main.

    The number comes from the commit title; GitHub's record of the merge decides.
    """
    number = _PR_NUMBER.search(subject)
    if number is None:
        raise ProofError("the title of the commit names no pull request")
    [pr] = api(f"repos/{repo}/pulls/{number[1]}")
    if pr["merged"] is not True or pr["merge_commit_sha"] != sha:
        raise ProofError(f"GitHub did not merge #{number[1]} as this commit")
    return _own(repo, pr)


def edited_pull_request(repo: str, number: int, head: str, api: Api) -> dict[str, Any]:
    """Return the pull request of an edit, when `head` is still its head commit."""
    [pr] = api(f"repos/{repo}/pulls/{number}")
    if pr["head"]["sha"] != head:
        raise ProofError(f"the head of #{number} moved")
    return _own(repo, pr)


def _own(repo: str, pr: dict[str, Any]) -> dict[str, Any]:
    if (pr["head"]["repo"] or {}).get("full_name") != repo:
        raise ProofError(f"#{pr['number']} comes from a fork")
    if pr["base"]["ref"] != BRANCH:
        raise ProofError(f"the base of #{pr['number']} is not {BRANCH}")
    return pr


def _check_base(repo: str, pr: dict[str, Any], api: Api) -> None:
    """Raise ProofError when a pull request of the same branch ever had another base."""
    head = quote(f"{repo.partition('/')[0]}:{pr['head']['ref']}", safe="")
    path = f"repos/{repo}/pulls?state=all&head={head}&per_page=100"
    pulls = api(path, ".[] | {number, base: .base.ref}")
    if pr["number"] not in [p["number"] for p in pulls]:
        raise ProofError(f"#{pr['number']} is not listed for its branch")
    for pull in pulls:
        events = api(f"repos/{repo}/issues/{pull['number']}/events?per_page=100", ".[] | {event}")
        if pull["base"] != BRANCH or any(e["event"] in BASE_CHANGED for e in events):
            raise ProofError(f"#{pull['number']} of the same branch had another base")


def candidates(event: str, planned: frozenset[str], private_checks: bool) -> frozenset[str]:
    """Return the planned jobs that a proof may leave out for `event` (`push` or `edited`)."""
    if event == "push":
        return planned & PLATFORM_JOBS
    return planned | {"sonar"} if private_checks else planned


def _executed(job: str, listed: dict[str, dict[str, Any]]) -> str:
    """Return what a run did with `job`: `passed`, `not run`, or `other` (failed, running, ...)."""
    states = set()
    for name in JOB_NAMES[job]:
        item = listed.get(name)
        if item is None or item["conclusion"] == "skipped":
            states.add("not run")
        elif item["conclusion"] == "cancelled" and not item["steps"]:
            states.add("not run")  # cancelled before a runner took it
        else:
            states.add("passed" if item["conclusion"] == "success" else "other")
    return states.pop() if len(states) == 1 else "other"


def _started(job: str, listed: dict[str, dict[str, Any]]) -> str:
    """Return the latest start of the parts of `job` in a run; one without a start is the newest."""
    parts = [listed[name] for name in JOB_NAMES[job] if name in listed]
    return max((str(p["started_at"] or "9999") for p in parts), default="")


def _fresh(job: str, listed: dict[str, dict[str, Any]], now: dt.datetime) -> bool:
    ends = [listed[name]["completed_at"] for name in JOB_NAMES[job]]
    return all(end and now - dt.datetime.fromisoformat(end) <= MAX_AGE for end in ends)


def _tested_tree(repo: str, head: str, names: list[str], api: Api) -> str | None:
    """Return the tree of the merge commit that the plan job of a run names."""
    commits = [found[1] for name in names if (found := _PLAN_NAME.match(name))]
    if len(commits) != 1:
        return None
    [commit] = api(f"repos/{repo}/git/commits/{commits[0]}")
    parents = [p["sha"] for p in commit["parents"]]
    if len(parents) != 2 or parents[1] != head:
        return None
    return str(commit["tree"]["sha"])


def prove(
    repo: str,
    pr: dict[str, Any],
    tree: str,
    wanted: frozenset[str],
    own_run: int,
    api: Api,
    now: dt.datetime,
) -> dict[str, str]:
    """Return the jobs of `wanted` that a run of `pr` passed on `tree`, with the page of the run.

    Args:
        repo: `owner/name`.
        pr: the pull request (merged_pull_request, edited_pull_request).
        tree: the git tree this run tests.
        wanted: job ids of JOB_NAMES (`candidates`).
        own_run: the id of this run, which proves nothing.
        api: `gh_api` or a stand-in.
        now: the current time, for MAX_AGE.

    Raises:
        ProofError: an API call failed, or the branch had another base than main.
    """
    _check_base(repo, pr, api)
    head, branch = pr["head"]["sha"], pr["head"]["ref"]
    same = {
        "event": "pull_request",
        "path": f".github/workflows/{WORKFLOW}",
        "head_sha": head,
        "head_branch": branch,
        "head_repo": repo,
    }
    path = f"repos/{repo}/actions/workflows/{WORKFLOW}/runs"
    runs = {
        int(run["id"]): run
        for run in api(f"{path}?event=pull_request&head_sha={head}&per_page=100", RUN_FIELDS)
        if run["id"] != own_run and all(run[key] == value for key, value in same.items())
    }
    jobs = {
        run: {
            j["name"]: j
            for j in api(
                f"repos/{repo}/actions/runs/{run}/jobs?filter=latest&per_page=100", JOB_FIELDS
            )
        }
        for run in runs
    }
    trees: dict[int, str | None] = {}
    proven: dict[str, str] = {}
    for job in sorted(wanted):
        # A rerun of an older run can be newer than a later run, so the start of the job counts.
        for _, run in sorted(((_started(job, jobs[r]), r) for r in runs), reverse=True):
            state = _executed(job, jobs[run])
            if state == "other":
                break
            green = runs[run]["status"] == "completed" and runs[run]["conclusion"] == "success"
            if state == "not run" or not green or not _fresh(job, jobs[run], now):
                continue
            if run not in trees:
                trees[run] = _tested_tree(repo, head, list(jobs[run]), api)
            if trees[run] == tree:
                proven[job] = str(runs[run]["html_url"])
                break
    return proven


def keep_sonar_inputs(proven: dict[str, str], wanted: frozenset[str]) -> dict[str, str]:
    """Return `proven` without the test jobs whose coverage sonar reads, when sonar must scan."""
    if "sonar" not in wanted or "sonar" in proven:
        return proven
    return {job: url for job, url in proven.items() if job not in ci_ok.SONAR_NEEDS}


def _git(*args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - git with fixed arguments
        ["git", *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; returns the exit code."""
    parser = argparse.ArgumentParser(description="Leave out jobs an earlier run proved.")
    parser.add_argument("--event", choices=("push", "edited"), required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--planned", required=True)
    parser.add_argument("--private-checks", choices=("true", "false"), required=True)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--head-sha", default="")
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args(argv)
    planned = ci_ok.parse_jobs(args.planned)
    proven: dict[str, str] = {}
    reason = "no finished green run passed a job of this plan on the same tree"
    try:
        tree = _git("rev-parse", f"{args.sha}^{{tree}}")
        if args.event == "push":
            subject = _git("log", "-1", "--format=%s", args.sha)
            pr = merged_pull_request(args.repo, args.sha, subject, gh_api)
        else:
            pr = edited_pull_request(args.repo, args.pr, args.head_sha, gh_api)
        wanted = candidates(args.event, planned, args.private_checks == "true")
        now = dt.datetime.now(dt.UTC)
        found = prove(args.repo, pr, tree, wanted, args.run_id, gh_api, now)
        proven = keep_sonar_inputs(found, wanted)
    except (
        ProofError,
        subprocess.CalledProcessError,
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        # An answer of another shape than expected is no proof either.
        reason = f"{type(exc).__name__}: {exc}"
    jobs = " ".join(sorted(planned - set(proven))) or "none"
    # `jobs` last: without that line the workflow starts the full plan.
    lines = f"proven={json.dumps(proven, sort_keys=True)}\njobs={jobs}\n"
    if args.github_output is not None:
        with args.github_output.open("a", encoding="utf-8") as fh:
            fh.write(lines)
    print(lines, end="")
    if proven:
        note = ci_ok.proven_table(proven)
    else:
        reason = " ".join(reason.split())
        note = f"**Full plan:** {reason}\n"
    print(note)
    if args.summary is not None:
        with args.summary.open("a", encoding="utf-8") as fh:
            fh.write(note)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
