# SPDX-License-Identifier: Apache-2.0
"""Check the minimum OS of every Mach-O file of a built app bundle (plan row V3-86).

The app promises iOS 15.0 and macOS 12.0 (IPHONEOS_DEPLOYMENT_TARGET and
MACOSX_DEPLOYMENT_TARGET of the Xcode projects). A framework, plugin or Swift package that is
built for a newer system makes the app fail to load there, and no runner runs macOS 12. This
reads the load commands of every Mach-O file of the bundle (fat files per architecture):
`LC_BUILD_VERSION` (its `minos`) and the older `LC_VERSION_MIN_*`, for the platform of the
bundle. It fails when a file asks for a newer system than `--minimum`, and when the main
executable (`CFBundleExecutable` of the bundle's Info.plist) is not built for exactly
`--minimum`, so a changed deployment target cannot pass unnoticed. Files without a version
command of that platform (scripts, resources, a slice of another platform) are not judged.

Usage: check_min_os.py --app <bundle> --platform ios|macos --minimum <major.minor>
The bundle may be a glob of one match (`build/macos/Build/Products/Debug/*.app`).
Exit codes: 0 every file fits, 1 a file asks for a newer system or the executable is not built
for the minimum, 2 the bundle or its executable is missing.
"""

from __future__ import annotations

import argparse
import plistlib
import struct
import sys
from pathlib import Path

# Mach-O magic numbers (mach-o/loader.h, mach-o/fat.h).
_MH = {0xFEEDFACE: 28, 0xFEEDFACF: 32}  # 32 and 64 bit header sizes, little endian
_FAT = {0xCAFEBABE: 20, 0xCAFEBABF: 32}  # fat_arch and fat_arch_64 sizes, big endian
LC_BUILD_VERSION = 0x32
LC_SEGMENT_64 = 0x19
LC_VERSION_MIN = {0x24: "macos", 0x25: "ios"}  # LC_VERSION_MIN_MACOSX, LC_VERSION_MIN_IPHONEOS
# Platforms of LC_BUILD_VERSION (mach-o/loader.h PLATFORM_*): the device and the simulator.
PLATFORMS = {"macos": {1}, "ios": {2, 7}}
MAX_FAT_ARCHES = 32


def _version(encoded: int) -> tuple[int, int, int]:
    """Decode the nibble form xxxx.yy.zz of a Mach-O version."""
    return encoded >> 16, (encoded >> 8) & 0xFF, encoded & 0xFF


def _text_size(data: bytes, offset: int) -> int | None:
    """The size of the `__text` section of the LC_SEGMENT_64 `__TEXT` at `offset`, if it has one."""
    if struct.unpack_from("<16s", data, offset + 8)[0].rstrip(b"\0") != b"__TEXT":
        return None
    nsects = struct.unpack_from("<I", data, offset + 64)[0]
    for index in range(nsects):
        base = offset + 72 + index * 80
        if struct.unpack_from("<16s", data, base)[0].rstrip(b"\0") == b"__text":
            return int(struct.unpack_from("<Q", data, base + 40)[0])
    return None


def _thin(data: bytes, platform: str) -> list[tuple[int, int, int]]:
    """The minimum versions one thin Mach-O image asks for on `platform`.

    An image whose `__TEXT,__text` section is empty runs no code and asks for nothing: Xcode
    embeds a static Swift package framework (sentry-cocoa) as such an empty dylib, built for
    iOS 100.0 (CI run 46801647042).
    """
    magic = struct.unpack_from("<I", data, 0)[0]
    ncmds = struct.unpack_from("<I", data, 16)[0]
    offset = _MH[magic]
    found: list[tuple[int, int, int]] = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, offset)
        if cmd == LC_SEGMENT_64 and _text_size(data, offset) == 0:
            return []
        if cmd == LC_BUILD_VERSION:
            plat, minos = struct.unpack_from("<II", data, offset + 8)
            if plat in PLATFORMS[platform]:
                found.append(_version(minos))
        elif LC_VERSION_MIN.get(cmd) == platform:
            found.append(_version(struct.unpack_from("<I", data, offset + 8)[0]))
        if size < 8:
            break
        offset += size
    return found


