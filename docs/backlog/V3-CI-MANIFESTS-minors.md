# Minors of V3-CI-MANIFESTS (toolchain action, pinned Xcode, native linters)

Collected, not fixed on their own; the next run in `.github/workflows`, `tools/ci` or
`tools/lint` reads and takes them along.

- `tools/ci/ios_runtime.py` can still download a runtime from Apple's index (about 5 GB, without
  a cache or a free disk step); the job uses the image's iOS 18.5 today, so the path runs only
  when the pinned runtime leaves the image.
- `tools/ci/check_min_os.py` raises an uncaught `struct.error` on a truncated Mach-O file; the run
  still fails, but with a traceback instead of the file name.
- `tools/ci/ios_runtime.py` checks the signature of a runtime in the `package` form only; the
  `diskImage` form goes to `simctl runtime add` without a check of its own. The iOS 15.0 entry is
  a package, so the path is unused today.
- No guard test holds the warnings-as-errors flags (`allWarningsAsErrors` in the Gradle builds,
  `OTHER_SWIFT_FLAGS` in the two Xcode projects); removing one stays green.
- `tools/lint/suppression_reasons.py` does not check SwiftLint (`swiftlint:disable`) or ktlint
  (`ktlint-disable`, `@Suppress`) suppressions for a reason.
- `tools/e2e/mobile_e2e.py` creates its own simulator for the local target `e2e-mobile` and does
  not use `tools/ci/ios_simulator.sh` (ruling V3-CI-MANIFESTS/11).
- The planted-finding tests of `tools/lint/tests/test_native_lint.py` call `native_lint.py`
  directly, not `make lint`, which runs the same script.
- `tools/ci/apps_platform.py` passes over the `ios-minimum` entries on a Mac without `--system` without a SKIP line (the `ios` entries print one); CI is not affected, `--system ios-minimum` fails when nothing ran.
- `tools/ci/workflow_steps.py` applies only conditions of the form `inputs.<x> == 'true'`; a step guarded by `== 'false'` would stay in the expanded steps of every job. None exists today.
- The Android instrumented test classes suppress `DEPRECATION` at class level for the runner's
  `AndroidJUnit4`, so another deprecated API in them would not fail the build; moving to
  `androidx.test.ext:junit` (as `devicekeycore` does) needs a lock file change of the app.
- The two classes under `src/androidTestFirebase` compile only with a Firebase configuration, so
  no CI run proves their suppression.
- The module text of `tools/ci/ios_runtime.py` does not say that the `diskImage` form has no
  integrity check of its own besides curl and `simctl runtime add`.
- `MINIMUM_MACOS` of `tools/distribution/appdist.py` (the Sparkle `minimumSystemVersion`) is not held to
  `MACOSX_DEPLOYMENT_TARGET` by `test_the_runtime_table_names_the_pins`; a later change of the target
  could leave the update feed behind without a failing test.
- The Swift of the plugin target `device_key` (`packages/device_key/darwin/device_key/Sources`)
  fails on no warning: Xcode builds it only as a dependency of Flutter's generated plugin
  package, which gets no warning flags, and its manifest may not set them (V3-CI-MANIFESTS/17,
  RED-RUNS-2026-12-03B/1). A `swift build` of the package with the warning flags needs a stand-in
  for `../FlutterFramework`.
- The iOS-only code of ClientKit's product `ClientKitShare` (the `os(iOS)` and `UIKit` parts of
  `ClientKitShareViewController.swift` and `ShareItemLoader.swift`) fails on no warning: the iOS
  app build compiles ClientKit with `-suppress-warnings`, and `run_tests.sh` passes the warning
  flags to `swift test` on the Mac only. No test or run holds it (RED-RUNS-2026-12-03B/3); an
  iOS `xcodebuild` of the package with the flags would.
- `tools/ci/tests/test_gradle_verification.py` does not bound `also-trust` in
  `apps/client/android/gradle/verification-metadata.xml`: any artifact may carry a second
  trusted checksum without a failing test. Today one entry has it (the POM of the Kotlin JVM
  plugin marker 2.2.20, RED-RUNS-2026-12-03B/2); an allow list of the artifacts that two
  repositories serve differently would hold it.
