# SPDX-License-Identifier: Apache-2.0
"""Select or install an older iOS simulator runtime and its named device (apps-ios-minimum, V3-86).

The app promises iOS 15.0 (IPHONEOS_DEPLOYMENT_TARGET), but CoreSimulator refuses the iOS 15
runtimes on hosts after macOS 14.99 (CI run 46797720120), so the job runs on the oldest runtime
a hosted runner runs, today iOS 18.5 of the image (docs/decisions.d/V3-CI-MANIFESTS.md,
V3-CI-MANIFESTS/12); a runtime the image lacks comes from Apple's index. This step makes the runtime
named by `--runtime` available and prints the UDID of the device named by `--device` on it,
creating that device when it is missing, so tools/ci/ios_simulator.sh finds it by its names:

1. `xcrun simctl list runtimes -j`: an available runtime of that name needs nothing else.
2. Otherwise the runtime comes from Apple's index of simulator downloads (INDEX_URL, the one Xcode
   reads): the entry `<runtime> Simulator` of the iOS platform, from DOWNLOAD_HOST only. Its size
   must fit the free disk space (with room for the installed runtime). The index's `fileSize`
   is not the exact size of the file Apple serves (iOS 15.0: 5320553831 named, 5304795932
   served, CI run 46780713891), so the download is not compared with it: curl fails a transfer
   shorter than its Content-Length, and a runtime of the old `package` form is installed only
   when `pkgutil --check-signature` reports Apple's signature, into RUNTIMES_DIR (with
   `sudo installer`; the runner has sudo without a password); a `diskImage` goes to
   `xcrun simctl runtime add`. The download is removed afterwards.
3. The runtime must then be listed as available within READY_SECONDS.

Usage: ios_runtime.py --runtime "iOS 15.0" --device "iPhone 13" [--download-dir <dir>]
Exit 0 with the UDID on stdout, 1 with the reason on stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

INDEX_URL = "https://devimages-cdn.apple.com/downloads/xcode/simulators/index2.dvtdownloadableindex"
DOWNLOAD_HOST = "https://devimages-cdn.apple.com/"
IOS_PLATFORM = "com.apple.platform.iphoneos"
# The free space a download needs: its own size, the installed runtime (about the same again)
# and a margin for the build and the run of the app.
SPACE_FACTOR = 2.5
# How long the runtime may take to be listed as available after the install.
READY_SECONDS = 300
POLL_SECONDS = 5.0
# What pkgutil prints for a package signed by Apple.
APPLE_SIGNATURE = "Status: signed Apple Software"
# Where the simulator finds the runtimes of the old package form.
RUNTIMES_DIR = "/Library/Developer/CoreSimulator/Profiles/Runtimes"
CURL = ["curl", "--fail", "--location", "--silent", "--show-error", "--retry", "5"]
CURL += ["--retry-all-errors", "--retry-delay", "10"]

_monotonic = time.monotonic
_sleep = time.sleep


class InstallError(Exception):
    """The runtime or device cannot be made available; the message says why."""


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def _json(argv: list[str]) -> Any:
    result = _run(argv)
    if result.returncode != 0:
        raise InstallError(f"{' '.join(argv)} failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def find_runtime(name: str) -> dict[str, Any] | None:
    """The available runtime of that name from `simctl list runtimes -j`, or None."""
    for runtime in _json(["xcrun", "simctl", "list", "runtimes", "-j"])["runtimes"]:
        if runtime.get("name") == name and runtime.get("isAvailable"):
            return dict(runtime)
    return None


def index_entry(index: bytes, name: str) -> dict[str, Any]:
    """The download of the runtime `name` in Apple's index; raises when it is missing or odd."""
    for entry in plistlib.loads(index).get("downloadables", []):
        if entry.get("name") == f"{name} Simulator" and entry.get("platform") == IOS_PLATFORM:
            source = str(entry.get("source", ""))
            if not source.startswith(DOWNLOAD_HOST):
                raise InstallError(f"{name}: the index names a download outside {DOWNLOAD_HOST}")
            if entry.get("contentType") not in ("package", "diskImage"):
                raise InstallError(f"{name}: unknown content type {entry.get('contentType')}")
            if not isinstance(entry.get("fileSize"), int) or entry["fileSize"] <= 0:
                raise InstallError(f"{name}: the index names no file size")
            return dict(entry)
    raise InstallError(f"{name}: not in Apple's index of simulator runtimes ({INDEX_URL})")


def _curl(url: str, target: Path) -> None:
    result = _run([*CURL, "--output", str(target), url])
    if result.returncode != 0:
        raise InstallError(f"download of {url} failed: {result.stderr.strip()}")


