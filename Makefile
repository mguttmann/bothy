# SPDX-License-Identifier: Apache-2.0
#
# Repository gates. `make check` runs every gate; CI runs the same three targets
# `gates`, `denylist` and `sonar` (docs/quality/gates.md). Gates of a component skip
# with a SKIP line while the component has no code; a missing tool is an error.
#
# Tool versions are pinned in tools/pyproject.toml + tools/uv.lock (Python tools),
# tools/node/package.json + package-lock.json (Node tools) and tools/bin/tools.lock.json
# (release binaries with sha256). `make bootstrap` installs all of them.

SHELL := bash
.SHELLFLAGS := -euo pipefail -c
# GNU make 3.81 (macOS) ignores .SHELLFLAGS and runs `$(SHELL) -c <line>`, split at blanks,
# so the flags go into SHELL there. Only make 3.82 and later know .SHELLFLAGS and list the
# feature `oneshell`. Recipes still end each step with `|| exit 1` (docs/DECISIONS.md M1-01/8,
# M1-05/22).
ifeq ($(filter oneshell,$(.FEATURES)),)
SHELL := bash -euo pipefail
endif
.DEFAULT_GOAL := help
.DELETE_ON_ERROR:
MAKEFLAGS += --no-builtin-rules --no-print-directory

# ---- configuration (named values: docs/spec/23-quality.md) -------------------------
COMPONENTS ?= all
# Repository-wide areas whose gates run (`all`, or `tools`, or `none`); only the pre-push gate
# narrows them (tools/hooks/push_plan.py, docs/quality/push-discipline.md). CI never sets it.
AREAS ?= all
# The file hygiene hooks of `make lint` run on the files changed between these two refs instead
# of every file, when both are set (the pre-push gate sets them); CI never sets them.
LINT_FROM_REF ?=
LINT_TO_REF ?=
LINT_SCOPE = $(if $(and $(LINT_FROM_REF),$(LINT_TO_REF)),--from-ref $(LINT_FROM_REF) --to-ref $(LINT_TO_REF),--all-files)
# Shell step that sets `base` to the remote main the branch builds on: its upstream, else
# origin/main, else empty. fragments-check, commitlint and denylist take the range `$base..HEAD`
# from it unless COMMIT_RANGE or DENYLIST_RANGE names one.
git_base = base=""; if git rev-parse --abbrev-ref '@{upstream}' >/dev/null 2>&1; then base='@{upstream}'; \
  elif git rev-parse --verify -q origin/main >/dev/null; then base=origin/main; fi
COVERAGE_GO_MIN ?= 80
COVERAGE_DART_MIN ?= 80
# Time limit of `make perf` per Go module (named value quality.perf.timeout).
PERF_TIMEOUT ?= 60m
# Time limit of each Go test binary in `make test` (named value quality.test.go_timeout).
GO_TEST_TIMEOUT ?= 40m
# One shard I/N of the Go tests (CI job "test (server)"): `make test` then runs only the packages
# and package parts tools/ci/go_shards.py assigns to shard I (go_shards.py test runs them) and
# records them in GO_SHARD_RECORD; empty runs all.
GO_TEST_SHARD ?=
GO_SHARD_RECORD ?= .cache/go-shard/go-shard.txt
# One shard I/N of the tests of the Python projects PY_PROJECTS (CI job "test (Hermes adapter)"):
# `make test` then runs only the test files tools/ci/py_shards.py assigns to shard I, without the
# coverage threshold, which the merge of the shards checks; empty runs every project whole.
PY_TEST_SHARD ?=
# Python and TypeScript projects and Dart members a run leaves out, for a CI job whose neighbour
# runs them ("test (SDKs and plugins)", "test (apps)"); a new one is in no such list, so it runs.
SKIP_PROJECTS ?=
# Build tags of `make test` (G8 response validation); the shard split lists packages with them.
GO_TEST_TAGS := contract_validate
# The flags of every `go test` of `make test`, in one run or in shards.
GO_TEST_FLAGS = -race -tags $(GO_TEST_TAGS) -covermode=atomic -coverpkg=./... -coverprofile=coverage.out -timeout=$(GO_TEST_TIMEOUT)
# CI=true (GitHub Actions sets it): every `go test` of the gates runs through tools/ci/flakes.py,
# which runs it with the pinned gotestsum, reruns failed tests and records each rerun that passed
# (a flake) in FLAKE_DIR and the job summary; `flutter test` runs a failed test once more (preset
# `ci` of each member's dart_test.yaml). Without CI=true every test runs once and a failure fails
# (docs/quality/gates.md, section "Flakes").
CI ?=
FLAKE_DIR ?= .cache/flakes
FLAKES_ON := $(filter true,$(CI))
comma := ,
# Host system of the Dart performance tests: they run in profile mode on macOS only.
PERF_HOST ?= $(shell uname -s)

# Examples per operation of G7, its seed and its time limit (named values
# quality.contract.max_examples, quality.contract.seed, quality.contract.timeout). The fixed seed
# makes every run draw the same cases; CONTRACT_SEED=<n> make contract-test tries another one.
CONTRACT_MAX_EXAMPLES ?= 100
CONTRACT_SEED ?= 238
CONTRACT_TIMEOUT ?= 180m
SONAR_HOST_URL ?= http://127.0.0.1:9000
SONAR_ORGANIZATION ?=
SONAR_PROJECT_KEY ?= bothy
# Whether the scan waits for the quality gate and fails with it; ci.yml sets false on main, whose
# analysis records the overall state and the new code baseline and must not block main.
SONAR_QUALITYGATE_WAIT ?= true
SONAR_STARTUP_TIMEOUT_S ?= 300
# renovate: datasource=go depName=github.com/google/go-licenses/v2
GO_LICENSES_VERSION := v2.0.1
# renovate: datasource=go depName=golang.org/x/vuln
GOVULNCHECK_VERSION := v1.8.0
# The CodeRabbit schema that `make lint` checks .coderabbit.yaml against: the vendor's copy at a
# fixed commit, checked by its SHA-256 (#734); raise both together.
CODERABBIT_SCHEMA_URL := https://raw.githubusercontent.com/coderabbitai/awesome-coderabbit/41993ea4a799a0bc35e2da1ead3b7f7a08d7de47/schema.v2.json
CODERABBIT_SCHEMA_SHA256 := 6959497f1c31426b4d9ca8ed42313ee681030bc94204c3eebc9494a7b6d9181a
CODERABBIT_SCHEMA := .cache/schemas/coderabbit-$(CODERABBIT_SCHEMA_SHA256).json
REVIEW_BASE ?= main
# Licenses allowed for dependencies of shipped components (`make licenses`).
LICENSE_ALLOWLIST := quality/licenses/allowed.txt
DENYLIST_FLAGS ?=
GITLEAKS_FLAGS ?=
GITLEAKS_LOG_OPTS ?= HEAD

UV := uv
UVRUN := $(UV) run --project tools --locked --quiet
NODE_BIN := tools/node/node_modules/.bin
# git exports GIT_DIR and friends to hooks (the pre-push hook runs `make check`); Flutter reads
# its own version with git inside the SDK, so it runs without them (docs/DECISIONS.md D-M2-38-22).
FLUTTER := env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR -u GIT_PREFIX flutter
FETCH := $(UVRUN) python tools/bin/fetch_tools.py
# go, a Docker-compatible runtime and the pins of the server gates; a gap fails (R-QA-02).
GO_PREREQS := $(UVRUN) python tools/ci/go_prereqs.py
GO_SHARDS := $(UVRUN) python tools/ci/go_shards.py
PY_SHARDS := $(UVRUN) python tools/ci/py_shards.py
# Absolute paths: the Go tests call it from inside a module.
FLAKES := $(UV) run --project $(CURDIR)/tools --locked --quiet python $(CURDIR)/tools/ci/flakes.py
CODEGEN_CHECK := $(UVRUN) python tools/ci/codegen_check.py
MIGRATIONS_LINT := $(UVRUN) python tools/ci/migrations_lint.py
# Semgrep from its own locked project (Python 3.12, every dependency with its hash; #755).
SEMGREP := $(UV) run --project tools/semgrep --locked --quiet semgrep
# Path of a pinned release binary, resolved (and fetched on first use) inside a recipe.
tool = "$$($(FETCH) path $(1))"
# `go test` with the flags $(1) for the packages $(2); with CI=true through flakes.py (reruns and
# the flake report), with the pinned gotestsum that $(gotestsum) sets as `gts` before.
go_test = $(if $(FLAKES_ON),$(FLAKES) go --dir $(abspath $(FLAKE_DIR)) --gotestsum "$$gts" --packages "$(2)" -- $(1),go test $(1) $(2))
gotestsum = $(if $(FLAKES_ON),gts=$(call tool,gotestsum) || exit 1;,)
# A pinned Node tool must be installed (`make bootstrap`); without it the gate fails with a hint.
need_node = [ -x $(NODE_BIN)/$(1) ] || { echo "$(1): $(NODE_BIN)/$(1) not found; run \`make bootstrap\`" >&2; exit 2; }
skip = printf '  SKIP  %-14s %s\n' '$(1)' '$(2)'
want = $(if $(filter all $(1),$(COMPONENTS)),yes,)
area = $(if $(filter all $(1),$(AREAS)),yes,)
# Sets `allowed` to the allowlist joined by commas. An empty list would become `--licenses=`
# and `--allowed_licenses=`, which no longer limit the licenses, so it fails.
allowed_licenses = allowed=$$(awk '!/^\#/ && NF' $(LICENSE_ALLOWLIST) | paste -sd, -) || exit 1; \
  [ -n "$$allowed" ] || { echo "licenses: $(LICENSE_ALLOWLIST) lists no license" >&2; exit 1; }

