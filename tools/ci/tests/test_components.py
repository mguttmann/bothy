# SPDX-License-Identifier: Apache-2.0
"""Tests for the component map (CI path filter and release tag resolution)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import components
import pytest


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # The real-server tests of both SDKs and the live test of the GitHub app build and run
        # the server of this tree (services/server/test/sdkserver, M2-29, M2-30 and M2-49), so a
        # server change runs them too.
        (
            ["services/server/internal/chat/x.go"],
            ["plugins", "sdk-python", "sdk-typescript", "server"],
        ),
        (
            ["services/server/internal/runs/app/patch.go"],
            ["plugins", "sdk-python", "sdk-typescript", "server"],
        ),
        (
            ["services/server/test/sdkserver/sdkserver_test.go"],
            ["plugins", "sdk-python", "sdk-typescript", "server"],
        ),
        (["apps/client/lib/main.dart", "packages/design_system/lib/a.dart"], ["apps"]),
        (["design/tokens/color.json"], ["apps"]),
        # The fake server of the client tests is a member of its own (issue #1639); a change of
        # it runs the Dart gates, which test every member and the apps that use it.
        (["packages/fake_server/lib/src/testing/world.dart"], ["apps"]),
        # The root files of the Dart workspace and its architecture test run the Dart gates
        # (docs/DECISIONS.md D-M4-01-8).
        (["pubspec.yaml"], ["apps"]),
        (["pubspec.lock"], ["apps"]),
        (["analysis_options.yaml"], ["apps"]),
        (["tools/arch-check/rules.yaml"], ["apps"]),
        (["tools/arch-check/arch_check.py", "packages/domain/lib/domain.dart"], ["apps"]),
        (["tools/arch-checker/x.py"], ["all"]),
        (["packages/pubspec.yaml.bak"], ["apps"]),
        (["docs/pubspec.yaml"], []),
        # The Dart tests of packages/bothy_noise read the shared Noise test data of the host
        # service, so a change there runs the Go and the Dart gates (docs/DECISIONS.md D-M2-38-5).
        (["services/host/testdata/noise/recordings/go.json"], ["apps", "server"]),
        (["services/host/internal/noise/noise.go"], ["server"]),
        # The client's note test reads the server's shared fixture of the note texts (#1242).
        (
            ["services/server/internal/runs/domain/testdata/wake_notes.json"],
            ["apps", "plugins", "sdk-python", "sdk-typescript", "server"],
        ),
        # The Hermes adapter imports the SDK from its source tree (M2-33); the agent conformance
        # suite of the server runs the Fake-Agent of the SDK (M2-31).
        (["sdk/python/src/x.py"], ["plugins", "sdk-python", "server"]),
        (["sdk/python/src/bothy_sdk/testing/fake_agent.py"], ["plugins", "sdk-python", "server"]),
        # The Jira app uses the whole SDK project as an editable path source and locks its
        # dependencies (M2-50): a change outside src/ selects the plugins too.
        (["sdk/python/pyproject.toml"], ["plugins", "sdk-python", "server"]),
        (["sdk/python/uv.lock"], ["plugins", "sdk-python", "server"]),
        # The GitHub app links the TypeScript SDK as a local package (M2-49).
        (["sdk/typescript/src/x.ts"], ["plugins", "sdk-typescript"]),
        (["plugins/hermes-adapter/x.py"], ["plugins"]),
        # Shared G5 fixtures of both SDKs (docs/DECISIONS.md M2-23/6).
        (["sdk/testdata/tolerance/unknown_field.json"], ["sdk-python", "sdk-typescript"]),
        (["docs/api/openapi.yaml"], ["apps", "plugins", "sdk-python", "sdk-typescript", "server"]),
        # The server generates its route table and action catalogue from the action catalogue
        # (services/server/api/generate.go); the tests of both read the chapters of the
        # specification (D-CSMQ-7).
        (["docs/spec/actions.yaml"], ["apps", "server"]),
        (["docs/spec/actions.yaml", "docs/spec/05-actions.md"], ["apps", "server"]),
        (["docs/spec/05-actions.md"], ["apps", "server"]),
        (["docs/decisions.d/M2-48.md"], []),
        (["mkdocs.yml"], []),
        # A fragment of the root changelog is read only by fragments-check, which always runs.
        (["changelog.d/AUD-1.md"], []),
        (["changelog.d/AUD-1.md", "docs/spec/05-actions.md"], ["apps", "server"]),
        # The terminal suite of the server starts the Compose stack with its test overlays and
        # the collector configuration, so infra/compose/ and infra/otel/ run the server gates
        # (brief M2-48 Design note 14).
        (
            ["docs/design/palette.md", "infra/compose/compose.yaml", "README.md"],
            ["plugins", "server"],
        ),
        (["docs/design/palette.md", "infra/compose/secrets.yaml", "README.md"], ["server"]),
        (["infra/compose/test/compose.terminal.yaml"], ["server"]),
        (["infra/otel/collector.yaml"], ["server"]),
        # The panel plugin reads the TypeScript tokens, its dashboard and the Grafana pin (M7-25).
        (["design/build/ts/tokens.gen.ts"], ["apps", "plugins"]),
        (["infra/observability/grafana/dashboards/bothy-live.json"], ["plugins"]),
        (["infra/observability/grafana/dashboards/push.json"], []),
        # Chapter 09 is the contract of the adapters; its 17.10 is bound to their evidence.
        (["docs/spec/09-agents.md"], ["apps", "plugins", "sdk-python", "sdk-typescript", "server"]),
        # The guide's check run is a server test; its example belongs to the Python SDK (M2-37).
        (["docs/guides/connect-agent.md"], ["sdk-python", "server"]),
        (["docs/spec/11-extensions.md"], ["apps", "plugins", "sdk-python", "server"]),
        (["sdk/python/examples/guide/agent.py"], ["plugins", "sdk-python", "server"]),
        # The SLI bounds generator and the Sloth files feed generated files of the server and
        # of bothy_viz (brief M6-11); infra/ outside slo/ selects nothing.
        (["tools/observability/sli_bounds.py"], ["apps", "server"]),
        (["infra/observability/slo/api.yaml"], ["apps", "server"]),
        (["infra/observability/prometheus/rules/slo-api.yaml"], []),
        (["Makefile"], ["all"]),
        (["tools/ci/check_runners.py"], ["all"]),
        ([".github/workflows/ci.yml"], ["all"]),
        (["some-new-top-level.toml"], ["all"]),
    ],
)
def test_changed_components(files: list[str], expected: list[str]) -> None:
    assert components.changed(files) == expected


def test_format_for_make() -> None:
    assert components.format_for_make([]) == "none"
    assert components.format_for_make(["all"]) == "all"
    assert components.format_for_make(["server", "apps"]) == "apps server"


def _repo_with_version(tmp_path: Path, rel: str, version: str) -> Path:
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(version + "\n")
    (path.parent / "CHANGELOG.md").write_text(
        f"# Changelog\n\n## [Unreleased]\n\n## [{version}] - 2026-10-15\n\n- Entry.\n"
    )
    return tmp_path


def test_release_rejects_a_missing_changelog_section(tmp_path: Path) -> None:
    repo = _repo_with_version(tmp_path, "services/server/VERSION", "1.4.0")
    changelog = repo / "services/server/CHANGELOG.md"
    changelog.write_text("# Changelog\n\n## [Unreleased]\n\n- Entry.\n\n## [1.4.0-beta.1]\n")
    with pytest.raises(components.ReleaseError, match=r"no section \[1\.4\.0\]"):
        components.release_info("server/v1.4.0", repo)
    changelog.unlink()
    with pytest.raises(components.ReleaseError, match=r"CHANGELOG\.md is missing"):
        components.release_info("server/v1.4.0", repo)


def test_release_resolves_component_tag(tmp_path: Path) -> None:
    repo = _repo_with_version(tmp_path, "services/server/VERSION", "1.4.0")
    info = components.release_info("server/v1.4.0", repo)
    assert info == {
        "component": "server",
        "version": "1.4.0",
        "path": "services/server",
        "gate_components": "server",
        "prerelease": False,
    }


def test_release_resolves_root_tag(tmp_path: Path) -> None:
    repo = _repo_with_version(tmp_path, "VERSION", "0.3.0-rc.1")
    info = components.release_info("v0.3.0-rc.1", repo)
    assert info["component"] == "bothy"
    assert info["gate_components"] == "all"
    assert info["prerelease"] is True


@pytest.mark.parametrize(
    ("tag", "message"),
    [
        ("nope/v1.0.0", "unknown release component"),
        ("server/1.0.0", "not a release tag"),
        ("server/v1.0", "not a release tag"),
        ("server/v1.0.0", "VERSION"),
    ],
)
def test_release_rejects_bad_tags(tmp_path: Path, tag: str, message: str) -> None:
    with pytest.raises(components.ReleaseError, match=message):
        components.release_info(tag, tmp_path)


def test_release_rejects_version_mismatch(tmp_path: Path) -> None:
    repo = _repo_with_version(tmp_path, "services/server/VERSION", "1.3.9")
    with pytest.raises(components.ReleaseError, match=r"1\.3\.9"):
        components.release_info("server/v1.4.0", repo)


def test_cli_changed_from_files(capsys: pytest.CaptureFixture[str]) -> None:
    assert components.main(["changed", "--files", "sdk/python/a.py", "docs/x.md"]) == 0
    assert capsys.readouterr().out.strip() == "plugins sdk-python server"


def test_cli_release_prints_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _repo_with_version(tmp_path, "sdk/python/VERSION", "2.0.0")
    assert components.main(["release", "--repo", str(repo), "--tag", "sdk-python/v2.0.0"]) == 0
    assert json.loads(capsys.readouterr().out)["component"] == "sdk-python"


def test_cli_release_github_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _repo_with_version(tmp_path, "apps/client/VERSION", "1.0.0-beta.2")
    rc = components.main(
        ["release", "--repo", str(repo), "--tag", "client/v1.0.0-beta.2", "--github-output"]
    )
    assert rc == 0
    assert capsys.readouterr().out.splitlines() == [
        "component=client",
        "version=1.0.0-beta.2",
        "path=apps/client",
        "gate_components=apps",
        "prerelease=true",
    ]


def test_cli_release_error_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert components.main(["release", "--repo", str(tmp_path), "--tag", "x/v1.0.0"]) == 1
    assert "unknown release component" in capsys.readouterr().err


# --- server version pinned by the product bundle (docs/spec/18-release.md 2.1) --------------

REPO = Path(__file__).resolve().parents[3]


def _bundle_repo(tmp_path: Path, product: str, lines: str) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "VERSION").write_text(product + "\n")
    env = tmp_path / "infra" / "compose" / ".env.example"
    env.parent.mkdir(parents=True)
    env.write_text(f"# template\nBOTHY_REGISTRY=ghcr.io/OWNER\n{lines}\nBOTHY_ENVIRONMENT=prod\n")
    return tmp_path


@pytest.mark.parametrize(
    ("product", "server"),
    [
        ("1.0.0", "2.0.0"),
        ("1.1.0-beta.1", "2.0.0-beta.1"),
        ("1.1.0-beta.1", "2.0.0"),
        # the template carries the placeholder until the first product release; release-prep
        # and release-build refuse it there
        ("0.0.0", "0.0.0-placeholder"),
    ],
)
def test_pins_accept(tmp_path: Path, product: str, server: str) -> None:
    repo = _bundle_repo(tmp_path, product, f"BOTHY_VERSION={server}")
    assert components.pinned_server_problems(repo) == []


@pytest.mark.parametrize(
    ("product", "lines", "message"),
    [
        ("1.0.0", "BOTHY_VERSION=2.0.0-beta.1", r"stable product 1\.0\.0 pins .*2\.0\.0-beta\.1"),
        ("1.0.0", "BOTHY_VERSION=2.0.0-rc.1", r"2\.0\.0-rc\.1"),
        ("1.0.0", "BOTHY_VERSION=v2.0.0", r"'v2\.0\.0' is not a SemVer version"),
        ("1.0.0", "BOTHY_VERSION=latest", r"'latest' is not a SemVer version"),
        ("1.0.0", "# BOTHY_VERSION=2.0.0", r"exactly one line BOTHY_VERSION=, found 0"),
        ("1.0.0", "BOTHY_VERSION=2.0.0\nBOTHY_VERSION=2.0.1", r"found 2"),
        ("1.0", "BOTHY_VERSION=2.0.0", r"VERSION says '1\.0'"),
        # only a product beta may pin a server pre-release (CHANNEL=beta gives -beta.N)
        ("1.1.0-rc.1", "BOTHY_VERSION=2.0.0-beta.1", r"product 1\.1\.0-rc\.1 is not a beta"),
    ],
)
def test_pins_reject(tmp_path: Path, product: str, lines: str, message: str) -> None:
    repo = _bundle_repo(tmp_path, product, lines)
    problems = components.pinned_server_problems(repo)
    assert len(problems) == 1
    assert re.search(message, problems[0])


def test_pins_need_the_files(tmp_path: Path) -> None:
    problems = components.pinned_server_problems(tmp_path)
    assert any("VERSION is missing" in p for p in problems)
    assert any(".env.example is missing" in p for p in problems)


def test_pins_of_this_repository() -> None:
    """The gate itself: the committed product version and template pass."""
    assert components.pinned_server_problems(REPO) == []


def test_cli_pins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = _bundle_repo(tmp_path / "good", "1.0.0", "BOTHY_VERSION=2.0.0")
    assert components.main(["pins", "--repo", str(good)]) == 0
    bad = _bundle_repo(tmp_path / "bad", "1.0.0", "BOTHY_VERSION=2.0.0-beta.3")
    assert components.main(["pins", "--repo", str(bad)]) == 1
    assert "2.0.0-beta.3" in capsys.readouterr().err


# --- the CI jobs a change needs (ci_plan) ------------------------------------------------

TESTS_SERVER = {"test-server"}
POSTGRES = {"postgres-image-amd64", "postgres-image-arm64"}
DESKTOP = {"apps-macos", "apps-ios", "apps-ios-minimum", "apps-windows"}
ANDROID = {"apps-android-26", "apps-android-36"}
PLATFORM = DESKTOP | ANDROID
CONSOLE = {"console-e2e"}
# The real-server tests of the Python SDK build the server of this tree (M2-29), and so do the
# end-to-end suites of the Python adapters (HERMES-E2E-REAL-SERVER).
# test (SDKs and plugins) leaves the suite of the Hermes adapter to its shards beside it.
SDK = {"test-sdk-plugins", "test-hermes-adapter", "test-adapters-e2e"}
TRIALS = {"desktop-trial-macos", "desktop-trial-windows"}
# The platform trials of the host packages follow the host service and its release steps (M7-23).
HOST_TRIALS = {"host-trial-macos", "host-trial-windows"}
# The phone trials follow the release steps and the files of the phone builds (M7-13).
MOBILE = {"mobile-trial-ios", "mobile-trial-android"}
# The tools tests run in every plan but the lane of the Hermes adapter, which runs only the
# adapter's suite (docs/decisions.d/HERMES-FAST-UPDATE-CI.md).
TOOLS = {"test-tools"}
# Every job a full run starts: the distribution trials only follow their own files (M7-12).
EVERY_JOB = set(components.CONDITIONAL_JOBS) - TRIALS - HOST_TRIALS - MOBILE


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # Server code inside the build context of bothy-postgres runs the image jobs.
        (["services/server/internal/chat/x.go"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        (["services/server/cmd/bothy-backupd/main.go"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        (["services/server/images/bothy-postgres/Dockerfile"], TESTS_SERVER | POSTGRES | SDK),
        (["services/server/images/bothy-postgres/entrypoint.sh"], TESTS_SERVER | POSTGRES | SDK),
        (
            ["services/server/test/postgresimage/postgresimage_test.go"],
            TESTS_SERVER | POSTGRES | SDK,
        ),
        (["services/server/migrations/00099_x.sql"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        (["services/server/go.mod"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        (["services/server/VERSION"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        # The console test runs for the build context of the server image and the Compose
        # stack of the test (M6-03), not for other server or app files.
        (["apps/console/lib/main.dart"], {"test-apps"} | PLATFORM | CONSOLE),
        (["services/server/test/smoke/seed.go"], TESTS_SERVER | CONSOLE | SDK),
        (["services/server/Dockerfile"], TESTS_SERVER | CONSOLE | SDK),
        # infra/compose/ also runs the server tests: the terminal suite starts that stack (M2-48).
        (["infra/compose/test/compose.console-e2e.yaml"], TESTS_SERVER | CONSOLE),
        (["infra/compose/test/compose.console-e2e-grafana.yaml"], TESTS_SERVER | CONSOLE),
        (["tools/console-e2e/console_e2e.py"], EVERY_JOB),
        # Server code outside the build context of bothy-postgres does not run its image jobs.
        (["services/server/api/rest/handler.go"], TESTS_SERVER | CONSOLE | SDK),
        (["services/server/cmd/bothy/main.go"], TESTS_SERVER | CONSOLE | SDK),
        (["services/server/test/appsworld/scenarios_api.go"], TESTS_SERVER | SDK),
        (["services/host/internal/noise/noise.go"], TESTS_SERVER | HOST_TRIALS),
        # The computer use code of the host service runs CU-T24 of test-adapters-e2e (CU-06).
        (
            ["services/host/test/computer_backend/backend.py"],
            TESTS_SERVER | HOST_TRIALS | {"test-adapters-e2e"},
        ),
        (
            ["services/host/cmd/bothy-computer-mcp/main.go"],
            TESTS_SERVER | HOST_TRIALS | {"test-adapters-e2e"},
        ),
        (
            ["services/host/internal/frame/computer.go"],
            TESTS_SERVER | HOST_TRIALS | {"test-adapters-e2e"},
        ),
        (["infra/compose/test/host/Dockerfile"], TESTS_SERVER | {"test-adapters-e2e"}),
        (["docs/spec/actions.yaml"], TESTS_SERVER | {"test-apps"}),
        # Members of the Dart workspace (with their native code) and its root files run the
        # platform jobs; inputs of generated Dart files that are committed under packages/ do not.
        (["apps/client/lib/main.dart"], {"test-apps"} | PLATFORM),
        (["packages/device_key/darwin/Sources/core.swift"], {"test-apps"} | PLATFORM | CONSOLE),
        (["packages/device_key/android/core/src/main/x.kt"], {"test-apps"} | PLATFORM | CONSOLE),
        (["packages/device_key/windows/core/core.cpp"], {"test-apps"} | PLATFORM | CONSOLE),
        (["apps/client/platform-tests.json"], {"test-apps"} | PLATFORM),
        (["pubspec.yaml"], {"test-apps"} | PLATFORM | CONSOLE),
        (["pubspec.lock"], {"test-apps"} | PLATFORM | CONSOLE),
        (["analysis_options.yaml"], {"test-apps"} | CONSOLE),
        (["design/tokens/color.json"], {"test-apps"}),
        (["tools/arch-check/rules.yaml"], {"test-apps"}),
        (
            ["services/host/testdata/noise/recordings/go.json"],
            {"test-apps", "test-server"} | HOST_TRIALS,
        ),
        (["tools/observability/sli_bounds.py"], {"test-apps", "test-server"}),
        # SDKs and plugins.
        (["sdk/python/src/x.py"], SDK | {"test-server"}),
        # sdk/typescript/ is an input of the component plugins too (the GitHub app).
        (["sdk/typescript/src/x.ts"], SDK),
        # The Hermes adapter alone takes its lane (test_the_hermes_adapter_lane below); with any
        # other plugin or SDK file the components decide.
        (["plugins/claude-code-runner/x.py"], SDK),
        (["plugins/hermes-adapter/x.py", "plugins/claude-code-runner/x.py"], SDK),
        # Documentation that no component reads needs no conditional job; test (tools) runs on
        # every change (D-CSMQ-7).
        (["docs/decisions.d/M2-48.md"], set()),
        (["docs/spec/07-permissions.md"], TESTS_SERVER | {"test-apps"}),
        # The terminal suite of the server starts the Compose stack and its collector (M2-48).
        (["README.md", "infra/compose/secrets.yaml"], TESTS_SERVER),
        (["infra/otel/collector.yaml"], TESTS_SERVER),
        # The Grafana pin of the Compose stack is an input of the panel plugin's tests (M7-25).
        (
            ["README.md", "infra/compose/compose.yaml"],
            SDK | TESTS_SERVER | CONSOLE,
        ),
        (
            ["services/server/internal/x.go", "docs/DECISIONS.md"],
            TESTS_SERVER | POSTGRES | CONSOLE | SDK,
        ),
        # Shared inputs run every job: the API contract, the Makefile, tools, workflows, root
        # files outside the component map, and an empty or unknown diff.
        (["docs/api/openapi.yaml"], EVERY_JOB),
        (["Makefile"], EVERY_JOB),
        (["tools/ci/components.py"], EVERY_JOB),
        (["tools/uv.lock"], EVERY_JOB),
        ([".github/workflows/ci.yml"], EVERY_JOB),
        (["sonar-project.properties"], EVERY_JOB),
        (["some-new-top-level.toml"], EVERY_JOB),
        ([], EVERY_JOB),
    ],
)
def test_ci_plan_selects_the_jobs_a_change_needs(files: list[str], expected: set[str]) -> None:
    assert set(components.ci_plan(files=files, public=True).jobs) == expected | TOOLS


def test_ci_plan_keeps_the_components_of_the_map() -> None:
    assert components.ci_plan(files=["services/host/x.go"], public=True).components == ["server"]
    assert components.ci_plan(files=["docs/x.md"], public=True).components == []
    assert components.ci_plan(files=["Makefile"], public=True).components == ["all"]
    assert components.ci_plan(files=[], public=True).components == ["all"]


def test_every_conditional_job_is_triggered_by_a_change_of_its_component() -> None:
    triggered: set[str] = set()
    for example in (
        "services/server/internal/x.go",
        "apps/client/lib/main.dart",
        "sdk/python/src/x.py",
        "tools/distribution/apple.py",
        "infra/host/linux/nfpm.yaml",
        "plugins/hermes-adapter/x.py",
    ):
        triggered |= set(components.ci_plan(files=[example], public=True).jobs)
    assert triggered == set(components.CONDITIONAL_JOBS)


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # The host packages reuse the signing steps of the desktop chain (M7-23).
        (["tools/distribution/apple.py"], TRIALS | MOBILE | HOST_TRIALS),
        (["apps/distribution/distribution.yaml"], {"test-apps"} | PLATFORM | TRIALS | MOBILE),
        (["apps/client/Makefile"], {"test-apps"} | PLATFORM | TRIALS | MOBILE),
        (["apps/client/macos/Runner/AppDelegate.swift"], {"test-apps"} | PLATFORM | TRIALS),
        # The file that names the version the app reports: every trial checks it in its build
        # (AUD-CM01/1).
        (["apps/client/lib/app/branding.dart"], {"test-apps"} | PLATFORM | TRIALS | MOBILE),
        ([".github/workflows/release.yml"], EVERY_JOB | TRIALS | MOBILE | HOST_TRIALS),
        # The phone builds (M7-13): the release steps of iOS and Android, the Gradle build and
        # the Xcode project run the phone trials only.
        (["tools/distribution/android.py"], TRIALS | MOBILE | HOST_TRIALS),
        (["apps/client/android/app/build.gradle.kts"], {"test-apps"} | PLATFORM | MOBILE),
        (["apps/client/ios/Runner.xcodeproj/project.pbxproj"], {"test-apps"} | PLATFORM | MOBILE),
        # The host release steps and package recipes run the host trials and the host tests,
        # which read them, not the desktop trials.
        (["tools/distribution/hostdist.py"], TESTS_SERVER | HOST_TRIALS),
        (["tools/distribution/tests/test_hostdist.py"], HOST_TRIALS),
        (["infra/host/windows/bothy-host.wxs"], TESTS_SERVER | HOST_TRIALS),
        (["services/host/Makefile"], TESTS_SERVER | HOST_TRIALS),
        # A full run for a shared input, and any other app change, leave the trials out.
        (["Makefile"], EVERY_JOB),
        (["apps/client/lib/main.dart"], {"test-apps"} | PLATFORM),
    ],
)
def test_the_distribution_trials_follow_their_files(files: list[str], expected: set[str]) -> None:
    assert set(components.ci_plan(files=files, public=True).jobs) == expected | TOOLS


def test_ci_plan_leaves_android_out_while_the_repository_is_private() -> None:
    private = set(components.ci_plan(files=["apps/client/lib/main.dart"], public=False).jobs)
    assert private == {"test-apps"} | DESKTOP | TOOLS
    assert set(components.ci_plan(files=["Makefile"], public=False).jobs) == EVERY_JOB - ANDROID


@pytest.mark.parametrize(
    ("selected", "expected"),
    [
        # A push to main, a manual run and the release gate of the product: every job.
        ("all", EVERY_JOB),
        # The release gate of one component (release.yml): its jobs.
        ("server", TESTS_SERVER | POSTGRES | CONSOLE),
        ("apps", {"test-apps"} | PLATFORM | CONSOLE),
        ("plugins", SDK),
        ("sdk-python", SDK),
    ],
)
def test_ci_plan_without_a_diff_follows_the_components(selected: str, expected: set[str]) -> None:
    plan = components.ci_plan(selected=selected.split(), public=True)
    assert set(plan.jobs) == expected | TOOLS
    assert plan.components == selected.split()


def test_ci_plan_rejects_an_unknown_component() -> None:
    with pytest.raises(ValueError, match="unknown component 'nope'"):
        components.ci_plan(selected=["nope"], public=True)


def test_ci_plan_needs_exactly_one_source() -> None:
    with pytest.raises(ValueError, match="files or selected"):
        components.ci_plan(public=True)
    with pytest.raises(ValueError, match="files or selected"):
        components.ci_plan(files=[], selected=["all"], public=True)


def test_cli_ci_plan(capsys: pytest.CaptureFixture[str]) -> None:
    files = ["services/host/x.go"]
    assert components.main(["ci-plan", "--files", *files, "--public", "true"]) == 0
    assert (
        capsys.readouterr().out
        == "components=server\njobs=host-trial-macos host-trial-windows test-server test-tools\n"
    )
    assert components.main(["ci-plan", "--files", "docs/x.md", "--public", "false"]) == 0
    assert capsys.readouterr().out == "components=none\njobs=test-tools\n"
    assert components.main(["ci-plan", "--components", "all", "--public", "false"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("components=all\njobs=")
    assert "apps-android-26" not in out


def test_cli_ci_plan_writes_none_when_no_conditional_job_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The value is never empty, so that ci-ok can tell a missing plan from an empty one.
    monkeypatch.setattr(components, "CONDITIONAL_JOBS", ())
    assert components.main(["ci-plan", "--files", "docs/x.md", "--public", "true"]) == 0
    assert capsys.readouterr().out.endswith("jobs=none\n")


def test_cli_ci_plan_from_a_diff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import subprocess

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    identity = ("-c", "user.name=Alex", "-c", "user.email=alex@example.com")
    git("init", "-q", "-b", "main")
    git(*identity, "commit", "-q", "--allow-empty", "-m", "base")
    base = git("rev-parse", "HEAD")
    (tmp_path / "sdk" / "python").mkdir(parents=True)
    (tmp_path / "sdk" / "python" / "x.py").write_text("x = 1\n")
    git("add", ".")
    git(*identity, "commit", "-q", "-m", "x")
    head = git("rev-parse", "HEAD")
    monkeypatch.chdir(tmp_path)
    assert components.main(["ci-plan", "--base", base, "--head", head, "--public", "true"]) == 0
    assert (
        capsys.readouterr().out == "components=plugins sdk-python server\n"
        "jobs=test-adapters-e2e test-hermes-adapter test-sdk-plugins test-server test-tools\n"
    )


def test_component_source_files() -> None:
    assert components.is_component_source("services/server/internal/x.go")
    assert components.is_component_source("packages/device_key/darwin/x.swift")
    assert not components.is_component_source("services/server/go.mod")
    assert not components.is_component_source("tools/ci/components.py")
    assert not components.is_component_source("docs/x.md")


def test_the_tools_tests_run_in_every_plan_but_the_adapter_lane() -> None:
    """Tools tests also cross build component sources (release builds), so every plan lists them;
    they are a conditional job only so that the lane of the Hermes adapter can leave them out."""
    assert "test-tools" in components.CONDITIONAL_JOBS
    assert "test-tools" not in components.COMPONENT_TEST_JOBS


def test_a_renamed_file_counts_with_its_old_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import subprocess

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    identity = ("-c", "user.name=Alex", "-c", "user.email=alex@example.com")
    git("init", "-q", "-b", "main")
    old = tmp_path / "services" / "server" / "internal" / "x.go"
    old.parent.mkdir(parents=True)
    old.write_text("package x\n\nfunc X() int { return 1 }\n")
    git("add", ".")
    git(*identity, "commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    (tmp_path / "services" / "server" / "api").mkdir(parents=True)
    git("mv", "services/server/internal/x.go", "services/server/api/x.go")
    git(*identity, "commit", "-q", "-m", "move")
    head = git("rev-parse", "HEAD")
    monkeypatch.chdir(tmp_path)
    assert components.main(["ci-plan", "--base", base, "--head", head, "--public", "true"]) == 0
    # The image lost a file of its build context, so the image jobs run.
    assert "postgres-image-amd64" in capsys.readouterr().out


# --- tool folders (docs/quality/gates.md, "Jobs a change needs") -----------------------------

ALL_COMPONENTS = ["apps", "plugins", "sdk-python", "sdk-typescript", "server"]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        # Read only by repository-wide gates and the tools tests, which run on every change.
        ("tools/configdoc/planned.yaml", []),
        ("tools/configdoc/configdoc.py", []),
        ("tools/catalog/action_catalog.py", []),
        ("tools/catalog/event_catalog_dart.py", []),
        ("tools/docs/language_check.py", []),
        ("tools/docs/tests/test_config_values.py", []),
        ("tools/doccheck/register_check.py", []),
        ("tools/opscheck/opscheck.py", []),
        ("tools/denylist/generic.rules", []),
        ("tools/scancode/Dockerfile", []),
        ("tools/sonarqube/quality_sync.py", []),
        ("tools/testing/git_fixtures.py", []),
        ("tools/templates/template_gate.py", []),
        ("tools/api-checks/api_checks.py", []),
        ("tools/README.md", []),
        # make api-breaking runs only for the component server.
        ("tools/api-checks/breaking.py", ["server"]),
        # The server test of pgtest reads the image pin of the local SonarQube.
        ("tools/sonarqube/compose.yaml", ["server"]),
        # The token generator writes the committed Dart tokens and icons, like design/.
        ("tools/design-tokens/tokens.py", ["apps", "server"]),
        # The server's designkeys generator and tests read the resolved tokens.
        ("design/build/tokens.resolved.json", ["apps", "server"]),
        ("design/tokens/color.json", ["apps"]),
        ("tools/arch-check/rules.yaml", ["apps"]),
        ("tools/observability/sli_bounds.py", ["apps", "server"]),
        # The server embeds a generated copy of the shipped agent templates (A1-06).
        ("templates/agents/writing-helper/CLAUDE.md", ["server"]),
    ],
)
def test_a_tool_folder_selects_the_components_that_read_it(path: str, expected: list[str]) -> None:
    assert components.changed([path]) == expected


@pytest.mark.parametrize(
    "path",
    [
        "tools/uv.lock",
        "tools/pyproject.toml",
        "tools/conftest.py",
        "tools/.python-version",
        "tools/bin/tools.lock.json",
        "tools/bin/fetch_tools.py",
        "tools/node/package-lock.json",
        "tools/node/package.json",
        "tools/ci/components.py",
        "tools/ci/ci_ok.py",
        "tools/ci/tests/test_components.py",
        "tools/hooks/push_plan.py",
        "tools/hooks/commit_msg.py",
        # A new tool folder is shared until the map assigns it.
        "tools/newtool/x.py",
        "tools/configdocs/x.py",
        "tools/sonarqube",
    ],
)
def test_shared_tool_inputs_still_select_everything(path: str) -> None:
    assert components.changed([path]) == ["all"]
    plan = components.ci_plan(files=[path], public=True)
    assert plan.jobs == sorted(EVERY_JOB)


def _tracked_tool_entries() -> set[str]:
    repo = Path(__file__).resolve().parents[3]
    out = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--", "tools/"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return {line.split("/")[1] for line in out.splitlines() if line.count("/") >= 2}


def test_every_tool_folder_is_assigned_or_shared() -> None:
    """A tool folder the map does not name stays shared; this list makes each choice explicit."""
    assigned = {key.split("/")[1] for key in components.TOOL_COMPONENTS}
    assigned |= {"arch-check", "observability"}
    tracked = _tracked_tool_entries()
    assert tracked - assigned == set(components.SHARED_TOOL_FOLDERS)
    for folder in components.SHARED_TOOL_FOLDERS:
        assert components.changed([f"tools/{folder}/x"]) == ["all"], folder


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # The feature pull request that adds a planned configuration key with server code.
        (
            ["tools/configdoc/planned.yaml", "services/host/internal/x.go"],
            {"test-server"} | HOST_TRIALS,
        ),
        (["tools/configdoc/planned.yaml", "docs/decisions.d/M2-48.md"], set()),
        # The configuration reference is read by the tests of every component (D-CSMQ-7).
        (
            ["tools/configdoc/planned.yaml", "docs/operations/configuration.md"],
            TESTS_SERVER | {"test-apps"} | SDK,
        ),
        (["tools/sonarqube/compose.yaml"], {"test-server"}),
        (["tools/design-tokens/tokens.py"], {"test-apps", "test-server"}),
        (["tools/api-checks/breaking.py"], {"test-server"}),
        (["tools/contract/auth.py"], {"test-server"}),
        (["tools/lint/sql_visibility.yaml"], {"test-server"}),
        (["tools/catalog/action_catalog.py", "tools/uv.lock"], EVERY_JOB),
    ],
)
def test_ci_plan_of_tool_changes(files: list[str], expected: set[str]) -> None:
    assert set(components.ci_plan(files=files, public=True).jobs) == expected | TOOLS


def test_tool_components_name_known_components() -> None:
    for key, owners in components.TOOL_COMPONENTS.items():
        assert key.startswith("tools/"), key
        assert set(owners) <= set(components.GATE_COMPONENTS), key


# --- the two stages of a pull request: fast checks, then the merge queue (CI-SPLIT-MERGE-QUEUE) ---

# One desktop and one mobile platform job for a Dart change in the fast pull request checks: no
# macOS runner, which GitHub has few of; the merge queue runs all five.
SMOKE = {"apps-windows", "apps-android-36"}
SMOKE_PRIVATE = {"apps-windows", "apps-ios"}


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # A change limited to one platform folder runs only that platform (and console-e2e for a
        # folder under packages/, which the console build reads, as in the full plan).
        (["apps/client/windows/runner/flutter_window.cpp"], {"apps-windows"}),
        (["apps/client/macos/Runner/Notifications.swift"], {"apps-macos"}),
        # The macOS job runs the tests of ios/ClientKit, which both apps share.
        (
            ["apps/client/ios/ClientKit/Sources/x.swift"],
            {"apps-ios", "apps-ios-minimum", "apps-macos"},
        ),
        (
            ["packages/device_key/darwin/Sources/core.swift"],
            {"apps-ios", "apps-ios-minimum", "apps-macos"} | CONSOLE,
        ),
        (["packages/device_key/windows/core/core.cpp"], {"apps-windows"} | CONSOLE),
        # The JVM tests of the Android code run in test (apps).
        (["packages/device_key/android/core/src/main/x.kt"], {"test-apps"} | ANDROID | CONSOLE),
        (["apps/client/android/app/src/main/x.kt"], {"test-apps"} | ANDROID),
        (
            [
                "apps/client/windows/runner/flutter_window.cpp",
                "apps/client/macos/Runner/Notifications.swift",
            ],
            {"apps-windows", "apps-macos"},
        ),
        # A file of the trials keeps its trials beside the platform job.
        (["apps/client/windows/CMakeLists.txt"], {"apps-windows"} | TRIALS),
        # A Dart change: the Linux app tests plus one desktop and one mobile platform job.
        (["apps/client/lib/main.dart"], {"test-apps"} | SMOKE),
        (["packages/domain/lib/domain.dart"], {"test-apps"} | SMOKE | CONSOLE),
        (["apps/console/lib/main.dart"], {"test-apps"} | SMOKE | CONSOLE),
        (
            ["apps/client/lib/main.dart", "apps/client/windows/runner/x.cpp"],
            {"test-apps"} | SMOKE,
        ),
        (
            ["apps/client/lib/main.dart", "apps/client/macos/Runner/x.swift"],
            {"test-apps", "apps-macos"} | SMOKE,
        ),
        # Dependencies, the Flutter pin and the list of platform tests reach every platform.
        (["pubspec.lock"], {"test-apps"} | PLATFORM | CONSOLE),
        (["pubspec.yaml"], {"test-apps"} | PLATFORM | CONSOLE),
        (["packages/domain/pubspec.yaml"], {"test-apps"} | PLATFORM | CONSOLE),
        (["apps/client/pubspec.yaml"], {"test-apps"} | PLATFORM),
        (["apps/client/platform-tests.json"], {"test-apps"} | PLATFORM),
        # Other components keep the jobs of their files.
        (["services/server/internal/chat/x.go"], TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        (["sdk/python/src/x.py"], SDK | {"test-server"}),
        (["docs/decisions.d/M2-48.md"], set()),
        (["docs/spec/07-permissions.md"], TESTS_SERVER | {"test-apps"}),
        # A shared input runs every component's tests, but of the platform jobs only the pair.
        (["Makefile"], (EVERY_JOB - PLATFORM) | SMOKE),
        ([".github/workflows/ci.yml"], (EVERY_JOB - PLATFORM) | SMOKE),
        ([], (EVERY_JOB - PLATFORM) | SMOKE),
        (["tools/distribution/apple.py"], TRIALS | MOBILE | HOST_TRIALS),
    ],
)
def test_the_pull_request_stage_runs_the_affected_jobs(
    files: list[str], expected: set[str]
) -> None:
    assert set(components.ci_plan(files=files, public=True, stage="pr").jobs) == expected | TOOLS


def test_the_pull_request_stage_keeps_the_components_of_the_gates() -> None:
    # The gates (lint, codegen) still run for the component of a platform folder.
    plan = components.ci_plan(files=["apps/client/windows/runner/x.cpp"], public=True, stage="pr")
    assert plan.components == ["apps"]
    assert components.ci_plan(files=["Makefile"], public=True, stage="pr").components == ["all"]


def test_the_pull_request_stage_picks_a_mobile_job_without_android() -> None:
    plan = components.ci_plan(files=["apps/client/lib/main.dart"], public=False, stage="pr")
    assert set(plan.jobs) == {"test-apps"} | SMOKE_PRIVATE | TOOLS
    plan = components.ci_plan(files=["packages/device_key/android/x.kt"], public=False, stage="pr")
    assert set(plan.jobs) == {"test-apps", "console-e2e"} | TOOLS


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        # The merge queue runs every job of a push to main for any change ...
        ([], EVERY_JOB),
        (["docs/spec/07-permissions.md"], EVERY_JOB),
        (["apps/client/windows/runner/x.cpp"], EVERY_JOB),
        # ... and the trials the change of a pull request needs, as the full plan does.
        (["apps/client/Makefile"], EVERY_JOB | TRIALS | MOBILE),
        (["services/host/x.go"], EVERY_JOB | HOST_TRIALS),
    ],
)
def test_the_merge_queue_stage_runs_every_job(files: list[str], expected: set[str]) -> None:
    plan = components.ci_plan(files=files, public=True, stage="queue")
    assert set(plan.jobs) == expected
    assert plan.components == ["all"]


def test_the_full_stage_is_the_default() -> None:
    files = ["apps/client/windows/runner/x.cpp"]
    assert components.ci_plan(files=files, public=True).jobs == (
        components.ci_plan(files=files, public=True, stage="full").jobs
    )
    assert (
        set(components.ci_plan(files=files, public=True).jobs) == {"test-apps"} | PLATFORM | TOOLS
    )


def test_ci_plan_rejects_an_unknown_stage_and_a_queue_without_a_diff() -> None:
    with pytest.raises(ValueError, match="unknown stage 'fast'"):
        components.ci_plan(files=[], public=True, stage="fast")
    with pytest.raises(ValueError, match="stage queue needs files"):
        components.ci_plan(selected=["all"], public=True, stage="queue")
    with pytest.raises(ValueError, match="stage pr needs files"):
        components.ci_plan(selected=["all"], public=True, stage="pr")


def test_cli_ci_plan_stage(capsys: pytest.CaptureFixture[str]) -> None:
    files = ["apps/client/windows/runner/x.cpp"]
    assert components.main(["ci-plan", "--files", *files, "--public", "true", "--stage", "pr"]) == 0
    assert capsys.readouterr().out == "components=apps\njobs=apps-windows test-tools\n"
    assert (
        components.main(["ci-plan", "--files", *files, "--public", "true", "--stage", "queue"]) == 0
    )
    out = capsys.readouterr().out
    assert out.startswith("components=all\njobs=")
    assert "apps-macos" in out


def test_cli_ci_plan_stage_needs_a_diff(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        components.main(["ci-plan", "--components", "all", "--public", "true", "--stage", "pr"])
    assert "needs --files" in capsys.readouterr().err


# --- pull requests that change only documentation (CI-SPLIT-MERGE-QUEUE D-CSMQ-7) -------------

# The documentation files a pull request may change without a conditional job: Markdown that no
# build, test or generator of a component reads, the site configuration and root Markdown.
PURE_DOCS = [
    "docs/design/autonomous-runs.md",
    "docs/decisions.d/CI-SPLIT-MERGE-QUEUE.md",
    "docs/briefs/M3-22.md",
    "docs/quality/gates.md",
    "docs/DECISIONS.md",
    "mkdocs.yml",
    "README.md",
]


@pytest.mark.parametrize("files", [[f] for f in PURE_DOCS] + [PURE_DOCS])
@pytest.mark.parametrize("stage", ["full", "pr"])
def test_a_docs_only_pull_request_runs_no_conditional_job(files: list[str], stage: str) -> None:
    # PR #555 changed docs/design/autonomous-runs.md and mkdocs.yml and ran every job, apps (iOS)
    # included; the docs gates and test (tools) run on every change without the plan.
    plan = components.ci_plan(files=files, public=True, stage=stage)
    assert plan == components.CIPlan(components=[], jobs=["test-tools"])


@pytest.mark.parametrize("docs", PURE_DOCS)
@pytest.mark.parametrize(
    "code",
    [
        "services/server/internal/chat/x.go",
        "apps/client/lib/main.dart",
        "Makefile",
        ".github/workflows/ci.yml",
    ],
)
def test_a_mixed_pull_request_keeps_the_plan_of_its_other_files(docs: str, code: str) -> None:
    for stage in ("full", "pr"):
        mixed = components.ci_plan(files=[docs, code], public=True, stage=stage)
        assert mixed == components.ci_plan(files=[code], public=True, stage=stage)


@pytest.mark.parametrize(
    ("doc", "expected"),
    [
        # Inputs of generators: the API contract feeds every client, the action catalogue the
        # server's route table, chapter 01 the term table of packages/l10n (tool/term_table.dart).
        ("docs/api/openapi.yaml", EVERY_JOB),
        ("docs/spec/actions.yaml", TESTS_SERVER | {"test-apps"}),
        ("docs/spec/01-product.md", TESTS_SERVER | {"test-apps"}),
        # Files that the tests of a component read.
        ("docs/spec/07-permissions.md", TESTS_SERVER | {"test-apps"}),
        ("docs/spec/09-agents.md", TESTS_SERVER | {"test-apps"} | SDK),
        ("docs/operations/configuration.md", TESTS_SERVER | {"test-apps"} | SDK),
        ("docs/observability/signals.md", TESTS_SERVER | {"test-apps"}),
        ("docs/quality/accessibility-mobile.md", {"test-apps"}),
        ("docs/PLAN.md", TESTS_SERVER),
    ],
)
def test_a_docs_file_that_a_component_reads_keeps_its_jobs(doc: str, expected: set[str]) -> None:
    assert set(components.ci_plan(files=[doc], public=True).jobs) == expected | TOOLS
    assert components.changed([doc]) != []


def test_a_push_to_main_keeps_the_full_run() -> None:
    plan = components.ci_plan(selected=["all"], public=True)
    assert plan.components == ["all"]
    assert set(plan.jobs) == EVERY_JOB


# --- the lane of the Hermes adapter (docs/decisions.d/HERMES-FAST-UPDATE-CI.md) ----------------

ADAPTER = "plugins/hermes-adapter/src/bothy_hermes_adapter/handler.py"
LANE = components.CIPlan(components=["plugins"], jobs=["test-hermes-adapter"])


@pytest.mark.parametrize(
    "files",
    [
        [ADAPTER],
        ["plugins/hermes-adapter/pyproject.toml", "plugins/hermes-adapter/uv.lock"],
        [ADAPTER, "plugins/hermes-adapter/changelog.d/HERMES-FAST-UPDATE.md"],
        # The adapter's rulings and minors belong to the lane.
        [ADAPTER, "docs/decisions.d/HERMES-FAST-UPDATE.md", "docs/backlog/HERMES-FAST-UPDATE.md"],
        ["docs/decisions.d/HERMES-PIN.md"],
    ],
)
@pytest.mark.parametrize("stage", ["full", "pr"])
@pytest.mark.parametrize("public", [True, False])
def test_the_hermes_adapter_lane(files: list[str], stage: str, public: bool) -> None:
    """A pull request or build branch of only the adapter runs only the adapter's suite: not
    test (SDKs and plugins), not the end-to-end suites, not the tools tests."""
    assert components.ci_plan(files=files, public=public, stage=stage) == LANE


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        # One file outside the lane keeps the plan of today, test (tools) included.
        ("sdk/python/src/x.py", SDK | {"test-server"}),
        ("services/server/internal/chat/x.go", TESTS_SERVER | POSTGRES | CONSOLE | SDK),
        ("docs/spec/09-agents.md", TESTS_SERVER | {"test-apps"} | SDK),
        ("plugins/claude-code-runner/x.py", SDK),
        ("docs/decisions.d/M2-48.md", SDK),
        ("docs/backlog/M2-48.md", SDK),
        ("changelog.d/HERMES-FAST-UPDATE.md", SDK),
        ("Makefile", EVERY_JOB),
    ],
)
def test_a_mixed_change_leaves_the_lane(other: str, expected: set[str]) -> None:
    plan = components.ci_plan(files=[ADAPTER, other], public=True)
    assert set(plan.jobs) == expected | TOOLS
    assert plan == components.ci_plan(files=[other, ADAPTER], public=True)


def test_a_mixed_pull_request_with_a_native_folder_leaves_the_lane() -> None:
    # The fast stage plans the files outside native folders on their own; the adapter file among
    # them must not take the lane for the whole pull request.
    files = [ADAPTER, "apps/client/windows/runner/x.cpp"]
    plan = components.ci_plan(files=files, public=True, stage="pr")
    assert set(plan.jobs) == SDK | {"apps-windows"} | TOOLS
    assert plan.components == ["apps", "plugins"]


def test_the_lane_needs_a_diff() -> None:
    for stage in ("full", "pr"):
        plan = components.ci_plan(files=[], public=True, stage=stage)
        assert {"test-hermes-adapter", "test-sdk-plugins", "test-tools"} <= set(plan.jobs)


@pytest.mark.parametrize("selected", ["all", "plugins"])
def test_a_run_without_a_diff_never_takes_the_lane(selected: str) -> None:
    # A push to main, a manual run, a release (--components) run test (SDKs and plugins) too.
    plan = components.ci_plan(selected=[selected], public=True)
    assert {"test-hermes-adapter", "test-sdk-plugins", "test-tools"} <= set(plan.jobs)


@pytest.mark.parametrize(
    ("selected", "listed"), [("sdk-python", True), ("plugins", True), ("sdk-typescript", False)]
)
def test_the_adapter_suite_follows_the_python_projects(selected: str, listed: bool) -> None:
    # `make test` runs the Python projects for sdk-python and plugins (PY_ON of the Makefile).
    plan = components.ci_plan(selected=[selected], public=True)
    assert ("test-hermes-adapter" in plan.jobs) is listed
    assert "test-sdk-plugins" in plan.jobs


def test_the_merge_queue_never_takes_the_lane() -> None:
    plan = components.ci_plan(files=[ADAPTER], public=True, stage="queue")
    assert plan.components == ["all"]
    assert set(plan.jobs) == EVERY_JOB


def test_cli_ci_plan_of_the_lane(capsys: pytest.CaptureFixture[str]) -> None:
    for stage in ("full", "pr"):
        args = ["ci-plan", "--files", ADAPTER, "--public", "true", "--stage", stage]
        assert components.main(args) == 0
        assert capsys.readouterr().out == "components=plugins\njobs=test-hermes-adapter\n"
    assert components.main(["ci-plan", "--components", "plugins", "--public", "true"]) == 0
    assert capsys.readouterr().out == (
        "components=plugins\n"
        "jobs=test-adapters-e2e test-hermes-adapter test-sdk-plugins test-tools\n"
    )


# What a reference to a file under docs/ looks like in component code: a string that is the
# path (`"docs/spec/01-product.md"`, `'../../docs/quality/x.md'`, `'${dir.path}/docs/spec/$name'`)
# or path segments joined after "docs" (`REPO / "docs" / "spec" / "09-agents.md"`,
# `filepath.Join(root, "docs", "PLAN.md")`). Comment lines only mention files. The scan reads line
# by line: a path split over several lines is not found (D-CSMQ-7).
_DOC_LITERAL = re.compile(
    r"""["'`](?:\$\{[^}]+\}/|\$\w+/|(?:\.\./)+)?docs/([\w.$-]+(?:/[\w.$-]+)*)/?["'`]"""
)
_DOC_JOIN = re.compile(
    r"""["']docs["']\s*[,/)]\s*["']([\w.-]+)["'](?:\s*[,/]\s*["']([\w.-]+)["'])?"""
)
_COMMENT_LINE = re.compile(r"^\s*(?://|#|\*|/\*|<!--|--)")
_BINARY = (".png", ".jpg", ".svg", ".ico", ".ttf", ".otf", ".woff2", ".gz", ".zip", ".jar")
# The component whose tests run the code of a directory; the other owners of a directory (the
# SDKs and plugins own services/server/ because their live tests start the server) do not run
# the server's own tests.
_READER = (
    ("services/", "server"),
    ("infra/", "server"),
    ("sdk/python/", "sdk-python"),
    ("sdk/typescript/", "sdk-typescript"),
    ("plugins/", "plugins"),
    ("apps/", "apps"),
    ("packages/", "apps"),
    ("design/", "apps"),
    # Tool folders whose make target runs only in a job of one component: `make sql-visibility`
    # and `make contract-test` (G7) for the server, `make api-breaking` for the server. The other
    # tool folders run in the jobs of every change (gates, test (tools)) or, like
    # tools/console-e2e, are covered by their tests in test (tools) (D-CSMQ-7).
    ("tools/lint/", "server"),
    ("tools/contract/", "server"),
    ("tools/api-checks/breaking.py", "server"),
)


