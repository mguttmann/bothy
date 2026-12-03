#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# Runs the phone integration tests (integration_test/phone_suite_test.dart) on an iOS simulator
# (platform-tests.json, brief M5-02 Design note 7) on the named simulator of
# tools/ci/ios_simulator.sh (IOS_SIMULATOR_DEVICE on IOS_SIMULATOR_RUNTIME, plan row V3-86), which
# fails when that simulator is missing; a simulator this script booted is shut down again by its UDID. Without Xcode there is no simulator: the script prints a
# SKIP line and exits 0; the apps-ios CI job (macos-15 with Xcode) runs it for real (PL/44).
set -eu
cd "$(dirname "$0")/.."
if ! xcrun --find simctl >/dev/null 2>&1 || ! xcrun --find xcodebuild >/dev/null 2>&1; then
  echo "SKIP client ios-simulator: Xcode with the iOS simulator is not installed on this host"
  # In CI the job provides the device: a SKIP there would be a green run that tested nothing.
  [ -z "${CI:-}" ] || exit 1
  exit 0
fi
udid=$(sh ../../tools/ci/ios_simulator.sh "client ios-simulator") || exit 1
booted=0
if ! xcrun simctl list devices | grep "$udid" | grep -q "(Booted)"; then
  xcrun simctl boot "$udid"
  booted=1
fi
trap 'if [ "$booted" = 1 ]; then xcrun simctl shutdown "$udid"; fi' EXIT
xcrun simctl bootstatus "$udid" -b >/dev/null
# The voice test (brief M5-07) records with the simulator's audio input only when
# CLIENT_VOICE_REAL_RECORDER is set (the audio input of a hosted runner is not dependable) and
# the microphone is allowed before the run, since no test can answer the system dialog;
# otherwise the test prints its SKIP line and uses the fake recorder.
# The branding of the build: the generated file of tool/branding_defines.dart, else the default.
xcconfig=build/branding/ios/Branding.xcconfig
[ -f "$xcconfig" ] || xcconfig=ios/Runner/Configs/Branding.xcconfig
bundle=$(sed -n 's/^BRANDING_BUNDLE_ID *= *//p' "$xcconfig")
if [ -n "$bundle" ]; then
  xcrun simctl privacy "$udid" grant microphone "$bundle" ||
    echo "client ios-simulator: the microphone could not be granted to $bundle before the run"
fi
# One line with the define always present (empty means false): the PL/44 check
# (tools/ci/tests/test_flutter_device_tests_one_file.py) reads each `flutter test` line on its own.
flutter test integration_test/phone_suite_test.dart -d "$udid" --dart-define=CLIENT_VOICE_REAL_RECORDER="${CLIENT_VOICE_REAL_RECORDER:+true}"
