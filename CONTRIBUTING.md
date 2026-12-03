# Contributing to Bothy

Thank you for helping. This guide covers the development setup, the gates every change
passes, and how commits, pull requests and decisions work. The detailed rules live in
[docs/quality/](docs/quality/README.md).

## Development setup

You need git, GNU make, [uv](https://docs.astral.sh/uv/) and Node.js (an LTS release;
`make bootstrap` checks the minimum version). Working on the server or the host service needs
Go, working on the apps or any Dart package needs Flutter. Go comes from the `go` and
`toolchain` lines of `services/*/go.mod` (every module has the same lines); Flutter from the
exact `environment.flutter` version of the root `pubspec.yaml`. The host service
(`services/host`) is a Go module of its own. The apps and packages form one Dart pub workspace
at the repository root: run `flutter pub get` there once (one `pubspec.lock`), and the gates
run `flutter analyze` at the root and `flutter test` per member; every member needs a `test/`
directory and reaches the coverage threshold, and `make arch` checks the dependency rules of
docs/spec/15-client-architecture.md 3.1. Platform tests of the apps run with
`make apps-platform` on macOS or Windows. A Docker-compatible runtime is needed for the local SonarQube and for server
work: integration tests run against PostgreSQL in throwaway containers, and `make perf` runs
the load tests. As soon as a Go module exists, every server gate fails without Go, a
Docker-compatible runtime or the pinned tools; there is no skip. Windows contributors use WSL.
Work on the server image (`make image`, `make image-test`) needs Docker with the buildx plugin
and a builder that builds several platforms: Docker Engine with the containerd image store does,
otherwise create one with `docker buildx create --name <name> --driver docker-container` and
pass `IMAGE_BUILDER=<name>` (services/server/README.md, section "Image").

What each part of the repository needs on top of git, GNU make, uv and Node.js; `make bootstrap`
checks only uv and Node.js, the gates check the rest when they run:

