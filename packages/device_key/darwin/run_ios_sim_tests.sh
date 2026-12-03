#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# Runs the tests of DeviceKeyCore in the iOS simulator (platform-tests.json, brief M4-10, note 5).
# The simulator has no Secure Enclave, so this run proves the keychain fallback on iOS. It runs on
# the named simulator of tools/ci/ios_simulator.sh (IOS_SIMULATOR_DEVICE on IOS_SIMULATOR_RUNTIME,
# plan row V3-86), which fails when that simulator is missing.
# Without Xcode there is no simulator: the script prints a SKIP line and exits 0; the apps-ios
# CI job (macos-15 with Xcode) runs it for real (docs/DECISIONS.md D-M4-10-5, PL/44).
# A warning fails the build, a deprecation stays a warning (OTHER_SWIFT_FLAGS below), as in
# run_core_tests.sh (docs/decisions.d/V3-CI-MANIFESTS.md, V3-CI-MANIFESTS/17).
set -eu
repo=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$(dirname "$0")/device_key/DeviceKeyCore"
if ! xcrun --find simctl >/dev/null 2>&1 || ! xcrun --find xcodebuild >/dev/null 2>&1; then
  echo "SKIP device_key ios-simulator: Xcode with the iOS simulator is not installed on this host"
  exit 0
fi
udid=$(sh "$repo/tools/ci/ios_simulator.sh" "device_key ios-simulator") || exit 1
derived=$(mktemp -d)
trap 'rm -rf "$derived"' EXIT
xcodebuild test \
  -scheme DeviceKeyCore \
  -destination "id=$udid" \
  -derivedDataPath "$derived" \
  -quiet \
  "OTHER_SWIFT_FLAGS=\$(inherited) -warnings-as-errors -Wwarning DeprecatedDeclaration"