# ---- component discovery (tracked files only, like CI) --------------------------------
GO_MODS := $(patsubst %/,%,$(sort $(dir $(shell git ls-files -- 'services/*go.mod' 2>/dev/null))))
# Modules with code per platform (the host service runs on Linux, macOS and Windows): typecheck
# and lint check them for every GOOS, so code for another platform is checked on every build host
# (docs/DECISIONS.md D-M2-42-21).
GO_CROSS_MODULES := services/host
GO_CROSS_OS := linux darwin windows
# Members of the Dart workspace; the root pubspec.yaml is the workspace itself, not a member.
DART_PKGS := $(filter-out . $(SKIP_PROJECTS),$(patsubst %/,%,$(sort $(dir $(shell git ls-files -- 'apps/*pubspec.yaml' 'packages/*pubspec.yaml' 2>/dev/null)))))
# Generated Dart files: out of the format check, the doc and style lint (root
# analysis_options.yaml) and coverage (tools/ci/lcov_filter.py); docs/DECISIONS.md D-M4-01-4.
# Gradle modules of the Dart members with JVM tests (brief M5-01): <member>/android/<module>
# with a tracked src/test/; each runs through the member's Gradle wrapper in <member>/android.
JVM_TEST_MODULES := $(sort $(shell git ls-files -- 'packages/*/android/*/src/test/*' 2>/dev/null | sed -E 's|^(packages/[^/]+/android/[^/]+)/src/test/.*|\1|'))
# Host compiler tests of the header-only code of the Windows runners (FIX-windows-dictation): each
# script builds its *_test.cpp files with CXX (default c++) and runs them, on any system.
RUNNER_TESTS := $(sort $(wildcard apps/*/windows/runner/test/run_tests.sh))
DART_GENERATED := \.(g|freezed|drift)\.dart$$|/lib/src/generated/|^(apps|packages)/[^/]+/build/
# Hand-written Dart files of the members, set in a recipe as `files`.
dart_files = files=$$(git ls-files -- $(foreach p,$(DART_PKGS),'$(p)/*.dart')) || exit 1; \
  files=$$(printf '%s\n' "$$files" | grep -Ev '$(DART_GENERATED)' || true)
PY_PROJECTS := $(filter-out $(SKIP_PROJECTS),$(patsubst %/,%,$(sort $(dir $(shell git ls-files -- 'sdk/python/pyproject.toml' 'plugins/*pyproject.toml' 2>/dev/null)))))
TS_PROJECTS := $(filter-out $(SKIP_PROJECTS),$(patsubst %/,%,$(sort $(dir $(shell git ls-files -- 'sdk/typescript/package.json' 'plugins/*package.json' 2>/dev/null)))))
# Lock files OSV-Scanner reads; named explicitly instead of a directory walk, so that
# only tracked files count and .gitignore rules of enclosing checkouts cannot hide them.
LOCK_NAMES := uv.lock package-lock.json pnpm-lock.yaml pubspec.lock go.mod
# Gradle lock files (gradle.lockfile, a variant such as gradle-firebase.lockfile and
# buildscript-gradle.lockfile). They also list what only the build and its tests resolve, so
# `osv` and `licenses` read them through tools/ci/advisories.py and tools/ci/dep_licenses.py,
# which judge the packages that ship (tools/ci/gradle_locks.py).
# tools/ci/tests/test_lock_file_gates.py holds every tracked lock file to one of the lists (with
# SWIFT_LOCKS below).
GRADLE_LOCKS := '*.lockfile'
# Those of the Dart members (the Android builds of the apps and plugins), for `licenses`.
DART_GRADLE_LOCKS := 'apps/*.lockfile' 'packages/*.lockfile'
# The Swift package locks of the Apple apps (plan row V3-84): `osv` reads them with the other
# lock files; `licenses` does not, because deps.dev has no license data for Swift packages
# (docs/decisions.d/V3-NATIVE-LOCKS.md).
SWIFT_LOCKS := '*/Package.resolved'
PRODUCT_SOURCES := $(shell git ls-files -- 'services/*.go' 'apps/*.dart' 'packages/*.dart' 'sdk/*.py' 'sdk/*.ts' 'plugins/*.py' 'plugins/*.ts' 2>/dev/null | head -n 1)
# Go modules with performance targets (docs/spec/02-architecture.md "Performance targets", R-AR-20);
# the host service has none (docs/spec/24-terminal.md), so `make perf` skips it
# (docs/DECISIONS.md D-M2-38-3). A listed module without perf/ still fails.
PERF_MODULES := services/server
PERF_MODS = $(filter $(PERF_MODULES),$(GO_MODS))
GO_ON := $(and $(GO_MODS),$(call want,server))
DART_ON := $(and $(DART_PKGS),$(call want,apps))
PY_ON := $(and $(PY_PROJECTS),$(or $(call want,sdk-python),$(call want,plugins)))
TS_ON := $(and $(TS_PROJECTS),$(or $(call want,sdk-typescript),$(call want,plugins)))
# The Python tools under tools/ (format, lint, types, tests, coverage).
TOOLS_ON := $(call area,tools)
tools_skip = $(call skip,$(1),AREAS=$(AREAS) leaves the Python tools out (pre-push gate))
# The tools tests that read source files of the components (the working name in every Go and
# Dart file, the patience of the Go test helper, the Dart sources of bothy_noise, the usage text
# of bothy-backupd, the integration test files of the client app): they run also when AREAS
# leaves the Python tools out, because a component change alone can fail them.
TOOLS_SOURCE_TESTS := ci/tests/test_product_name_places.py docs/tests/test_config_values.py \
  ci/tests/test_bothy_noise_package.py docs/tests/test_backupd_commands.py \
  ci/tests/test_integration_tests_run.py

.PHONY: help bootstrap bootstrap-ci check gates fmt fmt-check lint typecheck test coverage \
        sonar sonar-scan sonar-up sonar-down sonar-config sonar-config-check sonar-main-branch sonar-visibility sonar-new-code semgrep trivy osv discontinued gitleaks \
        gitleaks-staged denylist denylist-history licenses docs adr-index config-reference config-doc-check app-config event-catalog contract-documents apple-strings catalog catalog-check linkcheck \
        trivy-image portability portability-trial load-capacity console-e2e console-web-test alert-e2e adapters-e2e computer-e2e runner-real-cli linkcheck-external diagrams tokens api-lint api-checks api-breaking api-tables api-clients \
        runners-check release-pins install-options tofu-check tofu-vm-test templates-check commitlint fragments-check changelog-preview \
        review labels-check labels-sync tools-lock release-build release-prep release-trial scancode install-test clean \
        codegen-check arch register-check migrations-lint migrations-lock sql-visibility flag-check perf bench-search ops-check signal-check \
        print-image image image-test postgres-image postgres-image-test apps-platform device-leftovers runner-test contract-test e2e-desktop e2e-mobile perf-desktop \
        e2e-desktop-terminal perf-desktop-terminal terminal-stack demo demo-e2e showcase

help: ## Show the targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ---- setup ----------------------------------------------------------------------------
bootstrap: bootstrap-ci ## Install pinned tools and the git hooks (once per clone)
	$(UVRUN) pre-commit install --install-hooks
	@if [ -n "$${BOTHY_DENYLIST_FILE:-}" ] || [ -s .denylist-path ]; then \
	  echo "  deny list: configured"; \
	else \
	  echo "  deny list: NOT configured; set BOTHY_DENYLIST_FILE or write its path to .denylist-path"; \
	  echo "             (maintainers only; contributors see CONTRIBUTING.md)"; \
	fi
	@docker info >/dev/null 2>&1 && echo "  docker: ok (needed for make sonar-up and the server gates)" || \
	  echo "  docker: not reachable; make sonar-up and the server gates (once a Go module exists) need a Docker-compatible runtime"

bootstrap-ci: ## Install pinned tools without git hooks (CI)
	@command -v $(UV) >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/"; exit 1; }
	@node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>24||(a===24&&b>=0)?0:1)' \
	  || { echo "Node.js >= 24.0 is required"; exit 1; }
	$(UV) sync --project tools --locked --quiet
	npm ci --prefix tools/node --ignore-scripts --no-audit --no-fund --loglevel=error
	@# The browser for mermaid-cli, unless MMDC_PUPPETEER_CONFIG names its own executable.
	@if ! grep -qs executablePath "$${MMDC_PUPPETEER_CONFIG:-/dev/null}"; then \
	  $(NODE_BIN)/puppeteer browsers install chrome-headless-shell >/dev/null; fi
	$(FETCH) fetch
	@# SDK components (M2-23/8): their own locks, installed when tracked.
	@if git ls-files --error-unmatch sdk/typescript/package-lock.json >/dev/null 2>&1; then \
	  npm ci --prefix sdk/typescript --ignore-scripts --no-audit --no-fund --loglevel=error || exit 1; fi
	@if git ls-files --error-unmatch sdk/python/uv.lock >/dev/null 2>&1; then \
	  $(UV) sync --project sdk/python --locked --quiet || exit 1; fi
	@# The Hermes adapter (M2-33): its own lock, installed when tracked.
	@if git ls-files --error-unmatch plugins/hermes-adapter/uv.lock >/dev/null 2>&1; then \
	  $(UV) sync --project plugins/hermes-adapter --locked --quiet || exit 1; fi
	@# The npm programs under plugins/ (the Grafana panel plugin M7-25, the GitHub app M2-49): each
	@# tracked lock is installed after the SDK, which the GitHub app links as a local package.
	@for lock in $$(git ls-files -- 'plugins/*/package-lock.json'); do \
	  npm ci --prefix "$$(dirname "$$lock")" --ignore-scripts --no-audit --no-fund --loglevel=error || exit 1; done
	@# The SQLite libraries that the build hook of sqlite3 would download without a check go into
	@# its cache first, for this host, when Flutter is installed (RED-RUNS-2026-12-01/7).
	@if command -v flutter >/dev/null 2>&1 && git ls-files --error-unmatch pubspec.lock >/dev/null 2>&1; then \
	  $(UVRUN) python tools/ci/native_assets.py prefetch || exit 1; fi

# ---- aggregate ------------------------------------------------------------------------
# The deny list comes first: it takes seconds and fails at once when the private list is missing.
check: denylist gates sonar ## Every gate of the CI jobs of gates, denylist and sonar (before every push)
	@echo "check: all gates passed"

gates: ## All gates except denylist and sonar (CI job "gates")
# Generated code is checked before lint and type checks, so that stale generator output is
# reported as drift and not as a confusing compile error. The commit and fragment checks take
# seconds and come before the long ones. `perf` is not a gate (P-07).
gates: commitlint fragments-check fmt-check codegen-check lint typecheck arch register-check migrations-lint sql-visibility flag-check test coverage console-web-test contract-test \
       docs config-doc-check linkcheck diagrams catalog-check api-lint api-checks api-breaking ops-check signal-check \
       api-clients tokens runners-check labels-check release-pins install-options tofu-check gitleaks semgrep trivy osv licenses templates-check

# ---- code quality ---------------------------------------------------------------------
fmt: ## Format all code in place
	$(UVRUN) ruff format tools tests/portability
	$(UVRUN) ruff check --fix tools tests/portability
	@if [ -n "$(GO_ON)" ]; then for m in $(GO_MODS); do (cd $$m && gofmt -w .) || exit 1; done; fi
	@if [ -n "$(DART_ON)" ]; then $(dart_files); [ -z "$$files" ] || dart format $$files || exit 1; fi
	@if [ -n "$(PY_ON)" ]; then for p in $(PY_PROJECTS); do $(UV) run --project $$p --locked ruff format $$p || exit 1; done; fi
	@if [ -n "$(TS_ON)" ]; then for p in $(TS_PROJECTS); do npm --prefix $$p run format || exit 1; done; fi

fmt-check: ## Formatting is clean (no changes)
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,tools-format); else $(UVRUN) ruff format --check tools tests/portability; fi
	@if [ -z "$(GO_ON)" ]; then $(call skip,go-fmt,no Go module selected under services/); \
	else for m in $(GO_MODS); do out=$$(cd $$m && gofmt -l .) || exit 1; [ -z "$$out" ] || { echo "$$out"; exit 1; }; done; fi
	@if [ -z "$(DART_ON)" ]; then $(call skip,dart-format,no Dart package selected under apps/ or packages/); \
	else $(dart_files); [ -z "$$files" ] || dart format --output=none --set-exit-if-changed $$files || exit 1; fi
	@if [ -z "$(PY_ON)" ]; then $(call skip,py-format,no Python project selected under sdk/ or plugins/); \
	else for p in $(PY_PROJECTS); do $(UV) run --project $$p --locked ruff format --check $$p || exit 1; done; fi
	@if [ -z "$(TS_ON)" ]; then $(call skip,ts-format,no TypeScript project selected); \
	else for p in $(TS_PROJECTS); do npm --prefix $$p run format:check || exit 1; done; fi

lint: ## Linters: file hygiene hooks, ruff, bandit, Dockerfile pins, actionlint, zizmor, component linters
	SKIP=ruff-format,ruff-check,gitleaks-staged $(UVRUN) pre-commit run $(LINT_SCOPE) --hook-stage pre-commit
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,tools-lint); else $(UVRUN) ruff check tools tests/portability; fi
	@# Every FROM of a tracked Dockerfile is pinned by digest (SEC-SC-4, docs/spec/18-release.md "Server images").
	$(UVRUN) python tools/ci/dockerfile_pins.py
	@# Every Python noqa and Dart ignore names its rule and a reason, as nolintlint asks of Go.
	$(UVRUN) python tools/lint/suppression_reasons.py
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,tools-bandit); else $(UVRUN) bandit -q -c tools/pyproject.toml -r tools/api-checks tools/arch-check tools/bin tools/catalog tools/ci tools/console-e2e tools/configdoc tools/contract tools/denylist tools/design-tokens tools/distribution tools/doccheck tools/docs tools/e2e tools/hooks tools/lint tools/observability tools/opscheck tools/portability tools/load tools/showcase tools/signalcheck tools/sonarqube tools/templates tools/testing; fi
	$(UVRUN) check-jsonschema --builtin-schema vendor.github-issue-forms $(filter-out %/config.yml,$(wildcard .github/ISSUE_TEMPLATE/*.yml))
	$(UVRUN) check-jsonschema --builtin-schema vendor.github-issue-config .github/ISSUE_TEMPLATE/config.yml
	$(UVRUN) check-jsonschema --builtin-schema vendor.renovate renovate.json
	@# Fetched once into .cache and checked by its SHA-256 before every use; a changed file fails.
	@if [ ! -f $(CODERABBIT_SCHEMA) ]; then mkdir -p $(dir $(CODERABBIT_SCHEMA)) && \
	  curl -fsSL --retry 3 -o $(CODERABBIT_SCHEMA).tmp $(CODERABBIT_SCHEMA_URL) && \
	  mv $(CODERABBIT_SCHEMA).tmp $(CODERABBIT_SCHEMA); fi
	@$(UVRUN) python -c 'import hashlib, sys; f, want = sys.argv[1:]; got = hashlib.sha256(open(f, "rb").read()).hexdigest(); sys.exit(None if got == want else f"{f}: SHA-256 {got}, expected {want}")' $(CODERABBIT_SCHEMA) $(CODERABBIT_SCHEMA_SHA256) || { rm -f $(CODERABBIT_SCHEMA); exit 1; }
	$(UVRUN) check-jsonschema --schemafile $(CODERABBIT_SCHEMA) .coderabbit.yaml
	@# The pinned shellcheck also reads the run: blocks of the workflows; pyflakes stays off (no Python in run: blocks).
	sc=$(call tool,shellcheck) || exit 1; $(call tool,actionlint) -shellcheck="$$sc" -pyflakes= .github/workflows/*.yml
	@# Every tracked shell script, by its name (*.sh) or its first line (tools/ci/shell_scripts.py);
	@# each file's shebang selects the dialect.
	sc=$(call tool,shellcheck) || exit 1; $(UVRUN) python tools/ci/shell_scripts.py --shellcheck "$$sc"
	@if [ -n "$${GH_TOKEN:-}" ]; then $(UVRUN) zizmor --min-severity low .github/workflows .github/actions; \
	else echo "  zizmor: offline (set GH_TOKEN for the online audits)"; $(UVRUN) zizmor --offline --min-severity low .github/workflows .github/actions; fi
	@# Pins are looked up in the repository root: the lookup command uses paths relative to it.
	@if [ -z "$(GO_ON)" ]; then $(call skip,go-lint,no Go module selected); \
	else gl=$(call tool,golangci-lint) || exit 1; \
	  for m in $(GO_MODS); do (cd $$m && go vet -tags contract_validate,contract_live,perf,sdkserver,computere2e ./... && \
	    "$$gl" run --build-tags contract_validate,contract_live,perf,sdkserver,computere2e ./...) || exit 1; done; \
	  for m in $(filter $(GO_CROSS_MODULES),$(GO_MODS)); do for os in $(GO_CROSS_OS); do \
	    (cd $$m && GOOS=$$os go vet ./... && GOOS=$$os "$$gl" run ./...) || exit 1; done; done; fi
	@# One analysis at the root covers every member of the workspace (docs/DECISIONS.md D-M4-01-5).
	@if [ -z "$(DART_ON)" ]; then $(call skip,dart-lint,no Dart package selected); \
	else $(FLUTTER) pub get --enforce-lockfile && $(FLUTTER) analyze --fatal-infos || exit 1; \
	  for p in $(DART_PKGS); do if grep -q '^ *custom_lint:' $$p/pubspec.yaml; then (cd $$p && dart run custom_lint) || exit 1; fi; done; fi
	@# The hand-written Kotlin and Swift of the Dart packages: pinned ktlint (needs a JDK 17) and
	@# SwiftLint, rules in .editorconfig and .swiftlint.yml (plan row V3-81).
	@if [ -z "$(DART_ON)" ]; then $(call skip,native-lint,no Dart package selected); \
	else $(UVRUN) python tools/lint/native_lint.py $(DART_PKGS); fi
	@# bandit skips the project's virtual environment, generated code (docs/DECISIONS.md M2-23/7)
	@# and the tests of examples (docs/decisions.d/M2-37.md).
	@if [ -z "$(PY_ON)" ]; then $(call skip,py-lint,no Python project selected); \
	else for p in $(PY_PROJECTS); do $(UV) run --project $$p --locked ruff check $$p && \
	  $(UVRUN) bandit -q -r $$p -x "$$p/tests,$$p/.venv,*/generated/*,*/examples/*/tests/*" || exit 1; done; fi
	@if [ -z "$(TS_ON)" ]; then $(call skip,ts-lint,no TypeScript project selected); \
	else for p in $(TS_PROJECTS); do npm --prefix $$p run lint || exit 1; done; fi

typecheck: ## Type checks: mypy (strict), go build, flutter analyze, tsc
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,tools-types); else cd tools && uv run --locked --quiet mypy; fi
	@if [ -z "$(GO_ON)" ]; then $(call skip,go-build,no Go module selected); \
	else for m in $(GO_MODS); do (cd $$m && go build ./...) || exit 1; done; \
	  for m in $(filter $(GO_CROSS_MODULES),$(GO_MODS)); do for os in $(GO_CROSS_OS); do \
	    (cd $$m && GOOS=$$os go vet ./...) || exit 1; done; done; fi
	@if [ -z "$(DART_ON)" ]; then $(call skip,dart-types,no Dart package selected); \
	else echo "  dart types: covered by flutter analyze in make lint"; fi
	@# Inside each project: mypy finds its configuration and targets only from there.
	@if [ -z "$(PY_ON)" ]; then $(call skip,py-types,no Python project selected); \
	else for p in $(PY_PROJECTS); do (cd $$p && $(UV) run --locked --quiet mypy) || exit 1; done; fi
	@if [ -z "$(TS_ON)" ]; then $(call skip,ts-types,no TypeScript project selected); \
	else for p in $(TS_PROJECTS); do npm --prefix $$p run typecheck || exit 1; done; fi

test: ## All tests with coverage data
	@mkdir -p .cache/coverage
	@if [ -z "$(TOOLS_ON)" ]; then $(call skip,tools-test,AREAS=$(AREAS): only the tools tests that read component sources); \
	  cd tools && uv run --locked --quiet pytest -q $(TOOLS_SOURCE_TESTS); \
	else cd tools && uv run --locked --quiet pytest --cov --cov-report=xml:../.cache/coverage/tools.xml --cov-report=term; fi
	@# Prerequisites first: without a Docker runtime the integration tests fail clearly (P-09).
	@# The architecture tests of tools/archgen run the pinned go-arch-lint named by GO_ARCH_LINT.
	@# -coverpkg=./...: a statement counts as covered when any test of its module runs it, also a
	@# test in another package (a use case tested through its HTTP adapter); see PL/1.
	@# -timeout: each test binary gets GO_TEST_TIMEOUT instead of the default 10m, because the
	@# instrumentation of the whole module slows the larger packages down (PL/2); in CI a test
	@# binary that runs longer than half of it fails by name (tools/ci/flakes.py, PL/39).
	@# GO_TEST_SHARD: the same command for the packages of one shard; the CI job
	@# "test (server coverage)" merges the shards' profiles (tools/ci/go_shards.py).
	@if [ -z "$(GO_ON)" ]; then $(call skip,go-test,no Go module selected); \
	else $(GO_PREREQS) test || exit 1; gal=$(call tool,go-arch-lint) || exit 1; $(gotestsum) \
	  if [ -n "$(GO_TEST_SHARD)" ]; then mkdir -p "$(dir $(GO_SHARD_RECORD))" && : > "$(GO_SHARD_RECORD)" || exit 1; fi; \
	  for m in $(GO_MODS); do \
	    if [ -n "$(GO_TEST_SHARD)" ]; then \
	      GO_ARCH_LINT="$$gal" $(GO_SHARDS) test --shard "$(GO_TEST_SHARD)" --record "$(abspath $(GO_SHARD_RECORD))" --tags $(GO_TEST_TAGS) $(if $(FLAKES_ON),--flakes $(abspath $(FLAKE_DIR)) --gotestsum "$$gts") --module $$m $(GO_MODS) -- $(GO_TEST_FLAGS) || exit 1; \
	    else (cd $$m && GO_ARCH_LINT="$$gal" $(call go_test,$(GO_TEST_FLAGS),./...)) || exit 1; fi; done; fi
	@# --enforce-lockfile: a pubspec.lock that no longer matches pubspec.yaml fails instead of being
	@# rewritten silently, so osv and licenses always read the lock file the tests ran with.
	@# The workspace resolves once at the root (one pubspec.lock); then every member runs its tests.
	@if [ -z "$(DART_ON)" ]; then $(call skip,dart-test,no Dart package selected); \
	else for p in $(DART_PKGS); do \
	  [ -d $$p/test ] || { echo "$$p: no test/ directory (docs/spec/23-quality.md, 3)" >&2; exit 1; }; done; \
	  $(FLUTTER) pub get --enforce-lockfile || exit 1; \
	  $(if $(FLAKES_ON),mkdir -p .cache/dart-reports && printf 'add_presets: [ci]\n' > .cache/dart-reports/ci.yaml || exit 1;) \
	  for p in $(DART_PKGS); do \
	    $(if $(FLAKES_ON),r="$(CURDIR)/.cache/dart-reports/$$(printf '%s' "$$p" | tr / -).json"; rm -f "$$r";) \
	    rc=0; (cd $$p && $(if $(FLAKES_ON),DART_TEST_CONFIG="$(CURDIR)/.cache/dart-reports/ci.yaml") \
	      $(FLUTTER) test --coverage $(if $(FLAKES_ON),--file-reporter "json:$$r")) || rc=1; \
	    $(if $(FLAKES_ON),$(FLAKES) dart --dir $(abspath $(FLAKE_DIR)) --package $$p "$$r" || exit 1;) \
	    [ $$rc -eq 0 ] || exit 1; done; fi
	@# JVM tests of the Android code (brief M5-01): without a JDK 17 or the Android SDK
	@# (ANDROID_HOME) the Gradle wrapper fails, and so does this gate (P-09).
	@if [ -z "$(DART_ON)" ]; then $(call skip,jvm-test,no Dart package selected); \
	elif [ -z "$(JVM_TEST_MODULES)" ]; then $(call skip,jvm-test,no Gradle module with src/test under packages/*/android); \
	else for m in $(JVM_TEST_MODULES); do \
	  (cd $${m%/*} && ./gradlew --no-daemon --quiet --console=plain -p $${m##*/} testDebugUnitTest) || exit 1; done; fi
	@if [ -z "$(DART_ON)" ]; then $(call skip,runner-test,no Dart package selected); \
	else $(MAKE) --no-print-directory runner-test || exit 1; fi
	@if [ -z "$(PY_ON)" ]; then $(call skip,py-test,no Python project selected); \
	else for p in $(PY_PROJECTS); do $(if $(PY_TEST_SHARD),$(PY_SHARDS) test --project $$p $(PY_TEST_SHARD),(cd $$p && $(UV) run --locked pytest --cov --cov-report=xml:coverage.xml)) || exit 1; done; fi
	@if [ -z "$(TS_ON)" ]; then $(call skip,ts-test,no TypeScript project selected); \
	else for p in $(TS_PROJECTS); do npm --prefix $$p test || exit 1; done; fi
	@# The setup wizard infra/compose/install.sh with stubs, in a pinned container (docs/quality/gates.md),
	@# with the area tools only: in CI once in test (tools), not in every test job (ci-gates-17).
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,install-test); \
	elif [ ! -f infra/compose/test/install/run.sh ]; then $(call skip,install-test,no tests of infra/compose/install.sh); \
	else $(MAKE) --no-print-directory install-test || exit 1; fi