def _doc_references(repo: Path, tracked: list[str]) -> list[tuple[str, str, str]]:
    """Return (reading file, its component, docs path) of every docs reference in component code."""
    found = []
    for path in tracked:
        reader = next((c for prefix, c in _READER if path.startswith(prefix)), None)
        if reader is None or path.endswith((".md", *_BINARY)):
            continue
        try:
            text = (repo / path).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line in text.splitlines():
            if _COMMENT_LINE.match(line):
                continue
            refs = [m.group(1) for m in _DOC_LITERAL.finditer(line)]
            refs += ["/".join(g for g in m.groups() if g) for m in _DOC_JOIN.finditer(line)]
            found += [(path, reader, "docs/" + ref.rstrip(".")) for ref in refs]
    return found


def test_every_docs_file_that_component_code_reads_selects_that_component() -> None:
    # The real tree: a docs file that a test, build or generator of a component reads must select
    # that component, so that a docs-only pull request never skips a job its diff can break. A
    # reference to a directory (or a path with a variable, `docs/spec/$name`) covers every file
    # in it, a name prefix ending in "-" (`docs/decisions.d/HERMES-`) every file it starts.
    # Strings that name no tracked path (test fixtures like "docs/website") are left out.
    repo = Path(__file__).resolve().parents[3]
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    docs = [f for f in tracked if f.startswith("docs/")]
    missing = set()
    for reader_file, reader, ref in _doc_references(repo, tracked):
        path = ref.split("$")[0].rstrip("/")
        if "$" not in ref and path in docs:
            covered = [path]
        elif ref.endswith("-"):
            covered = [f for f in docs if f.startswith(ref)]
        else:
            covered = [f for f in docs if f.startswith(path + "/")]
        for doc in covered:
            selected = components.changed([doc])
            if reader not in selected and selected != ["all"]:
                missing.add(f"{doc} is read by {reader_file} ({reader})")
    assert not missing, "\n".join(sorted(missing))


