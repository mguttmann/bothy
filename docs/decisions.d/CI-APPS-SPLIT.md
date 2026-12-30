# CI-APPS-SPLIT The jobs of the apps below 40 minutes

Owner order: after CI-TEST-SHARDS the jobs `apps (iOS)` (60 to 70 minutes), `test (apps)` (55 to
62), `apps (macOS)` (54 to 65) and `apps (Windows)` (about 45) set the length of a pull request
run, which shall end after about 40 to 45 minutes. The minutes below are read from the logs of run
52653723517, in which these jobs took 60.8, 62.2, 54.3 and 45.4 minutes.

| No | Date | Ruling | Reason |
|---|---|---|---|
| CI-APPS-SPLIT/1 | 2026-12-30 | `test (apps)` is a matrix of two parts, `client` (`DART_PKGS=apps/client`, without the JVM and Windows runner tests) and `others` (`SKIP_PROJECTS=apps/client`, which now also leaves out Dart members), with the Android locks and `console-web-test` in `others`. A member is never split, so no coverage is merged: `make coverage` applies `COVERAGE_DART_MIN` per member to the same report as before. The limit is 50 minutes instead of 90. | The tests of `apps/client` took 29.4 minutes, the 15 other members and everything else 26, the setup with the Android locks 6.4. That gives about 33 minutes for each part. Shards of one member with a merge job would add jobs, a wait for them and a merge of the coverage data without a shorter run than the server tests need anyway. |
| CI-APPS-SPLIT/2 | 2026-12-30 | 21 desktop integration tests that had a line of their own in `platform-tests.json` run as groups of `integration_test/desktop_suite_test.dart`, on macOS and on Windows. A line of their own keep the files that work on the system itself (`a11y_platform_tree`, `copy_blocks`, `new_chat`, `notifications_windows`, `device_keys_windows`, the two macOS scripts) and, because the goal does not need them, `terminal_fake` and `viz/live`. It narrows D-M4-18-19 further, as AUD-CM01/2 began. | Every `flutter test` on a desktop builds the app again: 50 to 85 seconds on macOS and 55 on Windows for a test of 5 to 15 seconds. The 21 builds took 23 minutes on macOS and 20 on Windows. Without them the macOS job is expected at about 31 minutes and the Windows job at about 25, both without another job. The 21 files start the app from `support/test_app.dart` with fakes, a data folder and a fake server of their own, and pass in one process on the test runner. |
| CI-APPS-SPLIT/3 | 2026-12-30 | `apps (iOS)` is a matrix of two parts of the `ios` entries (`apps_platform.py --system ios --part`, `IOS_PARTS`): `share` runs the device tests of sharing and the simulator tests of `device_key`, `others` every entry no part names. The Swift package lock is resolved first and checked last in both. `apps (macOS)` is not split, and `make apps-platform` without a part runs everything. | The tests of sharing took 24.4 of the 60.8 minutes, the phone suite 14.7, the accessibility audit 13.1; each builds the app with other settings, so no build can be shared. Expected: about 35 minutes for `others` and 33 for `share`. GitHub runs five macOS jobs at once. A full plan started four (`apps (macOS)`, `apps (iOS)`, `apps (iOS minimum)`, `analyze (swift)`) and now starts five; a split of `apps (macOS)` too would make six, and one of them would wait for a runner. |
| CI-APPS-SPLIT/4 | 2026-12-30 | Time limits (PL/6): 75 minutes for `apps (macOS)` (105 before) and for each part of `apps (iOS)` (120 before); `apps (iOS minimum)` keeps 120 and `apps (Windows)` 60. They replace the ones of RED-RUNS-1128/1 for these jobs. | About twice the expected time, because a stalled start and its second run (PL/57) must fit and no run has confirmed the estimates yet. The first CI runs should confirm them. |

## Open minors

- `test (apps, client)` is one member. When its tests grow past about 35 minutes, it needs shards
  of its test files with a merge of the coverage, as `go_shards.py` and `py_shards.py` do.
- In run 52653723517 the macOS and Windows jobs found no cache of Flutter, the pub packages or the
  Swift packages, and saving them failed ("Unable to reserve cache"), which took 3.3 minutes on
  Windows. Why the caches were missing is not known.
- A trial of the release steps (desktop, phone, host) adds a macOS job each; a change that starts
  one has more than five macOS jobs, as it could before.