# G7 (06 "Contract tests and gate"): the Go test starts the server of this tree with a throwaway
# PostgreSQL and runs tools/contract/live_contract.py (Schemathesis) against it; G8 validates its
# responses on the server side (tag contract_validate).
contract-test: ## Contract tests G7: Schemathesis against the server of this tree (Docker runtime)
	@if [ -z "$(GO_ON)" ]; then $(call skip,contract-test,no Go module selected); \
	else $(GO_PREREQS) test || exit 1; $(gotestsum) \
	  cd services/server && CONTRACT_MAX_EXAMPLES=$(CONTRACT_MAX_EXAMPLES) CONTRACT_SEED=$(CONTRACT_SEED) $(call go_test,-count=1 -tags contract_validate$(comma)contract_live \
	    -run '^TestG7_' -timeout $(CONTRACT_TIMEOUT),./test/contract/...) || exit 1; fi

coverage: test ## Coverage thresholds (named values quality.coverage.*)
	@if [ -z "$(TOOLS_ON)" ]; then $(call tools_skip,tools-coverage); \
	else cd tools && uv run --locked --quiet coverage report >/dev/null && echo "  tools coverage: ok (fail_under in tools/pyproject.toml)"; fi
	@# Production code only: packages under <module>/test/ and <module>/perf/ are test code
	@# (docs/spec/02-architecture.md "Code layout"), and generated files (*.gen.go, docs/DECISIONS.md
	@# M1-05/7 and M1-17, and *_gen.go of catalogen and designkeysgen) are not hand-written code.
	@# The total comes from a filtered copy;
	@# coverage.out stays as go test wrote it, so SonarQube reads the same file in
	@# `make check` and in the CI job sonar, which scans the reports of the job gates.
	@if [ -z "$(GO_ON)" ]; then $(call skip,go-coverage,no Go module selected); \
	else for m in $(GO_MODS); do \
	  mod=$$(awk '$$1 == "module" { gsub(/"/, "", $$2); print $$2; exit }' $$m/go.mod); \
	  [ -n "$$mod" ] || { echo "coverage: no module path in $$m/go.mod" >&2; exit 1; }; \
	  f=$$(mktemp "$${TMPDIR:-/tmp}/bothy-coverage.XXXXXX") || exit 1; \
	  awk -v p="$$mod/" 'NR == 1 || (index($$0, p "test/") != 1 && index($$0, p "perf/") != 1 && index($$0, ".gen.go:") == 0 && index($$0, "_gen.go:") == 0)' \
	    $$m/coverage.out > "$$f" || { rm -f "$$f"; exit 1; }; \
	  out=$$(cd $$m && go tool cover -func="$$f") || { rm -f "$$f"; exit 1; }; rm -f "$$f"; \
	  total=$$(printf '%s\n' "$$out" | awk '/^total:/ {sub("%","",$$3); print $$3}'); \
	  [ -n "$$total" ] || { echo "coverage: go tool cover printed no total for $$m" >&2; exit 1; }; \
	  awk -v t="$$total" -v min=$(COVERAGE_GO_MIN) -v m=$$m 'BEGIN { if (t+0 < min) { printf "%s: coverage %s%% < %s%%\n", m, t, min; exit 1 } }' || exit 1; done; fi
	@# Generated files leave the sum first (tools/ci/lcov_filter.py, docs/DECISIONS.md D-M4-01-4).
	@if [ -z "$(DART_ON)" ]; then $(call skip,dart-coverage,no Dart package selected); \
	else for p in $(DART_PKGS); do \
	  [ -f $$p/coverage/lcov.info ] || { echo "$$p: coverage/lcov.info is missing; make test writes it" >&2; exit 1; }; \
	  sums=$$($(UVRUN) python tools/ci/lcov_filter.py --totals $$p/coverage/lcov.info) || exit 1; \
	  [[ "$$sums" =~ ^[0-9]+\ [0-9]+$$ ]] || { echo "coverage: tools/ci/lcov_filter.py printed no totals for $$p" >&2; exit 1; }; \
	  awk -v s="$$sums" -v min=$(COVERAGE_DART_MIN) -v p=$$p 'BEGIN { split(s, a, " "); lf = a[1]; lh = a[2]; pct = lf ? 100*lh/lf : 100; if (pct < min) { printf "%s: coverage %.1f%% < %s%%\n", p, pct, min; exit 1 } }' || exit 1; done; fi
	@[ -z "$(PY_ON)$(TS_ON)" ] || echo "  python/typescript components enforce their threshold in their own test config"

fragments-check: ## Changelog and ruling fragments are well formed; a pull request adds no entry to a CHANGELOG.md or DECISIONS.md directly (PL/24); every release section of every CHANGELOG.md starts with a summary for users (M7-28)
	@# The same range as commitlint: COMMIT_RANGE in CI, else the commits not yet on the remote main.
	@$(git_base); \
	range="$${COMMIT_RANGE:-$${base:+$$base..HEAD}}"; \
	$(UVRUN) python tools/ci/fragments.py check $${range:+--range "$$range"}
	@# Every release section starts with a "Summary: " line for users (brief M7-28 requirement 15).
	$(UVRUN) python tools/ci/changelog_summary.py

changelog-preview: ## The CHANGELOG.md of a component with its fragments assembled, on stdout (writes nothing): make changelog-preview COMPONENT=<name>
	@[ -n "$${COMPONENT:-}" ] || { echo "usage: make changelog-preview COMPONENT=<name>"; exit 2; }
	@$(UVRUN) python tools/ci/fragments.py assemble --component "$$COMPONENT" --print

commitlint: ## Conventional Commits and DCO sign-off for commits not yet on the remote main
	@$(git_base); \
	range="$${COMMIT_RANGE:-$${base:+$$base..HEAD}}"; \
	if [ -z "$$range" ]; then $(call skip,commitlint,no remote main yet; the commit-msg hook checks each commit); \
	else $(UVRUN) python tools/hooks/commit_msg.py --range "$$range" --require-signoff \
	  $${PR_AUTHOR:+--pr-author "$$PR_AUTHOR"}; fi
	@# CI sets PR_AUTHOR to the pull request author: a dependency bot's own commits need no
	@# sign-off in its own pull request (D-DEPS-3).
	@# The pull request title becomes the squash commit on main (CI sets PR_TITLE).
	@if [ -n "$${PR_TITLE:-}" ]; then f=$$(mktemp); printf '%s\n' "$$PR_TITLE" > "$$f"; \
	  rc=0; $(UVRUN) python tools/hooks/commit_msg.py "$$f" || rc=$$?; rm -f "$$f"; exit $$rc; fi
	@# So does the body (CI sets PR_BODY): it needs a DCO sign-off unless a bot opened the pull
	@# request (#872). PR_TITLE marks a pull request; an empty body fails.
	@if [ -n "$${PR_TITLE:-}" ]; then f=$$(mktemp); printf '%s\n' "$${PR_BODY:-}" > "$$f"; \
	  rc=0; $(UVRUN) python tools/hooks/commit_msg.py --pr-body "$$f" --pr-author "$${PR_AUTHOR:-}" || rc=$$?; \
	  rm -f "$$f"; exit $$rc; fi

