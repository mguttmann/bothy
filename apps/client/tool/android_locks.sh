#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# The lock files of the app's Android build against what the build resolves (plan row V3-83;
# docs/decisions.d/V3-NATIVE-LOCKS.md), a step of the CI job test-apps. :app:resolveReleaseLocks
# resolves every release configuration twice: without a Firebase configuration against
# android/gradle.lockfile, then with the fake one of android/fixtures/google-services.json
# against android/gradle-firebase.lockfile, the lock of the push-capable build that otherwise
# only a release resolves. Gradle fails a configuration that resolves a version the lock does not
# hold or no longer resolves a module it holds, the settings classpath against
# android/settings-gradle.lockfile, and every downloaded artifact against
# android/gradle/verification-metadata.xml. A build configuration with its own
# app/google-services.json is never replaced, so the script refuses to run with one.
set -eu
cd "$(dirname "$0")/.."
if [ -e android/app/google-services.json ]; then
  echo "client android locks: android/app/google-services.json exists; run without it" >&2
  exit 1
fi
# Gradle reads flutter.sdk from android/local.properties, which only a flutter command writes.
flutter build apk --debug --config-only
cd android
./gradlew --no-daemon --console=plain :app:resolveReleaseLocks
# The fake configuration names the branding's application ID, as tool/run_android_tests.sh does:
# the generated file of tool/branding_defines.dart first, else the tracked default.
props=../build/branding/android/branding.properties
[ -f "$props" ] || props=branding.properties
app_id=$(sed -n 's/^applicationId=//p' "$props")
trap 'rm -f app/google-services.json' EXIT
sed "s/\"package_name\": \"com.example.chat\"/\"package_name\": \"$app_id\"/" \
  fixtures/google-services.json >app/google-services.json
./gradlew --no-daemon --console=plain :app:resolveReleaseLocks
echo "client android locks: both lock files match the release configurations"
