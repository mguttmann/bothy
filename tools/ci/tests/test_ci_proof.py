# SPDX-License-Identifier: Apache-2.0
"""Jobs of ci.yml left out because an earlier run proved them (tools/ci/ci_proof.py).

A stand-in for the GitHub API holds one pull request with its runs; each test changes one fact.
Whatever is missing, unclear or of someone else gives no proof, and the job runs.
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import re
from pathlib import Path
from typing import Any

import ci_ok
import ci_proof
import components
import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CI = REPO / ".github" / "workflows" / "ci.yml"
NOW = dt.datetime(2026, 12, 31, 12, 0, tzinfo=dt.UTC)
NAME = "octo/bothy"
HEAD = "a" * 40
BASE = "b" * 40
MERGE = "c" * 40
MAIN = "d" * 40
TREE = "e" * 40
OTHER_TREE = "f" * 40
ALL = frozenset(components.CONDITIONAL_JOBS)
# The plan of a push to main: every job but the trials.
MAIN_PLAN = frozenset(components.ci_plan(selected=["all"], public=True).jobs)
PLATFORM = frozenset({*components.DESKTOP_JOBS, *components.ANDROID_JOBS})


def _jobs(
    ran: frozenset[str] = ALL, conclusion: str = "success", commit: str = MERGE, **changes: str
) -> list[dict[str, Any]]:
    """The jobs of a run that ran `ran` and sonar; `changes` sets the conclusion of a job."""
    listed: list[dict[str, Any]] = [
        {"name": f"plan ({commit})", "conclusion": "success", "steps": [{"name": "x"}]}
    ]
    for job in (*sorted(ran), "sonar"):
        result = changes.get(job.replace("-", "_"), conclusion)
        for name in ci_proof.JOB_NAMES[job]:
            listed.append({"name": name, "conclusion": result, "steps": [{"name": "x"}]})
    for job in ALL - ran:
        listed.append({"name": job, "conclusion": "skipped", "steps": []})
    for item in listed:
        item["started_at"] = "2026-12-31T09:00:00Z"
        item["completed_at"] = "2026-12-31T10:00:00Z"
    return listed


def _run(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "id": number,
        "event": "pull_request",
        "path": ".github/workflows/ci.yml",
        "status": "completed",
        "conclusion": "success",
        "head_sha": HEAD,
        "head_branch": "feat/x",
        "head_repo": NAME,
        "html_url": f"https://github.com/{NAME}/actions/runs/{number}",
        **changes,
    }


class Api:
    """The GitHub API of one merged pull request, number 7, with the runs of its head."""

    def __init__(self) -> None:
        self.pr: dict[str, Any] = {
            "number": 7,
            "merged": True,
            "merge_commit_sha": MAIN,
            "base": {"ref": "main"},
            "head": {"sha": HEAD, "ref": "feat/x", "repo": {"full_name": NAME}},
        }
        self.pulls: list[dict[str, Any]] = [{"number": 7, "base": "main"}]
        self.events: dict[int, list[str]] = {7: ["merged"]}
        self.runs: list[dict[str, Any]] = [_run(100)]
        self.jobs: dict[int, list[dict[str, Any]]] = {100: _jobs()}
        self.commits: dict[str, dict[str, Any]] = {
            MERGE: {"tree": {"sha": TREE}, "parents": [{"sha": BASE}, {"sha": HEAD}]}
        }
        self.broken = ""

    def __call__(self, path: str, jq: str = "") -> list[Any]:
        if self.broken and self.broken in path:
            raise ci_proof.ProofError("HTTP 502")
        if path == f"repos/{NAME}/pulls/7":
            return [self.pr]
        if path.startswith(f"repos/{NAME}/pulls?state=all&head=octo%3Afeat%2Fx&"):
            return self.pulls
        if found := re.match(rf"repos/{NAME}/issues/(\d+)/events\?", path):
            return [{"event": e} for e in self.events.get(int(found[1]), [])]
        if path.startswith(f"repos/{NAME}/actions/workflows/ci.yml/runs?"):
            assert "event=pull_request" in path
            assert f"head_sha={HEAD}" in path
            return self.runs
        if found := re.match(rf"repos/{NAME}/actions/runs/(\d+)/jobs\?filter=latest&", path):
            return self.jobs[int(found[1])]
        if found := re.match(rf"repos/{NAME}/git/commits/(\w+)$", path):
            return [self.commits[found[1]]]
        raise AssertionError(path)


def _main(api: Api, planned: frozenset[str] = MAIN_PLAN, tree: str = TREE) -> dict[str, str]:
    """The proof of a push to main."""
    subject = "feat(x): a change (#7)"
    pr = ci_proof.merged_pull_request(NAME, MAIN, subject, api)
    return ci_proof.prove(NAME, pr, tree, ci_proof.candidates("push", planned, True), 200, api, NOW)


def _edited(api: Api, planned: frozenset[str] = ALL, private: bool = True) -> dict[str, str]:
    """The proof of an edit of title or body."""
    api.pr.update(merged=False, merge_commit_sha=MERGE)
    pr = ci_proof.edited_pull_request(NAME, 7, HEAD, api)
    wanted = ci_proof.candidates("edited", planned, private)
    return ci_proof.keep_sonar_inputs(ci_proof.prove(NAME, pr, TREE, wanted, 200, api, NOW), wanted)


# --- the same tree is proven ----------------------------------------------------------------


def test_a_push_to_main_leaves_out_only_the_platform_jobs() -> None:
    proven = _main(Api())
    assert set(proven) == PLATFORM
    assert set(proven.values()) == {f"https://github.com/{NAME}/actions/runs/100"}


def test_an_edit_leaves_out_every_conditional_job_and_sonar() -> None:
    assert set(_edited(Api())) == ALL | {"sonar"}


def test_only_planned_jobs_are_left_out() -> None:
    assert set(_edited(Api(), planned=frozenset({"test-tools"}))) == {"test-tools", "sonar"}


def test_the_newest_light_run_does_not_hide_the_full_run_behind_it() -> None:
    """After an edit the newest run left the jobs out; the full run before it is the proof."""
    api = Api()
    api.runs = [_run(101), _run(100)]
    api.jobs[101] = _jobs(ran=frozenset())
    assert set(_main(api).values()) == {f"https://github.com/{NAME}/actions/runs/100"}
    # Also when that edit failed the title, or a second edit cancelled it.
    for conclusion in ("failure", "cancelled"):
        api.runs[0]["conclusion"] = conclusion
        assert set(_edited(api)) >= PLATFORM


# --- without a proof the job runs -----------------------------------------------------------


@pytest.mark.parametrize("prove", [_main, _edited])
def test_another_tree_proves_nothing(prove: Any) -> None:
    api = Api()
    api.commits[MERGE]["tree"]["sha"] = OTHER_TREE
    assert prove(api) == {}


@pytest.mark.parametrize("prove", [_main, _edited])
@pytest.mark.parametrize(
    "state",
    [
        {"conclusion": "failure"},
        {"conclusion": "cancelled"},
        {"conclusion": "timed_out"},
        {"status": "in_progress", "conclusion": None},
        {"status": "queued", "conclusion": None},
    ],
)
def test_a_run_that_did_not_finish_green_proves_nothing(prove: Any, state: dict[str, Any]) -> None:
    """Also when the job itself passed in that run."""
    api = Api()
    api.runs = [_run(100, **state)]
    assert prove(api) == {}


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", None])
def test_a_newer_red_or_running_job_ends_the_proof_of_an_older_run(conclusion: str | None) -> None:
    api = Api()
    api.runs = [_run(100), _run(101, conclusion="failure")]
    api.jobs[101] = _jobs()
    for item in api.jobs[101]:
        if item["name"] == "apps (macOS)":
            item["conclusion"] = conclusion
    assert set(_main(api)) == PLATFORM - {"apps-macos"}


def _set_start(jobs: list[dict[str, Any]], start: str | None) -> None:
    for item in jobs:
        item["started_at"] = start


@pytest.mark.parametrize("start", ["2026-12-31T11:00:00Z", None])
def test_a_later_red_rerun_of_an_older_run_ends_the_proof(start: str | None) -> None:
    """The newest execution of a job decides, not the newest run."""
    api = Api()
    api.runs = [_run(101), _run(100, conclusion="failure")]
    api.jobs[101] = _jobs()
    api.jobs[100] = _jobs(apps_macos="failure")
    _set_start(api.jobs[100], start)
    assert set(_main(api)) == PLATFORM - {"apps-macos"}


def test_an_older_red_execution_does_not_hide_a_later_pass() -> None:
    api = Api()
    api.runs = [_run(101), _run(100, conclusion="failure")]
    api.jobs[101] = _jobs()
    api.jobs[100] = _jobs(conclusion="failure")
    _set_start(api.jobs[100], "2026-12-31T08:00:00Z")
    assert set(_main(api)) == PLATFORM


def test_a_job_cancelled_before_it_started_ends_no_proof() -> None:
    api = Api()
    api.runs = [_run(101, conclusion="cancelled"), _run(100)]
    api.jobs[101] = _jobs(conclusion="cancelled")
    for item in api.jobs[101][1:]:
        item["steps"] = []
    assert set(_main(api)) == PLATFORM


def test_a_job_the_earlier_plan_left_out_runs() -> None:
    api = Api()
    api.jobs[100] = _jobs(ran=ALL - {"apps-ios", "apps-windows"})
    assert set(_main(api)) == PLATFORM - {"apps-ios", "apps-windows"}


def test_a_job_with_a_missing_part_runs() -> None:
    api = Api()
    api.jobs[100] = [j for j in _jobs() if j["name"] != "apps (iOS, share)"]
    assert set(_main(api)) == PLATFORM - {"apps-ios"}
    # The jobs that follow test-server belong to it (ci_ok.FOLLOWS).
    api.jobs[100] = [j for j in _jobs() if j["name"] != "test (server contract)"]
    assert "test-server" not in _edited(api)


@pytest.mark.parametrize("prove", [_main, _edited])
def test_a_fork_proves_nothing(prove: Any) -> None:
    api = Api()
    api.pr["head"]["repo"] = {"full_name": "someone/bothy"}
    with pytest.raises(ci_proof.ProofError, match="fork"):
        prove(api)
    api.pr["head"]["repo"] = None
    with pytest.raises(ci_proof.ProofError, match="fork"):
        prove(api)
    api = Api()
    api.runs = [_run(100, head_repo="someone/bothy")]
    assert prove(api) == {}


@pytest.mark.parametrize(
    "path", ["/pulls/7", "/pulls?", "/events", "/runs?", "/jobs?", "/git/commits/"]
)
@pytest.mark.parametrize("prove", [_main, _edited])
def test_an_api_error_proves_nothing(prove: Any, path: str) -> None:
    api = Api()
    api.broken = path
    with pytest.raises(ci_proof.ProofError):
        prove(api)


def test_an_old_job_proves_nothing() -> None:
    api = Api()
    old = NOW - ci_proof.MAX_AGE - dt.timedelta(minutes=1)
    for item in api.jobs[100]:
        if item["name"] == "apps (macOS)":
            item["completed_at"] = old.strftime("%Y-%m-%dT%H:%M:%SZ")
        if item["name"] == "apps (Windows)":
            item["completed_at"] = None
    assert set(_main(api)) == PLATFORM - {"apps-macos", "apps-windows"}


# --- what an author could forge -------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"event": "workflow_dispatch"},
        {"path": ".github/workflows/other.yml"},
        {"head_sha": BASE},
        {"head_branch": "feat/y"},
    ],
)
def test_a_run_of_another_kind_proves_nothing(change: dict[str, Any]) -> None:
    api = Api()
    api.runs = [_run(100, **change)]
    assert _main(api) == {}


def test_the_run_must_name_one_merge_commit_of_the_same_head() -> None:
    api = Api()
    api.jobs[100] = [j for j in _jobs() if not j["name"].startswith("plan ")]
    assert _main(api) == {}
    api.jobs[100] = [*_jobs(), {"name": f"plan ({MAIN})", "conclusion": "success", "steps": []}]
    assert _main(api) == {}
    api = Api()
    api.commits[MERGE]["parents"] = [{"sha": BASE}, {"sha": MAIN}]
    assert _main(api) == {}


@pytest.mark.parametrize("prove", [_main, _edited])
def test_a_branch_that_ever_had_another_base_proves_nothing(prove: Any) -> None:
    """The base branch supplies a part of the workflow a run executes: with a base of their own
    an author could run another ci.yml for the same head commit."""
    for event in ("base_ref_changed", "automatic_base_change_succeeded"):
        api = Api()
        api.events[7].append(event)
        with pytest.raises(ci_proof.ProofError, match="base"):
            prove(api)
    # A second pull request of the same branch, also a closed one.
    api = Api()
    api.pulls.append({"number": 8, "base": "evil"})
    with pytest.raises(ci_proof.ProofError, match="base"):
        prove(api)
    api.pulls[1]["base"] = "main"
    api.events[8] = ["base_ref_changed"]
    with pytest.raises(ci_proof.ProofError, match="base"):
        prove(api)
    # An answer without the pull request itself is not the whole list.
    api = Api()
    api.pulls = []
    with pytest.raises(ci_proof.ProofError, match="not listed"):
        prove(api)


def test_the_merge_commit_must_be_the_one_github_recorded() -> None:
    """The number in the commit title only names the pull request to ask for."""
    for change in ({"merged": False}, {"merge_commit_sha": BASE}, {"base": {"ref": "x"}}):
        api = Api()
        api.pr.update(change)
        with pytest.raises(ci_proof.ProofError):
            _main(api)
    with pytest.raises(ci_proof.ProofError, match="names no pull request"):
        ci_proof.merged_pull_request(NAME, MAIN, "feat: a direct push", Api())


def test_an_edit_of_a_head_that_moved_proves_nothing() -> None:
    api = Api()
    api.pr["head"]["sha"] = BASE
    with pytest.raises(ci_proof.ProofError, match="moved"):
        _edited(api)


# --- sonar and its coverage reports -----------------------------------------------------------


def test_the_test_jobs_run_when_sonar_must_scan() -> None:
    """A bot's run skips sonar; the edit of a maintainer needs the scan and its coverage."""
    api = Api()
    api.jobs[100] = [j for j in _jobs() if j["name"] != "sonar"]
    assert set(_edited(api)) == ALL - ci_ok.SONAR_NEEDS
    assert set(_edited(api, private=False)) == ALL