| Work on | `COMPONENTS` | Needs |
|---|---|---|
| documentation, the tools under `tools/`, workflows | | nothing more |
| server and host service (`services/`) | `server` | Go; a Docker-compatible runtime for every server gate; for the terminal suite in `make test` also buildx, privileged containers and cgroup version 2 ([gates](docs/quality/gates.md#skipping-and-failing)) |
| apps and Dart packages (`apps/`, `packages/`) | `apps` | Flutter; for `make lint` (ktlint) and `make test` a JDK 17 (`JAVA_HOME` or `java` on the `PATH`), for `make test` also the Android SDK (`ANDROID_HOME`) for the JVM tests of the Android code and a C++ compiler (`CXX`, default `c++`) for the tests of the Windows runner code; macOS or Windows for `make apps-platform` |
| SDKs and plugins (`sdk/`, `plugins/`) | `sdk-python`, `sdk-typescript`, `plugins` | nothing more: uv and npm install their locked dependencies |
| server image (`make image`, `make image-test`) | | Docker with buildx and a builder for several platforms |

```sh
git clone https://github.com/OWNER/bothy.git
cd bothy
make bootstrap   # pinned tools, git hooks (pre-commit, commit-msg, pre-push)
# In a fork, without the maintainers' deny list, a SonarQube and a reviewer ("The gates"):
export DENYLIST_FLAGS=--allow-missing SONAR_SKIP=1 REVIEW_SKIP=1
make check       # every gate of the CI jobs of make gates, denylist and sonar
```

Without the three switches `make check` stops on a fresh clone: the white-label scan fails
without the deny list and the SonarQube step without `SONAR_TOKEN`. `make help` lists all
targets. Gates of a component that has no code yet print a `SKIP` line; a missing tool is an
error, never a skip.

## The gates

`make check` runs formatting, linters, type checks, all tests with coverage thresholds,
the documentation build, link and diagram checks, the API lint, the workflow policy
check, secret and white-label scans, Semgrep, Trivy, OSV-Scanner, the license gate and
SonarQube. CI runs the same make targets in the jobs of `make gates`
([CI jobs](docs/quality/gates.md#ci-jobs)), the deny list and `sonar`. `ci-ok` can require
more jobs than `make check` runs: the platform jobs of the apps, the console end to end test,
the images and the end to end tests of the adapters run only in CI or through their own
targets, when the plan of the change lists them
([Jobs a change needs](docs/quality/gates.md#jobs-a-change-needs),
[Not in `make check`](docs/quality/gates.md#not-in-make-check)), and only CI reruns a failed test
([Flakes](docs/quality/gates.md#flakes)). The list with every threshold:
[docs/quality/gates.md](docs/quality/gates.md).

The pre-push hook first checks the review evidence of the pushed commit (see "Review
before every push"), then runs `make check`. Do not bypass it with `--no-verify`.

Maintainers additionally run the white-label scan with the project's private deny list.
Contributors from forks do not have that list: set `export DENYLIST_FLAGS=--allow-missing`
in your shell, so that `make check` runs the public generic rules only. If you do not run
the local SonarQube, also set `export SONAR_SKIP=1`, and without an independent reviewer
`export REVIEW_SKIP=1`. CI checks fork pull requests the same way; a maintainer runs the full
scan, SonarQube and the review before merging, and every push to `main` is scanned again
with the private list (`denylist-main.yml`).

### The short way

A full `make check` runs every test of every component on one machine and takes hours; most of
that is the Go tests of the server, which CI splits over several shards
(`tools/ci/go_shards.py`; `tools/ci/go_test_timings.json` holds the measured duration of every
package). The pre-push hook therefore runs `make check` only for the parts a push touches
([push discipline](docs/quality/push-discipline.md)). While you work, run less:

- One component: `make check COMPONENTS=server`, with the names of the table under
  "Development setup" (several in quotes, `COMPONENTS="apps plugins"`); the gates of the other
  components print `SKIP`.
- One gate: `make lint`, `make test`, `make docs` and the others `make help` lists.
- One test: `go test ./internal/<package>/...` in `services/server`, `flutter test test/<file>`
  in an app or package, `uv run --project tools --locked pytest tools/<tool>/tests/<file>` for
  a tool.
- Every gate on GitHub-hosted runners instead of your machine: with push access a build branch
  (`git push origin <branch>:build/<ticket>`,
  [build branches](docs/quality/push-discipline.md#build-branches)); from a fork the CI of your
  pull request, which runs the gates of the changed components
  ([gates](docs/quality/gates.md#how-a-pull-request-lands)).

## When a gate fails for no reason in your change

[docs/quality/troubleshooting.md](docs/quality/troubleshooting.md) lists the failures that come
from the environment (a shared lock of golangci-lint, a missing buildx plugin, the umask and
temporary directory of the host tests, Flutter tests on a busy machine).

## Known problems and open work

- Open issues of the repository, with the labels `good first issue` and `help wanted` for work
  that suits a first contribution.
- The sections "Open" or "Open minors" of the ruling fragments in `docs/decisions.d/` and of the
  design notes in `docs/design/`: known small gaps of each area that the next change in that area
  takes along.
- The plan rows of [docs/PLAN.md](docs/PLAN.md) that are not built, and the risks in
  [docs/RISKS.md](docs/RISKS.md).

## Database migrations

Server migrations are plain SQL files run by goose (ADR 0007). Create the next free number of
the base branch as `migrations/NNNNN_<slug>.sql` (five digits, a lower-case slug) and run
`make migrations-lock`; it records the checksum of the new file in
`<module>/migrations.sha256`. Never edit or delete a migration that is merged into the base
branch; write a new one. If another branch took your number first, renumber your file, remove
your own line from `migrations.sha256` and lock again before your final `make check`. A
timestamp version is fine for a draft, but `make migrations-lint` rejects it in every run.
Details: [docs/quality/gates.md](docs/quality/gates.md#migrations).

## Branches and commits

- Work on a branch named `<type>/<short-topic>`, for example `feat/thread-move` or
  `fix/reconnect-cursor`. Never commit to `main` directly; it is protected.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):
  `type(scope): description` with the types `feat`, `fix`, `docs`, `refactor`, `perf`,
  `test`, `build`, `ci`, `chore`, `style`, `revert`. Mark breaking changes with `!`.
- Every commit carries a Developer Certificate of Origin sign-off. Commit with
  `git commit -s`; the line `Signed-off-by: Your Name <you@example.com>` must match the
  commit author. By signing off you certify the
  [Developer Certificate of Origin 1.1](https://developercertificate.org/). There is no
  separate contributor license agreement; contributions are licensed under Apache-2.0.
- The person who signs off certifies the DCO for the whole commit, also for what a tool or an AI
  agent wrote in it: you are responsible that you may contribute it under Apache-2.0.
- Code, text, fonts, icons or data from a third party come in only with their source, a license
  that the license policy allows (docs/quality/licenses.md, `quality/licenses/allowed.txt`),
  and an entry in `NOTICE` when the license asks for one. Never paste code of unknown origin.
- Before you push, squash your work into meaningful commits (`git rebase -i main` in your
  terminal). Commits such as "fix CI" or "typo" do not belong in `main`.

The commit-msg hook checks format and sign-off; CI checks them again for the whole pull
request.

This flow (a branch, a pull request, changelog and ruling fragments) takes precedence over
section 3 of [docs/PLAN.md](docs/PLAN.md) and over older ticket briefs in `docs/briefs/` that say
to merge locally, never to open a pull request, or to write into `CHANGELOG.md` or
`docs/DECISIONS.md` directly.

## Review before every push

Before you push, an independent, read-only reviewer (a fresh AI review session without the
context of the work, or a second person) checks the diff of your branch against `main`
following [docs/quality/red-team-gate.md](docs/quality/red-team-gate.md). The report goes to
`.review/<sha>.md`, where `<sha>` is the commit you push (`git rev-parse HEAD`); the folder
is git-ignored and the report stays local: in the section "Review" of the pull request,
name the reviewed commit and the verdict in your own words, never the raw report (the body
becomes the commit message on `main`). Store the report as the reviewer wrote it, never add
or edit a verdict line yourself. Its first line is the verdict, `Urteil: JA` or
`Urteil: NEIN <reason>` (older reports with the verdict as the last line still count). The
pre-push hook refuses a push without a report, without `Urteil: JA` as the first or last line,
or with another line that states a different verdict. If you change the commit after the review, the reviewer checks the delta and
writes the report for the new commit. `make review` creates the folder, prints the expected
file name and, with `BOTHY_CODERABBIT=1`, also runs the CodeRabbit CLI.

## Pull requests

- One pull request per finished feature or fix. Draft pull requests are welcome for
  early feedback.
- Fill in the template. Describe what you verified and how. Title and body become the
  squash commit on `main`: write them fresh, without pasted tool output, local paths or
  host names. End the body with your `Signed-off-by:` line, the DCO sign-off of the squash
  commit, in one line and with your GitHub no-reply address (`<id>+<login>@users.noreply.github.com`),
  and sign off nowhere else in the body; `make commitlint` in CI fails otherwise. The body of a
  bot's pull request carries no `Signed-off-by` or `Co-authored-by` line: GitHub makes the bot
  the author of the squash commit, and the deny list on `main` accepts only a sign-off that
  repeats the author.
  CI scans both with the deny list and runs again when you edit them; check
  the planned text before the push with `PR_TITLE=... PR_BODY_FILE=<file> make denylist`.
- The required status check is `ci-ok`. Maintainers merge with squash only, so the history
  of `main` stays linear and every pull request is one commit.
- How a pull request lands once `main` has a merge queue
  ([gates](docs/quality/gates.md#how-a-pull-request-lands)): the pull request CI runs the fast
  checks (lint, codegen, docs, security and supply chain, and the tests of the changed
  components only) until `ci-ok` is green. Then `gh pr merge --squash --auto` (or "Merge when
  ready" on the page) adds it to the queue. The queue runs the full suite of every platform
  once per batch of up to five pull requests (`max_entries_to_merge` in
  `tools/ci/merge_queue.py`); when it is green the batch is squashed into
  `main`, and when it fails the queue removes the pull request at the head of the failed
  group and tests the others again without it. Without a merge queue `ci-ok` of the pull
  request runs the full plan of its diff, as before.
- Reviews from automated reviewers (CodeRabbit, SonarQube Cloud) are part of the review.
  If one of them finds something the local gates missed, we add a local rule so that it
  is caught before the next push ([push discipline](docs/quality/push-discipline.md)).

## Documentation is part of the change

- A change to behavior, an API, an event, a permission or a configuration value updates
  the specification under `docs/spec/` and `docs/api/` in the same pull request.
- Limits, time windows and thresholds are named configuration values with their default
  in the chapter's table; prose uses the name, not the number.
- All repository content is English (D-W-94; terms in [docs/glossary.md](docs/glossary.md)).
- Every public module, class, function and interface has a doc comment; the linters of each
  language enforce it (ruff `D` for Python, see chapter 23 "Documentation in code").
- Every lint suppression names its rule and says why: `//nolint:<linter> // <reason>` in Go
  (nolintlint), `# noqa: <code> - <reason>` in Python, `// ignore: <rule> - <reason>` in Dart, or
  a comment line directly above in both. `make lint` holds all three
  (`tools/lint/suppression_reasons.py` for Python and Dart).
- A doc comment says what the name does not: the unit, the value range, who sets the value, what
  happens on failure. Where a linter asks for a comment on a constructor or field whose name says
  it all (`public_member_api_docs` in Dart), one short line is enough; a comment that only repeats
  the name is replaced by such a statement when you touch the file, not in a separate pass.
- No en dashes or em dashes anywhere (the `text-rules` hook rejects them); use a hyphen
  or rephrase.
- Example credentials in documentation and tests contain the word `EXAMPLE`, so that the
  secret scan can tell them from real ones. The marker exempts only formats that GitHub
  secret scanning does not know (Bothy's own tokens, generic key-like values): GitHub
  ignores the word, so an example for a third-party provider's credential stays shorter than
  that provider's format (for example `whsec_EXAMPLE`), and a test that needs a full-length
  sample assembles it at runtime. gitleaks (for the formats its rules know) and the
  `secret-formats` hook (`whsec_`) reject such values; not every GitHub pattern is covered
  ([what the gates do not cover](docs/quality/gates.md#what-the-gates-do-not-cover), with
  GitHub's [supported patterns](https://docs.github.com/en/code-security/secret-scanning/introduction/supported-secret-scanning-patterns), retrieved 2026-10-11).
  Identifiers in examples are UUIDs, people are Alex, Sam and Robin, domains are
  `example.com`.
- Diagrams are Mermaid sources (`.mmd`) with the rendered `.svg` next to them, or
  ```` ```mermaid ```` blocks in Markdown; `make diagrams` renders all of them.
- Every component has a `CHANGELOG.md` in [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
  format. Do not edit it: write your entry into a file of its own, `changelog.d/<name>.md` next
  to the component's `CHANGELOG.md`, with only `### Added`, `### Changed`, `### Deprecated`,
  `### Removed`, `### Fixed` or `### Security` headings and list items; the release puts it under
  `Unreleased` ([Fragments](docs/quality/gates.md#fragments)).

## Reference notation in comments and texts

Code comments, docstrings, the API documents and the SDK references point to the specification
and to the history of a rule with a short notation:

| Form | Example | Means |
|---|---|---|
| `<chapter> <section>` | `13 4.6`, `06 section 2`, `(08, 6.1)` | section 4.6 of chapter 13 of [docs/spec/](docs/spec/), here `13-push-notifications.md` |
| `<chapter> "<label>"` | `06 section 2 "No effect"` | the heading, table row or run-in label of that name in the chapter |
| `<chapter> <ID>` | `07 AZ-P3`, `03 principle 12` | a named or numbered item of the chapter: a rule, a test ID, a principle |
| `R-<abbrev>-<n>` | `R-API-27` | a decision of a chapter; the abbreviation names the chapter |
| `ADR <n>` | `ADR 0053` | the architecture decision record in [docs/adr/](docs/adr/) |
| `D-...`, `P-<n>`, `W<n>` | `D-M2-27-5`, `D-W-94` | a ruling; the reading guide of [docs/DECISIONS.md](docs/DECISIONS.md) resolves every prefix |
| a ticket ID | `M2-34`, `FIX-TEAM-MEMBER-ATTRIBUTION`, `AUD-PKG-Q21-host-and-crosscut` | the ticket that built or changed the code: its brief in [docs/briefs/](docs/briefs/), its rulings in `docs/decisions.d/<ticket>.md`, its pull request |

A chapter number is always two digits. `make docs` checks that a cited spec file exists, that
a quoted label after `docs/spec/NN-name.md` or `NN section` is a section number or text of
that chapter, and that no old reference of `tools/docs/spec-ref-renames.txt` is left.

## Architecture decisions

Decisions with lasting effect are recorded as ADRs in `docs/adr/` (MADR 4, ADR 0001):

1. Copy `docs/adr/0000-template-madr-4.md` to the next free number,
   `NNNN-title-in-kebab-case.md`.
2. Fill in context, drivers, at least two real options, the outcome and its
   confirmation (the test or check that keeps the decision true). Status `proposed`.
3. Open a pull request; the discussion happens there. The merged ADR is `accepted`.
4. Run `make adr-index` to update the index.

Smaller rulings go into a file of their own, `docs/decisions.d/<name>.md` (the ruling log
`docs/DECISIONS.md`, section 10).

## Reporting security issues

See [SECURITY.md](SECURITY.md). Never in a public issue.

## Code of conduct

Everyone in this project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
