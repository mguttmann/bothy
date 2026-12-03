#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# The Swift package lock of the Apple apps (plan row V3-84; docs/decisions.d/V3-NATIVE-LOCKS.md).
# <platform>/Runner.xcworkspace/xcshareddata/swiftpm/Package.resolved pins every remote Swift
# package the plugins name (sentry-cocoa, CocoaAsyncSocket) by revision:
#   resolve <ios|macos>    writes the Flutter configuration, which generates the plugin package,
#                          and resolves the workspace with -disableAutomaticPackageResolution, so
#                          a remote package without a pin, or a pin the manifests do not accept,
#                          fails before any build;
#   unchanged <ios|macos>  fails when a build of the run changed the pins of the tracked file.
# platform-tests.json runs `resolve` first and `unchanged` last in its macos, ios and ios-minimum
# lists. After a change of a plugin that names a remote Swift package, write the file again on a
# Mac: `flutter build ios --config-only --simulator --debug` (or `flutter build macos
# --config-only --debug`), then `xcodebuild -resolvePackageDependencies -workspace
# <platform>/Runner.xcworkspace -scheme Runner` in apps/client.
set -eu
cd "$(dirname "$0")/.."
mode="${1:-}"
platform="${2:-}"
case "$platform" in
ios | macos) ;;
*)
  echo "usage: tool/swiftpm_locked.sh resolve|unchanged ios|macos" >&2
  exit 2
  ;;
esac
lock="$platform/Runner.xcworkspace/xcshareddata/swiftpm/Package.resolved"
if [ ! -f "$lock" ]; then
  echo "client swiftpm $platform: $lock is missing" >&2
  exit 1
fi
case "$mode" in
resolve)
  if ! xcrun --find xcodebuild >/dev/null 2>&1; then
    echo "SKIP client swiftpm $platform: Xcode is not installed on this host"
    # In CI the job provides Xcode: a SKIP there would be a green run that checked nothing.
    [ -z "${CI:-}" ] || exit 1
    exit 0
  fi
  if [ "$platform" = ios ]; then
    flutter build ios --config-only --simulator --debug
  else
    flutter build macos --config-only --debug
  fi
  mkdir -p build
  log="build/swiftpm-resolve-$platform.log"
  if ! xcodebuild -resolvePackageDependencies -disableAutomaticPackageResolution \
    -workspace "$platform/Runner.xcworkspace" -scheme Runner >"$log" 2>&1; then
    cat "$log"
    echo "client swiftpm $platform: the packages do not resolve from $lock" >&2
    exit 1
  fi
  cat "$log"
  # Without automatic resolution Xcode still resolves a remote package that has no pin, without
  # writing it into the file; every remote package of "Resolved source packages" must therefore
  # be pinned in the file with the version Xcode resolved.
  python3 - "$lock" "$log" <<'PY'
import json
import re
import sys

lock, log = sys.argv[1], sys.argv[2]
with open(lock, encoding="utf-8") as fh:
    pins = {
        p["location"].lower().removesuffix(".git"): p["state"].get("version")
        for p in json.load(fh)["pins"]
    }
with open(log, encoding="utf-8") as fh:
    resolved = re.findall(r"^\s+[^:\s]+: (https?://\S+) @ (\S+)\s*$", fh.read(), re.M)
if pins and not resolved:
    sys.exit(f"client swiftpm: xcodebuild listed no remote package, {lock} pins {len(pins)}")
bad = [
    f"{url} @ {version}"
    for url, version in resolved
    if pins.get(url.lower().removesuffix(".git"), "") != version
]
if bad:
    sys.exit(f"client swiftpm: resolved without a matching pin in {lock}: {', '.join(bad)}")
print(f"client swiftpm: {len(resolved)} remote packages resolved as {lock} pins them")
PY
  echo "client swiftpm $platform: resolved from $lock"
  ;;
unchanged)
  # The pins count, not the layout: another Xcode may write the same pins in a newer file format.
  mkdir -p build
  git show "HEAD:apps/client/$lock" >"build/swiftpm-tracked-$platform.json"
  python3 - "build/swiftpm-tracked-$platform.json" "$lock" <<'PY'
import json
import sys


def pins(path):
    with open(path, encoding="utf-8") as fh:
        return sorted(
            (p["identity"], p["location"], p["state"].get("revision"), p["state"].get("version"))
            for p in json.load(fh)["pins"]
        )


tracked, current = sys.argv[1], sys.argv[2]
if pins(tracked) != pins(current):
    sys.exit(f"client swiftpm: the run changed the pins of {current}; resolve it again and commit it")
PY
  echo "client swiftpm $platform: the pins of $lock are unchanged"
  ;;
*)
  echo "usage: tool/swiftpm_locked.sh resolve|unchanged ios|macos" >&2
  exit 2
  ;;
esac