# ---- server gates ---------------------------------------------------------------------
# Each server gate checks its prerequisites first (go, a Docker-compatible runtime, the pins
# of go-arch-lint and sqlc; tools/ci/go_prereqs.py). Every step ends with `|| exit 1`, so a
# recipe stops on its own even in a shell without errexit (docs/DECISIONS.md M1-01/8); the
# flags in SHELL (top of this file, also for GNU make 3.81) are the second line of defence.
codegen-check: ## Generated code equals a fresh generation (sqlc, go generate, flutter gen-l10n, Pigeon, drift, Riverpod, the domain tables, the contract copy of the fake)
	@if [ -z "$(GO_ON)" ]; then $(call skip,codegen-check,no Go module selected under services/); \
	else $(GO_PREREQS) codegen-check || exit 1; \
	  gal=$(call tool,go-arch-lint) || exit 1; sqlc=$(call tool,sqlc) || exit 1; \
	  for m in $(GO_MODS); do \
	    if [ -f $$m/sqlc.yaml ]; then $(CODEGEN_CHECK) --dir $$m -- "$$sqlc" generate -f sqlc.yaml || exit 1; fi; \
	    PATH="$$(dirname "$$gal"):$$(dirname "$$sqlc"):$$PATH" $(CODEGEN_CHECK) --dir $$m -- go generate ./... || exit 1; \
	  done; fi
	@# Localizations: each Dart member with an l10n.yaml runs `flutter gen-l10n` in a temporary
	@# copy; an untranslated message or a stale lib/src/generated/ fails (docs/DECISIONS.md D-M4-06-2).
	@if [ -z "$(DART_ON)" ]; then $(call skip,codegen-dart,no Dart package selected); \
	else l10n=""; for p in $(DART_PKGS); do [ ! -f $$p/l10n.yaml ] || l10n="$$l10n $$p"; done; \
	  if [ -z "$$l10n" ]; then $(call skip,codegen-dart,no Dart member with l10n.yaml); \
	  else for p in $$l10n; do $(UVRUN) python tools/ci/l10n_check.py --dir $$p || exit 1; done; fi; fi
	@# The permission texts of the iOS runner from the ARB files (brief M5-07): InfoPlist.strings
	@# per language and the English values in Info.plist; Python only, so it runs for every selection.
	@if [ ! -f apps/client/ios/Runner/Info.plist ]; then $(call skip,codegen-info-plist,apps/client/ios is not tracked); \
	else $(UVRUN) python tools/ci/info_plist_strings.py --check || exit 1; fi
	@# Pigeon channels of the Dart members (briefs M4-10, M4-11): every tracked pigeons/*.dart is generated
	@# again and the Dart output formatted, as the generation step in the member's README does.
	@# The comparison covers every output under the member (Dart, Swift and the C++ of windows/).
	@if [ -z "$(DART_ON)" ]; then $(call skip,codegen-pigeon-dart,no Dart package selected under apps/ or packages/); \
	else inputs=$$(git ls-files -- $(foreach p,$(DART_PKGS),'$(p)/pigeons/*.dart')) || exit 1; \
	  if [ -z "$$inputs" ]; then $(call skip,codegen-pigeon-dart,no Pigeon input under pigeons/); \
	  else $(FLUTTER) pub get --enforce-lockfile >/dev/null || exit 1; \
	    for f in $$inputs; do p=$${f%/pigeons/*}; \
	      $(CODEGEN_CHECK) --dir $$p -- sh -c 'dart run pigeon --input "$$1" && dart format lib/src/generated >/dev/null' pigeon "$${f#$$p/}" || exit 1; \
	    done; fi; fi
	@# drift of the Dart members with a drift build.yaml (brief M4-12): build_runner writes the
	@# database code and `drift_dev make-migrations` the stored schema file and the schema helpers
	@# of the migration tests; both must equal a fresh generation, so a changed table without a
	@# new schema version fails (docs/DECISIONS.md D-M4-12-7).
	@if [ -z "$(DART_ON)" ]; then $(call skip,codegen-drift-dart,no Dart package selected under apps/ or packages/); \
	else drift=""; for p in $(DART_PKGS); do ! grep -qs 'drift_dev:' $$p/build.yaml || drift="$$drift $$p"; done; \
	  if [ -z "$$drift" ]; then $(call skip,codegen-drift-dart,no Dart member with a drift build.yaml); \
	  else flutter pub get --enforce-lockfile >/dev/null || exit 1; \
	    for p in $$drift; do \
	      $(CODEGEN_CHECK) --dir $$p -- sh -c 'dart run build_runner build && dart run drift_dev make-migrations' || exit 1; \
	    done; fi; fi
	@# Riverpod providers of the Dart members with riverpod_generator (brief M4-18): build_runner
	@# writes the *.g.dart files of the providers, formatted as `make fmt` formats them; they must
	@# equal a fresh generation, so a changed provider without regeneration fails.
	@if [ -z "$(DART_ON)" ]; then $(call skip,codegen-riverpod-dart,no Dart package selected under apps/ or packages/); \
	else rp=""; for p in $(DART_PKGS); do ! grep -qs 'riverpod_generator:' $$p/pubspec.yaml || rp="$$rp $$p"; done; \
	  if [ -z "$$rp" ]; then $(call skip,codegen-riverpod-dart,no Dart member with riverpod_generator); \
	  else flutter pub get --enforce-lockfile >/dev/null || exit 1; \
	    for p in $$rp; do \
	      $(CODEGEN_CHECK) --dir $$p -- sh -c 'dart run build_runner build && dart format lib >/dev/null' || exit 1; \
	    done; fi; fi
	@# The tables of packages/domain: AppConfig from the configuration reference and the event
	@# catalogue from actions.yaml (docs/DECISIONS.md D-M4-08-3, D-M4-08-5). Python only, so
	@# they run for every component selection; a reference row added without regeneration fails.
	@# event_copies.py holds the hand-kept lists of the durable event types (TypeScript SDK,
	@# sync_engine) equal to the catalogue, whichever component a change selects (docs/decisions.d/M3-19.md D-M3-19-23).
	@if [ ! -f packages/domain/pubspec.yaml ]; then $(call skip,codegen-domain,packages/domain is not tracked); \
	else $(UVRUN) python tools/configdoc/app_config.py --check || exit 1; \
	  $(UVRUN) python tools/catalog/event_catalog_dart.py --check || exit 1; \
	  $(UVRUN) python tools/catalog/event_copies.py || exit 1; fi
	@# The copy of docs/api/ in the fake server (packages/fake_server), which the app's
	@# integration tests read inside the macOS app sandbox (docs/DECISIONS.md D-M4-18-17);
	@# Python only, like above.
	@if [ ! -f packages/fake_server/pubspec.yaml ]; then $(call skip,codegen-contract,packages/fake_server is not tracked); \
	else $(UVRUN) python tools/catalog/contract_documents_dart.py --check || exit 1; fi
	@# The native push strings of iOS and macOS from the ARB files of packages/l10n (brief M5-04
	@# Design note 6); Python only, so a changed text without regeneration fails on any selection.
	@if [ ! -f packages/l10n/pubspec.yaml ]; then $(call skip,codegen-apple-strings,packages/l10n is not tracked); \
	else $(UVRUN) python tools/catalog/apple_strings.py --check || exit 1; fi
	@# The hand-kept copies of the app histogram bounds and the notification kinds in Swift,
	@# Kotlin and Dart equal the server's (finding client-native-7); Python only, like above.
	@if [ ! -f apps/client/pubspec.yaml ]; then $(call skip,codegen-native-copies,apps/client is not tracked); \
	else $(UVRUN) python tools/catalog/native_copies.py || exit 1; fi

arch: ## Module boundaries: Go modules (go-arch-lint, from the module register) and the Dart workspace (tools/arch-check)
	@# go-arch-lint does not follow a linked directory but attributes it by the path of the link,
	@# while the compiler builds the code behind it; so no symbolic link may sit below a module
	@# (docs/DECISIONS.md M1-05/24). Only editor lock files pass: dangling links named .#*, behind
	@# which nothing can be built. go-arch-lint stops at any dangling link below a ** component,
	@# so with lock files it checks a copy without them and names the files of the module (M1-05/27).
	@if [ -z "$(GO_ON)" ]; then $(call skip,arch,no Go module selected under services/); \
	else $(GO_PREREQS) arch || exit 1; gal=$(call tool,go-arch-lint) || exit 1; \
	  for m in $(GO_MODS); do \
	    [ -f $$m/.go-arch-lint.yml ] || { echo "arch: $$m/.go-arch-lint.yml is missing (generated from $$m/architecture/modules.yaml, docs/spec/02-architecture.md \"Automatic check of the rules\")" >&2; exit 1; }; \
	    links=$$(cd $$m && find . -type l \( ! -name '.#*' -o -exec test -e {} \; \) -print) || exit 1; \
	    [ -z "$$links" ] || { printf 'arch: %s has symbolic links; go-arch-lint does not follow them, the Go compiler does (docs/quality/gates.md):\n%s\n' "$$m" "$$links" >&2; exit 1; }; \
	    locks=$$(cd $$m && find . -type l -name '.#*' -print) || exit 1; \
	    if [ -z "$$locks" ]; then \
	      (cd $$m && "$$gal" check --project-path "$$(pwd -P)" --arch-file .go-arch-lint.yml --output-color=false) || exit 1; \
	    else \
	      printf 'arch: %s: checking a copy without the editor lock files:\n%s\n' "$$m" "$$locks" >&2; \
	      dir=$$(cd $$m && pwd -P) || exit 1; copy=$$(mktemp -d) || exit 1; \
	      { tar -cf "$$copy/m.tar" --exclude='.#*' -C "$$dir" . && mkdir "$$copy/m" && tar -xf "$$copy/m.tar" -C "$$copy/m" \
	        && view=$$(cd "$$copy/m" && pwd -P); } || { rm -rf "$$copy"; exit 1; }; \
	      out=$$(cd "$$view" && "$$gal" check --project-path "$$view" --arch-file .go-arch-lint.yml --output-color=false 2>&1) && rc=0 || rc=$$?; \
	      rm -rf "$$copy"; printf '%s\n' "$${out//"$$view"/$$dir}"; [ "$$rc" -eq 0 ] || exit 1; \
	    fi; \
	  done; fi
	@# The counters scans of the server type-check the whole module; they run here without the race
	@# detector, because under -race in the test shards they outgrew the time budget (PL/42).
	@if [ -n "$(GO_ON)" ] && [ -n "$(filter services/server,$(GO_MODS))" ]; then \
	  (cd services/server && go test -count=1 -tags $(GO_TEST_TAGS) ./test/countersscan/) || exit 1; fi
	@# The dependency rules of docs/spec/15-client-architecture.md 3.1 for every member of the Dart
	@# workspace, from tools/arch-check/rules.yaml (docs/DECISIONS.md D-M4-01-3).
	@# Then VZ-T16 (docs/spec/25-visualization.md 12, SEC-VZ-1): no WebView and no iframe in apps/client.
	@if [ -z "$(DART_ON)" ]; then $(call skip,arch-dart,no Dart package selected under apps/ or packages/); \
	else $(UVRUN) python tools/arch-check/arch_check.py || exit 1; \
	  $(UVRUN) python tools/arch-check/no_webview.py || exit 1; fi

# Repository-wide like catalog-check: no SKIP, a missing source fails (exit 2).
register-check: ## Module register equals 03, actions.yaml, the tables of 02, the component diagram and the module READMEs (ADR 0050)
	$(UVRUN) python tools/doccheck/register_check.py

migrations-lint: ## Migration rules: sequential numbers, locked checksums, STORED, NO TRANSACTION (ADR 0007)
	@if [ -z "$(GO_ON)" ]; then $(call skip,migrations-lint,no Go module selected under services/); \
	else $(GO_PREREQS) migrations-lint || exit 1; \
	  for m in $(GO_MODS); do \
	    if [ ! -d $$m/migrations ] && [ ! -e $$m/migrations.sha256 ]; then \
	      printf '  SKIP  %-14s %s\n' migrations-lint "$$m has no migrations/ directory yet"; \
	    else $(MIGRATIONS_LINT) check --dir $$m/migrations --sum $$m/migrations.sha256 || exit 1; fi; \
	  done; fi

# AZ-P12 (07 "Query pattern" rule 1): every reading sqlc query on a content table carries the
# visibility predicate or stands on the reviewed exception list tools/lint/sql_visibility.yaml.
sql-visibility: ## SQL visibility predicate on content tables (AZ-P12)
	@if [ -z "$(GO_ON)" ]; then $(call skip,sql-visibility,no Go module selected under services/); \
	else $(UVRUN) python tools/lint/sql_visibility.py || exit 1; fi

# Repository-wide like register-check: the server module decides, not COMPONENTS (gates.md
# "Skipping and failing"). ADR 0064: no registered release flag outlives its remove_by.
flag-check: ## Feature flag registry valid, no release flag past remove_by, configuration.md 7 equal (ADR 0064)
	@if ! git ls-files --error-unmatch services/server/go.mod >/dev/null 2>&1; then $(call skip,flag-check,no server module); \
	else (cd services/server && go run ./tools/flagcheck -version-file VERSION \
	  -config-doc ../../docs/operations/configuration.md -modules architecture/modules.yaml) || exit 1; fi

migrations-lock: ## Record the checksums of new migrations in <module>/migrations.sha256 (not a gate)
	@found=""; for m in $(GO_MODS); do \
	  if [ -d $$m/migrations ]; then found=1; \
	    $(MIGRATIONS_LINT) lock --dir $$m/migrations --sum $$m/migrations.sha256 || exit 1; fi; \
	done; [ -n "$$found" ] || echo "  migrations-lock: no Go module with a migrations/ directory"

perf: ## Load and chaos tests against the performance targets (end of a milestone and releases, not a gate; P-07)
	@if [ -z "$(GO_ON)" ]; then $(call skip,perf,no Go module selected under services/); \
	elif [ -z "$(PERF_MODS)" ]; then $(call skip,perf,no Go module with performance targets selected); \
	else $(GO_PREREQS) perf || exit 1; \
	  for m in $(PERF_MODS); do \
	    [ -d $$m/perf ] || { echo "perf: $$m/perf does not exist; load tests live there (docs/spec/02-architecture.md \"Performance targets\")" >&2; exit 1; }; \
	    echo "  perf: targets hold only on perf.reference_profile (mode match or emulated, ADR 0063)"; \
	    rm -f .cache/perf/results.json; \
	    rc=0; (cd $$m && go test -tags perf -count=1 -p 1 -timeout $(PERF_TIMEOUT) ./perf/... ./test/chaos/...) || rc=1; \
	    (cd $$m && go run ./perf/internal/report/perfreport) || rc=1; \
	    [ $$rc -eq 0 ] || exit 1; \
	  done; fi
	@# Dart members run their performance test in profile mode on macOS (`tool/perf_macos.sh`
	@# of the member, for example the live topology of bothy_viz, brief M6-12 design note 6);
	@# other hosts print a SKIP line, the CI job apps-macos is the evidence there. `make perf` is
	@# the run on reference hardware, so it holds the reference budget (D-M6-12-10).
	@if [ -z "$(DART_ON)" ]; then $(call skip,perf-dart,no Dart package selected); \
	else found=""; for p in $(DART_PKGS); do \
	    if [ -f $$p/tool/perf_macos.sh ]; then found="$$found $$p"; fi; done; \
	  if [ -z "$$found" ]; then $(call skip,perf-dart,no Dart member with tool/perf_macos.sh); \
	  elif [ "$(PERF_HOST)" != Darwin ]; then $(call skip,perf-dart,needs macOS (CI job apps-macos)); \
	  else for p in $$found; do BOTHY_PERF_BUDGET=reference sh $$p/tool/perf_macos.sh || exit 1; done; fi; fi
	@# The phone targets client.perf.* of 15 19 (M5-11): a member's tool/mobile_perf.sh runs a
	@# profile build on an attached physical device on any host; only a reference device of its
	@# list counts, any other device ends "not proven" and fails here (ADR 0063: it does not end
	@# green). Without a physical device the script prints its own SKIP line.
	@# Its `flutter devices` starts an adb server that outlives the run, so the leftover check ends
	@# the adb, flutter_tester and emulator processes the step started, also after a failure or a
	@# signal (FIX-no-adb-host).
	@if [ -n "$(DART_ON)" ]; then since=$$(date +%s); \
	  trap '$(UVRUN) python tools/ci/device_leftovers.py --since '"$$since"' --root "$(CURDIR)"' EXIT; \
	  trap 'exit 1' INT TERM HUP; \
	  for p in $(DART_PKGS); do \
	    if [ -f $$p/tool/mobile_perf.sh ]; then bash $$p/tool/mobile_perf.sh || exit 1; fi; done; fi

bench-search: ## The search load test perf/search alone, by hand (make perf runs it too; not a gate, P-07)
	@if [ -z "$(GO_ON)" ]; then $(call skip,bench-search,no Go module selected under services/); \
	elif [ -z "$(PERF_MODS)" ]; then $(call skip,bench-search,no Go module with performance targets selected); \
	else $(GO_PREREQS) bench-search || exit 1; \
	  for m in $(PERF_MODS); do \
	    [ -d $$m/perf/search ] || { echo "bench-search: $$m/perf/search does not exist (brief M3-16)" >&2; exit 1; }; \
	    echo "  bench-search: targets hold only on perf.reference_profile (mode match or emulated, ADR 0063)"; \
	    rm -f .cache/perf/results.json; \
	    rc=0; (cd $$m && go test -tags perf -count=1 -timeout $(PERF_TIMEOUT) -run '^TestPerf_Search$$' ./perf/search/) || rc=1; \
	    (cd $$m && go run ./perf/internal/report/perfreport -required search.p95_target,search.prefix_p95_target) || rc=1; \
	    [ $$rc -eq 0 ] || exit 1; \
	  done; fi

# ---- documentation --------------------------------------------------------------------
docs: ## Documentation site builds strictly with the API references and the Dart API pages; ADR index is current; problem codes registered; brief dependencies consistent; register IDs unique; risk ranking and the list behind its last rank follow the register ratings; no German text in tracked files (D-W-94) and every reference into docs/spec resolves; no external assets; the showcase files match their manifest and carry no metadata
	$(UVRUN) python tools/docs/language_check.py --spec-refs
	$(UVRUN) python tools/docs/adr_index.py --check
	git ls-files -z -- '*.md' docs/api/openapi.yaml docs/api/asyncapi.yaml | xargs -0 $(UVRUN) python tools/docs/problem_code_refs.py
	$(UVRUN) python tools/docs/brief_deps.py
	$(UVRUN) python tools/docs/register_ids.py
	$(UVRUN) python tools/docs/risk_ranking.py
	$(UVRUN) python tools/docs/terminal_catalogue.py --check
	@# The showcase images and video: listed in their manifest, PNG or MP4 without metadata (M7-28).
	$(UVRUN) python tools/showcase/showcase_cli.py check
	@# docs/reference/dart-api.md links the generated Dart API pages, so they are built for every
	@# component selection, not only for `apps` (docs/DECISIONS.md D-M4-01-6).
	@if [ -z "$(DART_PKGS)" ]; then $(call skip,dart-api-docs,no Dart package tracked under apps/ or packages/); \
	else $(UVRUN) python tools/docs/dart_api_docs.py --out docs/api/dart || exit 1; fi
	@# The typedoc reference of the TypeScript SDK goes to sdk/typescript/build/reference/; the
	@# hook tools/docs/mkdocs_sdk_reference.py mounts it and fails without it (D-M2-30-13).
	@if git ls-files --error-unmatch sdk/typescript/package.json >/dev/null 2>&1; then \
	  npm --prefix sdk/typescript run docs || exit 1; \
	else $(call skip,ts-reference,sdk/typescript/package.json is not tracked); fi
	@# No --quiet: it hides the warnings that --strict turns into a failure.
	$(UVRUN) mkdocs build --strict --site-dir site
	@# The site bundles every script, stylesheet and font; nothing loads from another origin.
	$(UVRUN) python tools/docs/external_assets_check.py site

adr-index: ## Regenerate the ADR index in docs/adr/README.md
	$(UVRUN) python tools/docs/adr_index.py

config-reference: ## Regenerate section 4 of docs/operations/configuration.md from the schema and the chapter tables
	$(UVRUN) python tools/configdoc/configdoc.py

config-doc-check: ## Configuration reference matches schema, chapter tables, planned.yaml, retired.yaml and Compose (D1 to D10)
	@# Reads the committed services/server/architecture/config-schema.json, so no Go toolchain is
	@# needed; make codegen-check keeps that file equal to the schema in the code.
	$(UVRUN) python tools/configdoc/configdoc.py --check

catalog: ## Regenerate the tables of chapter 05 and the lists in docs/api/redocly.yaml from docs/spec/actions.yaml
	$(UVRUN) python tools/catalog/action_catalog.py generate

catalog-check: ## Action catalogue valid and its generated copies current (ADR 0049)
	$(UVRUN) python tools/catalog/action_catalog.py check

app-config: ## Regenerate the AppConfig key table of packages/domain from the configuration reference
	$(UVRUN) python tools/configdoc/app_config.py

event-catalog: ## Regenerate the event catalogue of packages/domain from docs/spec/actions.yaml
	$(UVRUN) python tools/catalog/event_catalog_dart.py

contract-documents: ## Regenerate the copy of docs/api/ in the fake server of packages/fake_server
	$(UVRUN) python tools/catalog/contract_documents_dart.py

apple-strings: ## Regenerate the native push strings of iOS, macOS and Android from the ARB files
	$(UVRUN) python tools/catalog/apple_strings.py

linkcheck: ## Local links and anchors of every tracked Markdown file (offline); no link to the placeholder repository
	@# docs/reference/dart-api.md links the generated Dart API pages; `make docs` builds them, and
	@# a run without them builds them first (docs/DECISIONS.md D-M4-01-6).
	@if [ -n "$(DART_PKGS)" ] && [ ! -d docs/api/dart ]; then $(UVRUN) python tools/docs/dart_api_docs.py --out docs/api/dart || exit 1; fi
	@# The typedoc reference exists only in the site build (`make docs`), not on disk below docs/:
	@# lychee skips exactly its mount (LINKCHECK_EXCLUDE of tools/docs/mkdocs_sdk_reference.py).
	git ls-files -z -- '*.md' | xargs -0 $(call tool,lychee) --offline --include-fragments --no-progress --quiet --exclude '^file://.*/docs/api/typescript-reference/'
	git ls-files -z -- '*.md' | xargs -0 $(UVRUN) python tools/docs/placeholder_links.py

linkcheck-external: ## External links too (network, not a gate)
	git ls-files -z -- '*.md' | xargs -0 $(call tool,lychee) --include-fragments --no-progress --max-concurrency 8 --exclude '^file://.*/docs/api/typescript-reference/'

diagrams: ## Every Mermaid diagram renders; .svg themed and readable; ERDs match the data model
	$(UVRUN) python tools/docs/render_diagrams.py

tokens: ## Design-token build check (contract: tools/design-tokens/Makefile target check)
	@if [ ! -d tools/design-tokens ]; then $(call skip,tokens,tools/design-tokens does not exist yet); \
	elif [ -f tools/design-tokens/Makefile ]; then $(MAKE) -C tools/design-tokens check; \
	else echo "tokens: tools/design-tokens exists but has no Makefile with target 'check'"; exit 1; fi

api-lint: ## Redocly lint of the OpenAPI and AsyncAPI documents
	@if [ ! -f docs/api/openapi.yaml ]; then $(call skip,api-lint,docs/api/openapi.yaml does not exist yet); \
	else cfg=""; [ -f docs/api/redocly.yaml ] && cfg="--config docs/api/redocly.yaml"; \
	  files="docs/api/openapi.yaml"; [ -f docs/api/asyncapi.yaml ] && files="$$files docs/api/asyncapi.yaml"; \
	  $(call need_node,redocly); REDOCLY_TELEMETRY=off $(NODE_BIN)/redocly lint $$cfg $$files; fi

api-checks: ## API contract copies equal their sources (06 G2, G3)
	$(UVRUN) python tools/api-checks/api_checks.py check

api-tables: ## Regenerate the generated tables of chapter 06 and webhooks.md
	$(UVRUN) python tools/api-checks/api_checks.py generate

api-breaking: ## G6: no breaking change of the API against the last server release (06 13)
	@# The API contract ships with the server (RELEASE_EXTRA_PATHS of tools/ci/components.py),
	@# and a change under docs/api/ selects every gate component, the server included.
	@if [ -z "$(call want,server)" ]; then $(call skip,api-breaking,component server not selected); \
	elif [ ! -f docs/api/openapi.yaml ]; then $(call skip,api-breaking,docs/api/openapi.yaml does not exist yet); \
	else allow=; case ",$${PR_LABELS:-}," in *",breaking change,"*) allow=--allow-break ;; esac; \
	  $(UVRUN) python tools/api-checks/breaking.py check --base "$${API_BREAKING_BASE:-origin/main}" $$allow; fi
	@# Before the first release the baseline is the merge base with the pull request's base
	@# (CI sets API_BREAKING_BASE); the label "breaking change" (PR_LABELS, comma-separated)
	@# releases a deliberate break while info.version is below 1.0 (#1508).

