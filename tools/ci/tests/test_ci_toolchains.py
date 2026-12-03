# SPDX-License-Identifier: Apache-2.0
"""CI installs Go and Flutter for every tracked component (briefs M2-38 note 3, M4-01 note 1).

The jobs `gates` and `sonar` of .github/workflows/ci.yml install Go when any `services/*/go.mod`
is tracked and Flutter when any Dart package is tracked, each pinned by a version file. Every Go
module shares one `go` and `toolchain` line (ADR 0005: CI installs one Go). Flutter comes from
the root `pubspec.yaml` of the Dart workspace in every job that installs it, and the root and
every member pin the same exact version.
"""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import workflow_steps
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
DOCS_WORKFLOW = REPO / ".github" / "workflows" / "docs.yml"
GO_IF = "hashFiles('services/*/go.mod') != ''"
GO_VERSION_FILE = (
    "${{ hashFiles('services/server/go.mod') != '' && 'services/server/go.mod' "
    "|| 'services/host/go.mod' }}"
)
FLUTTER_IF = "hashFiles('apps/*/pubspec.yaml', 'packages/*/pubspec.yaml') != ''"
# The root pubspec.yaml of the workspace carries the pin (docs/DECISIONS.md D-M4-01-1).
FLUTTER_VERSION_FILE = "pubspec.yaml"
APPS_JOBS = (
    "apps-macos",
    "apps-ios",
    "apps-ios-minimum",
    "apps-windows",
    "apps-android-26",
    "apps-android-36",
)
# The JVM tests of the Android core run in `make test` (brief M5-01): gates installs a JDK and
# the Android SDK when a Gradle project of a member is tracked.
ANDROID_IF = "hashFiles('packages/*/android/gradlew') != ''"


def _tracked(*patterns: str) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--", *patterns],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [line for line in out.splitlines() if line]


def _jobs(workflow: Path = WORKFLOW) -> dict[str, Any]:
    data = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    jobs = data["jobs"]
    assert isinstance(jobs, dict)
    return jobs


def _steps(job: str, workflow: Path = WORKFLOW) -> list[dict[str, Any]]:
    """The steps the job runs, its local composite actions expanded (tools/ci/workflow_steps.py)."""
    return workflow_steps.job_steps(REPO, _jobs(workflow)[job])


def _uses(step: dict[str, Any], action: str) -> bool:
    return str(step.get("uses", "")).startswith(action + "@")


def test_every_job_installs_the_same_exact_uv() -> None:
    """uv installs every hash-locked Python tool, also in the jobs with a release environment.

    Without `version` the action installs the newest release of the hour, before any cooldown
    (AUD-CG1/4): every step names one exact version, the same in every workflow, and Renovate
    moves it (the `with` input of its github-actions manager).
    """
    found: dict[str, set[object]] = {}
    for workflow in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        for job_id, job in _jobs(workflow).items():
            for step in job.get("steps", []):
                if _uses(step, "astral-sh/setup-uv"):
                    version = (step.get("with") or {}).get("version")
                    found.setdefault(f"{workflow.name}: {job_id}", set()).add(version)
    for action in sorted((REPO / ".github" / "actions").glob("*/action.yml")):
        for step in yaml.safe_load(action.read_text(encoding="utf-8"))["runs"]["steps"]:
            if _uses(step, "astral-sh/setup-uv"):
                version = (step.get("with") or {}).get("version")
                found.setdefault(f"{action.parent.name} action", set()).add(version)
    assert found, "no workflow installs uv: drop this test"
    versions = set().union(*found.values())
    floating = sorted(
        place
        for place, seen in found.items()
        if not all(isinstance(v, str) and re.fullmatch(r"\d+\.\d+\.\d+", v) for v in seen)
    )
    assert floating == [], f"setup-uv without an exact `version`: {floating}"
    assert len(versions) == 1, f"one uv for every job, found {sorted(map(str, versions))}"


@pytest.mark.parametrize("job", ["gates", "sonar"])
def test_setup_go_covers_every_go_module(job: str) -> None:
    [step] = [s for s in _steps(job) if _uses(s, "actions/setup-go")]
    assert step["if"] == GO_IF
    assert step["with"]["go-version-file"] == GO_VERSION_FILE
    assert step["with"]["cache-dependency-path"] == "services/*/go.sum"
    # Every tracked module is matched by the condition and its sums by the cache key.
    for go_mod in _tracked("services/*go.mod"):
        assert re.fullmatch(r"services/[^/]+/go\.mod", go_mod), go_mod


