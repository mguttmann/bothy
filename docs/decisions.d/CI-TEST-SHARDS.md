# CI-TEST-SHARDS The SDK and plugin tests in parallel jobs

Owner order: `test (SDKs and plugins)` took 85 to 104 minutes, by far the longest job of a pull
request. Its work runs in parallel jobs, none expected above about 30 minutes, with the same tests
and thresholds, and the lane of the Hermes adapter gets the same benefit.

In run 52727659958 the suite of the Hermes adapter took 77 minutes, the one of the Claude Code
runner 17 and the one of the cloud service 7; every other project stayed below 4. The time of the
adapter is the time of about 110 Fake-Hermes tests that start a gateway each and mostly wait: of
149 seconds of three of them, 71 were the wait for the first heartbeat after a start and 31 the
stop of the gateway.

| No | Date | Ruling | Reason |
|---|---|---|---|
| CI-TEST-SHARDS/1 | 2026-12-30 | The FakeServer of the Fake-Hermes tests announces a heartbeat interval of 10 s instead of 30 s, with a miss limit of 8 instead of 2 (`FAKE_TIMINGS` in `plugins/hermes-adapter/tests/fake_hermes_kit.py`). The adapter and the SDK do not change. | The SDK sends its first heartbeat after a random part of the interval (04 6.3), and every gateway start of the kit waits for it: 15 s on average, now 5 s. The miss limit keeps the server's deadline at 90 s. A shorter interval would save little more and come close to the seconds a synchronous installer call holds the event loop of the FakeServer; the adapter reconnects when an interval passes without an acknowledgement. The heartbeat rules themselves are tested in `sdk/python`. |
| CI-TEST-SHARDS/2 | 2026-12-30 | The kit stops the gateway at the end of a test in a thread. The stops inside a test that restarts its gateway stay as they are. | The stop held the event loop on which the FakeServer answers, so the adapter's close got no answer, Hermes logged `bothy disconnect timed out after 5.0s`, and each stop took 10.3 s. With the loop free it takes 0.5 s. The stops inside a test belong to the scenario it checks (what the adapter does after a restart), so they are left alone. |
| CI-TEST-SHARDS/3 | 2026-12-30 | `test (Hermes adapter)` runs in three shards (`tools/ci/py_shards.py`, `make test PY_TEST_SHARD=I/N`), the pattern of `go_shards.py` with a test file as the unit: found on disk, each in exactly one shard, balanced by `tools/ci/py_test_timings.json`. `test (Hermes adapter coverage)` checks that every shard ran and every file ran once, combines the coverage data, applies `fail_under` of the project and hands the one report to `sonar`. A shard itself runs without the threshold. The plan lists `test-hermes-adapter` whenever it lists a Python component, no longer only in the lane, and `test (SDKs and plugins)` leaves the adapter out. It replaces the command of D-HERMES-FAST-UPDATE-CI-2 and the sentence of D-HERMES-FAST-UPDATE-CI-1 that no other plan lists the job; the lane rule stays. | One job and one mechanism for the lane and for every other run. Two shards would run about 21 minutes of tests each and leave little room below 30 minutes; with three the Claude Code runner is the longest part. A file is the unit because pytest runs the fixtures and the order of a file unchanged. |
| CI-TEST-SHARDS/4 | 2026-12-30 | The session fixture `world` compares the checkout and the installed files of the pinned Hermes with their snapshots after the last test and fails the session when they differ. `test_zz_integrity.py` stays and runs in one shard. | That test checks the Hermes of its own session, after the files that sort before it. Each shard has a Hermes of its own, so the check at the end of the fixture covers the files of every shard, without a file that runs in several shards. `tests/recording` has its own Hermes and its own last test in the same file. |
| CI-TEST-SHARDS/5 | 2026-12-30 | `test (SDKs and plugins)` is a matrix of two parts, `claude-code-runner` and `others`; `others` names the two projects it leaves out (`SKIP_PROJECTS`), so a new project runs without an entry. Time limits (PL/6): 35 minutes for each part, 30 for each adapter shard, 10 for the coverage merge. They replace the 155 minutes of RED-RUNS-1128/4. In a full run this is five jobs more. | Expected: about 23 minutes for the Claude Code runner (17 measured in run 52727659958, plus about 5 of setup and tools tests), at most 20 for the others, about 20 for an adapter shard (15 measured on a machine with 4 cores that ran all three at once, plus setup), 2 for the merge. The first CI runs should confirm the estimates; the limits follow them. |
| CI-TEST-SHARDS/6 | 2027-01-01 | The suite of the Hermes adapter runs in four shards instead of the three of CI-TEST-SHARDS/3, and the durations of the files that changed by more than ten seconds are refreshed. | The tests of the cloud orders grew from 4 to 18 minutes, and with the old durations their shard reached the limit of 30 minutes. Balanced anew, three shards would run about 24 minutes of tests each and four run about 18; the longest file alone takes as long, so a fifth shard would save nothing. |
| CI-TEST-SHARDS/7 | 2027-01-02 | The durations of all test files of the Hermes adapter are refreshed from the JUnit reports of the last green run on `main`. | `test_reused_answer.py` had grown from 2 to 10 minutes, but CI-TEST-SHARDS/6 kept its old duration. Its shard took 28 of 30 minutes on `main` and was cancelled at the limit in the next run. |

## Open minors

- A new test file weighs the median of the measured files, about three seconds, because most files are unit tests. A
  long new Fake-Hermes file makes its shard longer until the durations are refreshed
  (`py_shards.py timings`).
- `test_reports_from_hermes_send_and_cron` takes over two minutes, because it waits for two ticks
  of Hermes' cron scheduler, one a minute. The live recording takes three and a half; its waits
  were not measured.
