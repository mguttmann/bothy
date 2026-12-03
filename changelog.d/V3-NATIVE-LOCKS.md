### Security

- The Android build of the app checks the sha256 of every Maven artifact it downloads against
  `apps/client/android/gradle/verification-metadata.xml` and locks the Gradle plugins of its
  settings in `settings-gradle.lockfile`; CI resolves the release configurations against both
  lock files, the second time with a fake Firebase configuration, so a build with push breaks in
  CI before a release when its lock drifts. Whoever changes an Android dependency of the app
  writes the checksums again with the command of the app's README (V3-NATIVE-LOCKS, issue #750).
- The remote Swift packages of the iOS and macOS app (sentry-cocoa, CocoaAsyncSocket) are pinned
  by revision in the tracked `Package.resolved` of both workspaces; CI resolves them without
  automatic package resolution and checks them for known vulnerabilities (V3-NATIVE-LOCKS,
  issue #751).
