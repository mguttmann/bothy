#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# Prints the UDID of the one iOS simulator the tests run on (plan row V3-86): the available
# device named IOS_SIMULATOR_DEVICE on the runtime named IOS_SIMULATOR_RUNTIME, as
# `xcrun simctl list devices available` shows them ("-- iOS 26.2 --", then "iPhone 16 (<UDID>)").
# The name must match in full: "iPhone 16" never selects "iPhone 16 Pro". The defaults are the
# simulator of the pinned Xcode (docs/quality/toolchain.md, "Supported runtimes and minimum
# platforms"); the iOS jobs of the workflows set both variables, and
# tools/ci/tests/test_ci_toolchains.py holds the defaults, the jobs and the table together.
# A missing runtime or device fails with exit code 1 and names both; nothing falls back to
# another simulator. The first argument is the label of the error message.
#
# Usage: udid=$(sh tools/ci/ios_simulator.sh "<label>")
set -eu

label=${1:-ios-simulator}
device=${IOS_SIMULATOR_DEVICE:-iPhone 16}
runtime=${IOS_SIMULATOR_RUNTIME:-iOS 26.2}

list=$(xcrun simctl list devices available) || {
  echo "$label: xcrun simctl list devices available failed" >&2
  exit 1
}
udid=$(printf '%s\n' "$list" | awk -v runtime="$runtime" -v device="$device" '
  /^-- .* --$/ { section = substr($0, 4, length($0) - 6); next }
  section == runtime && index($0, "    " device " (") == 1 {
    rest = substr($0, length(device) + 7)
    if (match(rest, /^[0-9A-F-]+\)/)) { print substr(rest, 1, RLENGTH - 1); exit }
  }
')
if [ -z "$udid" ]; then
  echo "$label: no available simulator \"$device\" on the runtime \"$runtime\"" \
    "(IOS_SIMULATOR_DEVICE, IOS_SIMULATOR_RUNTIME; xcrun simctl list devices available)" >&2
  exit 1
fi
printf '%s\n' "$udid"
