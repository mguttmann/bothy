#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# Runs the tests of the Swift package DeviceKeyCore on this Mac (platform-tests.json, brief M4-10).
# With Xcode, `swift test` finds Swift Testing by itself. The command line tools of a Mac without
# Xcode ship Swift Testing too, but outside the default search paths; then the paths are passed,
# so a Mac with an Apple chip can prove the Secure Enclave path without Xcode (D-M4-10-6).
# A warning fails the run, the use of a deprecated API stays a warning, as in the app's Xcode
# projects: the flags stand here, not in the package's manifest, because Xcode 26.3 builds every
# package of the app with `-suppress-warnings` (docs/decisions.d/V3-CI-MANIFESTS.md, /7 and /17).
set -eu
cd "$(dirname "$0")/device_key/DeviceKeyCore"
set -- -Xswiftc -warnings-as-errors -Xswiftc -Wwarning -Xswiftc DeprecatedDeclaration "$@"
developer=$(xcode-select -p 2>/dev/null || true)
frameworks="$developer/Library/Developer/Frameworks"
if [ ! -d "$developer/Platforms" ] && [ -d "$frameworks/Testing.framework" ]; then
  libs="$developer/Library/Developer/usr/lib"
  exec swift test \
    -Xswiftc -F -Xswiftc "$frameworks" \
    -Xlinker -F -Xlinker "$frameworks" \
    -Xlinker -rpath -Xlinker "$frameworks" \
    -Xlinker -rpath -Xlinker "$libs" "$@"
fi
exec swift test "$@"