signal-check: ## Dashboards, rules and SLOs use only catalogue metrics and labels; SLO thresholds are bucket bounds (M1-68)
	$(UVRUN) python tools/signalcheck/signalcheck.py

ops-check: ## Operations configuration valid with the pinned upstream tools; derived values equal their sources
	@# Collector, Prometheus, Alertmanager, Loki, Tempo, Sloth and OpenTofu files exist, so there
	@# is no SKIP; a validator that cannot be fetched fails (tools/opscheck/README.md).
	$(UVRUN) python tools/opscheck/opscheck.py

# Client directories of gate G4 with their gate component (component contract "Generated
# client", docs/spec/23-quality.md section 3); a test replaces the list.
API_CLIENTS ?= sdk/python:sdk-python sdk/typescript:sdk-typescript packages/api_client:apps

api-clients: ## G4: generated API clients equal a fresh generation and compile (each client: `make -C <dir> generate-check`)
	@# Fails closed: a client with a tracked manifest but without the target is an error
	@# (docs/quality/gates.md "Skipping and failing", D-QA-22).
	@# git exports GIT_DIR to hooks (the pre-push hook runs `make check`); without the variables
	@# git finds each client's repository from its directory, as tools/ci/codegen_check.py does.
	@for entry in $(API_CLIENTS); do d=$${entry%%:*}; c=$${entry#*:}; m=""; \
	  if [ -d "$$d" ]; then m=$$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR -u GIT_PREFIX \
	    git -C "$$d" ls-files -- pyproject.toml package.json pubspec.yaml) || exit 1; fi; \
	  if [ -z "$$m" ]; then printf '  SKIP  %-14s %s\n' api-clients "$$d has no tracked manifest yet"; continue; fi; \
	  case " $(COMPONENTS) " in *" all "*|*" $$c "*) ;; \
	    *) printf '  SKIP  %-14s %s\n' api-clients "$$d: component $$c not selected"; continue ;; esac; \
	  if [ ! -f "$$d/Makefile" ] || ! grep -q '^generate-check:' "$$d/Makefile"; then \
	    echo "api-clients: $$d has a manifest but no Makefile with the target generate-check (component contract \"Generated client\", docs/spec/23-quality.md section 3)" >&2; exit 1; fi; \
	  $(MAKE) -C "$$d" generate-check || exit 1; \
	done

# ---- CI policy and supply chain -------------------------------------------------------
runners-check: ## Workflow policy: GitHub-hosted runners, triggers, SHA pinning, timeouts, permissions
	$(UVRUN) python tools/ci/check_runners.py .github/workflows

release-pins: ## Server version pinned by the product bundle: SemVer, no server pre-release in a stable product (docs/spec/18-release.md 2.1)
	$(UVRUN) python tools/ci/components.py pins

install-options: ## Options of the portability test equal 16 3.1; documented install command names VERSION (brief M7-29)
	$(UVRUN) python tools/ci/install_options_check.py check

# OpenTofu modules (briefs M7-15 and M7-16, infra/tofu/README.md): format, then init and validate
# of the roots that call every module, then `tofu test` of the cloud modules with mocked
# providers (infra/tofu/test/cloud). The only provider source is the local mirror that
# tools/bin/tofu_providers.py fills from the lock files of the test roots (each archive checked
# against its `zh:` hash), so init never reaches a registry, and `-lockfile=readonly` refuses
# any provider the lock files do not pin (docs/DECISIONS.md D-M7-16-2). Data directories, the
# plugin cache and the CLI configuration are temporary.
TOFU_ROOTS := infra/tofu/test/validate infra/tofu/test/generic-vm infra/tofu/test/cloud
TOFU_TEST_ROOTS := infra/tofu/test/cloud
tofu-check: ## OpenTofu: fmt -check, offline init and validate of the roots that call every module, tofu test with mocked providers
	@tofu=$(call tool,tofu) || exit 1; \
	mirror=$$($(UVRUN) python tools/bin/tofu_providers.py mirror) || exit 1; \
	"$$tofu" fmt -check -recursive -diff infra/tofu || exit 1; \
	tmp=$$(mktemp -d) || exit 1; trap 'rm -rf "$$tmp"' EXIT; mkdir "$$tmp/plugins"; \
	printf 'plugin_cache_dir = "%s"\nplugin_cache_may_break_dependency_lock_file = true\nprovider_installation {\n  filesystem_mirror {\n    path = "%s"\n  }\n}\n' "$$tmp/plugins" "$$mirror" >"$$tmp/offline.tfrc"; \
	for root in $(TOFU_ROOTS); do \
	  data="$$tmp/data-$$(basename "$$root")"; \
	  TF_CLI_CONFIG_FILE="$$tmp/offline.tfrc" TF_DATA_DIR="$$data" "$$tofu" -chdir="$$root" init -backend=false -input=false -lockfile=readonly -no-color >/dev/null || exit 1; \
	  TF_CLI_CONFIG_FILE="$$tmp/offline.tfrc" TF_DATA_DIR="$$data" "$$tofu" -chdir="$$root" validate -no-color || exit 1; \
	done; \
	for root in $(TOFU_TEST_ROOTS); do \
	  data="$$tmp/data-$$(basename "$$root")"; \
	  TF_CLI_CONFIG_FILE="$$tmp/offline.tfrc" TF_DATA_DIR="$$data" "$$tofu" -chdir="$$root" test -no-color || exit 1; \
	done

