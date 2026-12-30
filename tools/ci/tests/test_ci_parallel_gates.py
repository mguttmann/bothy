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
import py_shards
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
    "test-hermes-adapter",
    "test-hermes-adapter-coverage",
)
# Component test jobs and the component each one tests; the plan may skip them.
COMPONENT_TESTS = {
    "test-server": {"server"},
    "test-apps": {"apps"},
    "test-sdk-plugins": {"sdk-python", "sdk-typescript", "plugins"},
    "test-hermes-adapter": {"sdk-python", "plugins"},
}
# The jobs that run their tests in shards; a job after them merges the coverage.
SHARDED = {"test-server", "test-hermes-adapter"}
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


@pytest.mark.parametrize("job", sorted(set(COMPONENT_TESTS) - SHARDED))
def test_component_tests_leave_the_tools_suite_to_its_job(job: str) -> None:
    [args] = [a for a in _make_args(job) if "test" in a]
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


# test-server-coverage only merges profiles and reads them with `go tool cover`; the jobs of the
# Hermes adapter need only uv (test_the_adapter_jobs_need_only_uv).
ADAPTER_JOBS = {"test-hermes-adapter", "test-hermes-adapter-coverage"}


@pytest.mark.parametrize("job", sorted(set(GATE_JOBS) - {"test-server-coverage"} - ADAPTER_JOBS))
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


# --- the shards of the Hermes adapter and the parts of the other projects -------------------------

SHARD_MAKE = [
    "test",
    "COMPONENTS=plugins",
    "AREAS=none",
    "PY_PROJECTS=plugins/hermes-adapter",
    "TS_PROJECTS=",
]


