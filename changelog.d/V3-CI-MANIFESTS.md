### Changed

- `make lint` checks the hand-written Kotlin and Swift of the app and the plugins with the pinned
  ktlint and SwiftLint, so it needs a JDK 17 or later (`JAVA_HOME` or `PATH`), as the JVM tests
  of `make test` already did. A compiler warning now fails the Gradle build of the Kotlin code
  and the Xcode builds of the app targets, and CodeQL analyses Kotlin and Swift with builds of
  the apps (V3-CI-MANIFESTS, issue #632).