# The local VM test of generic-vm (brief M7-15 Design note 2): the product trial on this host, a
# pinned Ubuntu cloud image in QEMU with the rendered user data, the smoke probe through SSH, a
# second delivery over SSH that must change nothing, and a tampered bundle that must stop the
# setup. Not part of `check` and not in CI: the trial refuses to run under GitHub Actions (D-W-127).
tofu-vm-test: ## Local VM test of the OpenTofu module generic-vm with QEMU (build host only, outside check)
	@[ -z "$${GITHUB_ACTIONS:-}" ] || { echo "tofu-vm-test: refuses to run under GitHub Actions" >&2; exit 2; }
	@tofu=$(call tool,tofu) && cosign=$(call tool,cosign) && syft=$(call tool,syft) || exit 1; \
	$(UVRUN) python tools/ci/tofu_vm_test.py --tofu "$$tofu" --cosign "$$cosign" --syft "$$syft" \
	  $(if $(TRIAL_PLATFORMS),--platforms '$(TRIAL_PLATFORMS)')

gitleaks: ## Secret scan of every commit reachable from HEAD (all refs: GITLEAKS_LOG_OPTS=--all)
	$(call tool,gitleaks) git --config .gitleaks.toml --redact --no-banner --log-opts="$(GITLEAKS_LOG_OPTS)" $(GITLEAKS_FLAGS) .

gitleaks-staged: ## Secret scan of the staged changes (pre-commit hook)
	$(call tool,gitleaks) git --pre-commit --staged --config .gitleaks.toml --redact --no-banner .

denylist: ## White-label scan with the private deny list (fails without the list); also PR_TITLE, PR_BODY, PR_BODY_FILE
	@$(git_base); \
	range="$${DENYLIST_RANGE:-$${base:+$$base..HEAD}}"; \
	$(UVRUN) python tools/denylist/denylist_scan.py $${range:+--range "$$range"} $(DENYLIST_FLAGS)

templates-check: ## Template gate (26 7.3): every template under templates/agents generic and closed; needs no private deny list
	$(UVRUN) python tools/templates/template_gate.py

denylist-history: ## White-label scan of every object and commit on every ref (public switch)
	$(UVRUN) python tools/denylist/denylist_scan.py --history $(DENYLIST_FLAGS)