@pytest.mark.parametrize("job", ["gates", "sonar"])
def test_flutter_covers_every_dart_package(job: str) -> None:
    [step] = [s for s in _steps(job) if _uses(s, "subosito/flutter-action")]
    assert step["if"] == FLUTTER_IF
    assert step["with"]["channel"] == "stable"
    for pubspec in _tracked("apps/*pubspec.yaml", "packages/*pubspec.yaml"):
        # A member one level down, or the nested harness of bothy_viz (D-M6-11-6).
        assert re.fullmatch(r"(apps|packages)/[^/]+(/harness)?/pubspec\.yaml", pubspec), pubspec


@pytest.mark.parametrize(
    ("workflow", "job"),
    [
        (WORKFLOW, "gates"),
        (WORKFLOW, "sonar"),
        (WORKFLOW, "apps-macos"),
        (WORKFLOW, "apps-ios"),
        (WORKFLOW, "apps-ios-minimum"),
        (DOCS_WORKFLOW, "build"),
    ],
)
def test_flutter_version_file_is_root_pubspec(workflow: Path, job: str) -> None:
    [step] = [s for s in _steps(job, workflow) if _uses(s, "subosito/flutter-action")]
    assert step["with"]["flutter-version-file"] == FLUTTER_VERSION_FILE
    assert step["with"]["channel"] == "stable"
    assert (REPO / FLUTTER_VERSION_FILE).is_file()


def test_docs_workflow_installs_flutter_before_make_docs() -> None:
    steps = _steps("build", DOCS_WORKFLOW)
    flutter = next(i for i, s in enumerate(steps) if _uses(s, "subosito/flutter-action"))
    docs = next(i for i, s in enumerate(steps) if s.get("run") == "make docs")
    assert flutter < docs


@pytest.mark.parametrize(
    ("job", "runner", "system"),
    [
        ("apps-macos", "macos-15", " --system macos"),
        # The iOS simulator entries run in their own job (PL/44).
        ("apps-ios", "macos-15", " --system ios"),
        ("apps-windows", "windows-2025", ""),
    ],
)
def test_apps_jobs_run_the_platform_tests(job: str, runner: str, system: str) -> None:
    spec = _jobs()[job]
    assert spec["runs-on"] == runner
    assert spec["needs"] == "plan"
    assert spec["permissions"] == {"contents": "read"}
    assert isinstance(spec["timeout-minutes"], int)
    assert spec["if"] == f"contains(format(' {{0}} ', needs.plan.outputs.jobs), ' {job} ')"
    [run] = [s for s in spec["steps"] if "run" in s and s.get("id") != FLUTTER_PIN_ID]
    assert run["run"] == (
        f"uv run --project tools --locked --quiet python tools/ci/apps_platform.py{system}"
    )
    assert run["shell"] == "bash"
    assert any(_uses(s, "astral-sh/setup-uv") for s in spec["steps"])


def test_ci_ok_requires_the_apps_jobs() -> None:
    # ci-ok needs every job; a skip passes only when the plan left the job out
    # (tools/ci/tests/test_ci_ok.py).
    import ci_ok

    needs = _jobs()["ci-ok"]["needs"]
    green = dict.fromkeys(needs, "success")
    for job in APPS_JOBS:
        assert job in needs, job
        assert ci_ok.check_needs({**green, job: "skipped"}, frozenset({job})) != [], job
        assert ci_ok.check_needs({**green, job: "skipped"}, frozenset()) == [], job


@pytest.mark.parametrize("level", [26, 36])
def test_apps_android_runs_the_instrumented_tests_on_an_emulator(level: int) -> None:
    # 26 is the minimum API level of 15 2, 36 the current stable one; one job per level, because
    # ci-ok requires its jobs by name (docs/DECISIONS.md D-M7-01-7).
    spec = _jobs()[f"apps-android-{level}"]
    assert spec["name"] == f"apps (Android API {level})"
    assert spec["runs-on"] == "ubuntu-24.04"
    assert spec["needs"] == "plan"
    assert spec["permissions"] == {"contents": "read"}
    assert isinstance(spec["timeout-minutes"], int)
    job = f"apps-android-{level}"
    assert spec["if"] == f"contains(format(' {{0}} ', needs.plan.outputs.jobs), ' {job} ')"
    # Only in the public phase: the plan leaves the emulator jobs out otherwise.
    [plan] = [s for s in _jobs()["plan"]["steps"] if s.get("id") == "jobs"]
    assert plan["env"]["PUBLIC"].startswith("${{ github.event.repository.visibility == 'public'")
    steps = spec["steps"]
    assert any("kvm" in str(s.get("run", "")) for s in steps), "hardware acceleration"
    assert any(_uses(s, "actions/setup-java") for s in steps)
    [emulator] = [s for s in steps if _uses(s, "reactivecircus/android-emulator-runner")]
    assert emulator["with"]["api-level"] == level
    assert emulator["with"]["arch"] == "x86_64"
    assert emulator["with"]["target"] == "google_apis"
    platform = "uv run --project tools --locked --quiet python tools/ci/apps_platform.py"
    assert emulator["with"]["script"] == f"{platform} --system android"
    # The packages of the emulator come first, with retries (tools/ci/android_sdk.py).
    [install] = [s for s in steps if "tools/ci/android_sdk.py" in str(s.get("run", ""))]
    sdk = "uv run --project tools --locked --quiet python tools/ci/android_sdk.py"
    assert install["run"] == f"{sdk} --api-level {level}"
    assert steps.index(install) < steps.index(emulator)
    assert any(_uses(s, "astral-sh/setup-uv") for s in steps[: steps.index(install)])


