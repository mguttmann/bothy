# Gates

`make check` runs all gates in a fixed order and stops at the first failure.
CI runs the same targets: the jobs of section "CI jobs" run `make gates` in parallel parts, job
`denylist` calls `make denylist`, job `sonar` calls `make sonar-scan`; `check` is exactly
`denylist gates sonar` (chapter 23, R-QA-01), the deny list first because it takes seconds,
and inside `gates` commitlint and fragments-check run before the long gates. `make sonar` is `make test` followed by
`make sonar-scan`. In CI the tests run once per run: each test job packs the coverage reports of
its `make test` (every report path of `sonar-project.properties`) into the artifact
`sonar-coverage-<part>`, and job `sonar` waits for the test jobs, unpacks every artifact and only
scans, with the same quality gate and `sonar.qualitygate.wait=true` (on `main` `false`: that
analysis must not block `main`). When a test job fails,
`sonar` is skipped and `ci-ok` fails through that job. ci.yml also runs on every
push to `main`, so SonarQube keeps an analysis of `main` (its overall state and the reference for
new code; on `main` only with the repository variable `SONAR_MAIN_ANALYSIS`, sonarqube-local.md
section 6); a running analysis of `main` is never cancelled by the next merge or by a manual run
of `main`, the newer run waits for it; a push event only comes from this repository's own branch, so fork code never runs
with the secrets (fork pull requests keep the rules of push-discipline.md). Thresholds appear as names; their default values appear only in
chapter 23, section 11.

![Flow from commit to release](pipeline.svg)

## CI jobs

`make gates` runs in seven jobs at the same time, each with every toolchain, the Go, npm, uv and
pub caches and the cache of the pinned binaries (the server tests as a matrix of shards, followed
by `test (server coverage)` with Go alone, the apps and the SDKs and plugins as a matrix of two
parts each), and in
the shards of the Hermes adapter's suite with `test (Hermes adapter coverage)` after them, which
need uv alone; together they run every target of `make gates`
once for the components of the plan, the tests split by component
(`tools/ci/tests/test_ci_parallel_gates.py`). `ci-ok` requires each of them (`tools/ci/ci_ok.py`).

| Job | Make targets | Runs |
|---|---|---|
| `gates` | `fmt-check codegen-check lint typecheck arch register-check migrations-lint sql-visibility flag-check commitlint fragments-check runners-check labels-check release-pins install-options tofu-check templates-check` | always |
| `gates (docs and contracts)` | `docs config-doc-check linkcheck diagrams catalog-check api-lint api-checks api-breaking ops-check signal-check api-clients tokens` | always |
| `gates (security and supply chain)` | `gitleaks semgrep trivy osv licenses`, after `gradle/actions/wrapper-validation` checks every tracked `gradle-wrapper.jar` (a gate of the merge through `ci-ok`: the jobs of the run that call `./gradlew` do not wait for it; the release build with a signing key waits for the whole workflow as its gate stage) | always |
| `test (tools)` | `test coverage` with no component (the Python tools) | always, but in the lane of the Hermes adapter |
| `test (server, shard I of N)` | `test COMPONENTS=server AREAS=none GO_TEST_SHARD=I/N`, one job per shard of a matrix | when the plan needs it |
| `test (server coverage)` | `-o test coverage COMPONENTS=server AREAS=none` on the merged profiles of the shards | when the plan needs it |
| `test (server contract)` | `contract-test COMPONENTS=server AREAS=none`, beside the shards | when the plan needs it |
| `test (apps, client)` | `test coverage COMPONENTS=apps AREAS=none DART_PKGS=apps/client JVM_TEST_MODULES= RUNNER_TESTS=`: the Dart tests of `apps/client` | when the plan needs it |
| `test (apps, others)` | `test coverage COMPONENTS=apps AREAS=none SKIP_PROJECTS=apps/client`: every other member of the Dart workspace, the JVM tests and the tests of the Windows runner code; then `console-web-test`, the console's browser adapter tests in Chrome | when the plan needs it |
| `test (SDKs and plugins, claude-code-runner)` | `test coverage` for the planned `sdk-python`, `sdk-typescript`, `plugins` with `AREAS=none PY_PROJECTS=plugins/claude-code-runner TS_PROJECTS=` | when the plan needs it |
| `test (SDKs and plugins, others)` | the same targets with `SKIP_PROJECTS` naming the Claude Code runner and the Hermes adapter: every other project | when the plan needs it |
| `test (Hermes adapter, shard I of N)` | `test COMPONENTS=plugins AREAS=none PY_PROJECTS=plugins/hermes-adapter TS_PROJECTS= PY_TEST_SHARD=I/N`, one job per shard of a matrix | when the plan needs it |
| `test (Hermes adapter coverage)` | no make target: `tools/ci/py_shards.py merge` combines the coverage of the shards and applies the project's threshold | when the plan needs it |

`AREAS=none` leaves the tools suite to `test (tools)`; only the tools tests that read component
sources (the list `TOOLS_SOURCE_TESTS` of the `Makefile`) run in each test job as well. The
targets of the three `gates` rows above are held equal to the `make` lines of their jobs in
`ci.yml` by `tools/ci/tests/test_ci_parallel_gates.py`.

Toolchain and build branches (plan row V3-82): the make jobs of `ci.yml` install uv, Node, Go,
Flutter, the JDK and the Android SDK, restore the cache of the pinned binaries and run `make
bootstrap-ci` through one local composite action, `.github/actions/toolchain` (inputs `jvm`,
`gradle-cache`, `binaries-cache`, `pub-get`); the guard tests read its steps in place of the job's
(`tools/ci/workflow_steps.py`), and `make runners-check` checks its pins like a workflow's.
`build-verify.yml` has no jobs of its own besides its sum: it calls `ci.yml` with
`build-verify: true`, as `release.yml` calls it for a tag, so a build branch runs the same jobs
with the same limits; in that mode the plan measures from the build base, the deny list runs with
the generic rules and `sonar` is skipped (no secrets).

