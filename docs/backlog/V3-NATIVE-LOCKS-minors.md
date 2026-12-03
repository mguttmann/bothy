# Minors of V3-NATIVE-LOCKS (Gradle verification, Firebase lock, Swift package locks)

Collected, not fixed on their own; the next run in `apps/client/android`, `apps/client/tool` or
the Apple jobs reads and takes them along.

- `gradle/verification-metadata.xml` lists the `aapt2` artifacts for Linux and macOS only; an
  Android build on a Windows host would fail verification. No job builds Android on Windows.
- Only the platform lists of `platform-tests.json` (and the accessibility audit) resolve the
  Swift packages without automatic resolution; CodeQL's Swift build, `e2e-desktop.yml`, the
  Apple trials and the release (`tools/distribution/apple.py`) still resolve automatically. They
  get the same pins from the tracked file, but a missing pin would not fail them.
- `tools/ci/tests/test_gradle_verification.py` checks that every locked package has a component
  in the metadata, not that its jar or aar has an entry.
- Xcode writes `Runner.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/` next to the tracked
  workspace file during a resolve; it stays untracked and is not ignored yet.