semgrep: ## Project Semgrep rules (.semgrep/) and their rule tests
	@# Semgrep skips hidden directories when it looks for tests, so each rule is tested
	@# against its fixture explicitly (rule X.yaml, fixture X.<ext>).
	@for rule in .semgrep/*.yaml; do \
	  fixture=""; for f in "$${rule%.yaml}".*; do case "$$f" in *.yaml) ;; *) fixture=$$f ;; esac; done; \
	  [ -n "$$fixture" ] || { echo "semgrep: $$rule has no test fixture"; exit 1; }; \
	  $(SEMGREP) --test --metrics=off --disable-version-check --config "$$rule" "$$fixture" || exit 1; \
	done
	@# Without --quiet the log shows what Semgrep skipped: files over the default limit of 1 MB (all
	@# generated: the OpenAPI documents and the largest *.gen.go) and rule timeouts in generated
	@# models. --strict stays off: the Go parser of Semgrep reads generic type constraints (~T) only
	@# partly, so valid files would fail the gate.
	$(SEMGREP) scan --config .semgrep --exclude .semgrep --error --metrics=off --disable-version-check .

trivy: ## Trivy misconfiguration scan of Dockerfiles, Kubernetes, Helm and Terraform files
	@# Trivy walks a directory; it scans a copy of the committable files (tools/ci/tracked_tree.py),
	@# so ignored content such as other worktrees or caches cannot change the result.
	@files=$$(git ls-files -- '*Dockerfile*' '*.tf' '*Chart.yaml' 'infra/k8s/*'); \
	if [ -z "$$files" ]; then $(call skip,trivy,no Dockerfile or Helm chart or Kubernetes or Terraform file yet); \
	else trivy=$(call tool,trivy); tree=$$(mktemp -d); trap 'rm -rf "$$tree"' EXIT; \
	  $(UVRUN) python tools/ci/tracked_tree.py "$$tree/repo"; \
	  (cd "$$tree/repo" && "$$trivy" config --skip-check-update --exit-code 1 --severity HIGH,CRITICAL --quiet .); fi

trivy-image: ## Trivy vulnerability scan of a built image: make trivy-image IMAGE=<ref@digest>
	@[ -n "$${IMAGE:-}" ] || { echo "usage: make trivy-image IMAGE=<ref@digest>"; exit 2; }
	@# The scanned image's repository may have time-limited accepted findings in
	@# tools/ci/trivy-ignore/<repository>.yaml (docs/quality/gates.md "Advisories", ruling
	@# RED-RUNS-2026-12-01/3); a registry reference of the release matches no file.
	ignore="tools/ci/trivy-ignore/$${IMAGE%%[:@]*}.yaml"; \
	if [ -f "$$ignore" ]; then set -- --ignorefile "$$ignore"; else set --; fi; \
	$(call tool,trivy) image --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed --quiet "$$@" "$$IMAGE"

osv: ## Known vulnerabilities: every lock file (OSV-Scanner), Go call graphs (govulncheck); with OSV_BASE only what HEAD adds (PL/25)
	@# OSV_BASE (ci.yml sets it to the base of a pull request): the findings of the merge base
	@# do not fail (tools/ci/advisories.py); without it the full scan, as on main and daily.
	@# The Gradle lock files go through tools/ci/advisories.py in the full scan too: it fails for
	@# the vulnerable packages that ship and counts the others (tools/ci/gradle_locks.py).
	@locks=$$(git ls-files -- $(foreach n,$(LOCK_NAMES),'*$(n)') $(SWIFT_LOCKS)) || exit 1; \
	gradle=$$(git ls-files -- $(GRADLE_LOCKS)) || exit 1; \
	if [ -n "$${OSV_BASE:-}" ]; then osv=$(call tool,osv-scanner) || exit 1; args=(); \
	  for l in $$locks $$gradle; do args+=(--lock "$$l"); done; \
	  for m in $(if $(GO_ON),$(GO_MODS)); do args+=(--go-module "$$m"); done; \
	  $(UVRUN) python tools/ci/advisories.py --base "$$OSV_BASE" --osv-scanner "$$osv" \
	    --govulncheck "go run golang.org/x/vuln/cmd/govulncheck@$(GOVULNCHECK_VERSION)" "$${args[@]}"; exit; fi; \
	if [ -z "$$locks$$gradle" ]; then $(call skip,osv,no lock file tracked); exit 0; fi; \
	osv=$(call tool,osv-scanner) || exit 1; \
	if [ -n "$$locks" ]; then args=(); for l in $$locks; do args+=(-L "$$l"); done; \
	  "$$osv" scan source --format table "$${args[@]}" || exit 1; fi; \
	if [ -n "$$gradle" ]; then args=(); for l in $$gradle; do args+=(--lock "$$l"); done; \
	  $(UVRUN) python tools/ci/advisories.py --osv-scanner "$$osv" "$${args[@]}" || exit 1; fi
	@if [ -n "$${OSV_BASE:-}" ]; then :; elif [ -z "$(GO_ON)" ]; then $(call skip,govulncheck,no Go module selected); \
	else for m in $(GO_MODS); do (cd $$m && go run golang.org/x/vuln/cmd/govulncheck@$(GOVULNCHECK_VERSION) ./...) || exit 1; done; fi

discontinued: ## Abandoned packages: lock entries pub.dev marks discontinued or npm deprecated (needs the network; daily in advisories.yml)
	@# Not part of `make check`: it asks pub.dev and the npm registry about every package of the
	@# tracked pubspec.lock and package-lock.json files (tools/ci/discontinued.py, issue #752).
	@# quality/discontinued-allowed.txt names the ones that stay, each with its reason.
	$(UVRUN) python tools/ci/discontinued.py

licenses: ## License gate: LICENSE text, SPDX headers, dependency licenses of shipped components
	$(UVRUN) python tools/ci/license_check.py
	@# No Dart package depends on an OpenTelemetry or analytics SDK (ADR 0057, M4-31).
	@if [ -n "$(DART_ON)" ]; then $(UVRUN) python tools/ci/dart_sdk_denylist.py --lock pubspec.lock; \
	else $(call skip,dart-sdk-denylist,no Dart package selected); fi
	@# OSV-Scanner also reports vulnerabilities here; tools/ci/dep_licenses.py judges only the
	@# licenses, advisories are the business of `make osv` (PL/32).
	@$(allowed_licenses); \
	dirs="$(if $(GO_ON),$(GO_MODS)) $(if $(PY_ON),$(PY_PROJECTS)) $(if $(TS_ON),$(TS_PROJECTS))"; \
	args=(); for d in $$dirs; do for n in $(LOCK_NAMES); do \
	  for l in $$(git ls-files -- "$$d/*$$n"); do args+=(-L "$$l"); done; done; done; \
	if [ -n "$(DART_ON)" ]; then for l in $$(git ls-files -- pubspec.lock $(DART_GRADLE_LOCKS)); do args+=(-L "$$l"); done; fi; \
	if [ $${#args[@]} -eq 0 ]; then $(call skip,dep-licenses,no lock file of a shipped component selected); \
	else osv=$(call tool,osv-scanner) || exit 1; \
	  $(UVRUN) python tools/ci/dep_licenses.py --osv-scanner "$$osv" --licenses "$$allowed" "$${args[@]}"; fi
	@# The module's own packages carry the repository license (checked above); go-licenses would
	@# look for a LICENSE only up to the module root, so it checks the dependencies alone.
	@if [ -n "$(GO_ON)" ]; then $(allowed_licenses); \
	  for m in $(GO_MODS); do \
	    mod=$$(awk '$$1 == "module" { gsub(/"/, "", $$2); print $$2; exit }' $$m/go.mod); \
	    [ -n "$$mod" ] || { echo "licenses: no module path in $$m/go.mod" >&2; exit 1; }; \
	    (cd $$m && go run github.com/google/go-licenses/v2@$(GO_LICENSES_VERSION) check ./... --allowed_licenses="$$allowed" --ignore "$$mod") || exit 1; \
	  done; fi

# ---- SonarQube ------------------------------------------------------------------------
sonar: test ## SonarQube analysis with the shared gate (local Community Build or SonarQube Cloud)
	@$(MAKE) --no-print-directory sonar-scan

# The scan alone, over the coverage reports that `make test` already wrote: the CI job sonar
# unpacks them from the gates job instead of running every test a second time.
sonar-scan: ## SonarQube analysis of the coverage reports already on disk (CI job sonar)
	@if [ -z "$(PRODUCT_SOURCES)" ]; then $(call skip,sonar,no product source code yet (tools are covered by ruff/mypy/bandit)); \
	elif [ "$${SONAR_SKIP:-0}" = 1 ]; then $(call skip,sonar,SONAR_SKIP=1 for fork contributors; maintainers and CI run it); \
	elif [ -z "$${SONAR_TOKEN:-}" ]; then echo "sonar: SONAR_TOKEN is not set (docs/quality/sonarqube-local.md)"; exit 1; \
	else $(call need_node,sonar-scanner-npm); $(NODE_BIN)/sonar-scanner-npm -Dsonar.host.url=$(SONAR_HOST_URL) -Dsonar.projectKey=$(SONAR_PROJECT_KEY) \
	  $(if $(SONAR_ORGANIZATION),-Dsonar.organization=$(SONAR_ORGANIZATION)) -Dsonar.qualitygate.wait=$(SONAR_QUALITYGATE_WAIT) \
	  || { SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) $(UVRUN) python tools/sonarqube/quality_sync.py ce-error; exit 1; }; fi

sonar-up: ## Start the local SonarQube Community Build (tools/sonarqube/compose.yaml)
	@if [ ! -f tools/sonarqube/.env ]; then umask 077; \
	  printf 'SONARQUBE_DB_PASSWORD=%s\n' "$$(python3 -c 'import secrets; print(secrets.token_hex(24))')" > tools/sonarqube/.env; \
	  echo "  created tools/sonarqube/.env with a random database password"; fi
	docker compose --env-file tools/sonarqube/.env -f tools/sonarqube/compose.yaml up -d --wait
	@url="http://127.0.0.1:$${SONARQUBE_PORT:-9000}/api/system/status"; \
	for i in $$(seq 1 $(SONAR_STARTUP_TIMEOUT_S)); do \
	  if curl -fsS "$$url" 2>/dev/null | grep -q '"status":"UP"'; then echo "  SonarQube is up"; exit 0; fi; sleep 1; \
	done; echo "SonarQube did not report UP within $(SONAR_STARTUP_TIMEOUT_S)s"; exit 1

sonar-down: ## Stop the local SonarQube (data stays in its volumes)
	docker compose --env-file tools/sonarqube/.env -f tools/sonarqube/compose.yaml down

sonar-config: ## Apply quality gate and profiles (quality/sonar) to SONAR_HOST_URL
	SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) SONAR_PROJECT_KEY=$(SONAR_PROJECT_KEY) \
	  $(UVRUN) python tools/sonarqube/quality_sync.py apply

sonar-config-check: ## Check that SONAR_HOST_URL enforces exactly quality/sonar
	SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) SONAR_PROJECT_KEY=$(SONAR_PROJECT_KEY) \
	  $(UVRUN) python tools/sonarqube/quality_sync.py check

sonar-main-branch: ## Name the main branch of the SonarQube Cloud project main
	SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) SONAR_PROJECT_KEY=$(SONAR_PROJECT_KEY) \
	  $(UVRUN) python tools/sonarqube/quality_sync.py main-branch

sonar-visibility: ## Make the SonarQube Cloud project public (a private one is capped in lines)
	SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) SONAR_PROJECT_KEY=$(SONAR_PROJECT_KEY) \
	  $(UVRUN) python tools/sonarqube/quality_sync.py visibility

sonar-new-code: ## Give the SonarQube Cloud project the new code of the last 30 days unless set
	SONAR_HOST_URL=$(SONAR_HOST_URL) SONAR_ORGANIZATION=$(SONAR_ORGANIZATION) SONAR_PROJECT_KEY=$(SONAR_PROJECT_KEY) \
	  $(UVRUN) python tools/sonarqube/quality_sync.py new-code

# ---- release support ------------------------------------------------------------------
# Product release (docs/spec/18-release.md 2.1): the bundle with the server version of the commit and
# the registry ghcr.io/<owner> (GITHUB_REPOSITORY_OWNER), and install.sh with version, checksum
# and download address (GITHUB_REPOSITORY). The images are checked with `docker manifest inspect`,
# so the release job logs in to ghcr.io first. Trial only: RELEASE_TRIAL_REGISTRY and
# RELEASE_TRIAL_BASE_URL (refused under GitHub Actions; docs/DECISIONS.md D-M7-29-3).
# The bundle carries the Grafana panel plugin (brief M7-26): its release ZIP of
# plugins/grafana-bothy-live/VERSION is built first into a temporary directory.
release-build: ## Product release bundle and install.sh (tag v<version>): make release-build VERSION=<x.y.z> OUT=<dir>
	@[ -n "$${OUT:-}" ] && [ -n "$${VERSION:-}" ] || { echo "usage: make release-build VERSION=<x.y.z> OUT=<dir>"; exit 2; }
	@tmp=$$(mktemp -d "$${TMPDIR:-/tmp}/bothy-plugin-zip.XXXXXX") || exit 1; trap 'rm -rf "$$tmp"' EXIT; \
	pv=$$(tr -d '[:space:]' < plugins/grafana-bothy-live/VERSION); \
	$(MAKE) -C plugins/grafana-bothy-live release-build VERSION="$$pv" OUT="$$tmp" || exit 1; \
	$(UVRUN) python tools/ci/product_release.py build --version "$$VERSION" --out "$$OUT" \
	  --plugin-zip "$$tmp/bothy-live-panel-$$pv.zip"

# SERVER_VERSION also names the server version of the image targets (from services/server/VERSION);
# only a value given on the command line is the pin of the product bundle (ADR 0060 item 6).
release-prep: ## Prepare a component release (ADR 0060): make release-prep COMPONENT=<name> [CHANNEL=beta] [SERVER_VERSION=<v>, product only]
	@[ -n "$${COMPONENT:-}" ] || { echo "usage: make release-prep COMPONENT=<name> [CHANNEL=beta] [SERVER_VERSION=<version>]"; exit 2; }
	@gc=$(call tool,git-cliff) || exit 1; \
	$(UVRUN) python tools/ci/release_prep.py --component "$$COMPONENT" --channel "$${CHANNEL:-stable}" --git-cliff "$$gc" \
	  $(if $(filter command line,$(origin SERVER_VERSION)),--server-version '$(SERVER_VERSION)')

# Trial release (D-W-127): the release steps of a component against a local registry on
# 127.0.0.1, a throwaway cosign key pair and a temporary directory, then the verification an
# instance operator runs. Never under GitHub Actions; never a tag, a release or a remote push.
# TRIAL_PLATFORMS narrows the platforms (default: linux/amd64,linux/arm64).
TRIAL_PLATFORMS ?=
release-trial: ## Trial release against local throwaway targets: make release-trial COMPONENT=server, the product, grafana-bothy-live or host
	@[ -n "$${COMPONENT:-}" ] || { echo "usage: make release-trial COMPONENT=<server, the product, grafana-bothy-live or host> [TRIAL_PLATFORMS=linux/amd64,linux/arm64]"; exit 2; }
	@[ -z "$${GITHUB_ACTIONS:-}" ] || { echo "release-trial: refuses to run under GitHub Actions" >&2; exit 2; }
	@if [ "$$COMPONENT" = host ]; then docker version >/dev/null 2>&1 || { echo "release-trial: docker is required for the package containers (CONTRIBUTING.md)" >&2; exit 1; }; \
	else docker buildx version >/dev/null 2>&1 || { echo "release-trial: docker buildx is required (CONTRIBUTING.md)" >&2; exit 1; }; fi
	@cosign=$(call tool,cosign) && syft=$(call tool,syft) || exit 1; \
	$(UVRUN) python tools/ci/release_trial.py --component "$$COMPONENT" --cosign "$$cosign" --syft "$$syft" \
	  $(if $(TRIAL_PLATFORMS),--platforms '$(TRIAL_PLATFORMS)')

# License and copyright scan of the tracked tree before every release (docs/quality/licenses.md
# section 4). ScanCode runs in a container built from tools/scancode/Dockerfile (base image by
# digest, release archive by sha256); its native parts exist for linux/amd64 only, so on an arm64
# host it runs emulated and slowly. Not a pull request gate: a run over the whole tree takes long.
SCANCODE_VERSION := $(shell sed -n 's/^ARG SCANCODE_VERSION=//p' tools/scancode/Dockerfile)
SCANCODE_IMAGE ?= bothy-scancode:$(SCANCODE_VERSION)-local
SCANCODE_OUT ?= .cache/scancode
# Parallel ScanCode processes; each needs up to about 2 GB on the largest files of the tree.
SCANCODE_PROCESSES ?= 4
scancode: ## ScanCode over the tracked tree with the license gate (release step): make scancode [SCANCODE_OUT=<dir>]
	@docker buildx version >/dev/null 2>&1 || { echo "scancode: docker buildx is required (CONTRIBUTING.md)" >&2; exit 1; }
	docker buildx build --platform linux/amd64 --load --tag '$(SCANCODE_IMAGE)' tools/scancode
	@mkdir -p '$(SCANCODE_OUT)' || exit 1; out=$$(cd '$(SCANCODE_OUT)' && pwd) || exit 1; \
	tree=$$(mktemp -d "$${TMPDIR:-/tmp}/bothy-scancode.XXXXXX") || exit 1; trap 'rm -rf "$$tree"' EXIT; \
	git archive HEAD | tar -x -C "$$tree" || exit 1; \
	docker run --rm --platform linux/amd64 --user "$$(id -u):$$(id -g)" --network none \
	  -v "$$tree:/scan/tree:ro" -v "$$out:/scan/out" '$(SCANCODE_IMAGE)' \
	  --license --copyright --strip-root --processes '$(SCANCODE_PROCESSES)' --timeout 600 --quiet \
	  --json-pp /scan/out/scancode.json /scan/tree || exit 1; \
	$(UVRUN) python tools/ci/scancode_policy.py --report "$$out/scancode.json"

# ---- server image (ADR 0012; not part of `gates`: needs Docker with buildx, see CONTRIBUTING.md) --
# The release (M7) and the Compose smoke test (M1-73) start from `make image`. The local tag is
# `<version>-local`, never `latest` (docs/spec/18-release.md "Channels" rule 3).
SERVER_VERSION := $(shell cat services/server/VERSION 2>/dev/null)
IMAGE_NAME ?= bothy-server
IMAGE_TAG ?= $(SERVER_VERSION)-local
IMAGE_PLATFORMS ?= linux/amd64,linux/arm64
IMAGE_OCI ?= .cache/image/bothy-server.oci.tar
# Empty: the current buildx builder. It must build several platforms (see `make image`).
IMAGE_BUILDER ?=
image_build = docker buildx build $(if $(IMAGE_BUILDER),--builder '$(IMAGE_BUILDER)') --file services/server/Dockerfile \
  --build-arg VERSION='$(SERVER_VERSION)' --build-arg REVISION="$$rev"

print-image: ## Print the reference `make image` loads, IMAGE_NAME:IMAGE_TAG (read by infra/compose/lib.sh)
	@echo '$(IMAGE_NAME):$(IMAGE_TAG)'

image: ## Build bothy-server for IMAGE_PLATFORMS into IMAGE_OCI and load the host platform as IMAGE_NAME:IMAGE_TAG
	@docker buildx version >/dev/null 2>&1 || { echo "image: docker buildx is required (Docker with the buildx plugin, CONTRIBUTING.md)" >&2; exit 1; }
	@[ -n "$(SERVER_VERSION)" ] || { echo "image: services/server/VERSION is empty" >&2; exit 1; }
	@[ "$(IMAGE_TAG)" != latest ] || { echo "image: the tag latest is not used (docs/spec/18-release.md \"Channels\" rule 3)" >&2; exit 1; }
	@mkdir -p "$(dir $(IMAGE_OCI))" || exit 1
	@rev=$$(git rev-parse HEAD) || exit 1; \
	log=$$(mktemp "$${TMPDIR:-/tmp}/bothy-image.XXXXXX") || exit 1; \
	rc=0; $(image_build) --platform '$(IMAGE_PLATFORMS)' --output 'type=oci,dest=$(IMAGE_OCI)' . 2>&1 | tee "$$log" || rc=$$?; \
	if [ "$$rc" -ne 0 ]; then \
	  if grep -qiE 'multi-?platform|multiple platforms' "$$log"; then \
	    echo "image: the buildx builder cannot build $(IMAGE_PLATFORMS). Create one and pass it:" >&2; \
	    echo "  docker buildx create --name <name> --driver docker-container" >&2; \
	    echo "  make image IMAGE_BUILDER=<name>" >&2; fi; \
	  rm -f "$$log"; exit 1; fi; \
	rm -f "$$log"; \
	$(image_build) --load --tag '$(IMAGE_NAME):$(IMAGE_TAG)' . || exit 1
	@echo "  image: $(IMAGE_NAME):$(IMAGE_TAG) loaded (host platform), $(IMAGE_PLATFORMS) in $(IMAGE_OCI)"

image-test: ## Structure tests of the image from make image (IMAGE=<ref> tests another loaded image)
	@docker info >/dev/null 2>&1 || { echo "image-test: no Docker runtime reachable; the image tests need one (P-09)" >&2; exit 1; }
	@[ -f "$(IMAGE_OCI)" ] || { echo "image-test: $(IMAGE_OCI) is missing; run make image first" >&2; exit 1; }
	@gl=$(call tool,golangci-lint) || exit 1; $(gotestsum) \
	cd services/server && "$$gl" run --build-tags imagetest ./test/image/... || exit 1; \
	BOTHY_TEST_IMAGE='$(or $(IMAGE),$(IMAGE_NAME):$(IMAGE_TAG))' BOTHY_TEST_IMAGE_OCI='$(abspath $(IMAGE_OCI))' \
	  $(call go_test,-tags imagetest -count=1,./test/image/...) || exit 1

# ---- database image (brief M7-01; not part of `gates`: needs Docker with buildx) ------------------
# bothy-postgres is postgres:18 plus pgBackRest and bothy-backupd; its tag is pg18-<server version>
# (docs/spec/18-release.md "Server images" rule 4), locally with the suffix -local, never latest.
# No build step runs on the target platform, so one host builds both platforms natively.
POSTGRES_IMAGE_NAME ?= bothy-postgres
POSTGRES_IMAGE_TAG ?= pg18-$(SERVER_VERSION)-local
POSTGRES_IMAGE_OCI ?= .cache/image/bothy-postgres.oci.tar
postgres_image_build = docker buildx build $(if $(IMAGE_BUILDER),--builder '$(IMAGE_BUILDER)') \
  --file services/server/images/bothy-postgres/Dockerfile \
  --build-arg VERSION='$(SERVER_VERSION)' --build-arg REVISION="$$rev"

postgres-image: ## Build bothy-postgres for IMAGE_PLATFORMS into POSTGRES_IMAGE_OCI and load the host platform
	@docker buildx version >/dev/null 2>&1 || { echo "postgres-image: docker buildx is required (Docker with the buildx plugin, CONTRIBUTING.md)" >&2; exit 1; }
	@[ -n "$(SERVER_VERSION)" ] || { echo "postgres-image: services/server/VERSION is empty" >&2; exit 1; }
	@case '$(POSTGRES_IMAGE_TAG)' in latest|*-latest) echo "postgres-image: the tag latest is not used (docs/spec/18-release.md \"Channels\" rule 3)" >&2; exit 1;; esac
	@mkdir -p "$(dir $(POSTGRES_IMAGE_OCI))" || exit 1
	@rev=$$(git rev-parse HEAD) || exit 1; \
	$(postgres_image_build) --platform '$(IMAGE_PLATFORMS)' --output 'type=oci,dest=$(POSTGRES_IMAGE_OCI)' . || exit 1; \
	$(postgres_image_build) --load --tag '$(POSTGRES_IMAGE_NAME):$(POSTGRES_IMAGE_TAG)' . || exit 1
	@echo "  postgres-image: $(POSTGRES_IMAGE_NAME):$(POSTGRES_IMAGE_TAG) loaded (host platform), $(IMAGE_PLATFORMS) in $(POSTGRES_IMAGE_OCI)"

postgres-image-test: ## Two-container test of bothy-postgres: archive-push, full backup, PITR, verify (after make postgres-image)
	@docker info >/dev/null 2>&1 || { echo "postgres-image-test: no Docker runtime reachable; the image tests need one (P-09)" >&2; exit 1; }
	@[ -f "$(POSTGRES_IMAGE_OCI)" ] || { echo "postgres-image-test: $(POSTGRES_IMAGE_OCI) is missing; run make postgres-image first" >&2; exit 1; }
	@gl=$(call tool,golangci-lint) || exit 1; $(gotestsum) \
	cd services/server && "$$gl" run --build-tags imagetest ./test/postgresimage/... || exit 1; \
	BOTHY_TEST_IMAGE='$(or $(POSTGRES_IMAGE),$(POSTGRES_IMAGE_NAME):$(POSTGRES_IMAGE_TAG))' BOTHY_TEST_IMAGE_OCI='$(abspath $(POSTGRES_IMAGE_OCI))' \
	  $(call go_test,-tags imagetest -count=1 -v -timeout 20m,./test/postgresimage/...) || exit 1

# Tests of the setup wizard (brief M7-29): POSIX shell tests with stubs for docker, curl, cosign
# and sudo (infra/compose/test/install/README.md). They run in the pinned Debian container, so the
# shell is dash as on most Linux hosts; INSTALL_TEST_NATIVE=1 runs them on this host instead
# (macOS /bin/sh). The repository is mounted read-only; the tests write only to their own temp dir.
# renovate: datasource=docker depName=debian
INSTALL_TEST_IMAGE := debian:trixie-slim@sha256:a29215f6a35e51e22adffa17f89e9d2ef06214e64a2bad10d765c46aea49f11f
install-test: ## Tests of infra/compose/install.sh with stubs (container; INSTALL_TEST_NATIVE=1 on the host)
	@if [ "$${INSTALL_TEST_NATIVE:-0}" = 1 ]; then sh infra/compose/test/install/run.sh; \
	else docker info >/dev/null 2>&1 || { echo "install-test: no Docker runtime reachable; set INSTALL_TEST_NATIVE=1 or start Docker (P-09)" >&2; exit 1; }; \
	  docker run --rm --network none -v "$(CURDIR):/src:ro" '$(INSTALL_TEST_IMAGE)' sh /src/infra/compose/test/install/run.sh; fi

# Portability test (docs/spec/16-operations.md 11.1, brief M7-14). With PORTABILITY_TAG it installs
# that product release with install.sh and the options of tests/portability/install-options and
# verifies what runs (tools/portability/portability_run.py, interface: PORTABILITY_TAG,
# PORTABILITY_INSTALL_SOURCE, PORTABILITY_RELEASE_DIR); without it, it is the Compose smoke test of
# M1-73 with the locally built image, unchanged.
portability: ## Portability test of PORTABILITY_TAG (16 11.1), or without it the Compose smoke test (SMOKE_SERVER_IMAGE; infra/compose/test/README.md)
	@if [ -n "$${PORTABILITY_TAG:-}" ]; then $(UVRUN) python tools/portability/portability_run.py; \
	else [ -x infra/compose/smoke.sh ] || { echo "portability: infra/compose/smoke.sh is missing (docs/quality/gates.md)"; exit 1; }; \
	  infra/compose/smoke.sh; fi

# The local proof of the portability test (brief M7-14 Design note 2, D-W-127): the trial release
# of the product, then make portability against it (both storage runs), a forced failure and an
# unsigned image. Build host only, outside check; refuses to run under GitHub Actions.
portability-trial: ## Portability test against the local trial release of the product (build host only; tests/portability/README.md)
	@[ -z "$${GITHUB_ACTIONS:-}" ] || { echo "portability-trial: refuses to run under GitHub Actions" >&2; exit 2; }
	@docker buildx version >/dev/null 2>&1 || { echo "portability-trial: docker buildx is required (CONTRIBUTING.md)" >&2; exit 1; }
	@cosign=$(call tool,cosign) && syft=$(call tool,syft) || exit 1; \
	$(UVRUN) python tools/portability/portability_trial.py --cosign "$$cosign" --syft "$$syft" \
	  $(if $(TRIAL_PLATFORMS),--platforms '$(TRIAL_PLATFORMS)')

# The capacity load test (docs/spec/16-operations.md 13, brief M7-18): the interface of make
# portability names the release; the stack is installed from its images like the portability test,
# the driver of services/server/test/load runs the ramp and LOAD_REPORT_DIR (default .cache/load)
# receives the report. Build host or a hosted runner, outside check (tests/load/README.md).
load-capacity: ## Capacity load test of PORTABILITY_TAG on the full stack; writes the report of 16 13 (tests/load/README.md)
	$(UVRUN) python tools/load/capacity_run.py

console-e2e: ## SEC-T05: the console under its CSP in Chromium, Firefox and WebKit against the Compose smoke stack (E2E_SERVER_IMAGE, default the tag of make image; tools/console-e2e/README.md)
	$(UVRUN) python tools/console-e2e/console_e2e.py

# The browser adapters of the console (WebAuthn, sessionStorage, the Grafana iframe, IndexedDB
# of the terminal pins) are `@TestOn('browser')`, so `make test` skips them on the VM; this runs
# them in Chrome (CHROME_EXECUTABLE, else the browser Flutter finds). CI: job "test (apps)".
console-web-test: ## The console's browser adapter tests in Chrome (apps/console/test/web)
	@if [ -z "$(DART_ON)" ]; then $(call skip,console-web,no Dart package selected); \
	else cd apps/console && $(FLUTTER) test --platform chrome test/web; fi

alert-e2e: ## M7-20: the alert path end to end (Prometheus, Alertmanager, the channel Operations, external and heartbeat stubs) against the Compose smoke stack (E2E_SERVER_IMAGE, default the tag of make image; docs/observability/alerting.md 5)
	$(UVRUN) python tools/observability/alert_e2e.py

# The end-to-end suites of the Python adapters (HERMES-E2E-REAL-SERVER): each runs the adapter's
# own code (the Hermes adapter with its fake Hermes runtime, the Claude Code runner with
# Fake-Claude) against the server of this tree through services/server/test/sdkserver, so they
# need the Go tool chain and a Docker-compatible runtime. `make test` leaves them out (marker e2e);
# the CI job test-adapters-e2e runs them.
adapters-e2e: ## End-to-end suites of the Hermes adapter and the Claude Code runner against the real server (tests/realserver)
	cd plugins/hermes-adapter && $(UV) run --locked pytest -m e2e tests/realserver
	cd plugins/claude-code-runner && $(UV) run --locked pytest -m e2e tests/realserver

# The end-to-end test of computer use CU-T24 (docs/spec/27-computer-use.md 15, brief CU-06): first
# Fake-Claude's MCP client against the bothy-computer-mcp of this tree, then the Compose stack of the
# terminal suite with the desktop (host service, Linux test backend in Xvfb, fixture app) and the
# runner machine (the Claude Code runner with runner.computer_use and the scripted Fake-Claude),
# services/server/test/terminal/e2e/computer (build tag computere2e). Needs Go, uv and a
# Docker-compatible runtime; `make check` leaves it out, the CI job test-adapters-e2e runs it.
computer-e2e: ## CU-T24: computer use end to end, server, host service with the Linux test backend and the runner with a scripted Fake-Claude in Compose (needs Docker)
	cd plugins/claude-code-runner && $(UV) run --locked pytest -m e2e tests/computer_mcp
	cd services/server && go test -tags computere2e -count=1 -timeout 60m -v ./test/terminal/e2e/computer/

# Level one of the runner's real-CLI suite (FIX-RUNNER-BG-NO-PROMPT, issue #1657): the contract
# checks and background sessions of the Claude Code CLI version the runner runs with
# (tests/real_cli/ci_cli.py) against the local stand-in for the API, free (no login, no model
# call). It refuses to run outside CI: a background session shares the CLI's supervisor with the
# host user's sessions, so it never runs beside an operator's runner. The CI job
# test-adapters-e2e runs it.
runner-real-cli: ## Level one of the real-CLI suite (contract checks, background sessions) against the stand-in API, CI only (plugins/claude-code-runner/tests/real_cli/ci_cli.py)
	cd plugins/claude-code-runner && $(UV) run --locked python tests/real_cli/ci_cli.py

# The desktop E2E suite and the performance level (M4-34; 15 19 and 20), each with its terminal
# part (M4-38: the client stack of the terminal with a host container, Go and Docker). Not part
# of `gates`: they need a Docker engine for the Compose stacks and a desktop session (or
# E2E_DEVICE=flutter-tester for the E2E suites headless); both parts run, and the target fails
# when either failed. apps/client/README.md, docs/quality/gates.md.
e2e-desktop: ## M4-34, M4-38: the desktop E2E suites against the Compose stack of infra/compose/e2e.sh and the terminal's client stack (E2E_SERVER_IMAGE, default the tag of make image; E2E_DEVICE, default the host system)
	@rc=0; infra/compose/e2e.sh apps/client/tool/e2e_suite.sh e2e || rc=1; \
	$(MAKE) --no-print-directory e2e-desktop-terminal || rc=1; exit $$rc

e2e-desktop-terminal: ## M4-38: the terminal part of e2e-desktop alone: pair a host, open, run, detach, reattach, end (E2E_DEVICE)
	$(UVRUN) python tools/ci/terminal_stack.py --mode e2e

perf-desktop: ## M4-34, M4-38: the performance level of the desktop app, profile builds against the same stacks; fails on a missed target client.perf.* (PERF_DEVICE_LABEL, PERF_REFERENCE)
	@rc=0; infra/compose/e2e.sh apps/client/tool/e2e_suite.sh perf || rc=1; \
	PERF_SUMMARY_MERGE=1 $(MAKE) --no-print-directory perf-desktop-terminal || rc=1; exit $$rc

perf-desktop-terminal: ## M4-38: the terminal targets of perf-desktop alone, frame to paint and throughput against the generator (PERF_DEVICE_LABEL, PERF_REFERENCE)
	$(UVRUN) python tools/ci/terminal_stack.py --mode perf

# The mobile device E2E suites (M5-11; 15 20 "E2E on devices"): the patrol suites of
# apps/client/e2e_test/phone on an iOS simulator and an Android emulator against the Compose stack
# of infra/compose/e2e.sh with the mobile overlay (the E2E server build and the fake push
# providers). Not part of `gates` or `check`: it needs Docker, Xcode for iOS and the Android SDK
# with an AVD; a platform whose tools are missing prints a SKIP line, and the target fails when no
# platform could run. Nightly for Android in .github/workflows/e2e-mobile.yml. apps/client/README.md,
# docs/quality/gates.md.
e2e-mobile: ## M5-11 and M5-13: the phone E2E suites (login, push, share, offline against the Compose stack; terminal against the terminal stack with a host container, needs Go) on an iOS simulator and an Android emulator (MOBILE_E2E_PLATFORMS, MOBILE_E2E_SUITES, MOBILE_E2E_AVD, MOBILE_E2E_SERIAL, MOBILE_E2E_UDID; E2E_SERVER_IMAGE)
	$(UVRUN) python tools/e2e/mobile_e2e.py

runner-test: ## Tests of the header-only code of the Windows runners with the host C++ compiler (CXX; part of `make test` for the apps)
	@if [ -z "$(RUNNER_TESTS)" ]; then $(call skip,runner-test,no apps/*/windows/runner/test/run_tests.sh); \
	else for t in $(RUNNER_TESTS); do sh $$t || exit 1; done; fi