Disk space: every Linux job of `ci.yml` (also run by `build-verify.yml`) except the short ones that only
plan, scan or report runs `tools/ci/free_disk.sh` right after checkout. The ubuntu runner image
ships toolchains that no job uses, and with them the disk ran full on main ("No space left on
device" in `gates`, `test (tools)` and `console-e2e`, FIX-main-red-2026-10-31). The script
removes .NET, GHC, Swift, Boost, the CodeQL bundles of the tool cache and every Docker image,
and the Android SDK unless the job installs a JDK, the Android SDK, Flutter or an emulator
(`--keep-android`); it prints the free space before and after. A new Linux job either runs it
or is listed as short in `tools/ci/tests/test_free_disk.py`.

Gradle downloads: Maven Central refused downloads with HTTP 429 in `test (apps)` and
`mobile trial (Android)`. Every job that runs Gradle (`test (apps)`, `mobile trial (Android)`,
`apps (Android API 26)`, `apps (Android API 36)` in `ci.yml`, and the
Android job of `e2e-mobile.yml`) restores `~/.gradle/caches/modules-2` and
`~/.gradle/wrapper/dists` with `actions/cache` right after the JDK, keyed on the job, the Gradle
build scripts, the Gradle lock files, the wrapper properties under `apps/*/android/` and
`packages/*/android/`, and the root `pubspec.lock` (the Flutter plugins add Android
dependencies). The key names the job because a key shared by all of them is saved by the first
job to finish, which resolves only part of the dependencies. A job saves its cache only when it
passes, and a run without a change of those files downloads nothing from Maven. The release
build restores no cache (cache poisoning) and relies on the retries alone. Every Gradle build
sets in its `gradle.properties` that a repository request failing with 408, 429 or a 5xx is
tried six times, waiting 2, 4, 8, 16 and 32 seconds (Gradle's default: three tries, 1 and 2
seconds), through the system properties `org.gradle.internal.repository.max.tentatives` and
`org.gradle.internal.repository.initial.backoff`. They are internal to Gradle, read from the
classes of the pinned Gradle 9.3.1 (`ErrorHandlingModuleComponentRepository`,
`NetworkingIssueVerifier`), so `tools/ci/tests/test_gradle_downloads.py` fails on a new wrapper
version until they are checked again; the same test holds the jobs, the paths and the key.
A cold cache still downloads everything, and Gradle stops at a 429 of Maven Central even when
a later repository has the module (`apps (Android API 26)` and `apps (Android API 36)` failed
that way in the first runs of this change, in the Flutter Gradle plugin and in the `buildscript`
of the plugin `patrol`). So each of these jobs also installs
`tools/ci/gradle/maven-central-mirror.init.gradle` into `~/.gradle/init.d/` after its cache step:
in every build of the build tree, every Maven Central repository (in the settings, a
`buildscript` block or a project) is pointed at Google's public mirror of Maven Central
(`maven-central.storage-download.googleapis.com`), and the plugin repositories get the mirror in
front before the settings script runs (the Plugin Portal sends Maven Central modules to Maven
Central; a build that declares no plugin repository keeps the Portal behind the mirror). No
repository is added to a project, so a build that refuses project repositories is unaffected.
The mirror serves the same files (the same SHA-1 checked for the module that failed), and the
lock files pin the versions. The release build does not use the mirror.

The Go tests run in shards at the same time (`tools/ci/go_shards.py`): every package of
`go list ./...` in every Go module is assigned to exactly one shard, balanced by the package
durations in `tools/ci/go_test_timings.json` (a package without a duration weighs the median),
and each shard runs `go test` with the flags of the single run for its packages only. A package
of `SPLITS` in `go_shards.py` (`internal/wire` and `test/agents` in four, `test/terminal` in three) runs in parts instead, each in one shard: its
top-level tests go into groups of about equal measured duration (`<package>#<test>` in the
timings), part J < K runs `-run '^(group J)$'` and the last part `-skip` with the other groups,
so every top-level test runs in exactly one part; in the shard split a part weighs its own
measured duration (`<package>@<J>/<K>`). Two parts of one package share a shard only when there are fewer
shards than parts (PL/55): a part goes to the least loaded of the shards with the fewest parts
of its package. The plan
lists `test-server` for all shards together; the result of the matrix fails when any shard
fails. `test (server coverage)` merges the profiles as one `go test ./...` writes them (one mode
line, then the blocks of every test binary; the same coverage, with fewer repeated count-0
copies), after checking that every shard ran, every package or part ran in exactly
one shard and the filters of the parts run each top-level test once, and runs the coverage threshold on the merged profile; `ci-ok`
requires the shards, `test (server coverage)` and `test (server contract)` (`FOLLOWS` in `tools/ci/ci_ok.py`). To refresh the durations, run
`tools/ci/go_shards.py timings` on the logs of the shards. A shard that runs an e2e package of
the terminal suite (`test/terminal/e2e/...`) first builds the server and host images of the
suite once (`PREBUILD`, `test/terminal/cmd/termsuite-images`), so the builds in their TestMain
are cache hits instead of five to ten minutes each inside the tests.

Time budget (PL/39): in the CI shards of `make test` (`flakes.py go --budget`) a Go test binary (a package, a part of a split package, a rerun)
that runs longer than half of its `-timeout` (`quality.test.go_timeout`) fails with its name and
time (`tools/ci/flakes.py`), so a package that creeps towards its timeout shows up as such and
not as a killed binary that names whichever test ran last. The remedy: split it (`SPLITS`), make
it faster, or refresh the durations when its shard was overloaded.

The suite of the Hermes adapter runs in shards too (`tools/ci/py_shards.py`,
docs/decisions.d/CI-TEST-SHARDS.md): every test file below `plugins/hermes-adapter/tests` is in
exactly one shard, balanced by the durations in `tools/ci/py_test_timings.json`. The files are
found on disk, so a new one runs without an entry anywhere (it weighs the median until the
durations are refreshed). Each shard provisions a pinned Hermes of its own, and the fixture
`world` checks at the end of every session that no test changed it, as `test_zz_integrity.py`
does. A shard runs pytest without the coverage threshold. `test (Hermes adapter coverage)` checks
that every shard ran and every test file ran in exactly one, combines the coverage data, applies
`fail_under` of the project and writes the report for `sonar`. The plan lists
`test-hermes-adapter` for all of them together (`FOLLOWS` in `tools/ci/ci_ok.py`), and one red or
cancelled shard makes `ci-ok` red. Locally `make test` runs the suite in one run, and
`make test COMPONENTS=plugins AREAS=none PY_PROJECTS=plugins/hermes-adapter TS_PROJECTS= PY_TEST_SHARD=1/3`
one shard. To refresh the durations, run `tools/ci/py_shards.py timings` on the `junit.xml` files
in the artifacts `py-shard-<I>` of a run.

`test (apps)` runs in two parts, `client` and `others` (docs/decisions.d/CI-APPS-SPLIT.md). Each
member of the Dart workspace runs whole in one part, so its coverage threshold reads the same
report as in one run and nothing is merged. `others` leaves out only `apps/client`, so a new member
runs there without an entry; `tools/ci/tests/test_ci_parallel_gates.py` compares both parts with
`make test coverage`.

`apps (iOS)` runs in two parts of the `ios` entries of the `platform-tests.json` files
(`apps_platform.py --system ios --part <part>`): `share` runs the entries that `IOS_PARTS` names
(the device tests of sharing and the simulator tests of `device_key`), `others` every entry that no
part names. Both resolve and check the Swift package lock. `tools/ci/tests/test_apps_platform_parts.py`
fails when an entry runs in no part or in two. `apps (macOS)` and `apps (Windows)` stay one job:
most integration tests share one app build in `integration_test/desktop_suite_test.dart`.
GitHub runs five macOS jobs at once; a pull request with the full plan starts four of `ci.yml`
and the Swift entry of `codeql.yml`, and a change of the release steps adds its trials.

## Jobs a change needs

One plan decides which jobs a change needs: `tools/ci/components.py ci-plan`, the component map
that the gates (`COMPONENTS`) and the pre-push plan (`tools/hooks/push_plan.py`) use. The job
`plan` of `ci.yml` (also for a build branch) runs it and writes `components` and `jobs`; each
conditional job runs exactly when `jobs` lists its id, and no other condition skips it
(`tools/ci/tests/test_ci_ok.py`). On a push to `main` and after an edit of title or body, `jobs`
is the plan without the jobs of section "Jobs already proven". The other jobs (`plan`, the three `gates` jobs, the deny list,
`sonar`, `ci-ok`) run on every change. `test (tools)` is a conditional job that every plan lists
but the lane of the Hermes adapter (below): the tools tests read workflows, the Makefile, docs and
manifests, and some build component sources for other platforms (the release builds of server and
host service).

The lane of the Hermes adapter (docs/decisions.d/HERMES-FAST-UPDATE-CI.md): when every file of a
non-empty diff is under `plugins/hermes-adapter/` or is a Hermes ruling or minor
(`docs/decisions.d/HERMES-*`, `docs/backlog/HERMES-*`), the plan of a pull request (stages `full`
and `pr`) and of a build branch has the component `plugins` and the one conditional job id
`test-hermes-adapter`: the shards of the adapter's suite with their coverage for `sonar`, and the tools tests that
read component sources (`TOOLS_SOURCE_TESTS` of the `Makefile`). It runs no other test job: not
`test (SDKs and plugins)`, `test (adapters end to end)` or `test (tools)`. The gates, the deny list,
`sonar` and `ci-ok` run as on every change. One file outside the lane, an empty diff, the merge
queue, a push to `main`, a manual run and a release keep the plans below, which list
`test-hermes-adapter` beside `test (SDKs and plugins)` (`HERMES_ADAPTER_LANE` in
`tools/ci/components.py`).

| Jobs | Run when the change touches |
|---|---|
| `test (server)` (all shards, `test (server coverage)` and `test (server contract)`), `test (apps)` and `test (SDKs and plugins)` (both parts of each) | their component in the component map (`server`; `apps`; `sdk-python`, `sdk-typescript` or `plugins`) |
| `test (Hermes adapter)` (all shards and `test (Hermes adapter coverage)`) | the component `sdk-python` or `plugins`; the lane above |
| `apps (macOS)`, `apps (iOS)` (both parts), `apps (iOS minimum)`, `apps (Windows)`, `apps (Android API 26)`, `apps (Android API 36)` | `apps/`, `packages/` (with the native code of the members), the root `pubspec.yaml` (Flutter pin) or `pubspec.lock`; the Android jobs only in the public phase. Other inputs of the component `apps` (`design/`, the SLO generator, `analysis_options.yaml`, `tools/arch-check/`) feed the Dart gates and committed generated files under `packages/`, which `test (apps)` checks |
| `postgres-image (amd64)`, `postgres-image (arm64)` | what `bothy-postgres` is built and tested from: `services/server/images/bothy-postgres/`, `internal/`, `cmd/bothy-backupd/`, `migrations/`, `migrations.sha256`, `test/postgresimage/`, `go.mod`, `go.sum`, `VERSION` and `.golangci.yml` under `services/server/` |
| `desktop trial (macOS)`, `desktop trial (Windows)` | the release steps of the desktop app (brief M7-12): `apps/distribution/`, `tools/distribution/` (but `hostdist.py` and its test), `apps/client/Makefile`, `.github/workflows/release.yml`, the branding tool and example, `apps/client/lib/app/branding.dart` (the version the app reports, which the trials check in the built app), and the runner files they package or sign (`DISTRIBUTION_FILES` in `tools/ci/components.py`); never for a shared input alone and never on `main`, because each builds the app twice on its own runner (docs/decisions.d/M7-12.md) |
| `mobile trial (iOS)`, `mobile trial (Android)` | the release steps of the phone apps (brief M7-13): `apps/distribution/`, `tools/distribution/` (but `hostdist.py` and its test) and the files that shape the phone builds (`MOBILE_TRIAL_FILES` in `tools/ci/components.py`: `apps/client/Makefile`, the Gradle build file of the app, the Xcode project, the branding tool, example and `branding.dart`, `.github/workflows/release.yml`); never for a shared input alone and never on `main`: the unsigned iOS archive of a test publisher with its structure and entitlements checked, and the Android App Bundle signed with a throwaway upload key and verified (docs/decisions.d/M7-13.md) |
| `host trial (macOS)`, `host trial (Windows)` | the host service and its release steps (brief M7-23): `services/host/`, `infra/host/`, `tools/distribution/` and `.github/workflows/release.yml` (`HOST_TRIAL_JOBS` in `tools/ci/components.py`); never for a shared input alone and never on `main`, because each builds, signs and installs the package on its own runner (docs/decisions.d/M7-23.md) |
| `test (adapters end to end)` | the component `sdk-python` or `plugins` (both own `services/server/`, so a server change runs it): `make adapters-e2e`, the end-to-end suites of the Hermes adapter and the Claude Code runner against the server of this tree (pytest marker `e2e`, left out of `make test`; docs/decisions.d/HERMES-E2E-REAL-SERVER.md), then `make runner-real-cli`, level one of the real-CLI suite (contract checks and background sessions of the Claude Code CLI version the runner runs with against the local stand-in for the API), free and CI only (docs/decisions.d/FIX-RUNNER-BG-NO-PROMPT.md), then `make computer-e2e` (CU-T24); a change of the computer use code of the host service, of `bothy-computer-mcp`, of the Linux test backend or of the test host image also selects the job (`COMPUTER_E2E_PREFIXES` in `tools/ci/components.py`, CU-06) |
| `console-e2e` | the build context of the server image (`services/server/Dockerfile.dockerignore`: `api/`, `cmd/`, `internal/`, `migrations/`, `test/smoke/`, `go.mod`, `go.sum`, `VERSION` and the Dockerfile under `services/server/`; `apps/console/`, `packages/`, the root `pubspec.yaml`, `pubspec.lock` and `analysis_options.yaml`) or the Compose stack of the test (`infra/compose/compose.yaml`, `compose.smoke.yaml`, `compose.console-e2e.yaml`, `smoke.env`, `console-e2e.env` and `console-e2e/` under `infra/compose/test/`) |

Every job but the desktop, phone and host trials runs on a push to `main` (but the platform jobs
of section "Jobs already proven"), on a manual run, for an empty
diff and when a shared input changes. The trials run only in a pull request or merge group whose
diff touches their files; the plan of a release tag leaves them out too, so the proof of the
release steps is as old as the last change of these files (plan row V3-42). A shared
input is every path the component map does not know (among them the `Makefile`, `.github/`, the
root configuration files but `mkdocs.yml`, and the shared parts of `tools/`) and the API contract `docs/api/`.

Under `tools/` the self-contained tool folders are components of the map
(`TOOL_COMPONENTS` in `tools/ci/components.py`): a change runs the conditional jobs of the
components that read the tool, and the repository-wide gates and `test (tools)` as on every
change. Most tools (`catalog`, `configdoc`, `denylist`, `doccheck`, `docs`, `opscheck`,
`scancode`, `sonarqube`, `templates`, `testing`, `api-checks`, `tools/README.md`) are read only by
repository-wide gates and the tools tests, so they need no conditional job. Some files select a
component: `tools/api-checks/breaking.py` (`make api-breaking` runs for `server`),
`tools/sonarqube/compose.yaml` (a test of the server reads its image pin),
`tools/contract/` (`make contract-test` runs G7 in the job `test (server contract)`), `tools/lint/`
(`make sql-visibility` checks the queries of the server module) and
`tools/design-tokens/` (`apps` like `design/`, and `server`, whose designkeys generator and tests
read `design/build/tokens.resolved.json`, which also selects `server`). Shared stay the folders every gate depends on
(`SHARED_TOOL_FOLDERS`: `tools/bin/`, `tools/ci/` with the component map, `tools/hooks/`,
`tools/node/` with its lock file), the root files of the tools project (`pyproject.toml`,
`uv.lock`, `conftest.py`) and any tool folder the map does not name yet. A release (`release.yml` calls `ci.yml`)
runs the jobs of the components of its tag. Documentation (`docs/` outside `docs/api/`, `infra/`,
the root Markdown files, the fragments of the root changelog `changelog.d/`, `LICENSE`, `NOTICE`,
the site configuration `mkdocs.yml`) needs no
conditional job, except the files the map assigns to a component (for example `docs/spec/actions.yaml` to `server` and `apps`, `templates/agents/` to `server`, whose embedded copy codegen-check holds equal (A1-06), and `infra/compose/` and `infra/otel/` to `server`, whose terminal suite starts that stack, M2-48).
A file under `docs/` that a test, build or generator of a component reads selects that component
(docs/decisions.d/CI-SPLIT-MERGE-QUEUE.md D-CSMQ-7): `docs/spec/` selects `server` and `apps`,
`docs/operations/` selects `server`, the Hermes decision files `docs/decisions.d/HERMES-*.md` select `plugins` (the pin tests of the Hermes adapter read their rulings), and single files such as `docs/operations/configuration.md`
(every component), `docs/observability/signals.md`, `docs/PLAN.md` and
`docs/quality/accessibility-mobile.md` select their readers. `tools/ci/tests/test_components.py`
scans the code of every component, and the tool folders whose target runs only in the job of
one component (`tools/lint/`, `tools/contract/`, `tools/api-checks/breaking.py`), for the docs
paths it names and fails while one does not select its reader. A pull request of only other documentation (other decisions, briefs, design notes,
architecture, this file) runs no conditional job but `test (tools)`: no component test, platform,
image or end-to-end job, only the jobs of every change. The plan reads the diff
without rename detection, so a moved file counts for its old and its new path. A build branch
(`build-verify.yml`, which calls `ci.yml` with `build-verify: true`) measures from the merge base with `build-base/<ticket>` when the build team
pushed that ref before it (the integration head the ticket branch was built on), else from the
merge base with `main`; without either merge base it runs every job (`tools/ci/build_base.py`;
push-discipline.md, "Build branches").

A skip never hides a failure: `ci-ok` is the last job of its run, needs every other job and runs
with `always()`, and `tools/ci/ci_ok.py needs` checks the results of its `needs` against the plan
of the run; `build-verify-ok` passes only when the call of `ci.yml`, whose `ci-ok` decides, passed. A skipped conditional job passes only when the plan did not
list it or an earlier run proves it (next section); a job that ran must pass, listed or not; a missing, empty or unknown plan fails
(docs/DECISIONS.md PL/14, PL/15). `sonar` and the deny-list pair keep their own rules: `sonar` is skipped without
the secrets and after a failed or cancelled test job, which fails `ci-ok` through that job. In a
pull request with the secrets (the plan's `private_checks`), `ci-ok` accepts a skipped `sonar` only
after such a failed or cancelled job (`SONAR_EXPECTED` of the job `ci-ok`), so a wrong condition of
the job `sonar` cannot drop the scan unnoticed.

A new commit of a pull request cancels the run of the older commit, and so does an edit of title or
body, which starts a new run (the `concurrency` group of `ci.yml` per pull request); a newer push
to a build branch cancels its older `build-verify` run. `ci.yml` cancels no other run in
progress: a push and a manual run of the same branch share one group and wait for the run before
them (`tools/ci/tests/test_ci_ok.py` evaluates the group and `cancel-in-progress` per event).

## Jobs already proven

Two kinds of runs would repeat jobs on a git tree that a pull request run has just tested: a push
to `main` (squash merge, `main` did not move in between) and an edit of title or body. The step
`proof` of the job `plan` (`tools/ci/ci_proof.py`, tests `tools/ci/tests/test_ci_proof.py`,
docs/decisions.d/CI-PROVEN-TREE.md) takes such jobs out of the plan:

| Run | Left out when proven | Always runs |
|---|---|---|
| push to `main` | the platform jobs: `apps (macOS)`, `apps (iOS)` (both parts), `apps (iOS minimum)`, `apps (Windows)`, `apps (Android API 26)`, `apps (Android API 36)` | every other job, among them the tests whose coverage the analysis of `main` reads |
| pull request event `edited` | every conditional job and `sonar`; when `sonar` has to scan, the test jobs that write its coverage reports run | the three `gates` jobs (commitlint reads title and body, `api-breaking` the labels) and the deny list |

A job is proven when all of this holds, else it runs:

* a run of `ci.yml` for the event `pull_request`, with the same head commit and head branch, in
  this repository and not from a fork, is finished and successful;
* every job of that id (each part of a matrix and the jobs that follow it) passed in that run, at
  most `MAX_AGE` (`ci_proof.py`) ago; a job that run left out is not proven by it;
* the merge commit that run checked out has the same tree as the commit of this run. The name of
  the job `plan` holds that commit (`plan (<commit>)`);
* no later execution of the job on that head (also in a rerun of an older run) failed, was
  cancelled after its start or still runs;
* on `main`, GitHub recorded the pushed commit as the merge commit of that pull request;
* no pull request of that branch ever had another base than `main`.

An API error, an answer that is not understood and a time out give the full plan. The summary of
the run names the reason. `ci-ok` accepts the skip only with the page of the run that proves the
job (`CI_PROVEN`) and lists both in its summary.

An edit cancels a run in progress, as a new commit does. A cancelled run proves nothing: the
run of the edit is a full one, unless another finished green run passed the jobs as above. "Re-run all jobs" of any run and a manual run
(`workflow_dispatch`) on `main` always run the full plan.

Not covered: a merge after `main` moved, and a job the plan of the pull request left out (a change
of only the server runs no platform job, so the push to `main` runs all of them).

## How a pull request lands

`ci.yml` has two stages (docs/decisions.d/CI-SPLIT-MERGE-QUEUE.md). They are switched on together
with the merge queue of `main`: the repository variable `BOTHY_MERGE_QUEUE` is `true` exactly while
the ruleset "main merge queue" exists (`tools/ci/merge_queue.py apply` sets both, the ruleset
first; `disable` takes the variable back first). Without it a pull request runs the full plan of
its diff as described above (a pull request of only documentation runs no conditional job but
`test (tools)`, D-CSMQ-7; the Hermes adapter's own rulings and backlog count as the adapter, so
they run `test (Hermes adapter)`, D-HERMES-FAST-UPDATE-CI), and a maintainer squashes it by hand.

1. **Pull request CI, the fast stage.** The plan runs `ci-plan --stage pr`: `gates`,
   `gates (docs and contracts)`, `gates (security and supply chain)`, `test (tools)` (but in the
   lane of the Hermes adapter) and the deny list run always, the gates for the components of the
   diff; the component tests,
   `postgres-image`, `console-e2e` and the trials as in the table above. Only the platform jobs
   are narrowed (`NATIVE_FOLDER_JOBS`, `ALL_PLATFORM_FILES` and `SMOKE_*` in
   `tools/ci/components.py`):

   | The change touches | Platform jobs in the pull request |
   |---|---|
   | only a native folder of a member (`apps/<m>/<folder>/`, `packages/<m>/<folder>/`) | `windows/`: `apps (Windows)`; `macos/`: `apps (macOS)`; `ios/` and `darwin/`: `apps (iOS)`, `apps (iOS minimum)` and `apps (macOS)`; `android/`: both Android jobs and `test (apps)` (the JVM tests); no other job of the component `apps`, but `console-e2e` for a folder under `packages/` or `apps/console/` |
   | other files of the Dart workspace, or a shared input | `apps (Windows)` and `apps (Android API 36)` (`apps (iOS)` while the repository is private): one desktop and one mobile job, on a macOS runner only while the repository is private |
   | the root `pubspec.yaml` or `pubspec.lock`, the `pubspec.yaml` or `platform-tests.json` of a member | all six, because dependencies and the Flutter pin reach every native build |

2. **Queue.** When `ci-ok` is green, `gh pr merge --squash --auto` (or "Merge when ready")
   adds the pull request to the queue. GitHub builds a merge group commit of `main` and the
   queued pull requests and sends `merge_group`; the plan runs `ci-plan --stage queue`: every
   job of a push to `main`, plus the trials the diff of the group needs, with the base of the
   group as base of the flake and advisory checks (`FLAKE_BASE`, `OSV_BASE`). `sonar` does not
   run there; the scan of the pull request is the quality gate of its new code. The ruleset
   (`tools/ci/merge_queue.py ruleset`, values in `QUEUE_PARAMETERS`): squash, up to five pull
   requests per group (`max_entries_to_merge`), no minimum (`min_entries_to_merge`), two groups
   built at a time (`max_entries_to_build`; each holds four macOS jobs), only the head of a group
   needs a green `ci-ok` (`grouping_strategy` `HEADGREEN`, one full run per batch), and a check
   that has not reported after 360 minutes (`check_response_timeout_minutes`) fails the group. When the run of a group fails, GitHub removes the pull request at its head
   from the queue and rebuilds the groups behind it without that pull request; the group in
   front of it, built at the same time with the earlier pull requests alone, can still land.
3. **Main.** The queue squashes the group into `main`; the push runs the full suite once more
   (a merge group run is no proof for "Jobs already proven"; the run the maintainers read, section "Red runs"), and
   `denylist-main.yml`.

`ci-ok` stays the only required check (branch protection of `main`) and applies to both events:
the pull request's run and the merge group's run each end with their own `ci-ok`. GitHub offers
merge queues only to repositories owned by an organization (docs/DECISIONS-PLANNING.md D-W-34);
`merge_queue.py apply` refuses a repository of a personal account before it changes anything.
`merge_queue.py show --repo <owner>/<name>` prints the ruleset, the branch protection of `main`
and the variable.

Source of the diagram: `docs/quality/pipeline.mmd`.

## List

| make target | Tool | Checks | Threshold | Active today |
|---|---|---|---|---|
| `fmt-check` | ruff format, gofmt, dart format, script `format:check` of the TypeScript projects | format without changes; dart format reads the tracked hand-written `*.dart` files of the workspace members (generated files excluded, docs/DECISIONS.md D-M4-01-4) | | tools |
| `codegen-check` | `tools/ci/codegen_check.py` with sqlc and `go generate` (go-arch-lint and sqlc from the pins at the front of `PATH`; oapi-codegen as a `tool` from `services/server/go.mod`) | generated code (sqlc code, `.go-arch-lint.yml`, the exported configuration schema `architecture/config-schema.json`, API code) matches a fresh generation; only changes by the generator count, not manual changes in the working tree; the hand-kept lists of the durable event types (`KNOWN_EVENT_TYPES` of the TypeScript SDK, the appliers and `skippedDurable` of `packages/sync_engine` with its README) equal the catalogue `docs/spec/actions.yaml` (`tools/catalog/event_copies.py`, for every component selection); the hand-kept app histogram bounds and notification kinds in Swift, Kotlin and Dart equal the server's (`tools/catalog/native_copies.py`, for every component selection) | | from the first Go module |
| `lint` | pre-commit hooks over all files (text rules, Stripe webhook secret format `whsec_` of GitHub secret scanning, whitespace, YAML/TOML/JSON, merge markers, private keys, file size), ruff (with required docstrings `D`, section "Documentation in code" in chapter 23), bandit, Dockerfile pin check (`tools/ci/dockerfile_pins.py`: every image of `FROM`, `COPY --from`, `RUN --mount=from` and every `# syntax=` line pinned by `@sha256` digest, except `scratch` and stages; SEC-SC-4), suppression reasons (`tools/lint/suppression_reasons.py`: every Python `# noqa` and Dart `// ignore` names its rule and a reason, as nolintlint asks of Go), native linters (`tools/lint/native_lint.py`, plan row V3-81: the pinned ktlint over the hand-written Kotlin, `*.kt` and `*.kts`, and the pinned SwiftLint with `--strict` and without SourceKit over the hand-written Swift of every Dart package, the generated Pigeon files skipped; rules and their reasoned exceptions in the `[*.{kt,kts}]` section of `.editorconfig` and in `.swiftlint.yml`; ktlint needs a JDK 17 or later through `JAVA_HOME` or the `PATH`, as the JVM tests of `make test` do), check-jsonschema (issue forms, Renovate, CodeRabbit), actionlint (with the pinned ShellCheck over the `run:` blocks of the workflows), zizmor, go vet and golangci-lint, `flutter analyze --fatal-infos` once at the root of the Dart workspace (every member, `public_member_api_docs` as an error, generated code excluded from doc and style lint) and custom_lint per member that declares it, script `lint` (ESLint; in `sdk/typescript` then `npm run docs:check`, typedoc with `notDocumented` as an error, so an undocumented export of the hand layer fails, D-M2-30-12); ruff, bandit, Prettier and ESLint skip the generated code of the SDKs, bandit also the project's `.venv`, ShellCheck 0.11.0 (pinned in `tools/bin/tools.lock.json`) over every tracked shell script, known by the suffix `.sh` or by `sh`, `bash`, `dash` or `ksh` in its first line (`tools/ci/shell_scripts.py`); bandit reads every folder of `tools/` with Python code and mypy (`typecheck`) every one but `tools/design-tokens`, which has its own gate `tokens` (`tools/ci/tests/test_lint_scope.py` holds both lists to the tracked folders; ruling AUD-ROOT-01/7) | style, sources of errors, workflow security | `repo.max_file_kb` | yes |
| `typecheck` | mypy (strict), go build, tsc | types; mypy runs inside each Python project with its configuration, generated SDK code included | | tools |
| `arch` | go-arch-lint with `<module>/.go-arch-lint.yml`, generated from `architecture/modules.yaml`; `tools/arch-check/arch_check.py` with `tools/arch-check/rules.yaml` for the Dart workspace; the counters scans of `services/server/test/countersscan` without the race detector (PL/42) | module boundaries and allowed third-party libraries of the Go modules (chapter 02 "go-arch-lint"); no symbolic links below a module, because go-arch-lint does not follow a linked directory and assigns it by the path of the link, while the Go compiler builds the code behind it (go-arch-lint v1.19.0 walks the module with [`filepath.WalkDir`](https://github.com/fe3dback/go-arch-lint/blob/v1.19.0/internal/services/project/scanner/scanner.go#L74), which [does not follow symbolic links](https://pkg.go.dev/path/filepath#WalkDir), retrieved 2026-10-12; M1-05/24). Dart: the dependency rules 1 to 9 of 15 3.1 for every member (manifests and every import and export, the reach of the diagram as an allow list, native code only in `device_key` and `apps/client`, every manifest a listed member; [README](../../tools/arch-check/README.md)); VZ-T16 `tools/arch-check/no_webview.py`: no WebView package, no `HtmlElementView` or iframe and no native WebView in `apps/client` (docs/spec/25-visualization.md 12, SEC-VZ-1) | | from the first Go module; Dart part with the first Dart package (`SKIP arch-dart` otherwise) |
| `register-check` | `tools/doccheck/register_check.py` | module register `services/server/architecture/modules.yaml` equal to the core contract (tables and their modules from chapter 03, actions, event types and ops from `docs/spec/actions.yaml`) and equal to the places that repeat it: tables "Module list", "Allowed dependencies", "Cross-cutting ports", "Actions per module" and "Event types and WebSocket ops per module" in chapter 02, component diagram `c4-3-server-components.mmd`, module READMEs; one line per difference with file and item (ADR 0050, rules C1 to C12 in the docstring) | | yes |
| `migrations-lint` | `tools/ci/migrations_lint.py` | consecutive five-digit numbers without gaps and without timestamp versions, checksums of merged migrations unchanged (`migrations.sha256`), `STORED` with `GENERATED ALWAYS AS`, `-- +goose NO TRANSACTION` with `CONCURRENTLY` (ADR 0007, chapter 14); from migration 00131 on the expand rules M1 to M5 of upgrade.md that a statement shows (section "Migrations") | | from the first migration |
| `sql-visibility` | `tools/lint/sql_visibility.py` with `tools/lint/sql_visibility.yaml` | AZ-P12 (07 "Query pattern" rule 1): every reading sqlc query on a content table (`content_tables` of the configuration, each a table heading of chapter 03) carries `channel_id = ANY(<param>)` or `space_id = ANY(<param>)` with a sqlc parameter (on `spaces` and `channels` their key `id`), in every top-level `UNION` branch and on the alias of a content table or of a table joined to one on that column, or stands under `exceptions` with a category (`authorize_resolution`, `after_authorize`, `system_job`, `log_tail`, `thread_scope`, `system_aggregate`) and a reason; a stale, duplicate or uncategorised exception fails too ([README](../../tools/lint/README.md)) | | from the first Go module |
| `flag-check` | `services/server/tools/flagcheck` | feature flag registration in `internal/instance` valid (key form, unique, kind, description, module from `architecture/modules.yaml`, `remove_by` exactly for `release`); no registered `release` flag whose `remove_by` the version in `services/server/VERSION` has reached; table in [configuration.md](../operations/configuration.md) 7 equal to the registration in key, kind and default ([ADR 0064](../adr/0064-feature-flag-registration-with-a-cleanup-gate.md)) | | once `services/server/go.mod` is tracked |
| `test` | pytest, go test -race -tags contract_validate (G8: every response of every Go integration test is validated against `docs/api/openapi.yaml`, a violation ends the test binary with exit code 3; [contractcheck](../../services/server/internal/platform/httpserver/contractcheck/README.md); G9: every frame of the gateway integration tests is validated by the harness `wstest` against `docs/api/asyncapi.yaml` and `openapi.yaml`, a violation fails the test, M1-67), flutter test (one `flutter pub get --enforce-lockfile` at the workspace root, then `flutter test --coverage` per member), the JVM tests of every Gradle module with a tracked `src/test/` under `packages/*/android/` (`./gradlew -p <module> testDebugUnitTest` in the member's `android/`; needs a JDK 17 and the Android SDK through `ANDROID_HOME`, without them the gate fails), the host compiler tests of the header-only code of the Windows runners (`make runner-test`: every `apps/*/windows/runner/test/run_tests.sh` builds its `*_test.cpp` files with `CXX`, default `c++`, and runs them; FIX-windows-dictation), script `test`; `make install-test` (only with the area `tools`, so in CI once in `test (tools)` and not in the component test jobs): the tests of the setup wizard `infra/compose/install.sh` (POSIX shell, stubs for `docker`, `curl`, `cosign` and `sudo`) in `debian:trixie-slim` pinned by digest, or on the host with `INSTALL_TEST_NATIVE=1` ([README](../../infra/compose/test/install/README.md)); the terminal conformance suite in the Go part of `test` (`services/server/test/terminal`, M2-48: Compose stacks with the server image built from the worktree and host containers with systemd) needs Docker with `docker buildx`, privileged containers, cgroup version 2 and `kernel.yama.ptrace_scope` of at least `1`; a machine without one of them fails the suite with the fix in the message ([README](../../services/server/test/terminal/README.md)); the agent conformance suite in the Go part of `test` (`services/server/test/agents`, M2-31) starts the fake agent of `sdk/python` through `uv` (`uv` on `PATH`, or the suite fails) ([README](../../services/server/test/agents/README.md)); the check run of the guide `docs/guides/connect-agent.md` in the Go part of `test` (`services/server/test/guide`, M2-37) runs the example adapter of `sdk/python/examples/guide` through `uv` against a fresh server (`uv` on `PATH`, or the check fails) ([README](../../services/server/test/guide/README.md)); the conformance of the fake server of the client tests in both parts of `test` (AUD-pkg-sync-engine-01): `services/server/test/fakeconformance` runs the scenario files of `packages/fake_server/test/fixtures/conformance/` against the real server and holds their recorded answers and events, and `packages/fake_server/test/conformance_test.dart` replays the same files against the fake ([README](../../services/server/test/fakeconformance/README.md)) | tests with coverage data | | tools |
| `coverage` | coverage, go tool cover, LCOV evaluation | minimum coverage; Go without the packages under `test/` and `perf/` (test code, chapter 23 "Component contract") and without generated files `*.gen.go` and `*_gen.go`; Dart per member without generated files (`tools/ci/lcov_filter.py`: `*.g.dart`, `*.freezed.dart`, `*.drift.dart`, `lib/src/generated/`, `build/`); Python and TypeScript projects without generated code, threshold in the project's own test configuration (pytest-cov `fail_under`, Vitest `coverage.thresholds`) | `quality.coverage.tools_min_percent`, `quality.coverage.go_min_percent`, `quality.coverage.dart_min_percent`, `quality.coverage.python_min_percent`, `quality.coverage.typescript_min_percent` | tools |
| `contract-test` | Go test `TestG7_SchemathesisAllEnabledOperations` (tags `contract_validate`, `contract_live`) with Schemathesis from `tools/contract/` | G7 (06 "Contract tests and gate"): the server of this tree with a throwaway PostgreSQL and the matrix world; every operation of the enable list as owner and as a plain user, positive and negative cases, the stateful phase over inferred links, SEC-T06; built-in checks plus problem format, `Correlation-Id`, no JSON `null`, 404 equality; every failure prints a `curl` reproduction and the seed ([README](../../services/server/test/contract/README.md)) | `quality.contract.max_examples`, `quality.contract.seed`, `quality.contract.timeout` | from the first Go module (Docker runtime) |
| `commitlint` | `tools/hooks/commit_msg.py` | Conventional Commits and DCO of the commits that are not yet on `origin/main`; in CI also the pull request title and a `Signed-off-by` line as the last line of the pull request body, the rest of the squash commit (`PR_BODY`; with the no-reply address of the pull request author `PR_AUTHOR`; a pull request of a bot of `PR_BODY_BOTS` carries no `Signed-off-by` or `Co-authored-by` line, FIX-LAND-IDENTITY), and a dependency bot's own commits in its own pull request need no sign-off (`PR_AUTHOR`, D-DEPS-3) | `commit.header_max_length` | from the first remote |
| `fragments-check` | `tools/ci/fragments.py check`, `tools/ci/changelog_summary.py` | changelog and ruling fragments (section "Fragments"): name `<ticket>.md`, place next to a release component's `CHANGELOG.md` or in `docs/decisions.d/`, form; no ticket or integration section in `docs/DECISIONS.md`; in a pull request no line added under "Unreleased" of a `CHANGELOG.md`, against the merge base (the range of `commitlint`); every release section `## [<version>] - <date>` of every `CHANGELOG.md` starts with a `Summary: ` line for users before its first entry, the placeholder of `make release-prep` does not count, `Unreleased` is exempt (M7-28); a release section of `services/server/CHANGELOG.md` also has the headings `### Upgrade notes`, `### Migrations` and `### Compatibility` (18 section 4 item 3) | | yes |
| `docs` | `tools/docs/language_check.py --spec-refs`, `tools/docs/adr_index.py`, `tools/docs/problem_code_refs.py`, `tools/docs/brief_deps.py`, `tools/docs/register_ids.py`, `tools/docs/risk_ranking.py`, `tools/docs/dart_api_docs.py` (`dart doc` per package into the ignored folder `docs/api/dart/`), MkDocs `--strict` with the hooks `tools/docs/mkdocs_repo_links.py` and `tools/docs/mkdocs_api_reference.py`, then `tools/docs/external_assets_check.py`; `tools/showcase/showcase_cli.py check` (M7-28); `tools/docs/terminal_catalogue.py --check` (M2-48) | ADR index up to date, every pair of status and problem code in Markdown and API files appears as such in `x-problem-codes` (06 section 5 item 7), index, waves and graph of the briefs match the plan and no brief calls a `make` target that only a ticket outside its dependencies creates, every ID that a table in `docs/**/*.md` defines in the first column (rulings, tests, guard rules, threats, decisions, risks, open questions, tickets) appears as such exactly once in the whole repository (D-W-60), every table row has as many cells as its header (D-W-71), the overview and the sections of the open questions name the same IDs, the ranking of the largest risks names the rating of the register and leaves out no higher-rated risk (D-W-78), and the list behind its last rank names exactly the remaining risks with that rank's rating (D-W-79), the site builds without a warning; links to existing files outside `docs/` point to the repository in the site, a missing target stays an error; no tracked text file contains German prose or a word with an umlaut, except the exceptions in `tools/docs/language-allow.txt` and text between the marker lines `language-check: off` and `language-check: on` (D-W-94); every cited `docs/spec` file exists, a quoted label after `spec/NN-name.md` or `NN section` is a section number or text of that chapter, and no old reference of `tools/docs/spec-ref-renames.txt` is left; the REST, schema and gateway reference pages are rendered from `docs/api/openapi.yaml` and `docs/api/asyncapi.yaml` in every build (a committed copy, an unresolved `$ref` or a duplicate anchor fails); every file under `docs/assets/showcase` is listed in its `manifest.json` (script, commit, demo seed) and every entry names an existing file and capture script, names are `<platform>/<[a-z0-9-]+>.png` or `.mp4`, the content is PNG or MP4 and carries no metadata (no text, EXIF, time or ICC chunk of a PNG, no `udta`, `meta`, `uuid` box or creation time of an MP4); the built HTML and CSS load nothing from another origin (script, stylesheet, font, image, frame, media, object, icon, manifest, preconnect) (anchors to external pages stay allowed; requests a bundled script makes at run time are not covered); the terminal catalogue `services/server/test/terminal/catalogue.yaml` equals the test table of 24 section 14, every ID of the PLAN row M2-48 and of M2 exit criterion 8 has a run in `make check` (TM-T16 also one in `make perf`, the `doctor` matrix platform runs on macOS, Windows 10 and Windows 11), every T-TM row of threat model 6.7 names a test that exists and the catalogue lists the threat, and every place the catalogue names exists; `dart doc` of every Dart package without a warning or an error, its pages in the site ([Dart API reference](../reference/dart-api.md)); the typedoc reference of the TypeScript SDK (`npm --prefix sdk/typescript run docs` before MkDocs when `sdk/typescript/package.json` is tracked), mounted under `api/typescript-reference/` by the hook `tools/docs/mkdocs_sdk_reference.py`, which fails when the package is tracked and the reference is missing; built for every component selection, because the site links them | | yes |
| `config-doc-check` | `tools/configdoc/configdoc.py --check` | configuration reference (ruling L4): no name twice, every key of the schema with a row, chapter, place `Server` and the same default in its chapter table, every planned server key with a milestone in `tools/configdoc/planned.yaml` and no stale rule, no name retired by W1 (`tools/configdoc/retired.yaml`), Compose waits longer than `shutdown.total_timeout`, no two names with the same environment variable, section 4 current (rules D1 to D10 in [configuration.md](../operations/configuration.md) 10). Reads the committed schema file and needs no Go | | yes |
| `linkcheck` | lychee `--offline --include-fragments`; `tools/docs/placeholder_links.py` | local links and anchors of all tracked Markdown files; no link outside code to the placeholder repository `OWNER` (P-05), because it leads nowhere after publishing; builds the Dart API pages first when `docs/api/dart/` is missing, because `docs/reference/dart-api.md` links them; the mount of the typedoc reference (`docs/api/typescript-reference/`) is excluded, because it exists only in the site build | | yes |
| `diagrams` | `tools/docs/render_diagrams.py` with mermaid-cli, `tools/docs/erd_check.py` | every Mermaid diagram renders; every `.mmd` has its `.svg` and its `.dark.svg`, rendered with the light and the dark design theme (`design/build/mermaid.config.json`, `design/build/mermaid.dark.config.json`), each stamped with the SHA-256 of `.mmd` and its theme (otherwise stale, D-W-56) and not wider or taller than `MAX_ASPECT`; texts and lines of both renderings meet the contrast gate of the design tokens (`tools/docs/diagram_contrast.py`: theme text colors on their backgrounds and `classDef`/`style` colors on their fill at `text`, line and border colors on the canvas at `ui`, each SVG carries its theme's background and text color); `.mmd` files name only token colors; the ERDs show every table and every foreign key from 03 | | yes |
| `templates-check` | `tools/templates/template_gate.py` | the agent templates under `templates/agents/` (docs/spec/26-builtin-agents.md 7.3, BA-T17): only `template.yaml`, `CLAUDE.md` and `skills/<name>/SKILL.md` per listed skill (no `.claude/`, `.mcp.json`, `.lsp.json`, plugin manifest, hooks, commands, agents, output styles or other file of 26 5.5), `template.yaml` of schema `agent_template.v1`, `SKILL.md` frontmatter of `name` and `description` only, the template as a definition draft through the rules of 26 4.3 (`tools/templates/definition_rules.py`, held equal to the server's validator by the corpus `tests/agent-definitions`), no host, URL or e-mail address outside `example.com`, `example.org` and `example.net`, no absolute or `~` path, no IP address, no person's name outside Alex, Sam and Robin in a person position (a heuristic, docs/decisions.d/A1-06.md), no value in a token format of `.gitleaks.toml`, and the generic deny rules of `tools/denylist/`; the private deny list only when one is reachable, never required; one failing fixture template per surface and rule under `tools/templates/tests/fixtures/` ([README](../../templates/agents/README.md)) | | yes |
| `catalog-check` | `tools/catalog/action_catalog.py` | `docs/spec/actions.yaml` valid (schema, unique IDs, rate-limit classes, receive actions, ops without a system action), equal to the hand-maintained parts of chapter 05 (scopes for apps, effect, configuration values of the classes); the generated tables in 05 and lists in `docs/api/redocly.yaml` are current ([ADR 0049](../adr/0049-machine-readable-action-catalogue-as-the-single-source.md)) | | yes |
| `api-lint` | Redocly CLI with `docs/api/redocly.yaml` | OpenAPI and AsyncAPI, requirement of `x-authz-action` | | once `docs/api/openapi.yaml` exists |
| `api-checks` | `tools/api-checks/api_checks.py` | copies of the API contracts equal their sources (chapter 06, G2 and G3): `x-authz-action`, `x-rate-limit-class`, ops, events, receive actions, scopes (`AppScope`) and the union `Event` in `openapi.yaml` and `asyncapi.yaml` equal `docs/spec/actions.yaml`, close codes equal 04, `Idempotency-Key` or `x-idempotency-exempt` with a known reason on every POST and PATCH, deprecation dates against `api.deprecation_min_notice`, `x-problem-codes` and `x-status` complete; the generated tables in 06 and `docs/api/webhooks.md` are current; rule `viz-fixtures`: every fixture of `packages/bothy_viz/fixtures/` is valid against its schema in `openapi.yaml`, every listed schema has a file, and the metrics of a series fixture have the names and scales its operation describes (25 7.2, VZ-T11) ([README](../../tools/api-checks/README.md)) | | yes |
| `api-breaking` | `tools/api-checks/breaking.py` | G6 (06 13 and 15): no breaking change of `docs/api/openapi.yaml`, its frame and event schemas included, against the same file of the newest stable tag `server/v*` merged into `HEAD` (a pre-release tag only while no stable tag exists); every row of the right column of the 06 13 table is a finding with its location and row; a major step of `info.version` accepts a break; below 1.0 (and without a tag) the base is the merge base with the base of the pull request (`API_BREAKING_BASE`, locally `origin/main`), and below 1.0 the pull request label `breaking change` (`PR_LABELS`) accepts a deliberate break; without either base the gate passes with a notice ([README](../../tools/api-checks/README.md)) | | when the component `server` is selected (a change under `docs/api/` selects it) |
| `ops-check` | `tools/opscheck/opscheck.py` with the pinned validators otelcol-contrib, promtool, amtool, loki, tempo, sloth and tofu ([README](../../tools/opscheck/README.md)) | collector base alone, with each overlay and with every ordered pair of two overlays; Prometheus configuration, rules and rule unit tests (every hand-written alert has one); Alertmanager configuration and routing; Loki; Tempo; OpenTofu modules; generated SLO rules equal to a fresh Sloth generation; SLO table equal to the Sloth files; collector allowlist equal to the signal catalogue; alert thresholds equal to their configuration values; validator versions equal to the image versions of the Compose stack; checks `sli-bounds` (the generated SLI bounds of server and apps equal a fresh run of `tools/observability/sli_bounds.py`) and `sli-labels` (one valid label `bothy_sli_metric` per SLO, one SLO per `sli.*` metric; VZ-T03); check `grafana-unsigned-plugins` (Grafana allows exactly the unsigned plugin `bothy-live-panel`; SEC-VZ-5) | | yes |
| `signal-check` | `tools/signalcheck/signalcheck.py` with the pinned promtool (rule 6; [README](../../tools/signalcheck/README.md)) | Dashboards, rules and SLOs against the signal catalogue (M1-68): the catalogue rows parse, the Prometheus column follows the translation rule, every histogram has exactly one row of bounds and no metric names a person or ID attribute; every metric of a dashboard, rule or Sloth query is a catalogue metric, a recording rule or a built-in series; every label in the braces of a catalogue metric is one of its attributes, a resource attribute, `job`, `instance` or `le`; every `le` threshold is a bucket bound; every dashboard query parses (`promtool check rules`) | | yes |
| `api-clients` | target `generate-check` of each client directory (`sdk/python`, `sdk/typescript`, `packages/api_client`): `tools/ci/codegen_check.py` with the pinned generator, then compileall and mypy or `tsc --noEmit`; for Dart `packages/api_client/tool/generate.sh check`: the pinned `dart-dio` image, `build_runner` and `dart format` in a temporary copy, a byte comparison of `lib/src/generated/` (missing, extra and changed files by path) and `dart analyze` (errors in generated code, any finding in hand-written code) | G4 (06 15): generated clients equal a fresh generation from `docs/api/openapi.yaml` and compile; a directory with a tracked manifest but without `generate-check` fails, a directory without a manifest or an unselected component gives `SKIP` | | from the first client package (today `sdk/python`, `sdk/typescript`, `packages/api_client`) |
| `tokens` | target `check` in `tools/design-tokens/` | tests of the generator; design tokens build, contrast and palette guard checks pass, generated files up to date, embedded files match `vendor/MANIFEST.json` | | yes |
| `runners-check` | `tools/ci/check_runners.py` | Only fixed GitHub-hosted runner labels (ADR 0039), triggers, SHA pinning, timeouts, permissions (no `write-all`, no `actions: write`, also not on a job, D-W-111; no write on top level, a job that needs one names it itself), no `pull_request_target` and no `workflow_run` trigger; environment names only literal (D-W-110); in jobs with environment `release*` in any spelling, outputs of jobs without this environment only in the `if:` of the job or of a step (allow-list D-W-61, D-W-72), artifacts only via `artifact-ids` (D-W-52); matrix values in `runs-on` checked per combination, no runtime matrix behind `runs-on` (D-W-53); release workflows are called only by a job of `release.yml` without a matrix (D-W-73); `push` only on tags, except `denylist-main.yml` on `main` | | yes |
| `release-pins` | `tools/ci/components.py pins` | the server version that the product bundle pins (`BOTHY_VERSION=` in `infra/compose/.env.example`): exactly one line, SemVer without `v` or the placeholder of the template, and a stable product (`VERSION` without a pre-release identifier) pins no server pre-release, which only a product beta (`X.Y.Z-beta.N`) may pin; so a typo fails at the latest in the required check `ci-ok` of the pull request with the release commit, that is before the tag, not only in the build of the release chain; the push of the tag alone starts no check ([18 2.1](../spec/18-release.md#21-server-version-and-registry-in-the-product-bundle), D-W-98) | | yes |
| `install-options` | `tools/ci/install_options_check.py check` | the options of the portability test in `tests/portability/install-options` equal the options after `sh -s --` of the second block of [16 3.1](../spec/16-operations.md#31-installation-in-one-command-setup-wizard) in order, except the value of `--storage` and a `--bundle`; the version in every documented command `https://github.com/<owner>/bothy/releases/download/v<version>/install.sh` of `README.md` and `docs/operations/install-compose.md` equals `VERSION` (brief M7-29 requirement 19); while `VERSION` is `0.0.0` both `README.md` and `docs/index.md` say "No release yet" in their status block, and from the first release on neither does (DOCS-README-HONEST) | | yes |
| `tofu-check` | `tofu` (pinned in `tools/bin/tools.lock.json`) | `tofu fmt -check` over `infra/tofu`, then `tofu init -backend=false -lockfile=readonly` with the local provider mirror of `tools/bin/tofu_providers.py` as the only source (offline, each archive checked against the lock files) and `tofu validate` of `infra/tofu/test/validate` (a root that calls all four modules), of the test root `infra/tofu/test/generic-vm` (brief M7-15) and of `infra/tofu/test/cloud`, then `tofu test` there: the cloud modules against mocked providers (brief M7-16); the rendered user data of `generic-vm` is checked by `tools/ci/tests/test_tofu_generic_vm.py` and the interface of the cloud modules by `tools/ci/tests/test_tofu_cloud_modules.py` in `test` | | yes |
| `labels-check` | `tools/ci/labels.py` | label file valid, templates and GOVERNANCE.md use only defined labels | | yes |
| `gitleaks` | gitleaks with `.gitleaks.toml` | secrets in every commit reachable from `HEAD`; before going public, in all refs; the EXAMPLE marker exempts only this product's own token formats and generic key-like values | | yes |
| `apps-platform` (not in `gates`) | `tools/ci/apps_platform.py` | the platform tests that a member lists in `platform-tests.json` (argument lists per system, no shell) for the host system, in the member folder; SKIP for the other system and without such a member; the system `android` runs only with `--system android` (`make apps-platform APPS_PLATFORM_SYSTEM=android`), on any host, when `adb devices` lists exactly one device or emulator, and fails without a device, with two or more, or when no Android command ran, so the emulator jobs cannot pass without a test (AUD-PKG-P10/B4); without it the run prints `SKIP ... android: not requested (--system android)` and runs no adb command, because the first one starts an adb server that outlives the run (FIX-no-adb-host); an Android run ends its adb server with `adb kill-server` in its teardown, also after a failure, SIGTERM or SIGHUP, and every run ends the `adb`, `flutter_tester` and emulator processes it started and lists the others (`tools/ci/device_leftovers.py`, also `make device-leftovers SINCE=<epoch seconds> [ROOT=<tree>]` for the teardown of an agent run; `make e2e-mobile` and the Android capture of the showcase end their adb server too, unless one ran before the run); the device scripts of `apps/client/tool/` that print a SKIP fail when `CI` is set, AUD-PKG-P02/1); the system `ios` (the iOS simulator) runs on macOS with `--system ios` or without `--system` (PL/44); the system `ios-minimum` (the simulator of the oldest supported iOS version) only with `--system ios-minimum`, and that run fails when no command ran (V3-86); a command that stalls while the app starts or whose test file failed to load runs once more (PL/41, PL/44), on Android up to two more times (FAPS/1), and a failed test never runs again; before each attempt of an Android command it restarts the adb server and waits up to `ANDROID_READY_SECONDS` of `tools/ci/apps_platform.py` for the one device in state `device` with `sys.boot_completed` 1, else that attempt fails with the reason (PL/51), and a failed Android attempt prints the end of the device log (`adb logcat`, cleared before each attempt) and of the adb server log (FIX-android36-dds-start); no Android command starts `flutter test`, `flutter drive` or `flutter run` on the device, the client's phone suite runs as the instrumented test `PhoneSuiteTest` (`tools/ci/tests/test_android_device_tests_instrumented.py`, FIX-android36-dds-start); every test file under `apps/client/integration_test/` is reached by a command of the client's `platform-tests.json`, as a line of its own, through a suite that calls its `main` or through a script that names it, on macOS and Windows or, for the phone folders and the named exceptions, on its own systems (`tools/ci/tests/test_integration_tests_run.py`, in `test`; docs/decisions.d/AUD-client-misc-01.md); needs a desktop session or a device, so CI runs it in the jobs `apps (macOS)` (`macos-15`, `--system macos`), `apps (iOS)` (`macos-15`, `--system ios`), `apps (iOS minimum)` (`macos-15`, `--system ios-minimum` after `tools/ci/ios_runtime.py` installed the runtime of the minimum iOS version; docs/quality/toolchain.md, "Supported runtimes and minimum platforms"), `apps (Windows)` (`windows-2025`), `apps (Android API 26)` and `apps (Android API 36)` (`ubuntu-24.04` with hardware acceleration, x86_64 Google APIs emulator images that `tools/ci/android_sdk.py` installs with retries before the emulator action, PL/18; only in the public phase), which `ci-ok` accepts as `skipped` only when the plan does not need them (section "Jobs a change needs") | | SKIP until the first member has platform tests (M4-10) |
| `terminal-stack` (not in `gates`) | `tools/ci/terminal_stack.py`, the Go helper `services/server/test/terminal/clientstack` and `apps/client/terminal_stack_test/terminal_stack_test.dart` | the app's terminal adapters and `TerminalController` against the terminal stack of M2-48 with one host container: open with the step-up, a command and its output, detach, reattach with the scrollback, `4103` from a second device and `4100` with `access_revoked` after a revocation; the helper removes the stack and fails on a leftover; needs Go, a Docker engine with buildx and the pinned Flutter SDK, so it runs on a developer machine, not in CI | | fails with the preflight message without Docker |
| `demo-e2e` (not in `gates`) | `go test -race -run '^TestDemoViews$'` in `services/server/cmd/bothy/demo` (brief M7-27) | `bothy setup demo` with an exchange directory on an empty harness instance, the demo agent of the Python SDK (`bothy_sdk.testing.demo_agent`) as the agents and the Fake-Host of the terminal tests as the demo host: after the command every view of 25 has data through its query (`getStatsLive`, `getStatsTimeline`, `getStatsSlo`, `getStatsBackends`), a watcher run is `running` with a live box, an approval card waits, the warm-up runs booked their costs and a terminal session opens on the host; the same test also runs in the server shards of CI, the target only names it | | fails without Docker or uv |
| `demo` (not in `gates`) | `infra/compose/demo.sh` with `infra/compose/demo.yaml` (brief M7-27) | not a check: starts the demo instance from the image of `make image`, runs `bothy setup demo` in `api`, pairs the host service container and keeps the demo running until Ctrl-C ([../operations/demo.md](../operations/demo.md)); with `DEMO_CHECK_RESTART=1` it restarts `api` once the demo is ready and fails unless discovery answers again at the address and in the demo agent and the demo host reaches the server on its loopback; `tools/ci/tests/test_compose_demo.py` (tools tests) holds the overlay to one namespace holder that is not `api` and every long-running service to a restart policy | | exit 2 without Docker, buildx, the image or uv |
| `semgrep` | Semgrep with `.semgrep/` | project rules and their rule tests | | yes |
| `trivy` | Trivy `config` on a copy of the tracked and not ignored files (`tools/ci/tracked_tree.py`) | misconfiguration in Dockerfiles, Kubernetes, Helm, Terraform | `HIGH`, `CRITICAL` | once such files exist |
| `osv` | OSV-Scanner, govulncheck; in a pull request, and for the Gradle lock files always, through `tools/ci/advisories.py` | known vulnerabilities of all lock files (`tools/ci/tests/test_lock_file_gates.py` holds the lists of the Makefile to the tracked lock files); of a Gradle lock file the packages that ship; reachable Go vulnerabilities; a pull request fails only for what it adds or changes (section "Advisories") | | yes |
| `licenses` | `tools/ci/license_check.py`, OSV-Scanner `--licenses` through `tools/ci/dep_licenses.py`, go-licenses | license text, SPDX header lines, licenses of shipped dependencies (license violations only, no advisories: section "Advisories", PL/32), among them the Maven packages of the Android builds that ship, read from the Gradle lock files under `apps/` and `packages/`; a list without a license is an error (if it were empty, `--licenses=` and `--allowed_licenses=` would no longer restrict the licenses: OSV-Scanner v2.6.0 then prints only a summary, [getters.go](https://github.com/google/osv-scanner/blob/v2.6.0/cmd/osv-scanner/internal/helper/getters.go#L17-L21), and go-licenses v2.0.1 rejects only forbidden and unknown licenses, [check.go](https://github.com/google/go-licenses/blob/v2.0.1/check.go#L64-L68), both retrieved 2026-10-12; M1-05/23) | `quality/licenses/allowed.txt`, `license.spdx_header_lines` | yes (dependencies from the first component) |
| `denylist` | `tools/denylist/denylist_scan.py` | white label in contents, names, commits (message, identities and the files each commit of the range adds or changes), refs, and the pull request title and body (`PR_TITLE`, `PR_BODY`, `PR_BODY_FILE`) | | yes, needs the private list |
| `sonar` | SonarScanner (npm) against the local server or SonarQube Cloud | gate "Bothy way" | `quality.sonar.*` | from the first product code |

In addition, the release workflow runs: `trivy-image` (vulnerabilities in the built image; daily on `main` also in `images.yml`, section "Advisories"), SBOM
(Syft via `anchore/sbom-action`), build provenance and SBOM attestation (public),
`portability` (whole stack on a fresh machine, `make portability` with `PORTABILITY_TAG`, M7-14).

Not gates, but meant for the release (M7) and the Compose smoke test (M1-73): `make image`
builds `bothy-server` from `services/server/Dockerfile` for `IMAGE_PLATFORMS` (default
`linux/amd64,linux/arm64`) into the OCI archive `IMAGE_OCI` and loads the host platform as
`IMAGE_NAME:IMAGE_TAG` (default `bothy-server:<VERSION>-local`, never `latest`); `make image-test`
checks that image with the structure tests in `services/server/test/image` (build tag
`imagetest`: user, health check equal to Compose, no shell, static binary, a run with a read-only
root file system and without capabilities, both platforms in the archive). Both need Docker with
buildx and a builder that builds several platforms (CONTRIBUTING.md); without Docker they fail
with a hint.

`make postgres-image` builds `bothy-postgres` (brief M7-01) from
`services/server/images/bothy-postgres/Dockerfile` the same way into `POSTGRES_IMAGE_OCI` and loads
the host platform as `POSTGRES_IMAGE_NAME:POSTGRES_IMAGE_TAG` (default
`bothy-postgres:pg18-<VERSION>-local`); no build step runs on the target platform, so both
platforms build without emulation. `make postgres-image-test` runs the two-container test of
`services/server/test/postgresimage` (build tag `imagetest`: archive-push over TLS, full backup,
point-in-time restore, `pgbackrest verify`, a foreign client certificate rejected, no egress of the
database container, labels, both platforms). Neither is part of `check`. The CI jobs
`postgres-image (amd64)` and `postgres-image (arm64)` run both targets natively on `ubuntu-24.04`
and `ubuntu-24.04-arm` when the plan needs them (section "Jobs a change needs"); `ci-ok` accepts a
skip only then.

## Skipping and failing

* A gate writes `SKIP <name> <reason>` and counts as passed when the component
  has no code. The Makefile decides this from `git ls-files`: a Go module is a
  tracked `go.mod` under `services/`, a Dart package a `pubspec.yaml` under `apps/`
  or `packages/`, a Python project a `pyproject.toml` under `sdk/python/` or
  `plugins/`, a TypeScript project a `package.json` under `sdk/typescript/` or
  `plugins/`. New files count only after `git add`.
* A missing tool, a missing list, a missing token or a missing
  part of the component contract (chapter 23, section 3) is an error. A Dart package without
  `test/` fails in `make test`, one without `coverage/lcov.info` after the tests in
  `make coverage`.
* CI installs Go as soon as a `services/*/go.mod` is tracked (version from the `go.mod` of the
  server, otherwise of the host service; all modules have the same `go` and `toolchain` lines), and
  Flutter as soon as a Dart package is tracked (version from `environment.flutter` of the root
  `pubspec.yaml` of the Dart workspace; root and every member pin the same exact version).
  `tools/ci/tests/test_ci_toolchains.py` holds both. A change under
  `services/host/testdata/noise/` also selects the component `apps`, because the Dart tests read
  this test data.
* Contributors from forks explicitly switch off what they do not have:
  `DENYLIST_FLAGS=--allow-missing` (public rules only), `SONAR_SKIP=1` and
  `REVIEW_SKIP=1` (no independent review of their own). Everything is visible in the output;
  CI treats fork pull requests the same way (R-QA-02), and also runs that a dependency bot
  (`dependabot[bot]`, `renovate[bot]`) starts on its own pull request: GitHub gives
  Dependabot runs no secrets, and this project treats Renovate the same way
  (`tools/ci/pr_mode.py`, push-discipline.md, section
  [Dependency bot pull requests](push-discipline.md#dependency-bot-pull-requests)); such a
  run shows the notice "Reduced checks". What the fork or the bot run could not check, the
  maintainer catches up on before the merge; after the merge, `denylist-main.yml` also
  checks every push to `main` with the private list.
* `COMPONENTS=<list>` limits the component gates; CI sets it from the changed
  paths. Locally the default is `all`.
* Server prerequisites: as soon as a Go module is selected, all server gates
  (`codegen-check`, `arch`, `migrations-lint`, `perf`) and the Go part of `test` first check
  `go` on the `PATH`, a reachable Docker-compatible runtime (`docker info`) and the
  pins of go-arch-lint and sqlc (`tools/ci/go_prereqs.py`, downloads missing pins and checks
  their sha256). If something is missing, the gate fails with one line per missing part; there
  is no `SKIP` for this (R-QA-02, PLAN P-09). Docker is required for every server gate,
  not only for the tests, so that a host that cannot run the integration tests
  never reports a half-green server state.
  The terminal conformance suite (M2-48) needs more of that runtime: `docker buildx`, privileged
  containers, cgroup version 2 and `kernel.yama.ptrace_scope` of at least `1` on the Docker host;
  its preflight fails with a message that names the fix and never skips. The Docker runtime of the
  GitHub-hosted CI runners (ADR 0039, D-W-92) must therefore start privileged containers on cgroup
  version 2 with `kernel.yama.ptrace_scope` of at least `1`.
* `migrations-lint` skips a Go module with a `SKIP` line as long as it has neither
  `migrations/` nor `migrations.sha256` (no migration, nothing to check). If only
  the checksum file is left, it fails.

## Flakes

A flake is a test that failed in CI and passed when it ran again. Reruns keep a flake from
blocking a pull request or `main`; every one of them is recorded, so the class fixes have a list.
Only CI reruns: GitHub sets `CI=true`, and without it (`make test`, `make check`, the pre-push
gate on a workstation) every test runs once and a failure fails.

What reruns (`tools/ci/flakes.py`, tests `tools/ci/tests/test_flakes.py`):

* Go: every `go test` of `test` (each shard of `test (server)` and the host module), `contract-test`,
  `image-test` and `postgres-image-test` runs through the pinned gotestsum
  (`tools/bin/tools.lock.json`) with `--rerun-fails=2 --rerun-fails-max-failures=10
  --rerun-fails-abort-on-data-race --rerun-fails-run-root-test`. A failed test runs again
  alone as its top-level test (`-run '^Name$'` in its package), at most twice; a package that
  failed without a failed test (TestMain, a check after the tests, an exit outside a test) runs
  again as a whole with the filters of the first run. The flags stay those of the single run
  (`-race`, the tags, `-covermode=atomic -coverpkg=./...`, the timeout), and so does the shard
  split. gotestsum runs `go test -json` through `flakes.py exec` (`--raw-command`), which tests
  only the package of a rerun; the packages are the ones the recipe or `go_shards.py` names.
* Coverage: each attempt writes its own profile, and `coverage.out` is their merge in the form
  `go test ./...` and `go_shards.py merge` write (one mode line, then the blocks of every
  attempt). A statement counts as covered when any attempt ran it, so a run with a rerun has
  the coverage of a run without one; a rerun never replaces the profile of the first run.
* Dart and Flutter: `flutter test` of the pinned Flutter has no `--retry` option, and the global test configuration
  (`DART_TEST_CONFIG`) rejects `retry`. Each member's `dart_test.yaml` therefore defines the
  preset `ci` with `retry: 1`, and `make test` with `CI=true` switches it on through a global
  configuration `add_presets: [ci]`: a failed test runs once more. A member without the preset
  fails in CI ("Undefined preset") and in `test_flakes.py`. The JSON report of
  `flutter test --file-reporter` names the tests that reported an error and then passed.
* Not in the packages a pull request changes (PL/26): `ci.yml` sets `FLAKE_BASE` to the base
  commit of a pull request, and a failed test of a package whose directory (or a `testdata`
  folder below it) has a file the pull request adds, changes or removes against the merge base
  fails the job even when its rerun passed, because the pull request may have made it flaky
  (`FAIL in a package the pull request changes`). It is not listed as a flake. Packages outside
  the change rerun as above; a push to `main` (no `FLAKE_BASE`) reruns every package. When git
  cannot compare with the base (the base commit is not checked out), `flakes.py go` fails
  before the tests, so every job that runs `go test` checks out with `fetch-depth: 0`
  (`test_ci_sets_the_base_of_a_pull_request_and_fetches_it_for_every_go_test`).
* Not rerun: `perf` (not in CI; a budget miss must not pass on a second try), the platform
  suite of the host service (`make -C services/host platform-test`, it changes the machine), the
  JVM tests and the Python and TypeScript tests. A job that fails for one of them on `main` or
  in a scheduled run is named by the report of section "Red runs".

What still fails:

* a test that fails in every attempt, the first run and each rerun;
* more failed tests in one `go test` than `--rerun-fails-max-failures` allows (then nothing
  reruns: that is no flake);
* a data race (`WARNING: DATA RACE`): never rerun, it fails at once;
* a panic, a test timeout, a build error and any other error of `go test` (gotestsum
  stops the reruns);
* a rerun whose package fails in another place (TestMain after the rerun, a new failure).

What a rerun does not catch: a rerun runs only the failed top-level test, alone in its package
(the owner's rule: rerun the failed tests only, not the whole package). A test that fails only
after other tests of its package ran (an order dependency, state that another test leaves behind)
therefore fails in every full run and passes in every rerun: CI passes, and the test is a flake
in every run, so it heads the flake list (`test_an_order_dependent_failure_is_a_flake_of_every_run`).
A check in TestMain that only the other tests trip passes the same way when a test of the same
package flakes in that run. In a package the pull request changes both fail (PL/26); local runs
without `CI=true` keep failing on both. Fix such a test like a flake: the list is the queue.

Where the list is:

* each run prints `FLAKE (<tool>): <package> <test>` lines and writes a table to the job summary;
* each test job uploads its flakes as the artifact `flakes-<job>` (`FLAKE_DIR`, default
  `.cache/flakes/`, JSON with the schema of `flakes.py`; none without a flake);
* the scheduled workflow `flakes.yml` reads the flake artifacts of the CI runs that finished in
  the window its `--hours` names: it adds one comment per run with flakes to the open issue labelled `flake`
  (title "Flaky tests (reruns that passed in CI)", created with the label when there is none) and
  keeps the issue body as the list of the flaky tests, the most frequent first. It uses only
  the `GITHUB_TOKEN` (`actions: read`, `issues: write`).
* each row of the list names how many runs had the flake, the last of them and the day it was
  last seen (when the run finished; the hidden line of each comment keeps that time, and a
  comment written before it did counts from the time of the comment). A row not seen for 7 days
  (`AGE` in `flakes.py`) moves out of the table into the collapsed section "No longer seen",
  with its counts; a row that flakes again returns to the table with all its runs. The workflow
  edits the body every hour the list changes, also without a new run.
* when no row is left in the table, the workflow closes the issue itself with a comment (reason
  completed). The runs it reported stay reported, and the next run with a flake opens a new
  issue, as before. Closing the issue by hand ends the list the same way, and an open issue
  without any row is closed too.
  Tests: `test_a_row_not_seen_for_seven_days_moves_out_of_the_table_with_its_count`,
  `test_a_recurring_row_stays_in_the_table_and_comes_back_from_the_aged_ones`,
  `test_an_empty_table_closes_the_issue_and_the_next_flake_opens_a_new_one`,
  `test_an_open_issue_without_a_row_is_closed`.
* a rerun of the failed jobs of a run keeps its run id and counts up its attempt: the hidden
  line keeps the attempt, and a later attempt of a reported run is read again when it left a
  flake artifact of its own (one created after the attempt started). The run still counts once,
  with the flakes of all its attempts, and is last seen when the rerun finished. The window of
  `--hours` counts from when the run was created, so a rerun after that window is not read; a
  longer window would read the artifacts of every run without a flake every hour.
  Tests: `test_a_rerun_of_a_reported_run_with_a_new_flake_artifact_is_seen_again`,
  `test_the_attempts_of_one_run_count_once_with_the_flakes_of_each`.

Known class, the scenario waits of the Claude Code runner (`plugins/claude-code-runner/tests/scenarios`):
a few scenarios ran out of their wait in CI (`test_br_05_counter_check_aborts_turn`,
`test_resume_same_reference_attempt`). The failed waits lasted the whole of
`quality.test.patience`, so a longer bound would not have changed them, and the bound stays. Their
errors carried no evidence of what the runner was doing, and most waits for a runner process
called `Popen.wait`, which blocked the event loop that the FakeServer of the test runs on. In the `test_*.py`
files of the scenarios, the waits for a condition and for the exit of a runner process now go
through `World.until` (a process through `World.exited`, which polls through it), and a wait that
runs out fails with the end of every runner process log, the state of every runner process and
the last Fake-Claude records (`World.diagnostics`). Tests: `tests/scenarios/test_world_waits.py`,
which also fails on a new `Popen.wait` with a bound, a `to_thread` of a process wait or an own
deadline loop in those files. Not covered: the `stop --turns` commands that `test_handover.py` and
`test_launch_crash_points.py` run with `subprocess.run` and a time limit, and the teardown of the
worlds in `tests/scenarios/conftest.py` and `tests/hosting_world.py`; a time limit there fails
without that evidence. The cause of the long waits is open until such a report names it.

## Red runs

Keeping `main` green is a duty of the maintainers (GOVERNANCE.md, "Roles"): they read the runs of
`main` and of the scheduled workflows and act on a red one. Older rulings name two parts of that
duty: "the watcher" reads the run of `ci.yml` on `main` (D-CSMQ-1), and "the keeper" opens the
update pull request after a new advisory (PL/25). Both are duties of the maintainers;
GOVERNANCE.md knows no further role.

What tells a maintainer about a red run:

* `denylist-main.yml` opens or updates an issue with the label `denylist-main`
  (push-discipline.md, "Deny-list hit on `main`"). It is the only workflow that reports its own
  red run.
* For every other run GitHub alone notifies, by its own rules ([Notifications for workflow
  runs](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs),
  retrieved 2026-11-12): the person whose push started a run on `main`, and for a scheduled run
  one person, the one who created the workflow or last changed its `cron` line, each only with
  notifications for GitHub Actions switched on.

The scheduled workflows are `advisories.yml`, `codeql.yml`, `docs.yml`, `e2e-desktop.yml`,
`e2e-mobile.yml`, `flakes.yml`, `hermes-pin.yml`, `host-platform.yml`, `images.yml`,
`red-runs.yml` and `scorecard.yml`
(`tools/docs/tests/test_red_runs_doc.py` holds this list to the workflows with a `schedule`
trigger). Without the alert below, a red run of one of them, or of `ci.yml` on `main`, would
reach at most that one person until a maintainer looks at the Actions page.

The alert for these runs is switched on: the owner decided on 2026-11-25 that a workflow may
write public issues for red runs without a person in between (the question of ruling AUD-CG1/7
in `docs/decisions.d/AUD-misc-ci-gates-01.md` and of docs/decisions.d/AUD-misc-testing-01.md,
ruling 11; decided in docs/decisions.d/AUD-PKG-R2-owner-ops.md), and the repository variable
`BOTHY_RED_RUN_ISSUES` is `true` since that day. The scheduled workflow `red-runs.yml` runs
`tools/ci/red_runs.py report` every hour (tests `tools/ci/tests/test_red_runs.py`). With any
other value of the variable it passes `--dry-run`: the tool reads the runs and the issues,
writes nothing, and prints to the log of its job the red runs with the `gh` commands it would
run. With the variable `true` it does what the rest of this section describes:

* Watched are the scheduled runs of every workflow with a `schedule` trigger and the pushes to
  `main` of `ci.yml` (`MAIN_PUSH_WORKFLOWS` in `tools/ci/check_runners.py`), the full suite of a
  change after its merge without the platform jobs its pull request already passed on the same
  tree (section "Jobs already proven"). The tool reads both sets from `.github/workflows`, so a new scheduled
  workflow is watched without a change
  (`test_every_scheduled_workflow_and_the_push_to_main_of_ci_is_watched`). `denylist-main.yml`
  reports its own failed scan (job `alert`). Runs of a pull request and runs started by hand
  are not read: the person who started them sees them.
* Red is a run that ended as `failure`, `timed_out` or `startup_failure`, and a run that GitHub
  lists as `cancelled` when one of its jobs ran and did not pass. GitHub cancels a job that
  reaches its `timeout-minutes` and then lists the whole run as cancelled, also when another
  job of it failed. A run cancelled before a job started (a newer push took the place of a
  waiting run) is not red.
* Each workflow has one issue, `Red runs of <file>` with the label `red-run`
  (`.github/labels.yml`), opened by its first red run. Every red run adds one comment with its
  jobs that did not pass and their steps that did not pass, linked to the job pages. The tool
  reads no log: the failed test is on the job page. The issue body lists the jobs, the most
  frequent first. For `ci.yml` that is the list of the jobs that make `main` red, whatever
  their tests are written in; the flake list above holds only the Go and Dart tests that passed
  in a rerun.
* The workflow closes an issue when the newest watched run of its workflow passed and no run
  failed for `AGE` of `red_runs.py`. The next red run opens a new issue. An issue closed by hand
  keeps its runs reported.
* The workflow reads the runs created in the window its `--hours` names and uses only the
  `GITHUB_TOKEN` (`actions: read`, `issues: write`; the job holds the second also while the
  variable is unset, because a permission cannot depend on a variable). Only the comments it
  wrote itself count as reported, so a comment of someone else hides no run.
* The issue is the open item of its workflow: a maintainer of the area takes it
  ([GOVERNANCE.md](../../GOVERNANCE.md)).

Not covered: a red run created before the window when the workflow did not run for longer than
that; a failed run of `red-runs.yml` itself until a later run of it passes; a workflow whose
file was removed while its issue was open (close that issue by hand).

## Advisories

A new public advisory makes a dependency vulnerable that `main` and every open pull request
already have. So that it does not stop every landing at once, the advisory gate `osv` of a pull
request fails only for vulnerable dependencies the pull request itself adds or changes (PL/25):

* `ci.yml` sets `OSV_BASE` to the base commit of the pull request in the job
  `gates (security and supply chain)`, and `make osv` then runs `tools/ci/advisories.py`
  (tests `tools/ci/tests/test_advisories.py`) against the merge base of `HEAD` and `OSV_BASE`.
* OSV-Scanner scans the lock files of `HEAD` as in the full scan. When it fails, each failing
  package counts as new unless the same lock file of the merge base has the same package at the
  same version; the base lock files (with the `osv-scanner.toml` files of the base) are scanned
  in the same run, against the same database. An added package, a changed version and a lock
  file new to the pull request fail.
* govulncheck runs per Go module in JSON mode. A called finding counts as new unless the merge
  base, checked out in a temporary worktree, has the same finding (OSV entry, module, version),
  so a new call into a vulnerable dependency fails too. The base runs only when `HEAD` has a
  called finding.
* Findings the merge base has too are printed as warnings. A scanner error, a failing scan
  without a readable finding and a failed scan of the base fail the gate.
* A push to `main` (`ci.yml`) and the daily workflow `advisories.yml` run the full scan without
  `OSV_BASE`; local runs scan in full too. When either fails on a new advisory, a maintainer
  opens the update pull request at once (section "Red runs" says how a red run reaches one).
* The daily workflow `advisories.yml` also runs `make discontinued` (`tools/ci/discontinued.py`,
  tests `tools/ci/tests/test_discontinued.py`; issue #752): it asks pub.dev and the npm
  registry about every package of the tracked `pubspec.lock` and `package-lock.json` files and
  fails for a package pub.dev marks discontinued or npm deprecated, unless
  `quality/discontinued-allowed.txt` names it with a reason; an entry there that no lock file
  holds abandoned any more fails too, and so does a registry without an answer. It needs the
  network, so it is not part of `make check`; a finding is fixed by an update or a replacement
  of the package, or recorded in the allow list with its reason.
* The daily workflow `images.yml` scans the operating system packages and binaries of the
  images an instance runs, which no lock file names: it builds bothy-server and bothy-postgres
  from `main` for the runner's platform and runs `make trivy-image` (HIGH and CRITICAL with a
  fix) over them and over the third-party images of `infra/compose/compose.yaml` and
  `compose.multi-node.yaml` at their default versions (`tools/ci/compose_images.py`, tests
  `tools/ci/tests/test_compose_images.py`). Every image is scanned before the job fails. A
  finding is fixed by a new base image digest or a raised default version; one in a third-party
  image can stay red until upstream publishes a fixed release, which is why the scan is not part
  of `advisories.yml` (#908). Only when no release of that image has the fix (checked against
  the newest releases, also of the next minor line), `tools/ci/trivy-ignore/<repository>.yaml`
  accepts it for that image alone: one advisory `id`, the `purls` of the packages it is accepted
  for (without a version; the same advisory in another package still fails), a `statement` that
  names the affected part, the newest release checked and where the service is reachable, and an
  `expired_at` date, after which Trivy reports the finding again and the scan fails until a
  maintainer checks anew (rulings RED-RUNS-2026-12-01/3 and IMAGES-SCAN-2026-12-25/3). `make
  trivy-image` passes the file of the scanned image's repository. Of the images of Bothy only the
  scan image `bothy-postgres` of `images.yml` may have one, for packages of its base image that no
  published digest of the base image fixes yet; the release scans its images by their registry
  reference, which no file matches, so a release still fails on them.
  `tools/ci/tests/test_trivy_ignores.py` refuses an entry without one advisory id, a package, a
  statement or a date, a date more than 92 days ahead, and a file for any other image.
* For a `go.mod`, OSV-Scanner runs its own call analysis whenever `go` is on `PATH` (as in CI
  and in local runs) and then neither reports nor fails for a vulnerability that the module's
  code does not call; only `--all-vulns` lists such findings, under "Uncalled vulnerabilities",
  and without `go` on `PATH` the analysis is skipped and they fail. An advisory without Go import
  data cannot be classified and counts as called, so it fails even when nothing calls it. So the
  Go modules are gated on reachable findings and on those OSV cannot classify, close to
  govulncheck. Uncalled findings of a Go module show with
  `"$(uv run --project tools --locked --quiet python tools/bin/fetch_tools.py path osv-scanner)"
  scan source --all-vulns -L <module>/go.mod` (the pinned scanner) and are bumped with the next
  dependency change of that module (issue 550: x/net 0.60.0 and x/crypto 0.57.0 passed this way).
* The fix is an upgrade of the direct dependency or an npm `overrides` entry to a fixed release
  in the affected lock file. Only when no release that the callers can use has the fix and the
  vulnerable code is not reachable, the `osv-scanner.toml` next to the lock file accepts the
  finding with an `[[IgnoredVulns]]` entry: one advisory `id`, a `reason` that names the
  packages, the reachability argument and a ruling, and an `ignoreUntil` date that forces a new
  check (D-QA-19). `tools/ci/tests/test_osv_ignores.py` refuses an entry without one advisory
  id, a reason or a TOML date as expiry, because OSV-Scanner ignores an entry without
  `ignoreUntil` forever.

The app's Android build checks the sha256 of every Maven artifact it downloads against
`apps/client/android/gradle/verification-metadata.xml`, and the CI job `test (apps)` resolves the
release configurations against both of its lock files, the second time with the fake Firebase
configuration (`apps/client/tool/android_locks.sh`, plan row V3-83,
docs/decisions.d/V3-NATIVE-LOCKS.md; tests `tools/ci/tests/test_gradle_verification.py`).

Gradle lock files (`*.lockfile`: `gradle.lockfile`, a variant such as `gradle-firebase.lockfile`,
`buildscript-gradle.lockfile`, `settings-gradle.lockfile`) list every package a build resolves,
each with the configurations that resolve it, and OSV-Scanner reads them as a flat list. Most of
these packages never reach a device: the test platform of the Android Gradle Plugin, lint, the
Kotlin compiler, the classpaths of unit and instrumented tests, the debug and profile variants and
the build and settings script classpaths. `osv` and `licenses` therefore judge a package of a
Gradle lock file only when it ships (`tools/ci/gradle_locks.py`, tests
`tools/ci/tests/test_gradle_lock_scope.py`; ruling AUD-ROOT-01/2):

* on the runtime classpath of a release build (`releaseRuntimeClasspath`, with product flavors
  `<flavor>ReleaseRuntimeClasspath`, `runtimeClasspath` of a module without build variants), or
* as `coreLibraryDesugaring`, the library the build compiles into the app.

The other packages with a finding are counted in one line per lock file and do not fail. A lock
file that names none of these configurations fails, so another variant layout cannot make the
gates read nothing; a `buildscript-gradle.lockfile` ships nothing. Because the scanner has no
such rule, the Gradle lock files go through `tools/ci/advisories.py` in the full scan too
(without `OSV_BASE` every shipped finding fails), and OSV-Scanner, which picks its parser by the
file name, gets a variant as `gradle.lockfile:<path>`. A shipped finding is fixed with a
dependency constraint in the build that resolves the package (`constraints` in
`apps/client/android/app/build.gradle.kts`) and new lock files; an accepted one goes into the
`osv-scanner.toml` next to the lock file as above.

`make licenses` judges no advisory (PL/32): OSV-Scanner has no license-only mode and also
exits 1 for a vulnerability when it checks licenses, so `tools/ci/dep_licenses.py` (tests
`tools/ci/tests/test_dep_licenses.py`) reads its JSON report and fails only for license
violations. Otherwise every new public advisory would turn the license step red on every pull
request after `osv` had let the merge base's finding pass. A scan that cannot decide fails the
step too: an exit code other than 0 or 1, a report that is not JSON, and an exit code 1 that no
license violation and no vulnerability of the report explains. A package of a Gradle lock file
that does not ship explains it only by such a finding of its own (ruling FIX-DLF/1).

Trivy runs as `trivy config` with `--skip-check-update` (misconfiguration, no advisory
database) and is not affected; `trivy-image` of the release scans the built images in full.

## Fragments

Every ticket writes its changelog entries and its rulings into files of its own, so that pull
requests that land in parallel do not conflict in one shared file (GitHub's merge ignores git
merge drivers such as `merge=union`; docs/DECISIONS.md PL/24):

* changelog: `<component>/changelog.d/<ticket>.md` next to the `CHANGELOG.md` of the release
  component (`changelog.d/<ticket>.md` at the root for the repository as a whole, the
  directories of `RELEASE_COMPONENTS` in `tools/ci/components.py`). The file holds only Keep a
  Changelog headings `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`
  and `### Security`, each followed by list items (`- `; a continuation line is indented), for
  example the line `### Added`, a blank line and `- Runs and their state machine.`.
  `make release-prep COMPONENT=<name>` puts the entries of the component's fragments at the end
  of their subsection under "Unreleased" (a missing subsection in Keep a Changelog order),
  fragments in file name order with numbers compared as numbers, and deletes the fragments;
  `make changelog-preview COMPONENT=<name>` prints that `CHANGELOG.md` without writing.
* rulings: `docs/decisions.d/<ticket>.md`, first line `# <ticket> <title>`, then the table of
  the ticket's rulings as in docs/DECISIONS.md section 10. The site lists the files on the
  generated page "Ruling log: tickets" (`tools/docs/mkdocs_ruling_fragments.py`); a committed
  `docs/decisions.d/index.md` fails the build.

`make fragments-check` (CI job `gates`) refuses a fragment with another name, place or form, a
section of a ticket or an integration wave in `docs/DECISIONS.md` (`## <ticket> ...`,
`## Integration ...`), and, for the commits of a pull request, a line added under "Unreleased"
of a `CHANGELOG.md`. Edits and deletions of existing lines pass, and so does a release commit,
which empties "Unreleased" into a version section. Not covered: two tickets that change the same
existing line still conflict; a ruling added as a row to a table of `docs/DECISIONS.md` passes
the gate (section 10 asks for the ticket file); and a conflict resolution that drops another
ticket's lines loses them unnoticed, so a branch that still has its rulings in
`docs/DECISIONS.md` moves its section into `docs/decisions.d/<ticket>.md` when it rebases.

The append-only registries that stay shared (every `CHANGELOG.md`, `docs/DECISIONS.md`, every
`migrations.sha256` and `tools/docs/language-allow.txt`) carry `merge=union` in `.gitattributes`
(docs/DECISIONS.md PL/27): when two branches append lines at the same place, a local rebase,
cherry-pick or merge keeps the lines of both sides without a conflict. GitHub ignores the
driver, so a pull request still shows the conflict until its branch is rebuilt locally. A
union does not resolve anything else: when both sides change the same line it keeps both
versions, and two rows that both sides added with the same PL number both stay, so read
the result; two migrations with the same number still fail
`migrations-lint` (`duplicate-version`), and an unsorted sum file is rewritten by
`make migrations-lock`. Code, JSON, YAML and the other Markdown documents keep the normal merge
(`tools/ci/tests/test_merge_union.py` holds the list).

## Performance (`make perf`)

`make perf` runs the load tests of every Go module with performance targets (list `PERF_MODULES`
in the root `Makefile`, today only `services/server`; the host service has no performance targets, 24):
`go test -tags perf -count=1` over `<module>/perf/...`, with the time limit `quality.perf.timeout`
per module. It is meant
for the close of every milestone and for a release, never in `gates` and never in the pre-push
hook (PLAN P-07). No workflow runs it: `release.yml` has no load test step yet, although spec 14
section 7 and ADR 0032 ask for one, so a run on the reference profile is a step by hand. The
performance targets from chapter 02 "Performance targets" apply only on
`perf.reference_profile`; on arbitrary hardware the measurements would not be comparable
(ADR 0063). That is why the output shows the note about `perf.reference_profile` before every
module.

Load tests carry the build tag `perf`, so that `make test` does not run them. Their packages
are under `<module>/perf/` and do not count toward coverage. Without a Go module,
`make perf` reports `SKIP`, as it does without a selected module from `PERF_MODULES`; a module
from `PERF_MODULES` without `perf/` is an error. Like the server gates,
`make perf` needs go, a Docker-compatible runtime and the pins.

The capacity gate (M7-18): `TestPerf_CapacitySteadyThroughput` in `perf/capacity` runs the
scenario of the capacity load test as one steady step at `perf.capacity_steady_messages_per_s`
and fails `make perf` when its goodput (messages answered within `perf.message_create_p99` per
second) falls below `perf.capacity_min_messages_per_s`; both are rows of chapter 02 section 22,
set from the measurement of M7-18 with the margin of `docs/decisions.d/M7-18.md`.

`make load-capacity` (M7-18, [tests/load/README.md](../../tests/load/README.md)) is the capacity
load test itself, not a gate: with the interface of `make portability` it installs the full stack
from the images of a release, ramps people, gateway connections and the message rate in steps
until a performance target of 02 section 17 is missed, and writes the report behind the capacity
table of [16 13](../spec/16-operations.md#13-capacity-and-resources) into `LOAD_REPORT_DIR`. It
runs on the build host against the trial release or on a GitHub-hosted runner, never in `gates`,
`check` or the pre-push hook.

`make bench-search` runs only the search load test `perf/search` (`TestPerf_Search`, M3-16) with
the same tag, time limit and results file and prints the table of its two targets
(`search.p95_target`, `search.prefix_p95_target`); it is the run by hand after a change of the
search, for tuning after a missed target and for the maintenance window of a release that changes
a search vector expression (`docs/operations/upgrade.md` section 4). Like `make perf` it is not in
`gates`, `check` or the pre-push hook.

Terminal (M2-48): TM-T16 runs in `make check` (`services/server/test/terminal/e2e/restart`) and
again under load in `make perf` as `TestChaosTMT16` in `services/server/test/chaos/terminal_test.go`
(build tag `perf`, no `-race`): the scenario file `tm-t16.yaml` on its own Compose stack of the
terminal suite with several parallel sessions that print continuously, through a server restart,
the cut of the device connection and the loss of the host network, then `bothy-host restart`. Its
database is the PostgreSQL of that stack with the image defaults (`fsync` and
`synchronous_commit` on, ADR 0063). It needs the Docker runtime of the terminal suite (section
"Skipping and failing").

Dart members (M6-12): a member with `tool/perf_macos.sh` runs its performance test in profile
mode on macOS, today the live topology of `packages/bothy_viz/harness` (derive and build per
frame of `StatsLiveFrame.load.json`; the agent trees of `StatsLiveFrame.load_tasks.json` are measured and reported only, plan row V3-127) against `viz.perf.frame_build_p95`. On another host `make perf` prints `SKIP perf-dart needs macOS`;
the CI job `apps-macos` runs the same script through `platform-tests.json` (`make
apps-platform`), there against the CI budget `viz.perf.frame_build_p95_ci`, because the
reference budget holds on reference hardware only (`make perf` sets
`BOTHY_PERF_BUDGET=reference`; docs/DECISIONS.md D-M6-12-10). The variable `PERF_HOST` (default `uname -s`) names the host system.

Since M1-72 `make perf` runs the load tests and the chaos tests (`<module>/test/chaos`, same tag)
one package after another (`go test -p 1`), then `perf/internal/report/perfreport`: it prints the
profile mode (`match`, `emulated` or `below`, ADR 0063) and one line per target with value,
threshold, comparison and pass, writes nothing but `.cache/perf/results.json`, and exits non-zero
when a target is missed or missing, the mode is `below`, or a measured database ran without
`fsync` or `synchronous_commit`. A failed chaos test fails `make perf` as well.
`services/server/perf/README.md` describes every test. `make lint` vets and lints the tagged code
(`go vet` and golangci-lint with the tag `perf` next to `contract_validate,contract_live`, and the
tag `sdkserver` of the real server of the Python SDK tests, M2-29), so it cannot rot between
milestones.

## Not in `make check`

These targets check the whole system and run only at their occasion, never in `make check`, `gates`
or the pre-push hook:

| Target | What it checks | When |
|---|---|---|
| `perf` | load tests of the performance targets of 02, the chaos tests of the event path and TM-T16 of the terminal (`TestChaosTMT16`), on `perf.reference_profile` (section above, ADR 0063) | end of a milestone, before every release, tickets that touch a performance target (PLAN P-07); by hand on a maintainer machine, in no CI workflow |
| `portability` | with `PORTABILITY_TAG` the portability test of [16 11.1](../spec/16-operations.md#111-portability-test-in-ci) ([tests/portability/README.md](../../tests/portability/README.md), M7-14): a product release installed with `install.sh` and the options of `tests/portability/install-options` for `fs` and `s3`, every version image verified by its signature before `install.sh`, the running images compared, the smoke scenario of M1-73 and the portability scenario (a run of the test adapter, an upload clean and with EICAR, search, status page), backup and restore test, telemetry through the overlay `local` without a canary, the tailnet case without an account, the digests reported; without `PORTABILITY_TAG` the Compose smoke test (`infra/compose/smoke.sh`) | release workflow (`portability.yml` after `publish` of a product tag, or by hand) |
| `release-trial` | `make release-trial COMPONENT=<server, bothy, grafana-bothy-live or host>` (`tools/ci/release_trial.py`): the release steps of a component against local throwaway targets (a local registry, a throwaway signing key), with the checks of their results ([18-release.md](../spec/18-release.md) section 6.2) | by hand on the build host before a release; refuses to run under GitHub Actions, so no CI job runs it |
| `portability-trial` | the portability test end to end against the local trial release of the product (source `release-download`), plus a forced failure that must print state and logs before the cleanup and an unsigned image that must fail before `install.sh`; refuses to run under GitHub Actions (D-W-127) | build host, tickets that change `install.sh`, the bundle, `compose.yaml` or the test |
| `tofu-vm-test` | the OpenTofu module `generic-vm` on a local VM: the product trial, a pinned Ubuntu cloud image in QEMU (KVM, HVF or TCG) with the rendered user data, the smoke probe against the stack, a second delivery over SSH that changes nothing, a wrong checksum and a wrong signature that stop the setup ([infra/tofu/test/generic-vm/README.md](../../infra/tofu/test/generic-vm/README.md)); needs QEMU on the build host and refuses to run under GitHub Actions (D-W-127) | build host, tickets that change `infra/tofu/modules/generic-vm` or the bundle |
| `console-e2e` | SEC-T05: the web console of the server image under its CSP in Chromium, Firefox and WebKit against the Compose smoke stack (`tools/console-e2e`, M6-03) | CI job `console-e2e` of `ci.yml` (also run by `build-verify.yml`) when the plan lists it ("Jobs a change needs"), feeding `ci-ok` |
| `console-web-test` | the console's browser adapter tests (`apps/console/test/web`, `@TestOn('browser')`: WebAuthn, sessionStorage, the Grafana iframe, IndexedDB of the terminal pins) in Chrome, which `make test` skips on the VM | CI job `test (apps, others)` of `ci.yml` (also run by `build-verify.yml`) in a step of its own after `test coverage`, feeding `ci-ok` |
| `runner-real-cli` | level one of the runner's real-CLI suite: the Linux x64 package of the CLI version named in `plugins/claude-code-runner/tests/real_cli/ci_cli.py`, checked against its recorded integrity, runs the contract checks (version against the pin, `--help` flags, error texts, stream fields, `check-config`, the named pipe) and background sessions against the local stand-in for the API (no login, no model call); it refuses to run outside GitHub Actions, because a background session shares the CLI's supervisor with the host user's sessions (FIX-RUNNER-BG-NO-PROMPT) | CI job `test (adapters end to end)` |
| `computer-e2e` | 27 15 row CU-T24 (CU-06): Fake-Claude's MCP client against the `bothy-computer-mcp` of the tree (`plugins/claude-code-runner/tests/computer_mcp`), then `services/server/test/terminal/e2e/computer` (build tag `computere2e`): the terminal stack with a desktop (host service with `host_service.computer_use`, the Linux test backend in Xvfb, the fixture app) and a runner machine (the runner with `runner.computer_use` and a scripted Fake-Claude); enable, open, click, type, zoom with pixel checks, lock and unlock, `stopComputerSession`, no key pressed, no image byte on the server; needs Go, uv and a Docker-compatible runtime | CI job `test (adapters end to end)` |
| `alert-e2e` | 17 10: the alert path end to end against the Compose smoke stack with the profile `observability` (`tools/observability/alert_e2e.py`, M7-20): Alertmanager refuses to start without its URL files, the owner sets up the channel "Operations", app and incoming webhook with step-up, `alert-setup.sh` writes the URLs, a test rule fires and resolves; the channel shows firing and resolved messages with origin `app`, the external stub gets only the `page` alert, the heartbeat stub the Watchdog | before a release and on a change of `infra/observability/alertmanager`, `infra/compose/alert-setup.sh` or the incoming webhooks; locally, needs `make image`; most of its run time is the `group_interval` of Alertmanager before the resolved message |
| `showcase` | `make showcase PLATFORM=<platform>[,...]` (`tools/showcase/capture.py`, M7-28): the demo instance of `make demo` started, the apps captured inside the app through Flutter's image API (`apps/client/e2e_test/showcase`, both themes, on Android also the video of one flow with the emulator's screen recorder), the console and the Grafana panel plugin in headless Chromium, every file stripped of metadata and filed with its manifest entry, the demo removed; refuses a working tree with changes outside `docs/assets/showcase` | by hand on a build host with Docker next to the platform (the Windows app on a host that runs it, D-W-128); after a change of a shown view |
| `e2e-desktop` | 15 20 "E2E on devices": the desktop app against the real server of the Compose stack of `infra/compose/e2e.sh` (installation file, smoke overlay and `test/compose.e2e.yaml` with a TLS front on `127.0.0.1`, the world job, the Fake-Agent and clamd with a test signature, so every upload is scanned as in an installation), one test per flow of `apps/client/e2e_test` (M4-34; the file flows of V3-90: a file saved again, an image scanned up to `clean` with its thumbnail, a voice message with its transcript state and a video played through file tickets, a draft attachment across a restart of the app): on the host's desktop system through `flutter drive`, headless with `E2E_DEVICE=flutter-tester`; then its terminal part `e2e-desktop-terminal`; the stacks and their temporary data are removed after the run, and the target fails when either part failed | headless every night on a Linux runner (job `headless` of `.github/workflows/e2e-desktop.yml`, not a pull request check; docs/decisions.d/AUD-misc-testing-01.md); on a desktop before a release and at the close of M4, locally; needs `make image`, Go, a Docker engine and for the device run a desktop session |
| `e2e-desktop-terminal` | 15 20 and 23.5 row "E2E" (M4-38): `tools/ci/terminal_stack.py --mode e2e` starts the client stack of the terminal (the stack of M2-48 with its TLS front and one host container, installed but not paired; the helper checks that the server knows no host and that only the TLS front publishes a port) and runs `apps/client/e2e_test/terminal_e2e_test.dart`: Alex pairs the host through the administration (the code goes to the helper's loopback endpoint, which runs `bothy-host pair` in the host container of the project), opens a shell with the step-up, runs a command, detaches, reattaches with the scrollback, exits with a code and ends the tab; the canary he typed is in none of the app's paths and none of the stack's logs, database dump, collector export or host journal | with `e2e-desktop`; on its own after a change of the terminal or the client stack |
| `e2e-mobile` | 15 20 "E2E on devices" for the phone apps (M5-11): `tools/e2e/mobile_e2e.py` starts the Compose stack of `infra/compose/e2e.sh` with the overlay `test/compose.e2e-mobile.yaml` (the E2E server build of the Go build tag `e2e`, whose push goes to the fake APNs and FCM providers of the service `fakepush`; their capture endpoint is the only extra published port, on `127.0.0.1`), an iOS simulator it creates and an Android emulator from an AVD (or the ones named by `MOBILE_E2E_UDID` and `MOBILE_E2E_SERIAL`), and runs the `patrol` suites of `apps/client/e2e_test/phone` per platform: login (address, password and TOTP, the device confirmed by a second session), the push permission dialog, a push from Sam that the runner's relay hands to the device (the Android service fetches its text from the real server; the iOS simulator shows the payload's text, its `simctl push` runs no Notification Service Extension), tapping it to the thread, sharing an image from the system share sheet, sending offline with delivery after the reconnect; then the terminal suite of M5-13 against the terminal stack of `services/server/test/terminal/clientstack` (mode `mobile`: a real host service in a container, paired through the API, needs Go): opening from M9 with the step-up, Ctrl+C from the extra keys bar, the reattach with the scrollback after a network loss, no terminal content in the app switcher picture, the reattach within `terminal.quick_reattach_window` without and after it with the step-up; a platform whose tools are missing prints a SKIP line, the target fails when no platform ran; stacks (the host container among them), devices it started and temporary data are removed after the run, also after a failing suite | nightly for Android (`.github/workflows/e2e-mobile.yml`, not a pull request check), both platforms on a macOS host with Docker, Xcode and the Android SDK before a release and at the close of M5; needs `make image` |
| `perf-desktop` | 15 19: the desktop targets `client.perf.*` from `AppConfig` measured in a profile build against the same stack (`apps/client/perf_test`, M4-34), then the terminal targets of `perf-desktop-terminal` added to the same summary; writes `apps/client/build/perf/summary.json` with the device (`PERF_DEVICE_LABEL`, `PERF_REFERENCE=1` on a reference device) and fails when a target is missed | before a release and at the close of M4; on a reference device of 15 19 |
| `perf-desktop-terminal` | 15 19 and 23.5 row "Performance" (M4-38): `client.perf.terminal_frame_to_paint_p95` (a decrypted `data` frame until the rasterization of the first frame that shows its line, p95 over at least 1000 lines of the generator's rate profile) and `client.perf.terminal_throughput_min` (bytes per second of the generator's burst profile, per acknowledged chunk, without a detach) in a profile build with `--dart-define=TERMINAL_PERF_HOOKS=true` against the client stack of the terminal with a paired host (`tools/ci/terminal_stack.py --mode perf`, `apps/client/perf_test/terminal_perf_test.dart`); fails when a target is missed. Not met: the run of M4-38 on a development machine, no reference device, measured frame to paint above `16ms` and stays red; at 60 Hz the wait for the next frame alone can take 16.7 ms, so the target or its definition is decided again (plan row V3-50) | with `perf-desktop`; on a reference device of 15 19 |

## Migrations

Flow for the migrations of a Go module (ADR 0007, gate `migrations-lint`):

1. Take the next free number of the base branch: `migrations/NNNNN_<slug>.sql`
   (five digits, slug of lowercase letters, digits and single underscores) with exactly
   one line `-- +goose Up`.
2. Call `make migrations-lock`. It enters the checksum of every new file in
   `<module>/migrations.sha256` and never changes or removes an existing line.
3. A migration that is merged in the base branch is never changed or deleted;
   a correction is a new migration.
4. If two branches chose the same number, the branch merged later renumbers its
   file, removes its own line from `migrations.sha256` and calls
   `make migrations-lock` again, before its last `make check`.
5. A draft may carry a timestamp version. The gate rejects it in every run,
   also on feature branches, because the local merge only follows after a green `make check`.

Every column `GENERATED ALWAYS AS (...)` writes `STORED`, because PostgreSQL 18 otherwise creates
a virtual column (chapter 14 "Expressions"). A statement with `CONCURRENTLY` (except
`REFRESH MATERIALIZED VIEW CONCURRENTLY`) stands in its own file with the line
`-- +goose NO TRANSACTION` (ADR 0007, rule 3). Comments, strings and quoted identifiers
do not count for either rule. The checksum file has the format of
`shasum -a 256` (two spaces, sorted by file name, line ending at the end) and is located
next to `migrations/`, so that neither the embedding pattern `*.sql` nor sqlc reads it.

From migration 00131 on (`DDL_RULES_AFTER` of the tool; the older ones were reviewed by hand),
the up part of a migration also keeps the expand rules of docs/operations/upgrade.md section 4
that a single statement shows, for every table the file does not create itself: no `DROP TABLE`,
`DROP COLUMN` or type change (`drop`, `column-type`, M1), no `RENAME` (`rename`, M2), no new
`NOT NULL` column without a default (`not-null-column`, M3), an index only `CONCURRENTLY` and one
such index per file (`index-not-concurrent`, `index-per-file`, M4), a new `FOREIGN KEY` or `CHECK`
constraint only `NOT VALID` and no `SET NOT NULL` (`constraint-not-valid`, `set-not-null`, M5). A
contract step that a later release takes on purpose names the rule and the reason in a line
`-- migrations-lint: allow <rule>: <reason>` of the file; a marker without a known rule or a reason
is a finding (`allow-marker`). Rules M6 to M12 and whether a step is safe for the previous release
stay with the review.

## Hooks

`make bootstrap` installs three hooks from `.pre-commit-config.yaml`:

| Hook | Runs | Content |
|---|---|---|
| pre-commit | on every commit, on the changed files | text rules (no en or em dashes), Stripe webhook secret format `whsec_` (`tools/hooks/secret_formats.py`), file hygiene, ruff for `tools/`, gitleaks on the staged changes |
| commit-msg | on every commit | Conventional Commits and DCO sign-off |
| pre-push | before every push | `tools/hooks/review_gate.py` (report `.review/<sha>.md` of the pushed commit starts with `Urteil: JA` (older reports: ends with it) and states no other verdict, [red-team-gate.md](red-team-gate.md)), then `make check` for the parts the push touches (`tools/hooks/push_plan.py`, [push-discipline.md](push-discipline.md#affected-only-pre-push)); a push to `build/**` runs only the fast gates and needs no report, because `build-verify.yml` runs every gate ([push-discipline.md](push-discipline.md#build-branches)) |

## Individual gates

Every gate also runs alone, for example `make lint` or `make diagrams`. For the
diagrams, `MMDC_PUPPETEER_CONFIG` can point to a Puppeteer configuration, which the diagram
tests of `make test` use too; a relative path counts from the repository root, also when a test
renders from `tools/`. If it names its own Chromium (`executablePath`), `make bootstrap`
downloads no browser; otherwise it downloads the one that matches Puppeteer. CI sets
`tools/node/puppeteer-ci.json` (Chromium without sandbox, because Ubuntu from 23.10 on keeps the
Chromium of Puppeteer from using user namespaces through AppArmor, [Puppeteer troubleshooting,
"Issues with AppArmor on Ubuntu"](https://pptr.dev/troubleshooting), retrieved 2026-10-12; only
the project's own diagrams are rendered) in every step that reaches
`make diagrams` or `make test`, that is for `make gates` (job `sonar` runs `make sonar-scan`,
which starts no tests); a test in
`tools/doccheck` holds this.

Further switches: `COMMIT_RANGE` and `DENYLIST_RANGE` (commit range instead of
`origin/main..HEAD`), `GITLEAKS_LOG_OPTS` (default `HEAD`, all refs with `--all`), `GITLEAKS_FLAGS` (for
example a JSON report), `DENYLIST_FLAGS` (for example `--reveal` locally).

## What the gates do not cover

* The diagram contrast check measures the colours of the Mermaid theme variables and of the
  `classDef` and `style` lines, not rendered pixels: the fill of a node against the canvas, text
  that Mermaid draws across a line and colours a diagram type takes from variables outside the
  checked list are not measured.
* The showcase check reads names, formats and metadata, not pixels: whether an image shows a
  host, a person or a window title is held by the capture method (inside the app, the page of a
  headless browser, the emulator's screen in demo mode) and by the review of the images; `make
  denylist` reads file names and embedded text chunks, no rendered text (no OCR).
* Links to the internet: `make linkcheck-external` when needed (R-QA-09).
* `register-check` compares only names: the machine columns of the tables in 02, nodes and
  edges of the diagram, lists of the READMEs. Prose ("Responsibility", "Reason per edge", the
  table "Ports, events and sources per module", purpose, port texts and other paragraphs of the
  READMEs) stays with review. It reports a name outside a code span only when a source knows
  it; an unknown word (such as a typo) stays with review. Its static reading approximates
  Python-Markdown (it does not read Setext headings); a test in `make test` holds that it equals
  the rendered site on the real files (DECISIONS M1-06/11). GitHub renders the READMEs as
  GitHub Flavored Markdown ([GFM spec](https://github.github.com/gfm/), retrieved 2026-10-12); what
  only GitHub shows differently from Python-Markdown is not seen by the test. It reads the
  diagram through a closed line grammar; a test with the pinned mermaid-cli holds that it equals
  Mermaid on the real diagram (needs `make bootstrap`).
  Table ownership in the query files and the alignment of the register with the tables of the
  migrations (ADR 0050) are held by `tools/docs/tests/test_table_ownership.py` in the tools
  tests, not by `register-check`. It judges only names of tables of the register after `FROM`,
  `JOIN`, `INTO`, `UPDATE` and `TABLE`, so SQL built in Go code is not covered, and the foreign
  reads of today stand in its list with their reason.
* Whether the content of an `.svg` matches what mermaid-cli would render today from its `.mmd`:
  the output depends on the browser version, so a byte comparison would differ on every
  host. Instead, `make diagrams` checks the stamp that `render_diagrams.py
  --write` writes from `.mmd` and theme (D-W-56); a hand-edited `.svg` with an old
  stamp goes unnoticed.
* `osv` and `licenses` judge the packages of a Gradle lock file that ship (section
  "Advisories"). A known vulnerability or a license outside the list in a package that only the
  build or its tests resolve (the Android Gradle Plugin and its test platform, lint, the Kotlin
  compiler, test libraries, plugins of the debug and profile variants) fails no gate; such
  packages follow the updates of the Gradle plugins that Renovate proposes once it is active, by
  hand until then ([toolchain](toolchain.md#updates), SEC-ALERTS/9).
* The Swift packages of the Apple apps are outside `licenses`: deps.dev has no license data for
  them. `osv` reads their locks, the `Package.resolved` of the iOS and the macOS workspace
  (`SWIFT_LOCKS`), which pin the remote packages of the plugins (sentry-cocoa, CocoaAsyncSocket)
  by revision; the macOS and iOS jobs resolve the workspaces from them without automatic package
  resolution and fail when a build rewrote them (`apps/client/tool/swiftpm_locked.sh`, plan row
  V3-84, docs/decisions.d/V3-NATIVE-LOCKS.md).
* The equality of local SonarQube and the cloud is checked by `make sonar-config-check`, not by
  every run (sonarqube-local.md). The plan of the SonarQube Cloud organization does not allow
  assigning the gate and profiles of `quality/sonar/` to the project, so the `sonar` job of
  `ci-ok` applies the built-in gate "Sonar way" and the built-in profiles (run of `sonar-config`
  on 2026-10-20, sonarqube-local.md section 6); the workflow lists these gaps in its job summary.
* `migrations-lint` does not check whether a migration runs on PostgreSQL; that is shown by the
  integration test with all migrations on an empty PostgreSQL 18 (ADR 0007,
  "Confirmation"). `goose validate` checks the files without a database; it comes with
  `bothy migrate validate` (PLAN M1-12) and is not yet part of `migrations-lint`.
* `migrations-lint` compares merged migrations only with `migrations.sha256` in the
  working tree, not with the state of the base branch. Anyone who changes a migration and its line in
  the checksum file by hand at the same time, removes the newest migration together with its line
  or deletes `migrations/` together with `migrations.sha256` passes the gate; the review of the diff
  must catch that.
* GitHub secret scanning has its own patterns
  ([supported patterns](https://docs.github.com/en/code-security/secret-scanning/introduction/supported-secret-scanning-patterns),
  retrieved 2026-10-11): it knows provider formats that gitleaks does not, and its
  `stripe_webhook_signing_secret` type also reports `whsec_` values shorter than the
  gitleaks rule `standard-webhooks-secret` accepts. An example in a third-party format
  can therefore pass the gates and still raise an alert on push; only the `whsec_` format has
  its own check with a wider margin (`tools/hooks/secret_formats.py`). Examples therefore
  stay short of every third-party format (CONTRIBUTING.md).
* `ops-check` checks the files with the same tools and versions as the running components, but
  does not start them. What fails only in operation (a target is unreachable, a secret is wrong, a
  component rejects a value only at start) shows in the portability test. `ops-check` does not
  check Grafana dashboards and their provisioning: `signal-check` (PLAN M1-68) checks the metric
  names and the PromQL of the dashboards, the portability test the provisioning.
* An OpenTofu module must pass `tofu init` offline. `ops-check` and `tofu-check` give `tofu` the
  local mirror of `tools/bin/tofu_providers.py` as the only provider source; before any validator
  runs it holds only the archives the lock files under `infra/tofu/test/` pin, each checked
  against its `zh:` hash (D-M7-16-2), and `ops-check` gives every validator a closed proxy. A
  provider the lock files do not pin and a remote module source therefore fail. Filling the
  mirror needs the network once per version and platform, like the tools of
  `tools/bin/tools.lock.json`.
* That no validator reaches the network is proven by a test only on macOS
  (`test_no_validator_reaches_the_network` in `tools/opscheck/tests/`, with `sandbox-exec`). On
  Linux, so in CI, there is no equivalent lock in the test; there the closed proxy and
  `GCE_METADATA_HOST` work without a proof of their own.
* `otelcol-contrib validate` accepts unknown keys under some exporters (seen on 2026-10-11 with
  0.162.0: `otlp_http`); a typo in an optional key of such an exporter shows only in operation.