def test_jdk_and_android_sdk_for_the_jvm_tests() -> None:
    # Only gates: the job sonar runs no tests (tools/ci/tests/test_sonar_coverage_handoff.py).
    steps = _steps("gates")
    [java] = [s for s in steps if _uses(s, "actions/setup-java")]
    assert java["if"] == ANDROID_IF
    assert java["with"]["java-version"] == "17"
    [sdk] = [s for s in steps if _uses(s, "android-actions/setup-android")]
    assert sdk["if"] == ANDROID_IF
    make = next(i for i, s in enumerate(steps) if str(s.get("run", "")).startswith("make "))
    assert steps.index(sdk) < make
    for gradlew in _tracked("packages/*gradlew"):
        assert re.fullmatch(r"packages/[^/]+/android/gradlew", gradlew), gradlew


def _directive(go_mod: str, name: str) -> str:
    lines = (REPO / go_mod).read_text(encoding="utf-8").splitlines()
    values = [line.split()[1] for line in lines if line.startswith(name + " ")]
    assert len(values) == 1, f"{go_mod}: {len(values)} {name} lines"
    return values[0]


def test_go_directives_agree() -> None:
    modules = _tracked("services/*go.mod")
    assert "services/host/go.mod" in modules
    assert len(modules) >= 2, "the test needs two modules to compare"
    for name in ("go", "toolchain"):
        values = {m: _directive(m, name) for m in modules}
        assert len(set(values.values())) == 1, f"{name} lines differ: {values}"


def _pubspec(rel: str) -> dict[str, Any]:
    data = yaml.safe_load((REPO / rel).read_text(encoding="utf-8"))
    assert isinstance(data, dict), rel
    return data


def test_flutter_pins_agree() -> None:
    """The root and every member pin the same exact Flutter version (D-M4-01-1)."""
    pins: dict[str, object] = {"pubspec.yaml": _pubspec("pubspec.yaml")["environment"]["flutter"]}
    sdks: dict[str, object] = {"pubspec.yaml": _pubspec("pubspec.yaml")["environment"]["sdk"]}
    for pubspec in _tracked("apps/*pubspec.yaml", "packages/*pubspec.yaml"):
        environment = _pubspec(pubspec).get("environment") or {}
        pins[pubspec] = environment.get("flutter")
        sdks[pubspec] = environment.get("sdk")
    assert len(pins) == 1 + len(_pubspec("pubspec.yaml")["workspace"]), sorted(pins)
    assert all(isinstance(v, str) and re.fullmatch(r"\d+\.\d+\.\d+", v) for v in pins.values()), (
        pins
    )
    assert len(set(pins.values())) == 1, pins
    assert len(set(sdks.values())) == 1, sdks


# The Python project that runs as a service with the interpreter of the tools, not on the lower
# bound it promises (issue #1556): the live runner starts offline with the pinned interpreter.
PYTHON_SERVICES = ("plugins/claude-code-runner",)


def test_python_projects_pin_their_interpreter() -> None:
    """Every Python project of `PY_PROJECTS` pins one interpreter in `.python-version`.

    A library or plugin pins the lower bound of its `requires-python`, so its suite runs on the
    promised oldest version; a service of `PYTHON_SERVICES` pins the Python of
    `tools/.python-version`, which its tests and its host use. uv reads the file both from the
    project folder (`cd <project> && uv run`) and with `--project <project>`.
    """
    tools = (REPO / "tools" / ".python-version").read_text(encoding="utf-8").strip()
    tracked = _tracked("sdk/python/pyproject.toml", "plugins/*pyproject.toml")
    projects = [str(Path(p).parent) for p in tracked]
    assert projects, "no Python project"
    pins: dict[str, str] = {}
    for project in projects:
        pin_file = REPO / project / ".python-version"
        assert pin_file.is_file(), f"{project} has no .python-version"
        pin = pin_file.read_text(encoding="utf-8").strip()
        assert re.fullmatch(r"3\.\d+", pin), (project, pin)
        meta = tomllib.loads((REPO / project / "pyproject.toml").read_text(encoding="utf-8"))
        lower = re.fullmatch(r">=(3\.\d+)", meta["project"]["requires-python"])
        assert lower, (project, meta["project"]["requires-python"])
        pins[project] = pin
        want = tools if project in PYTHON_SERVICES else lower.group(1)
        assert pin == want, f"{project}: .python-version {pin}, want {want}"
    assert set(PYTHON_SERVICES) <= set(pins), pins


