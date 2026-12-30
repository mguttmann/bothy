### Changed

- CI: the jobs of the apps are expected to end after about 25 to 35 minutes instead of 45 to 70.
  `test (apps)` runs `apps/client` beside the other members, `apps (iOS)` runs the tests of sharing
  beside the other entries (`apps_platform.py --part`), and 21 desktop integration tests share the
  app build of `desktop_suite_test.dart` on macOS and Windows instead of building the app once
  each. The same tests and thresholds as before; `make test` and `make apps-platform` still run
  everything in one command.
