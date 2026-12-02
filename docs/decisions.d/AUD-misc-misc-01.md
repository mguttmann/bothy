# AUD-misc-misc-01 Platform runs of the host service, the SQL rule of Semgrep, native code in CodeQL

Work package of the audit of 2026-11-11 for the workflows and rules outside one component
(`.github/workflows/host-platform.yml`, `.github/workflows/codeql.yml`, `.github/workflows/ci.yml`,
`.semgrep/`). Findings: `fn-terminal-hosts-2` (rulings 1 to 6), `quality-tools-2` (rulings 7 and
8), `config-devex-2` and `client-native-3` (one cause, rulings 9 to 11), `config-devex-5`
(ruling 12).

| No | Date | Ruling | Reason |
|---|---|---|---|
| AUD-MISC-MISC-01/1 | 2026-11-11 | On Linux `host-platform.yml` gives `/opt` the owner root and the mode `0755` before the platform suite, the folder alone and not its content. `tools/ci/tests/test_host_platform_workflow.py` reads the program folder of the install plan, the folder of the suite and `PLATFORM_OUT` of the workflow and fails when a Linux step before the suite does not reset the folder above each. | Cause of every failed test of the Ubuntu job (run 42556146760 of 2026-11-09 and the runs before): the image of the hosted Ubuntu runner opens `/opt` to every user while it is built (`chmod -R 777 /opt` in [`images/ubuntu/scripts/build/configure-system.sh`](https://github.com/actions/runner-images/blob/main/images/ubuntu/scripts/build/configure-system.sh) of actions/runner-images, retrieved 2026-11-11). The product installs to `/opt/bothy-host/bin`, the suite keeps its programs under `/opt/bothy-platform`, and `bothy-host` refuses a helper or a program below a folder a session user can write (HD10 `helper_untrusted`, HD11 `program_location_untrusted`, exit `78`), so `pair` met a service that had ended and a crash was not restarted. Reproduced with the Linux bundle of the suite in the host image of the terminal suite: with `/opt` at `0777` `TestPlatform_TMT29g_Token`, `TestPlatform_ExitPolicy` and `TestPlatform_PTYRunsAsSessionUser` fail with the messages and journal lines of the hosted run, with `0755` the same three pass. The refusal is the product working as specified, so the runner is brought to the state of a stock system and the product is left alone. |
| AUD-MISC-MISC-01/2 | 2026-11-11 | The entry scan of HD11 reads the owner and the type of an entry without its ACL: `hostos.LstatOwner` asks a `Security` that is an `OwnerReader` for exactly that and falls back to `Lstat`. Only the reader of macOS implements it (lstat alone); Linux and Windows read as before. Every other check keeps the full `Lstat`. | Cause of the macOS job: `TestPlatform_EntryScanMeasurement` scans a home of one million entries, and the reader of macOS starts `/bin/ls -led` once per path for the extended ACL. The scan compares only the owner of each entry with the other session users and follows folders, it never judged the ACL; with one program start per entry the run ended at the test bound of one hour inside `doctor`. A real home on macOS met the same cost in every full run of the checks. `TestEntryScanStartsNoProgramPerEntry` walks a real tree with the reader of macOS and counts the programs (one per entry before, none now); `TestEntryScanStillFindsAForeignEntry` holds that the owner read this way is the real one. |
| AUD-MISC-MISC-01/3 | 2026-11-11 | The accounts the platform suite creates live in the untagged file `test/platform/accounts.go`, and `TestAccountNamesFitWindows` holds each name to the bound of Windows for a local account name. The person of TM-T24 is `bothy-person`. | One cause of the Windows job: `net user bothy-platform-person ... /add` printed its usage text, because the name has 21 characters and Windows accepts 20 ([Net user](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2012-r2-and-2012/cc771865%28v=ws.11%29), retrieved 2026-11-11), so TM-T24 failed before it checked anything. The test runs in every `make check`, also on a build host that is not Windows. |
| AUD-MISC-MISC-01/4 | 2026-11-11 | 24 section 14 and `services/host/README.md` say that no platform has a recorded passing run of `host-platform.yml` and that no Windows 10 or Windows 11 run is recorded. `tools/docs/tests/test_platform_run_texts.py` holds both sentences against the list of platforms with a recorded run (`internal/buildinfo`); the commit that records the first run changes the texts with the list. The test lives with the tools tests, which run on every change, also on one that touches only the chapter. | Both texts named the hosted macOS and Windows runs as the place where the `doctor` matrix, the PTY and the process tree are tested, while every run of the workflow had failed on all three systems. "Recorded" is the measure, not the state of the last run: a run counts once a commit records it (D-M2-42-19), so the sentence stays true between a first green run and that commit. |
| AUD-MISC-MISC-01/5 | 2026-11-11 | Plan row V1-13 tracks the platform runs until one run per system passes on `main`. It runs from its row without a brief, as P-28 rules for V1-07 to V1-12, and belongs to the maintainers of `services/host` (`.github/CODEOWNERS`). | The audit found no ticket for the red workflow; the round notes of earlier fixes were the only trace. The row repeats no new scope: M2 exit criterion 8 already asks for the PTY tests on all three systems. The causes change with every run, so a brief written now would describe what the next run disproves. |
| AUD-MISC-MISC-01/6 | 2026-11-11 | Not fixed in this ticket, listed under "Open" below: the remaining causes of the Windows job, and the tests of the macOS job behind the entry scan measurement, which have never run on a hosted runner. The finding stays open with V1-13. | Each needs runs on a disposable hosted runner, which exist only after a push, and a Windows machine to read the cause from; nothing here can reproduce them. Guessing a fix for a check that refuses a start (`state_dir_owner`, `helper_untrusted` on Windows) without seeing the owner and the ACL the runner really has would weaken or misdirect a safety check. |
| AUD-MISC-MISC-01/7 | 2026-11-11 | The Semgrep rule `bothy-go-sql-string-building` runs in taint mode: a text built with `fmt.Sprintf` or by joining a string literal (on either side) is a source, every argument of `Query`, `QueryRow`, `Exec`, `Prepare`, their `Context` forms and `SendBatch` is a sink. The method list and the excluded test paths are unchanged. The fixture gains the forms through a variable, a list and a function literal and two cases that stay allowed. | The rule matched only a statement built inside the argument list, so SQL built in a variable first passed the gate of ADR 0007; three places in the server did. Taint mode follows the built text through assignments, lists and function literals of the function, and a statement built inline is still found, because source and sink are then the same expression. A rule that refuses every statement that is not a literal was tried and dropped: it reported the pass-through methods of `platform/pg` and other wrappers that build nothing. |
| AUD-MISC-MISC-01/8 | 2026-11-11 | The nine places the widened rule finds keep their code and carry `nosemgrep` with the reason on the line: the queue count and the pending read of the job runtime, the bootstrap of the database roles, and six statements of the test database helper `pgtest`. | Each builds its text from sanitized identifiers (`pgx.Identifier`) and constants only, in positions where SQL takes no parameter (a schema-qualified table of River, `ALTER`, `CREATE`, `DROP` and `COMMENT ON DATABASE`, `GRANT`); every value is passed as a parameter. Checked per place at its source. `pgtest` is not excluded as a folder, so a new statement there is judged again. |
| AUD-MISC-MISC-01/9 | 2026-11-11 | The CodeQL matrix gains `c-cpp` with `build-mode: none` on the Linux runner. The guard `tools/ci/tests/test_codeql_workflow.py` derives the native languages from the tracked sources (`NATIVE_SOURCES`) and allows `c-cpp` only without a build. | The C++ of the Windows runner and of the plugin `device_key` had no analysis but the compiler warnings of its Windows targets. CodeQL infers the compilation units of C and C++ from the source files ([build options of CodeQL](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages), retrieved 2026-11-11), so the entry needs no toolchain and no step the guard does not know. Tried with the CodeQL bundle the pinned action uses, in a Linux container over the tracked files: the database is created from every compilation unit, `security-extended` runs and reports nothing. Without the Windows headers the extraction is partial; a Windows runner would see more and is not used, because the job has one fixed runner. |
| AUD-MISC-MISC-01/10 | 2026-11-11 | Swift and Kotlin stay outside the CodeQL matrix as named exceptions (`NOT_ANALYSED` of the guard, each with its reason). The header of `codeql.yml` no longer claims every supported language and names both; a test fails when an exception is in the matrix after all or when no tracked source needs it any more. 23 section 3 gains the row "Native code of a Dart package" with the gates that cover this code and those that do not. | CodeQL extracts Swift and Kotlin only while it watches a build (same source as ruling 9): an Xcode build on a macOS runner and the Gradle build of the Android app, each with the Flutter toolchain, in every pull request, because `codeql.yml` may carry no path filter. That is a second full app build per pull request next to the platform jobs. SonarQube Cloud analyses both languages in every pull request (`quality/sonar/profiles.json`), so they are not without a gate; the false sentence in the header was the defect that could be fixed at once. |
| AUD-MISC-MISC-01/11 | 2026-11-11 | Not built, listed under "Open": CodeQL for Swift and Kotlin, and a linter or formatter gate for the native code. | Both are larger than this ticket and partly a question of cost: the first is the build described in ruling 10, the second brings a new tool per language into `make lint` and its first run over all hand-written native files of two components, with the findings fixed or ruled in the same change. |
| AUD-MISC-MISC-01/12 | 2026-11-11 | `ci.yml` and `build-verify.yml` stay two files with their toolchain steps inline. The composite action for the toolchain block and the reusable workflow for the shared jobs are not built here; "Open" names the size. Current state: built in V3-CI-MANIFESTS/1 and /2 (the composite action `.github/actions/toolchain`, `build-verify.yml` as a caller of `ci.yml`). | The audit confirmed no wrong behaviour: required tests hold the two files equal. The change is a redesign of the two largest manifests and of the guard tests that read their inline steps (toolchain versions, free disk space, the target set of `make gates`, the coverage hand-over, the release call), it cannot run before a push, and every other change of the audit lands through these manifests at the same time. |

## Open

For the next run in each area. None of these is a known wrong result of the product (the one
found on macOS, HD3, is fixed by V1-13/3).

Platform runs (V1-13), read from run 42556146760 of 2026-11-09 on commit `7c46cbd84`:

- Windows, cause not known: the seven tests that pair first end with `the host service did not
  log in and report` after about 200 seconds each. In TM-T13 and TM-T27 `doctor` reports, next
  to the expected code, `HD2 FAIL forbidden_group`, `HD4 FAIL state_dir_owner`, `HD10 FAIL
  helper_untrusted`, `HD10 FAIL helper_unreachable` per session user and `HD11 FAIL
  program_location_untrusted`, which would also explain the refused starts. First step: on the
  runner, print the owner and the ACL of the program folder, the state directory and the folders
  above them after `install`, and the groups of the service account and of a session user.
  Since AUD-host-01 the service keeps `bothy-host.log` in the state directory on Windows; since
  V1-13/6 a failed test prints its last lines, since V1-13/8 also the helper services and their
  event log lines. In run 46116195975 every test that pairs ends with `pair: the running service
  did not answer: EOF` because the host service refuses its start with `HD10 helper_unreachable`
  for every session user, and the suite ends at its bound of one hour after seven tests, each of
  whose cleanups waits for helper services that do not stop. Run 46122005337 showed the helpers
  running; the cause, the synchronous pipe handles of the local channel, is V1-13/9.
- Windows: the causes of `HD11 shared_location` at the first opening, of the profiles that stayed
  loaded and of the full system drive are V1-13/16 to V1-13/20 (a profile the service control
  manager keeps loaded, working directories readable through an inherited grant, a junction the
  resolver did not follow, a stale password of the suite, the profile entry of a deleted
  account). In run 46292477665 every test of the suite up to `TestPlatform_HelperChannelBreak`
  passed, and the suite then ran into its bound of one hour in `TestPlatform_LocalConfirm`.
- Windows: the helper services that did not stop in the cleanups (three minutes each, run
  46292477665 and 46317122223) waited in `winpipe` for a cancelled connect whose `OVERLAPPED` had
  moved with the goroutine stack (V1-13/23); `TestPlatform_LocalConfirm` hung on a pipe the
  started agent held (V1-13/22); the macOS unit test `TestQuietInSession` aliased its clock-driven
  screen with the looks of the wait (V1-13/21). `TestPlatform_TMT29l` with `profile_unknown` (run
  46317122223 and an earlier diagnostic run; passed in 46292477665 and 46324787318) has no cause
  read yet. `TestPlatform_TMT21_Sessions` (d) failed on a configuration file that `session-user
  remove` left owned by the runner account (V1-13/24), and a pipe had no instance between two
  connections (V1-13/25). `TestPlatform_EntryScanMeasurement` alone took 702 seconds of the hour.
- macOS: run 46103059338 ran the whole suite; its causes are V1-13/2 to V1-13/5. The attach part
  of TM-T26 is not provable on the hosted runner, which runs without System Integrity Protection
  (V1-13/7). Decided for the owner on 2026-11-28 (V1-13/10) and built in V1-13/13: `doctor` warns
  with `sip_disabled` on such a host, and TM-T26 checks that warning there.
- Linux: the folder a session user could write was `/opt` with its default ACL (V1-13/1).
- No run on a Windows 10 or Windows 11 machine is recorded (M2 exit criterion 8, TM-T29 (i)).
- Windows: of the three findings of D-M2-42-29, the overlapped handles of V1-13/9 settle the
  first two (`Accept` and `Read` on synchronous pipe handles); the third, the impostor of
  `TestPlatform_TMT26` on Windows created by the administrator of the suite, stays open with
  this row.
- A failed scheduled run of `host-platform.yml` reports to nobody. AUD-misc-testing-01 built the
  report (`red-runs.yml`); it writes the issue "Red runs of host-platform.yml" only once the
  owner switched it on (AUD-MISC-TESTING-01/11, AUD-CG1/7).
- More for this row in [AUD-misc-testing-01.md](AUD-misc-testing-01.md), "Open": the unit tests
  of the other packages on Windows, a run on Windows 11, the suite as a job of pull requests.

Native code:

- CodeQL for Swift and Kotlin (ruling 10). Question for the owner: accept a second build of the
  iOS or macOS app and of the Android app in `codeql.yml` on every pull request, or run these two
  analyses on a schedule only, which needs a rule of its own in the guard.
- A linter or formatter gate per native language, and warnings as errors for the Swift and Kotlin
  builds (today only the Windows targets, `/W4 /WX`).
- `c-cpp` on a Windows runner, where the platform headers exist.
- Current state (2026-12-02): CodeQL for Swift and Kotlin, a linter per native language for Swift
  and Kotlin and warnings as errors for their builds are built in V3-CI-MANIFESTS
  ([V3-CI-MANIFESTS.md](V3-CI-MANIFESTS.md), V3-CI-MANIFESTS/4 to /9); `c-cpp` on a Windows runner and a C++
  linter stay open (V3-CI-MANIFESTS/8).

CI manifests:

- One composite action for the toolchain block that stands in every job with `make
  bootstrap-ci` of `ci.yml` and `build-verify.yml`, and `build-verify.yml` as a caller of the
  shared jobs of `ci.yml` (which `release.yml` already calls), with the guard tests reading the
  steps through the action. Best done alone, with no other change of the manifests in flight. Built in V3-CI-MANIFESTS/1 to /3.