def test_members_resolve_in_the_workspace_and_are_never_published() -> None:
    root = _pubspec("pubspec.yaml")
    assert root["name"] == "bothy_workspace"
    assert root["publish_to"] == "none"
    members = _tracked("apps/*pubspec.yaml", "packages/*pubspec.yaml")
    assert sorted(f"{m}/pubspec.yaml" for m in root["workspace"]) == sorted(members)
    for pubspec in members:
        data = _pubspec(pubspec)
        assert data["resolution"] == "workspace", pubspec
        assert data["publish_to"] == "none", pubspec
        assert data["version"] == "0.0.0", pubspec
    # One resolution: only the root tracks a lock file.
    assert _tracked("*pubspec.lock") == ["pubspec.lock"]


def test_sonar_reads_the_lcov_of_every_member() -> None:
    text = (REPO / "sonar-project.properties").read_text(encoding="utf-8")
    [line] = [x for x in text.splitlines() if x.startswith("sonar.dart.lcov.reportPaths=")]
    paths = line.split("=", 1)[1].split(",")
    members = _pubspec("pubspec.yaml")["workspace"]
    assert paths == [f"{m}/coverage/lcov.info" for m in members]
    [exclusions] = [x for x in text.splitlines() if x.startswith("sonar.exclusions=")]
    for pattern in ("**/*.g.dart", "**/*.freezed.dart", "**/*.drift.dart", "**/generated/**"):
        assert pattern in exclusions.split("=", 1)[1].split(","), pattern


# The Windows image has no yq, and flutter-action installs it from Chocolatey whenever it reads
# `flutter-version-file`; that feed failed the Windows jobs again and again (HTTP 503, 504 and
# 404 from community.chocolatey.org, then "yq not found"). Every job on a Windows runner reads
# the root pin with this step and hands flutter-action the version, so no Chocolatey call is left.
FLUTTER_PIN_ID = "flutter-pin"
FLUTTER_PIN_VERSION = "${{ steps.flutter-pin.outputs.version }}"
FLUTTER_PIN_RUN = (
    "version=\"$(sed -n -E 's/^  flutter: ([0-9]+\\.[0-9]+\\.[0-9]+)$/\\1/p' pubspec.yaml)\"\n"
    'test -n "$version"\n'
    'echo "version=$version" >> "$GITHUB_OUTPUT"\n'
)


def _windows_flutter_jobs() -> list[tuple[str, str, list[dict[str, Any]]]]:
    found = []
    for workflow in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        for name, job in _jobs(workflow).items():
            runner = f"{job.get('runs-on', '')} {job.get('strategy', '')}".lower()
            steps = job.get("steps") or []
            if "windows" in runner and any(_uses(s, "subosito/flutter-action") for s in steps):
                found.append((workflow.name, name, steps))
    return found


def test_windows_jobs_exist() -> None:
    names = {(w, j) for w, j, _ in _windows_flutter_jobs()}
    assert ("ci.yml", "apps-windows") in names
    assert ("release.yml", "build-windows") in names


