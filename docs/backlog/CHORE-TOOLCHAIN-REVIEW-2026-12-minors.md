# Open updates of the pin review of 2026-12-29

Differences the review found and did not take (docs/decisions.d/CHORE-TOOLCHAIN-REVIEW-2026-12.md);
the next change of the same tool or the next review takes them along. Versions as of 2026-12-29.

Changes of their own:

- Flutter 3.47.7 to 3.47.9 (patch, no security fix named); the newest stable line is 3.50.
- go-arch-lint 1.19.0 to 1.19.3: first `make arch` has to pass with
  `services/host/test/platform/bighome`, which has no Go file for macOS (CTR/4).
- Trivy 0.69.3 is affected by GHSA-mcj4-mphf-j9ff (high, path traversal through a crafted
  vulnerability database, fixed in 0.71.1), GHSA-q3fv-x8vg-qqm4 and GHSA-8rc5-4fr6-64pw. The
  newest release 0.77.0 is marked immutable; the other conditions of "Trivy: keep the version"
  are not checked. Do that check before its date 2027-02-28.
- `registry` 3.1.2 to 3.1.5 or later: several advisories (denial of service, pull-through cache,
  authentication, storage back ends). The image only runs in `make release-trial`, on 127.0.0.1,
  without these features, and is removed afterwards. 3.1.5 is itself affected by
  GHSA-698c-72xm-mm4w and GHSA-mr3p-9h96-j49c.
- `@sonar/scan` 5.0.1 to 5.1.0 with axios 1.22.0 to 1.23.0: Dependabot has proposed an update of
  both; the overrides of axios and node-forge stay needed.

- ktlint 1.8.0 to 2.0.0 (major): fixes GHSA-x7q5-2w27-9h7m (medium), which needs the option
  `--baseline`; `make lint` does not use it.

Minor and major versions without an advisory for the pin:

- Release binaries: golangci-lint 2.16.0, lychee 0.25.0, osv-scanner 2.8.1, shellcheck 0.12.0,
  sqlc 1.32.0, syft 1.58.0.
- Python: uv 0.14.0, pyyaml 6.0.5, ruff 0.17.8, mypy 2.5.0, playwright 1.66.1 (with its image),
  pytest 9.2.0, coverage 7.18.1, schemathesis 4.36.5, cryptography 51.0.1, markdown-it-py 4.4.0,
  pre-commit 4.7.0, check-jsonschema 0.40.0, zizmor 1.33.1, mkdocs-material 9.8.3,
  mkdocstrings-python 2.0.12, semgrep 1.190.0, openapi-python-client 0.30.0,
  scancode-toolkit 33.0.0.
- Node: mermaid-cli 12.2.0, puppeteer 26.3.0, katex 0.19.4, `@redocly/cli` 2.99.0, typedoc 0.28.20.
- Go tools: oapi-codegen 2.9.0, govulncheck 1.11.0.
- Images: openapi-generator-cli 7.29.0, SonarQube 26.12.0.136340-community, and newer digests of
  the Debian, PostgreSQL, Ubuntu, Fedora and AlmaLinux tags.
- Actions: setup-node 7.2.0, setup-go 7.1.0, setup-uv 10.4.2, sbom-action 0.24.4,
  login-action 4.8.0, setup-java 6.3.0, gradle/actions 6.5.0, codeql-action 4.39.7,
  scorecard-action 2.6.0, upload-pages-artifact 5.0.1.

Search for tests with a fixed date (CTR/7), run on 2026-12-30 with the clock set to 2027-04-01. No
test is known to fail on a day that is not a due date. A search of the tracked tests, fixtures and
CI files for days from 2026-12-30 to 2027-12-31 found none in the parts below that is compared with
the real clock, but these parts gave no valid result with the later clock:

- Golden tests: they failed on the macOS host, and the comparison with a run at the real clock is
  missing.
- Client integration tests `sidebar_sync`, `sidebar_threads`, `sidebar_keyboard`,
  `switcher_mentions_running`, `terminal_fake`, `viz/live`, `desktop_suite` and
  `device_keys_windows`, and the browser tests of the console.
- Server packages `test/smoke`, `test/status`, `test/textextract`, `test/uploads`, `test/voice`,
  `test/image`, `test/postgresimage`, `test/edge`, `test/scan`, `test/terminal` and the generators
  under `tools/`.
- Tests that compare the process clock with another one (a container, the file system, a child
  process, the start time of a process): S3 adapters, `pgtest`, `test/guide`, `test/harness`,
  `test/reconcile`, the crash and handover scenarios of `claude-code-runner`, the live tests of
  `jira-app` and `github-app`, and the parts of `hermes-adapter` that start a gateway.
