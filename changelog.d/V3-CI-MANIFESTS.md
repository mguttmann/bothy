### Changed

- `make lint` checks the hand-written Kotlin and Swift of the app and the plugins with the pinned
  ktlint and SwiftLint, so it needs a JDK 17 or later (`JAVA_HOME` or `PATH`), as the JVM tests
  of `make test` already did. A compiler warning now fails the Gradle build of the Kotlin code
  and the Xcode builds of the app targets, and CodeQL analyses Kotlin and Swift with builds of
  the apps (V3-CI-MANIFESTS, issue #632).
- The Apple builds of the app use Xcode 26.3 with the iOS 26.2 and macOS 26.2 SDKs, the same
  Xcode in every CI job and in the release; App Store Connect takes only builds of Xcode 26 or
  later. The minimum systems stay iOS 15.0 and macOS 12.0: CI now checks every binary of the
  iOS and macOS builds against them and runs the phone tests on iOS 18.5, the oldest simulator
  a hosted runner runs.