def test_the_reference_scan_finds_the_known_readers() -> None:
    # The scan itself: it finds the reads the map above was built from.
    repo = Path(__file__).resolve().parents[3]
    files = [
        "apps/client/test/a11y/phone/routes_checklist_test.dart",
        "services/server/test/agents/registry_test.go",
        "plugins/hermes-adapter/tests/unit/test_pin.py",
        "plugins/hermes-adapter/tests/pin_rules.py",
        "packages/admin_ui/test/admin/access_fake.dart",
        "tools/lint/tests/test_sql_visibility.py",
        "tools/contract/tests/test_live_seed.py",
    ]
    refs = {(f, ref) for f, _, ref in _doc_references(repo, files)}
    assert (
        "apps/client/test/a11y/phone/routes_checklist_test.dart",
        "docs/quality/accessibility-mobile.md",
    ) in refs
    assert ("services/server/test/agents/registry_test.go", "docs/PLAN.md") in refs
    assert ("plugins/hermes-adapter/tests/unit/test_pin.py", "docs/spec/09-agents.md") in refs
    assert ("packages/admin_ui/test/admin/access_fake.dart", "docs/spec/07-permissions.md") in refs
    assert ("plugins/hermes-adapter/tests/pin_rules.py", "docs/decisions.d/HERMES-") in refs
    # Tool folders whose gate runs only in the job of a component are scanned like its code.
    assert ("tools/lint/tests/test_sql_visibility.py", "docs/spec/03-data-model.md") in refs
    assert ("tools/contract/tests/test_live_seed.py", "docs/api/openapi.yaml") in refs
    assert components.changed(["docs/decisions.d/HERMES-MAIN-A8B0.md"]) == ["plugins"]
    assert components.changed(["docs/decisions.d/M2-48.md"]) == []