# --- the command ------------------------------------------------------------------------------


def _cli(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, api: Any) -> tuple[str, str]:
    monkeypatch.setattr(ci_proof, "gh_api", api)
    monkeypatch.setattr(ci_proof, "_git", lambda *a: TREE if a[0] == "rev-parse" else "x (#7)")
    monkeypatch.setattr(ci_proof, "MAX_AGE", dt.timedelta(days=36500))
    out, summary = tmp_path / "out", tmp_path / "summary"
    args = ["--event", "push", "--repo", NAME, "--sha", MAIN, "--run-id", "200"]
    args += ["--planned", " ".join(sorted(MAIN_PLAN)), "--private-checks", "true"]
    assert ci_proof.main([*args, "--github-output", str(out), "--summary", str(summary)]) == 0
    return out.read_text(encoding="utf-8"), summary.read_text(encoding="utf-8")


def test_the_command_writes_the_jobs_to_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out, summary = _cli(monkeypatch, tmp_path, Api())
    values = dict(line.split("=", 1) for line in out.splitlines())
    assert set(values["jobs"].split()) == MAIN_PLAN - PLATFORM
    assert set(json.loads(values["proven"])) == PLATFORM
    assert f"| apps-macos | https://github.com/{NAME}/actions/runs/100 |" in summary