@pytest.mark.parametrize(
    ("workflow", "job", "steps"),
    _windows_flutter_jobs(),
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_windows_jobs_install_flutter_without_chocolatey(
    workflow: str, job: str, steps: list[dict[str, Any]]
) -> None:
    flutter = next(i for i, s in enumerate(steps) if _uses(s, "subosito/flutter-action"))
    pin = [i for i, s in enumerate(steps) if s.get("id") == FLUTTER_PIN_ID]
    assert pin, f"{workflow} {job}: no {FLUTTER_PIN_ID} step"
    assert pin[0] < flutter
    assert steps[pin[0]]["run"] == FLUTTER_PIN_RUN
    assert steps[pin[0]]["shell"] == "bash"
    assert "flutter-version-file" not in steps[flutter]["with"]
    assert steps[flutter]["with"]["flutter-version"] == FLUTTER_PIN_VERSION
    assert steps[flutter]["with"]["channel"] == "stable"


def _run_pin(tmp_path: Path, pubspec: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "pubspec.yaml").write_text(pubspec, encoding="utf-8")
    out = tmp_path / "out"
    out.write_text("", encoding="utf-8")
    return subprocess.run(
        ["bash", "-e", "-c", FLUTTER_PIN_RUN],
        cwd=tmp_path,
        env={"GITHUB_OUTPUT": str(out), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )


def test_flutter_pin_step_reads_the_root_pin(tmp_path: Path) -> None:
    root = (REPO / "pubspec.yaml").read_text(encoding="utf-8")
    result = _run_pin(tmp_path, root)
    assert result.returncode == 0, result.stderr
    pin = _pubspec("pubspec.yaml")["environment"]["flutter"]
    assert (tmp_path / "out").read_text(encoding="utf-8") == f"version={pin}\n"


def test_flutter_pin_step_fails_without_a_pin(tmp_path: Path) -> None:
    result = _run_pin(tmp_path, "name: x\nenvironment:\n  sdk: ^3.13.5\n")
    assert result.returncode != 0
    assert (tmp_path / "out").read_text(encoding="utf-8") == ""


# The Swift package binary targets (sentry-cocoa xcframeworks) come from GitHub release downloads.
# Main run 42044761383 (apps (iOS)) failed in both attempts on such a download; SwiftPM hides the
# server error behind "already exists in file system" (its retry after a 5xx moves the second
# body onto the first). The app jobs on the Mac restore the SwiftPM cache before the tests, keyed
# on the workspace lock, so a run without a dependency change downloads nothing.
SWIFTPM_CACHE = "~/Library/Caches/org.swift.swiftpm"


@pytest.mark.parametrize("job", ["apps-macos", "apps-ios", "apps-ios-minimum"])
def test_mac_app_jobs_restore_the_swiftpm_cache(job: str) -> None:
    steps = _steps(job)
    caches = [
        i
        for i, step in enumerate(steps)
        if str(step.get("uses", "")).startswith("actions/cache@")
        and SWIFTPM_CACHE in str(step.get("with", {}).get("path", ""))
    ]
    assert len(caches) == 1, f"{job}: one actions/cache step for {SWIFTPM_CACHE}"
    step = steps[caches[0]]
    assert "hashFiles('pubspec.lock')" in step["with"]["key"]
    assert "restore-keys" not in step["with"]
    platform = next(i for i, s in enumerate(steps) if "apps_platform.py" in str(s.get("run", "")))
    assert caches[0] < platform, f"{job}: the cache is restored before the tests"


def _node_minimum(spec: str) -> tuple[int, int]:
    match = re.fullmatch(r">=\s*(\d+)(?:\.(\d+))?(?:\.\d+)?", spec.strip())
    assert match, f"engines.node {spec!r} is not a plain >= range"
    return int(match.group(1)), int(match.group(2) or 0)


def test_bootstrap_requires_the_highest_node_of_every_package() -> None:
    """bootstrap-ci installs every tracked npm package, so it asks for the highest engines.node."""
    manifests = [
        json.loads((REPO / path).read_text(encoding="utf-8"))
        for path in _tracked("package.json", "*/package.json", "*/*/package.json")
    ]
    highest = max(
        _node_minimum(m["engines"]["node"]) for m in manifests if "node" in m.get("engines", {})
    )
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    recipe = makefile.split("\nbootstrap-ci:", 1)[1].split("\n\n", 1)[0]
    check = re.search(r"process\.exit\(a>(\d+)\|\|\(a===(\d+)&&b>=(\d+)\)\?0:1\)", recipe)
    assert check, "bootstrap-ci has no Node version check"
    above, major, minor = (int(g) for g in check.groups())
    assert above == major == highest[0]
    assert minor == highest[1]
    assert f"Node.js >= {highest[0]}.{highest[1]} is required" in recipe
    for workflow in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        for version in re.findall(r'node-version: "(\d+)"', workflow.read_text(encoding="utf-8")):
            assert int(version) >= highest[0], (
                f"{workflow.name}: node-version {version} is below {highest}"
            )


# ---- Pinned Xcode, named simulators and the minimum platforms (plan row V3-86) -----------------
WORKFLOWS = REPO / ".github" / "workflows"
TOOLCHAIN_DOC = REPO / "docs" / "quality" / "toolchain.md"
RUNTIMES_SECTION = "Supported runtimes and minimum platforms"
XCODE_DIR = re.compile(
    r"/Applications/Xcode_(?P<version>\d+\.\d+(?:\.\d+)?)\.app/Contents/Developer"
)
SIMULATOR_HELPER = REPO / "tools" / "ci" / "ios_simulator.sh"
# The Apple code of the client app: the Xcode projects and configurations of its runners and
# extensions, and the Swift packages it links (ClientKit, the device_key plugin and its core).
APPLE_PACKAGES = (
    "apps/client/ios/ClientKit/Package.swift",
    "packages/device_key/darwin/device_key/Package.swift",
    "packages/device_key/darwin/device_key/DeviceKeyCore/Package.swift",
)


def _macos_jobs() -> list[tuple[str, str, dict[str, Any]]]:
    """Every job of every workflow that runs on a macOS runner, also as one leg of a matrix."""
    found = []
    for workflow in sorted(WORKFLOWS.glob("*.yml")):
        for name, job in _jobs(workflow).items():
            runner = f"{job.get('runs-on', '')} {json.dumps(job.get('strategy', {}))}"
            if "macos" in runner:
                found.append((workflow.name, name, job))
    return found


def _pinned_xcode() -> str:
    """The one Xcode version of the DEVELOPER_DIR of the macOS jobs."""
    versions = set()
    for _, _, job in _macos_jobs():
        match = XCODE_DIR.fullmatch(str((job.get("env") or {}).get("DEVELOPER_DIR", "")))
        if match:
            versions.add(match.group("version"))
    assert len(versions) == 1, f"one Xcode for the repository, found {sorted(versions)}"
    return versions.pop()


def test_the_macos_jobs_are_found() -> None:
    names = {(w, j) for w, j, _ in _macos_jobs()}
    for expected in [
        ("ci.yml", "apps-macos"),
        ("ci.yml", "apps-ios"),
        ("ci.yml", "apps-ios-minimum"),
        ("ci.yml", "mobile-trial-ios"),
        ("release.yml", "build-apple"),
        ("host-platform.yml", "platform"),
        ("e2e-desktop.yml", "build"),
    ]:
        assert expected in names, expected


@pytest.mark.parametrize(
    ("workflow", "job", "spec"), _macos_jobs(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_every_macos_job_selects_the_pinned_xcode(
    workflow: str, job: str, spec: dict[str, Any]
) -> None:
    """The runner image's default Xcode changes with the image; DEVELOPER_DIR names one (V3-86).

    The job-level variable reaches every step, `xcrun` and `xcodebuild` included; no step may
    choose another Xcode.
    """
    developer_dir = str((spec.get("env") or {}).get("DEVELOPER_DIR", ""))
    assert XCODE_DIR.fullmatch(developer_dir), f"{workflow} {job}: no pinned DEVELOPER_DIR"
    assert XCODE_DIR.fullmatch(developer_dir).group("version") == _pinned_xcode()  # type: ignore[union-attr]
    for step in spec.get("steps", []):
        assert "DEVELOPER_DIR" not in (step.get("env") or {}), f"{workflow} {job}: {step}"
        assert "xcode-select -s" not in str(step.get("run", ""))
        assert "xcode-select --switch" not in str(step.get("run", ""))
        assert "setup-xcode" not in str(step.get("uses", ""))


def _simulator(job: str) -> tuple[str, str]:
    env = _jobs()[job].get("env") or {}
    return env.get("IOS_SIMULATOR_DEVICE", ""), env.get("IOS_SIMULATOR_RUNTIME", "")


def _helper_defaults() -> tuple[str, str]:
    text = SIMULATOR_HELPER.read_text(encoding="utf-8")
    device = re.search(r"^device=\$\{IOS_SIMULATOR_DEVICE:-(.+)\}$", text, re.MULTILINE)
    runtime = re.search(r"^runtime=\$\{IOS_SIMULATOR_RUNTIME:-(.+)\}$", text, re.MULTILINE)
    assert device, "tools/ci/ios_simulator.sh has no default device"
    assert runtime, "tools/ci/ios_simulator.sh has no default runtime"
    return device.group(1), runtime.group(1)


def test_the_ios_jobs_name_their_simulator() -> None:
    """apps-ios runs on the named simulator of the pinned Xcode, the helper's default (V3-86)."""
    device, runtime = _simulator("apps-ios")
    assert (device, runtime) == _helper_defaults()
    assert re.fullmatch(r"iPhone [\w ()-]+", device), device
    assert re.fullmatch(r"iOS \d+\.\d+", runtime), runtime
    for _, name, spec in _macos_jobs():
        env = spec.get("env") or {}
        if "IOS_SIMULATOR_DEVICE" in env or "IOS_SIMULATOR_RUNTIME" in env:
            assert name in ("apps-ios", "apps-ios-minimum"), name


def _deployment_targets(setting: str, swift: str, folder: str) -> dict[str, str]:
    found: dict[str, str] = {}
    pattern = re.compile(rf"^\s*{setting} = ([0-9.]+);?\s*$", re.MULTILINE)
    for rel in _tracked(f"{folder}/*.pbxproj", f"{folder}/*.xcconfig"):
        for value in pattern.findall((REPO / rel).read_text(encoding="utf-8")):
            found[f"{rel}: {value}"] = value
    for rel in APPLE_PACKAGES:
        text = (REPO / rel).read_text(encoding="utf-8")
        match = re.search(rf"\.{swift}\((?:\.v(\d+)|\"([0-9.]+)\")\)", text)
        assert match, f"{rel}: no {swift} platform"
        value = match.group(2) or f"{match.group(1)}.0"
        found[f"{rel}: {value}"] = value
    assert len(found) > len(APPLE_PACKAGES), found
    assert len(set(found.values())) == 1, f"{setting} differs: {sorted(found)}"
    return found


def _ios_minimum() -> str:
    return next(
        iter(_deployment_targets("IPHONEOS_DEPLOYMENT_TARGET", "iOS", "apps/client/ios").values())
    )


def _macos_minimum() -> str:
    return next(
        iter(_deployment_targets("MACOSX_DEPLOYMENT_TARGET", "macOS", "apps/client/macos").values())
    )


# The oldest iOS simulator runtime a hosted macOS runner runs without an Apple developer sign-in
# (V3-CI-MANIFESTS/12): iOS 15 refuses hosts after macOS 14.99, the runtimes of iOS 16 and 17
# are behind the sign-in, and iOS 18.5 is the oldest of the macos-15 image.
OLDEST_HOSTED_IOS = "iOS 18.5"


def test_apps_ios_minimum_runs_on_the_oldest_hosted_runtime() -> None:
    """The job selects the oldest runtime a hosted runner runs, then runs its entries."""
    spec = _jobs()["apps-ios-minimum"]
    assert spec["name"] == "apps (iOS minimum)"
    assert spec["runs-on"] == "macos-15"
    assert spec["needs"] == "plan"
    assert spec["permissions"] == {"contents": "read"}
    assert spec["if"] == "contains(format(' {0} ', needs.plan.outputs.jobs), ' apps-ios-minimum ')"
    device, runtime = _simulator("apps-ios-minimum")
    assert runtime == OLDEST_HOSTED_IOS
    assert _ios_minimum() == "15.0", "a new deployment target: check whether a runner runs it"
    assert device
    assert (device, runtime) != _simulator("apps-ios")
    steps = spec["steps"]
    install = next(
        i for i, s in enumerate(steps) if "tools/ci/ios_runtime.py" in str(s.get("run", ""))
    )
    assert steps[install]["run"] == (
        "uv run --project tools --locked --quiet python tools/ci/ios_runtime.py"
        ' --runtime "$IOS_SIMULATOR_RUNTIME" --device "$IOS_SIMULATOR_DEVICE"'
    )
    platform = next(i for i, s in enumerate(steps) if "apps_platform.py" in str(s.get("run", "")))
    assert install < platform
    assert steps[platform]["run"] == (
        "uv run --project tools --locked --quiet python tools/ci/apps_platform.py"
        " --system ios-minimum"
    )


def test_the_built_apps_are_checked_against_the_deployment_targets() -> None:
    """check_min_os.py runs on the macOS build and on the build of the minimum iOS job (V3-86)."""
    tests = json.loads(
        (REPO / "apps" / "client" / "platform-tests.json").read_text(encoding="utf-8")
    )
    for system, platform, minimum in (
        ("macos", "macos", _macos_minimum()),
        ("ios-minimum", "ios", _ios_minimum()),
    ):
        checks = [c for c in tests[system] if "../../tools/ci/check_min_os.py" in c]
        assert len(checks) == 1, system
        [check] = checks
        assert check[check.index("--platform") + 1] == platform
        assert check[check.index("--minimum") + 1] == minimum
        # After the builds: the last command of its system.
        assert tests[system][-1] == check, system


# The packages Xcode builds as a root (a local package of the Runner projects) and those it builds
# only as a dependency (of ClientKit or of Flutter's generated plugin package). Xcode 26.3 passes
# `-suppress-warnings` to a dependency and refuses it next to the flags of `treatAllWarnings`
# ("conflicting options '-warnings-as-errors' and '-suppress-warnings'", CI run 47035550798).
ROOT_PACKAGES = ("apps/client/ios/ClientKit/Package.swift",)
DEPENDENCY_PACKAGES = (
    "packages/device_key/darwin/device_key/Package.swift",
    "packages/device_key/darwin/device_key/DeviceKeyCore/Package.swift",
)
WARNING_FLAGS = ("-warnings-as-errors", "-Wwarning", "DeprecatedDeclaration")


def test_the_swift_packages_treat_warnings_as_errors() -> None:
    """Every target fails on a warning but a deprecation (V3-81), each where Xcode allows it.

    The Xcode projects do this through OTHER_SWIFT_FLAGS (V3-CI-MANIFESTS/7); a root package takes
    its settings from its Package.swift, a package Xcode builds only as a dependency gets the flags
    in its own test scripts instead (V3-CI-MANIFESTS/17).
    """
    assert set(ROOT_PACKAGES) | set(DEPENDENCY_PACKAGES) == set(APPLE_PACKAGES)
    for rel in ROOT_PACKAGES:
        text = (REPO / rel).read_text(encoding="utf-8")
        tools = re.match(r"// swift-tools-version: ?(\d+)\.(\d+)", text)
        assert tools, rel
        assert (int(tools.group(1)), int(tools.group(2))) >= (6, 2), f"{rel}: SE-0480 needs 6.2"
        assert ".treatAllWarnings(as: .error)" in text, rel
        assert '.treatWarning("DeprecatedDeclaration", as: .warning)' in text, rel
        targets = re.findall(r"\.(?:target|testTarget|executableTarget)\(", text)
        settings = text.count("swiftSettings: warningsAsErrors") + len(
            re.findall(r"swiftSettings: \[\s*\.treatAllWarnings\(as: \.error\)", text)
        )
        assert targets, rel
        assert settings == len(targets), f"{rel}: {settings} of {len(targets)} targets"
    for rel in DEPENDENCY_PACKAGES:
        text = (REPO / rel).read_text(encoding="utf-8")
        assert ".treatAllWarnings(" not in text, f"{rel}: Xcode 26.3 refuses it in a dependency"
        assert ".treatWarning(" not in text, f"{rel}: Xcode 26.3 refuses it in a dependency"
        assert "unsafeFlags" not in text, rel
    darwin = REPO / "packages/device_key/darwin"
    core = (darwin / "run_core_tests.sh").read_text(encoding="utf-8")
    assert (
        "set -- -Xswiftc -warnings-as-errors -Xswiftc -Wwarning -Xswiftc DeprecatedDeclaration"
        ' "$@"' in core
    )
    assert core.count('"$@"') == 3, "every swift test call takes the flags"
    sim = (darwin / "run_ios_sim_tests.sh").read_text(encoding="utf-8")
    assert (
        "'OTHER_SWIFT_FLAGS=$(inherited) -warnings-as-errors -Wwarning DeprecatedDeclaration'"
        in sim
    )


_TABLE_ROW = re.compile(r"^\| (?P<name>[^|`]+?) \| `(?P<value>[^`]+)` \|", re.MULTILINE)


def _runtime_table() -> dict[str, str]:
    text = TOOLCHAIN_DOC.read_text(encoding="utf-8")
    assert f"## {RUNTIMES_SECTION}\n" in text
    part = text.split(f"## {RUNTIMES_SECTION}\n", 1)[1].split("\n## ", 1)[0]
    return {m.group("name"): m.group("value") for m in _TABLE_ROW.finditer(part)}


def _one(values: list[str], what: str) -> str:
    assert values, f"no {what}"
    assert len(set(values)) == 1, f"{what} differs: {sorted(set(values))}"
    return values[0]


def _expected_runtimes() -> dict[str, str]:
    text = {w.name: w.read_text(encoding="utf-8") for w in sorted(WORKFLOWS.glob("*.yml"))}
    node = _one([v for t in text.values() for v in re.findall(r'node-version: "(\d+)"', t)], "Node")
    jdk = _one([v for t in text.values() for v in re.findall(r'java-version: "(\d+)"', t)], "JDK")
    gradle = [REPO / p for p in _tracked("apps/*build.gradle.kts", "packages/*build.gradle.kts")]
    min_sdk = _one(
        [v for p in gradle for v in re.findall(r"^\s*minSdk = (\d+)$", p.read_text("utf-8"), re.M)],
        "minSdk",
    )
    levels = sorted(
        int(s["with"]["api-level"])
        for name, spec in _jobs().items()
        if name.startswith("apps-android-")
        for s in spec["steps"]
        if _uses(s, "reactivecircus/android-emulator-runner")
    )
    client = (REPO / "apps/client/ios/ClientKit/Package.swift").read_text(encoding="utf-8")
    modes = re.search(r"swiftLanguageModes: \[\.v(\d+)\]", client)
    assert modes, "ClientKit names no Swift language mode"
    tested_device, tested_runtime = _simulator("apps-ios")
    minimum_device, minimum_runtime = _simulator("apps-ios-minimum")
    return {
        "Xcode": _pinned_xcode(),
        "iOS deployment target": _ios_minimum(),
        "iOS simulator of the tests": f"{tested_device} on {tested_runtime}",
        "iOS simulator of the minimum": f"{minimum_device} on {minimum_runtime}",
        "macOS deployment target": _macos_minimum(),
        "macOS of the tests": _jobs()["apps-macos"]["runs-on"],
        "Android minSdk": min_sdk,
        "Android API levels of the tests": ", ".join(str(level) for level in levels),
        "Node major version": node,
        "JDK major version (Temurin)": jdk,
        "Go": _directive("services/server/go.mod", "toolchain").removeprefix("go"),
        "Flutter": str(_pubspec("pubspec.yaml")["environment"]["flutter"]),
        "Swift language mode of ClientKit": modes.group(1),
    }


def test_the_runtime_table_names_the_pins() -> None:
    """docs/quality/toolchain.md names each supported runtime as the workflows and projects pin it.

    A row that differs from its source, a missing row and a row without a source fail (V3-86).
    """
    assert _runtime_table() == _expected_runtimes()