def minimum_versions(data: bytes, platform: str) -> list[tuple[int, int, int]] | None:
    """The minimum versions of every slice of a Mach-O file; None when it is no Mach-O file."""
    if len(data) < 32:
        return None
    if struct.unpack_from("<I", data, 0)[0] in _MH:
        return _thin(data, platform)
    magic = struct.unpack_from(">I", data, 0)[0]
    if magic not in _FAT:
        return None
    count = struct.unpack_from(">I", data, 4)[0]
    # A Java class file starts with the same magic; its version makes no sane architecture count.
    if count > MAX_FAT_ARCHES or 8 + count * _FAT[magic] > len(data):
        return None
    found: list[tuple[int, int, int]] = []
    for index in range(count):
        base = 8 + index * _FAT[magic]
        if magic == 0xCAFEBABE:
            offset, size = struct.unpack_from(">II", data, base + 8)
        else:
            offset, size = struct.unpack_from(">QQ", data, base + 8)
        slice_ = data[offset : offset + size]
        if len(slice_) >= 32 and struct.unpack_from("<I", slice_, 0)[0] in _MH:
            found += _thin(slice_, platform)
    return found


def _parse_minimum(text: str) -> tuple[int, int, int]:
    parts = [int(p) for p in text.split(".")]
    if not 1 <= len(parts) <= 3:
        raise argparse.ArgumentTypeError(f"not a version: {text}")
    return (*parts, 0, 0)[:3]  # type: ignore[return-value]


def _show(version: tuple[int, int, int]) -> str:
    major, minor, patch = version
    return f"{major}.{minor}" + (f".{patch}" if patch else "")


def _executable(app: Path, platform: str) -> Path | None:
    info = app / ("Contents/Info.plist" if platform == "macos" else "Info.plist")
    if not info.is_file():
        return None
    name = plistlib.loads(info.read_bytes()).get("CFBundleExecutable")
    if not isinstance(name, str):
        return None
    path = app / ("Contents/MacOS" if platform == "macos" else "") / name
    return path if path.is_file() else None


def check(app: Path, platform: str, minimum: tuple[int, int, int]) -> int:
    """Check the bundle and print one line per finding; returns the exit code."""
    executable = _executable(app, platform)
    if executable is None:
        print(f"check-min-os: {app}: no executable (CFBundleExecutable)", file=sys.stderr)
        return 2
    failures: list[str] = []
    checked = 0
    for path in sorted(p for p in app.rglob("*") if p.is_file() and not p.is_symlink()):
        with path.open("rb") as fh:
            head = fh.read(4)
        if len(head) < 4:
            continue
        if struct.unpack("<I", head)[0] not in _MH and struct.unpack(">I", head)[0] not in _FAT:
            continue
        versions = minimum_versions(path.read_bytes(), platform)
        if not versions:
            if path == executable:
                failures.append(f"{path.relative_to(app)}: no minimum {platform} version")
            continue
        checked += 1
        rel = path.relative_to(app)
        newer = sorted({v for v in versions if v > minimum})
        if newer:
            shown = ", ".join(_show(v) for v in newer)
            failures.append(f"{rel}: built for {platform} {shown}, newer than {_show(minimum)}")
        if path == executable and set(versions) != {minimum}:
            shown = ", ".join(_show(v) for v in sorted(set(versions)))
            failures.append(
                f"{rel}: the executable is built for {platform} {shown}, not {_show(minimum)}"
            )
    for line in failures:
        print(f"check-min-os: {line}", file=sys.stderr)
    if failures:
        return 1
    print(f"check-min-os: {app.name}: {checked} Mach-O files run on {platform} {_show(minimum)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module documentation."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app", required=True)
    parser.add_argument("--platform", required=True, choices=sorted(PLATFORMS))
    parser.add_argument("--minimum", required=True, type=_parse_minimum)
    args = parser.parse_args(argv)
    pattern = Path(args.app)
    matches = sorted(pattern.parent.glob(pattern.name)) or [pattern]
    if len(matches) != 1 or not matches[0].is_dir():
        print(f"check-min-os: {args.app}: not exactly one app bundle", file=sys.stderr)
        return 2
    return check(matches[0], args.platform, args.minimum)


if __name__ == "__main__":
    sys.exit(main())
