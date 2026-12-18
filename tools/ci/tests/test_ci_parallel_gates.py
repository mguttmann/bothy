# SPDX-License-Identifier: Apache-2.0
"""ci.yml runs `make gates` in parallel jobs and still runs exactly its targets.

docs/quality/gates.md, "CI jobs": the static gates, the docs and contract gates, the security and
supply-chain gates and the tests run in their own jobs at the same time. Together they run every
target of `make gates` once (the tests split by component), for the components of the plan, and
ci-ok requires every one of them (tools/ci/ci_ok.py).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import ci_ok
import components as component_map
import pytest
import workflow_steps
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
GATE_JOBS = (
    "gates",
    "gates-docs",
    "gates-security",
    "test-tools",
    "test-server",
    "test-server-coverage",
    "test-server-contract",
    "test-apps",
    "test-sdk-plugins",
)
# Component test jobs and the component each one tests; the plan may skip them.
COMPONENT_TESTS = {
    "test-server": {"server"},
    "test-apps": {"apps"},
    "test-sdk-plugins": {"sdk-python", "sdk-typescript", "plugins"},
}
GO_IF = "hashFiles('services/*/go.mod') != ''"
FLUTTER_IF = "hashFiles('apps/*/pubspec.yaml', 'packages/*/pubspec.yaml') != ''"
ANDROID_IF = "hashFiles('packages/*/android/gradlew') != ''"
_MAKE = re.compile(r"(?:^|[;&|]\s*|\n\s*)make\s+([^\n]*)")


def _jobs() -> dict[str, Any]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    jobs = data["jobs"]
    assert isinstance(jobs, dict)
    return jobs


def _make_args(job: str) -> list[list[str]]:
    out = []
    for step in _jobs()[job]["steps"]:
        for args in _MAKE.findall(str(step.get("run", ""))):
            if args.strip() != "bootstrap-ci":
                out.append(args.split())
    return out


def _targets(job: str) -> list[str]:
    # `-o test` names a target make does not run (the merged coverage of the Go shards).
    out = []
    for args in _make_args(job):
        old = {args[i + 1] for i, a in enumerate(args[:-1]) if a == "-o"}
        out += [a for a in args if re.fullmatch(r"[a-z][a-z0-9-]*", a) and a not in old]
    return out


def _gates_prerequisites() -> set[str]:
    text = (REPO / "Makefile").read_text(encoding="utf-8").replace("\\\n", " ")
    [line] = [ln for ln in text.splitlines() if ln.startswith("gates: ") and "##" not in ln]
    return set(line.removeprefix("gates:").split())


def test_the_parallel_jobs_run_every_target_of_make_gates() -> None:
    covered = {t for job in GATE_JOBS for t in _targets(job)}
    assert covered == _gates_prerequisites()


def test_no_gate_runs_twice_except_the_tests_split_by_component() -> None:
    seen: dict[str, list[str]] = {}
    for job in GATE_JOBS:
        for target in _targets(job):
            seen.setdefault(target, []).append(job)
    twice = {t: jobs for t, jobs in seen.items() if len(jobs) > 1}
    assert set(twice) == {"test", "coverage"}, twice
    assert set(twice["test"]) == {"test-tools", *COMPONENT_TESTS}


def test_no_job_runs_make_gates_whole() -> None:
    for job, spec in _jobs().items():
        for step in spec.get("steps", []):
            assert not re.search(r"\bmake gates\b", str(step.get("run", ""))), job


def test_the_tools_tests_run_with_no_component_and_every_area() -> None:
    [args] = _make_args("test-tools")
    assert args[:2] == ["test", "coverage"]
    assert 'COMPONENTS="$COMPONENTS"' in args
    assert not any(a.startswith("AREAS=") for a in args)
    [step] = [s for s in _jobs()["test-tools"]["steps"] if "make test" in str(s.get("run", ""))]
    assert step["env"]["COMPONENTS"] == "none"


@pytest.mark.parametrize("job", sorted(set(COMPONENT_TESTS) - {"test-server"}))
def test_component_tests_leave_the_tools_suite_to_its_job(job: str) -> None:
    [args] = _make_args(job)
    assert args[:2] == ["test", "coverage"]
    assert "AREAS=none" in args


def test_the_server_tests_run_in_shards_and_their_coverage_after_them() -> None:
    # Each shard runs `make test` for its packages (tools/ci/go_shards.py); the coverage
    # threshold reads the merged profile in test-server-coverage without testing again.
    [shard] = _make_args("test-server")
    assert shard == [
        "test",
        'COMPONENTS="$COMPONENTS"',
        "AREAS=none",
        'GO_TEST_SHARD="$GO_TEST_SHARD"',
    ]
    [coverage] = _make_args("test-server-coverage")
    assert coverage == ["-o", "test", "coverage", 'COMPONENTS="$COMPONENTS"', "AREAS=none"]
    [step] = [s for s in _jobs()["test-server-coverage"]["steps"] if "make " in str(s.get("run"))]
    assert step["env"]["COMPONENTS"] == "server"
    # The contract tests G7 run beside the shards, not after them.
    assert _make_args("test-server-contract") == [
        ["contract-test", 'COMPONENTS="$COMPONENTS"', "AREAS=none"]
    ]


@pytest.mark.parametrize(("job", "components"), sorted(COMPONENT_TESTS.items()))
def test_component_tests_run_when_the_plan_selects_their_component(
    job: str, components: set[str]
) -> None:
    # The plan lists the job for these components (tools/ci/components.py COMPONENT_TEST_JOBS).
    assert _jobs()[job]["if"] == f"contains(format(' {{0}} ', needs.plan.outputs.jobs), ' {job} ')"
    assert set(component_map.COMPONENT_TEST_JOBS[job]) == components


@pytest.mark.parametrize("job", ["gates", "gates-docs", "gates-security"])
def test_repository_gates_follow_the_plan(job: str) -> None:
    assert "if" not in _jobs()[job]
    [step] = [
        s
        for s in _jobs()[job]["steps"]
        if "make " in str(s.get("run", "")) and "bootstrap" not in str(s["run"])
    ]
    assert step["env"]["COMPONENTS"] == "${{ needs.plan.outputs.components }}"


# test-server-coverage only merges profiles and reads them with `go tool cover`.
@pytest.mark.parametrize("job", sorted(set(GATE_JOBS) - {"test-server-coverage"}))
def test_gate_jobs_install_every_toolchain_with_caches(job: str) -> None:
    # The steps that run, with the local toolchain action expanded (V3-82).
    steps = workflow_steps.job_steps(REPO, _jobs()[job])

    def step(action: str) -> dict[str, Any]:
        [found] = [s for s in steps if str(s.get("uses", "")).startswith(action + "@")]
        return found

    assert step("actions/checkout")["with"]["fetch-depth"] == 0
    assert step("astral-sh/setup-uv")["with"]["enable-cache"] is True
    assert step("actions/setup-node")["with"]["cache"] == "npm"
    go = step("actions/setup-go")
    assert go["if"] == GO_IF
    assert go["with"]["cache-dependency-path"] == "services/*/go.sum"
    flutter = step("subosito/flutter-action")
    assert flutter["if"] == FLUTTER_IF
    assert flutter["with"]["cache"] is True
    assert step("actions/setup-java")["if"] == ANDROID_IF
    assert step("android-actions/setup-android")["if"] == ANDROID_IF
    # The jobs that run Gradle restore a second cache (tools/ci/tests/test_gradle_downloads.py).
    caches = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache@")]
    assert any(".cache/tools" in c["with"]["path"] for c in caches)
    runs = [str(s.get("run", "")) for s in steps]
    assert runs.index("make bootstrap-ci") < max(
        i for i, r in enumerate(runs) if "make " in r and "bootstrap" not in r
    )


def test_ci_ok_requires_every_gate_job() -> None:
    assert set(GATE_JOBS) <= set(_jobs()["ci-ok"]["needs"])
    green = dict.fromkeys(_jobs()["ci-ok"]["needs"], "success")
    for job in GATE_JOBS:
        assert ci_ok.check_needs({**green, job: "failure"}, frozenset()) == [f"{job}: failure"]


# The rows of the table "CI jobs" in docs/quality/gates.md whose cell lists make targets, by job.
DOC_GATE_ROWS = {
    "gates": "gates",
    "gates (docs and contracts)": "gates-docs",
    "gates (security and supply chain)": "gates-security",
}


def _doc_targets(row: str) -> list[str]:
    text = (REPO / "docs" / "quality" / "gates.md").read_text(encoding="utf-8")
    [line] = [ln for ln in text.splitlines() if ln.startswith(f"| `{row}` | `")]
    cell = line.split("|")[2].strip()
    return cell.split("`")[1].split()


@pytest.mark.parametrize(("row", "job"), DOC_GATE_ROWS.items())
def test_the_table_of_gates_md_names_the_targets_of_each_gates_job(row: str, job: str) -> None:
    # The table is the documented contract of the gates (ci-gates-15): it drifted from ci.yml twice.
    assert _doc_targets(row) == _targets(job)


# --- the lane of the Hermes adapter (docs/decisions.d/HERMES-FAST-UPDATE-CI.md) ----------------

LANE_MAKE = [
    "test",
    "coverage",
    "COMPONENTS=plugins",
    "AREAS=none",
    "PY_PROJECTS=plugins/hermes-adapter",
    "TS_PROJECTS=",
]


def test_the_tools_tests_run_when_the_plan_lists_them() -> None:
    # Every plan but the adapter lane lists them (tools/ci/components.py).
    job = _jobs()["test-tools"]
    assert job["if"] == "contains(format(' {0} ', needs.plan.outputs.jobs), ' test-tools ')"


def test_the_adapter_lane_runs_the_adapter_suite_as_make_test_does() -> None:
    job = _jobs()["test-hermes-adapter"]
    assert job["if"] == (
        "contains(format(' {0} ', needs.plan.outputs.jobs), ' test-hermes-adapter ')"
    )
    assert job["needs"] == "plan"
    assert job["timeout-minutes"] == _jobs()["test-sdk-plugins"]["timeout-minutes"]
    assert _make_args("test-hermes-adapter") == [LANE_MAKE]
    make = shutil.which("make")
    assert make
    out = subprocess.run(  # nosec B603 - a dry run of the repository's own Makefile
        [make, "-n", "--no-print-directory", *LANE_MAKE],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    # The one Python project with the command of `make test`, and the tools tests that read
    # component sources (TOOLS_SOURCE_TESTS), which test (tools) would run otherwise.
    assert (
        "for p in plugins/hermes-adapter; do (cd $p && uv run --locked pytest --cov"
        " --cov-report=xml:coverage.xml)"
    ) in out
    assert "ci/tests/test_product_name_places.py" in out
    for skipped in ("go-test", "dart-test", "jvm-test", "ts-test", "install-test"):
        assert f"if [ -z \"\" ]; then printf '  SKIP  %-14s %s\\n' '{skipped}'" in out, skipped


def test_the_adapter_lane_needs_only_uv() -> None:
    steps = workflow_steps.job_steps(REPO, _jobs()["test-hermes-adapter"])
    actions = [str(s["uses"]).split("@")[0] for s in steps if "uses" in s]
    assert actions[0] == "actions/checkout"
    assert "astral-sh/setup-uv" in actions
    for heavy in ("actions/setup-go", "subosito/flutter-action", "actions/setup-java"):
        assert heavy not in actions, heavy