def _install_package(image: Path, folder: Path, name: str) -> None:
    """Install a runtime of the old `package` form into RUNTIMES_DIR.

    The package of such a runtime installs into a folder of an old Xcode by itself, so its
    `PackageInfo` gets the install location of the runtime first, as Xcode and xcodes do
    (`RuntimePackageInstallService` of XcodesOrg/XcodesKit). The signature is checked on the
    package as Apple ships it, before that change; the image is removed once it is expanded.
    """
    mount = folder / "mount"
    mount.mkdir()
    attach = ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mount), str(image)]
    result = _run(attach)
    if result.returncode != 0:
        raise InstallError(f"hdiutil attach failed: {result.stderr.strip()}")
    expanded = folder / "expanded"
    try:
        packages = sorted(mount.glob("*.pkg"))
        if len(packages) != 1:
            raise InstallError(f"the image holds {len(packages)} packages, not one")
        signature = _run(["pkgutil", "--check-signature", str(packages[0])])
        if signature.returncode != 0 or APPLE_SIGNATURE not in signature.stdout:
            raise InstallError(
                f"{packages[0].name} is not signed by Apple: {signature.stdout.strip()}"
            )
        _step(["pkgutil", "--expand", str(packages[0]), str(expanded)])
    finally:
        _run(["hdiutil", "detach", str(mount)])
    image.unlink()
    info = expanded / "PackageInfo"
    info.write_text(with_location(info.read_text(encoding="utf-8"), name), encoding="utf-8")
    package = folder / "runtime.pkg"
    _step(["pkgutil", "--flatten", str(expanded), str(package)])
    shutil.rmtree(expanded)
    _step(["sudo", "installer", "-pkg", str(package), "-target", "/"])
    package.unlink()
    # CoreSimulator reads RUNTIMES_DIR when it starts; a running service keeps its old list
    # (CI run 46789505671). It starts again on the next simctl call.
    _run(["killall", "-9", "com.apple.CoreSimulator.CoreSimulatorService"])


def with_location(package_info: str, name: str) -> str:
    """`PackageInfo` with the install location of the runtime `name` (one existing one replaced)."""
    location = f'install-location="{RUNTIMES_DIR}/{name}.simruntime"'
    start = package_info.find("<pkg-info")
    if start < 0:
        raise InstallError(f"{name}: PackageInfo has no pkg-info element")
    end = package_info.index(">", start)
    head = re.sub(r'\s+install-location="[^"]*"', "", package_info[start:end])
    return (
        f"{package_info[:start]}<pkg-info {location}{head[len('<pkg-info') :]}{package_info[end:]}"
    )


def _step(argv: list[str]) -> None:
    result = _run(argv)
    if result.returncode != 0:
        raise InstallError(
            f"{' '.join(argv[:2])} failed: {(result.stderr or result.stdout).strip()}"
        )


def install(name: str, download_dir: Path) -> None:
    """Download and install the runtime `name` from Apple's index (step 2 of the module text)."""
    with tempfile.TemporaryDirectory(dir=download_dir) as tmp:
        folder = Path(tmp)
        _curl(INDEX_URL, folder / "index.plist")
        entry = index_entry((folder / "index.plist").read_bytes(), name)
        size = int(entry["fileSize"])
        free = shutil.disk_usage(folder).free
        if free < size * SPACE_FACTOR:
            raise InstallError(
                f"{name}: {free / 2**30:.1f} GiB free, the runtime needs"
                f" {size * SPACE_FACTOR / 2**30:.1f} GiB"
            )
        image = folder / "runtime.dmg"
        print(
            f"ios-runtime: downloading {name} ({size / 2**30:.1f} GiB) from {entry['source']}",
            file=sys.stderr,
        )
        _curl(str(entry["source"]), image)
        if entry["contentType"] == "package":
            _install_package(image, folder, name)
        else:
            added = _run(["xcrun", "simctl", "runtime", "add", str(image)])
            if added.returncode != 0:
                raise InstallError(f"simctl runtime add failed: {added.stderr.strip()}")


def wait_for_runtime(name: str) -> dict[str, Any]:
    """The runtime once it is listed as available; raises after READY_SECONDS."""
    deadline = _monotonic() + READY_SECONDS
    while True:
        runtime = find_runtime(name)
        if runtime is not None:
            return runtime
        if _monotonic() >= deadline:
            listed = [
                str(r.get("availabilityError") or "no reason given")
                for r in _json(["xcrun", "simctl", "list", "runtimes", "-j"])["runtimes"]
                if r.get("name") == name
            ]
            reason = f"; listed as unavailable: {', '.join(listed)}" if listed else "; not listed"
            raise InstallError(f"{name}: not available {READY_SECONDS} s after the install{reason}")
        _sleep(POLL_SECONDS)


def device(runtime: dict[str, Any], name: str) -> str:
    """The UDID of the available device `name` on `runtime`, created when it is missing."""
    listing = _json(["xcrun", "simctl", "list", "devices", "-j"])["devices"]
    for found in listing.get(runtime["identifier"], []):
        if found.get("name") == name and found.get("isAvailable"):
            return str(found["udid"])
    types = [t for t in runtime.get("supportedDeviceTypes", []) if t.get("name") == name]
    if not types:
        raise InstallError(f"{runtime['name']} has no device type {name!r}")
    created = _run(
        ["xcrun", "simctl", "create", name, types[0]["identifier"], runtime["identifier"]]
    )
    udid = created.stdout.strip()
    if created.returncode != 0 or not udid:
        raise InstallError(f"simctl create {name!r} failed: {created.stderr.strip()}")
    return udid


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module documentation."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runtime", required=True, help='for example "iOS 15.0"')
    parser.add_argument("--device", required=True, help='for example "iPhone 13"')
    parser.add_argument(
        "--download-dir",
        type=Path,
        default=Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()),
    )
    args = parser.parse_args(argv)
    try:
        runtime = find_runtime(args.runtime)
        if runtime is None:
            install(args.runtime, args.download_dir)
            runtime = wait_for_runtime(args.runtime)
        udid = device(runtime, args.device)
    except (InstallError, OSError, ValueError, KeyError) as exc:
        print(f"ios-runtime: {exc}", file=sys.stderr)
        return 1
    print(
        f"ios-runtime: {args.device} on {args.runtime}"
        f" ({runtime.get('buildversion', '?')}): {udid}",
        file=sys.stderr,
    )
    print(udid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