def _dry_run(*args: str) -> str:
    make = shutil.which("make")
    assert make
    return subprocess.run(  # nosec B603 - a dry run of the repository's own Makefile
        [make, "-n", "--no-print-directory", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def _tested_projects(out: str) -> list[str]:
    """The Python and TypeScript projects whose tests a dry run of `make test` runs."""
    loops = re.findall(r"for p in ([^;]*); do (?:\(cd \$p && uv run|npm|uv run[^;]*py_shards)", out)
    return [p for loop in loops for p in loop.split()]


def test_the_tools_tests_run_when_the_plan_lists_them() -> None:
    # Every plan but the adapter lane lists them (tools/ci/components.py).
    job = _jobs()["test-tools"]
    assert job["if"] == "contains(format(' {0} ', needs.plan.outputs.jobs), ' test-tools ')"


def test_the_adapter_shards_run_the_adapter_suite_through_make_test() -> None:
    job = _jobs()["test-hermes-adapter"]
    assert job["needs"] == "plan"
    shards = job["strategy"]["matrix"]["shard"]
    assert shards == list(range(1, len(shards) + 1))
    assert job["strategy"]["fail-fast"] is False
    assert job["name"] == f"test (Hermes adapter, shard ${{{{ matrix.shard }}}} of {len(shards)})"
    [step] = [s for s in job["steps"] if "make test" in str(s.get("run"))]
    assert step["env"]["PY_TEST_SHARD"] == f"${{{{ matrix.shard }}}}/{len(shards)}"
    assert _make_args("test-hermes-adapter") == [[*SHARD_MAKE, 'PY_TEST_SHARD="$PY_TEST_SHARD"']]
    out = _dry_run(*SHARD_MAKE, "PY_TEST_SHARD=1/2")
    # The one Python project, and the tools tests that read component sources
    # (TOOLS_SOURCE_TESTS), which test (tools) would run otherwise.
    assert _tested_projects(out) == ["plugins/hermes-adapter"]
    assert "ci/tests/test_product_name_places.py" in out
    for skipped in ("go-test", "dart-test", "jvm-test", "ts-test", "install-test"):
        assert f"if [ -z \"\" ]; then printf '  SKIP  %-14s %s\\n' '{skipped}'" in out, skipped


def test_the_adapter_coverage_follows_its_shards() -> None:
    jobs = _jobs()
    job = jobs["test-hermes-adapter-coverage"]
    assert job["needs"] == ["plan", "test-hermes-adapter"]
    assert job["if"] == jobs["test-hermes-adapter"]["if"]
    [upload] = [
        s
        for s in jobs["test-hermes-adapter"]["steps"]
        if str(s.get("uses", "")).startswith("actions/upload-artifact@")
    ]
    assert upload["with"]["name"] == "py-shard-${{ matrix.shard }}"
    assert upload["with"]["path"] == f"{py_shards.RECORDS}/"
    assert upload["with"]["if-no-files-found"] == "error"
    [download] = [
        s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/download-artifact@")
    ]
    assert download["with"]["pattern"] == "py-shard-*"
    [merge] = [s for s in job["steps"] if "py_shards.py merge" in str(s.get("run"))]
    assert '--project plugins/hermes-adapter --from "$RUNNER_TEMP/py-shards"' in merge["run"]


def test_every_sdk_and_plugin_project_runs_in_exactly_one_job(tmp_path: Path) -> None:
    """The parts of test (SDKs and plugins) and the adapter shards together test the projects of
    `make test`: the step of each part runs here with a `make` that records its arguments."""
    job = _jobs()["test-sdk-plugins"]
    assert job["strategy"]["fail-fast"] is False
    [step] = [s for s in job["steps"] if "make test" in str(s.get("run"))]
    assert step["env"]["PART"] == "${{ matrix.part }}"
    fake = tmp_path / "make"
    fake.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n", encoding="utf-8")
    fake.chmod(0o755)
    tested = ["plugins/hermes-adapter"]
    for part in job["strategy"]["matrix"]["part"]:
        args = subprocess.run(  # nosec B603 B607 - the workflow's own step
            ["bash", "-e", "-c", str(step["run"])],
            env={"PATH": f"{tmp_path}:/usr/bin:/bin", "PLANNED": "all", "PART": part},
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        assert args[:2] == ["test", "coverage"]
        assert "COMPONENTS=sdk-python sdk-typescript plugins" in args
        projects = _tested_projects(_dry_run(*args))
        assert projects, part
        tested += projects
    components = "COMPONENTS=sdk-python sdk-typescript plugins"
    every = _tested_projects(_dry_run("test", components, "AREAS=none"))
    assert {"sdk/python", "sdk/typescript", "plugins/hermes-adapter"} < set(every)
    assert sorted(tested) == sorted(every)


# --- the parts of the app tests ------------------------------------------------------------------


def _app_tests(out: str) -> list[str]:
    """What a dry run of `make test coverage` tests: the members, the Gradle modules, the tests of
    the Windows runners, and (with the prefix `coverage `) the members the threshold reads."""
    found: list[str] = []
    for loop, body in re.findall(r"for [pmt] in ([^;]*); do(.*?)done", out, re.DOTALL):
        if " test --coverage" in body or "testDebugUnitTest" in body or "sh $t" in body:
            found += loop.split()
        elif "lcov_filter.py" in body:
            found += [f"coverage {p}" for p in loop.split()]
    return found


def test_every_app_test_runs_in_exactly_one_part(tmp_path: Path) -> None:
    """The parts of test (apps) together test what `make test coverage` tests for the apps: the
    step of each part runs here with a `make` that records its arguments."""
    job = _jobs()["test-apps"]
    assert job["name"] == "test (apps, ${{ matrix.part }})"
    assert job["strategy"]["fail-fast"] is False
    parts = job["strategy"]["matrix"]["part"]
    [step] = [s for s in job["steps"] if "make test" in str(s.get("run"))]
    assert step["env"]["PART"] == "${{ matrix.part }}"
    fake = tmp_path / "make"
    fake.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n", encoding="utf-8")
    fake.chmod(0o755)
    tested: list[str] = []
    for part in parts:
        args = subprocess.run(  # nosec B603 B607 - the workflow's own step
            ["bash", "-e", "-c", str(step["run"])],
            env={"PATH": f"{tmp_path}:/usr/bin:/bin", "COMPONENTS": "apps", "PART": part},
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        assert args[:2] == ["test", "coverage"]
        own = _app_tests(_dry_run(*args))
        assert own, part
        tested += own
    every = _app_tests(_dry_run("test", "coverage", "COMPONENTS=apps", "AREAS=none"))
    members = {str(p.parent.relative_to(REPO)) for p in REPO.glob("apps/*/pubspec.yaml")}
    assert members <= set(every)
    assert {f"coverage {m}" for m in members} <= set(every)
    assert "packages/bothy_viz/harness" in every, "the nested member"
    assert any("/android/" in t for t in every), "the JVM tests"
    assert any(t.endswith("run_tests.sh") for t in every), "the Windows runner tests"
    assert sorted(tested) == sorted(every)


def test_the_steps_of_one_part_name_a_part_that_runs() -> None:
    """The Android locks, Gradle's cache and the console's browser tests belong to one part."""
    job = _jobs()["test-apps"]
    only = "matrix.part == 'others'"
    assert "others" in job["strategy"]["matrix"]["part"]
    guarded = [str(s["run"]).split()[:2] for s in job["steps"] if s.get("if") == only]
    assert guarded == [["sh", "apps/client/tool/android_locks.sh"], ["make", "console-web-test"]]
    [toolchain] = [s for s in job["steps"] if "toolchain" in str(s.get("uses"))]
    assert toolchain["with"]["gradle-cache"] == f"${{{{ {only} }}}}"


@pytest.mark.parametrize("job", sorted(ADAPTER_JOBS))
def test_the_adapter_jobs_need_only_uv(job: str) -> None:
    steps = workflow_steps.job_steps(REPO, _jobs()[job])
    actions = [str(s["uses"]).split("@")[0] for s in steps if "uses" in s]
    assert actions[0] == "actions/checkout"
    assert "astral-sh/setup-uv" in actions
    for heavy in ("actions/setup-go", "subosito/flutter-action", "actions/setup-java"):
        assert heavy not in actions, heavy