def test_the_command_keeps_the_full_plan_without_an_answer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    api = Api()
    api.broken = "/runs?"
    out, summary = _cli(monkeypatch, tmp_path, api)
    assert out.splitlines() == ["proven={}", f"jobs={' '.join(sorted(MAIN_PLAN))}"]
    assert "HTTP 502" in summary


@pytest.mark.parametrize("malformed", [None, "x", {"unexpected": 1}])
def test_a_malformed_answer_keeps_the_full_plan(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, malformed: Any
) -> None:
    out, _ = _cli(monkeypatch, tmp_path, lambda path, jq="": [malformed])
    assert out.splitlines()[0] == "proven={}"


def test_gh_errors_become_proof_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    gh = tmp_path / "gh"
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    gh.write_text("#!/bin/sh\necho '{\"a\": 1}'\necho '{\"a\": 2}'\n", encoding="utf-8")
    gh.chmod(0o755)
    assert ci_proof.gh_api("x", ".[]") == [{"a": 1}, {"a": 2}]
    for script in ("echo no >&2; exit 1", "echo '{'"):
        gh.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        with pytest.raises(ci_proof.ProofError):
            ci_proof.gh_api("x")


# --- the real workflow ------------------------------------------------------------------------


def _workflow() -> dict[Any, Any]:
    data = yaml.safe_load(CI.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _names(job: dict[str, Any]) -> tuple[str, ...]:
    """The names GitHub gives the job: one per value of its matrix."""
    matrix = job.get("strategy", {}).get("matrix", {})
    names = []
    for values in itertools.product(*matrix.values()):
        name = str(job["name"])
        for key, value in zip(matrix, values, strict=True):
            name = name.replace(f"${{{{ matrix.{key} }}}}", str(value))
        names.append(name)
    return tuple(names)


def test_the_job_names_are_those_of_the_workflow() -> None:
    jobs = _workflow()["jobs"]
    assert set(ci_proof.JOB_NAMES) == ALL | {"sonar"}
    for job, names in ci_proof.JOB_NAMES.items():
        group = [job, *(f for f, parent in ci_ok.FOLLOWS.items() if parent == job)]
        assert sorted(names) == sorted(n for g in group for n in _names(jobs[g])), job


def test_the_plan_job_names_the_commit_it_tests() -> None:
    plan = _workflow()["jobs"]["plan"]
    assert plan["name"] == "plan (${{ github.sha }})"
    # Every job tests the commit of the event: no checkout names another one.
    for name, job in _workflow()["jobs"].items():
        for step in job.get("steps", []):
            if str(step.get("uses", "")).startswith("actions/checkout@"):
                assert not {"ref", "repository"} & set(step.get("with", {})), name


def test_the_proof_step_runs_only_for_main_and_edits_of_own_branches() -> None:
    steps = _workflow()["jobs"]["plan"]["steps"]
    step = steps[-1]
    assert step["id"] == "proof"
    assert " ".join(step["if"].split()) == (
        "github.run_attempt == 1"
        " && ((github.event_name == 'push' && github.ref == 'refs/heads/main')"
        " || (github.event_name == 'pull_request' && github.event.action == 'edited'"
        " && github.event.pull_request.head.repo.full_name == github.repository))"
    )
    # A crash or a hang of the step leaves its outputs empty: the full plan.
    assert step["continue-on-error"] is True
    assert step["timeout-minutes"] < _workflow()["jobs"]["plan"]["timeout-minutes"]
    outputs = _workflow()["jobs"]["plan"]["outputs"]
    assert outputs["planned"] == "${{ steps.jobs.outputs.jobs }}"
    assert outputs["jobs"] == "${{ steps.proof.outputs.jobs || steps.jobs.outputs.jobs }}"
    assert outputs["proven"] == "${{ steps.proof.outputs.proven || '{}' }}"


def test_the_checks_of_title_and_body_are_never_left_out() -> None:
    jobs = _workflow()["jobs"]
    readers = {n for n, j in jobs.items() if re.search(r"PR_(TITLE|BODY|LABELS)", json.dumps(j))}
    assert readers == {"gates", "gates-docs", "denylist", "denylist-fork"}
    assert not readers & set(ci_proof.JOB_NAMES)


def test_an_edit_still_cancels_the_run_in_progress() -> None:
    """The cancelled run is no proof, so the run of the edit is a full one."""
    concurrency = _workflow()["concurrency"]
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    api = Api()
    api.runs = [_run(100, conclusion="cancelled")]
    api.jobs[100] = _jobs(apps_macos="cancelled")
    assert _edited(api) == {}