# ---- platform tests of the apps (not part of `gates`: they need a desktop session or a device) -
apps-platform: ## Platform tests of the members on this host (platform-tests.json; the Android ones only with APPS_PLATFORM_SYSTEM=android; CI jobs apps-macos, apps-ios, apps-windows, apps-android)
	$(UVRUN) python tools/ci/apps_platform.py $(if $(APPS_PLATFORM_SYSTEM),--system $(APPS_PLATFORM_SYSTEM))

# A run's teardown (an agent run, a script): adb, flutter_tester and emulator processes that the
# run started (since SINCE, in its process group or with a cwd inside ROOT) end, others are listed
# (FIX-no-adb-host, docs/quality/gates.md).
device-leftovers: ## Report leftover adb, flutter_tester and emulator processes and end those of the run (SINCE=<epoch seconds of the run start>, ROOT=<its tree>, default this tree)
	@test -n "$(SINCE)" || { echo "device-leftovers: set SINCE to the start of the run (date +%s)" >&2; exit 2; }
	$(UVRUN) python tools/ci/device_leftovers.py --since "$(SINCE)" --root "$(or $(ROOT),$(CURDIR))"

terminal-stack: ## The app's terminal against the terminal stack of M2-48 with a host container, then the phone run on TERMINAL_STACK_DEVICE (an iOS simulator or Android emulator; a SKIP line without one) (needs Go and Docker; not a gate, briefs M4-36, M5-12)
	@rc=0; $(UVRUN) python tools/ci/terminal_stack.py || rc=1; \
	$(UVRUN) python tools/ci/terminal_stack.py --mode phone || rc=1; exit $$rc

demo: ## The demo instance with made-up data (16 16): stack, bothy setup demo, demo agent and host; runs until Ctrl-C (needs `make image`, Docker, uv; brief M7-27)
	infra/compose/demo.sh

demo-e2e: ## Integration test of the demo: bothy setup demo on an empty instance, demo agent and Fake-Host, every view of 25 and a terminal (needs Go, Docker, uv; brief M7-27)
	cd services/server && go test -race -count=1 -run '^TestDemoViews$$' ./cmd/bothy/demo/

# The showcase (brief M7-28): every image and the video come from the demo instance by script.
# PLATFORM names one or more of android, ios, macos, windows, console, grafana (comma separated);
# the run refuses a working tree with changes outside docs/assets/showcase (tools/showcase/README.md).
showcase: ## The showcase from the demo instance into docs/assets/showcase: make showcase PLATFORM=<android,console,grafana,...> [SEED=<n>] (needs `make image`, Docker, uv and the platform's tools; brief M7-28)
	@[ -n "$${PLATFORM:-}" ] || { echo "usage: make showcase PLATFORM=<android|ios|macos|windows|console|grafana>[,...] [SEED=<n>]"; exit 2; }
	$(UVRUN) python tools/showcase/capture.py --platform "$$PLATFORM" --seed "$${SEED:-1}"

# ---- review and repository maintenance -------------------------------------------------
review: ## Local AI review before a push (CodeRabbit CLI only with BOTHY_CODERABBIT=1)
	@if [ "$${BOTHY_CODERABBIT:-0}" = 1 ]; then \
	  command -v coderabbit >/dev/null || { echo "coderabbit CLI not installed"; exit 1; }; \
	  coderabbit review --committed --base "$(REVIEW_BASE)"; \
	else echo "  CodeRabbit CLI off: it sends the diff to the CodeRabbit service (docs/quality/push-discipline.md)"; fi
	@mkdir -p .review
	@echo "  independent review: a fresh read-only reviewer checks the diff against $(REVIEW_BASE)"
	@echo "  (docs/quality/red-team-gate.md) and writes .review/$$(git rev-parse HEAD).md;"
	@echo "  the pre-push hook requires 'Urteil: JA' as its first line (older reports: last line)"
	@echo "  and no other verdict line. The report stays local;"
	@echo "  the pull request names the reviewed commit and the verdict in fresh words"
	$(UVRUN) python tools/hooks/review_gate.py || true

labels-check: ## Validate .github/labels.yml and the labels used by templates
	$(UVRUN) python tools/ci/labels.py check

labels-sync: ## Create or update the GitHub labels (needs gh login; maintainers)
	$(UVRUN) python tools/ci/labels.py sync

tools-lock: ## Re-pin a release binary: make tools-lock TOOL=<name> VERSION=<x.y.z>
	@[ -n "$${TOOL:-}" ] && [ -n "$${VERSION:-}" ] || { echo "usage: make tools-lock TOOL=<name> VERSION=<x.y.z>"; exit 2; }
	$(FETCH) refresh "$$TOOL" "$$VERSION"

clean: ## Remove build outputs (keeps the tool caches)
	rm -rf site .cache/coverage docs/api/dart
