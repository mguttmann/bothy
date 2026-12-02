# SPDX-License-Identifier: Apache-2.0
"""Fetch the prebuilt SQLite libraries of the sqlite3 build hook before a Flutter build.

The build hook of the package `sqlite3` downloads its prebuilt library from the package's GitHub
release during `flutter build` and `flutter test`. It does not check the HTTP status and does not
try again, so an error body of the release CDN (an expired signed link, CI-fetch-signed-link-retry)
is hashed and the build fails with "Hash of downloaded file <name> is <x>, expected <y>" (runs
46603298344 and the one of #1840; ruling RED-RUNS-2026-12-01/7).

Before it downloads, the hook looks for the file in its shared output directory,
`.dart_tool/hooks_runner/shared/sqlite3/build/download-<first 8 hex of the SHA-256>/<library>`,
and takes it when the SHA-256 matches the one the package pins. This script puts the files of the
requested target systems there first, through `fetch_tools.download` (a fresh signature on a
refused signed link, the retries of CI-fetch-signed-link-retry) and with the same hash check, so
the hook finds them and downloads nothing. It reads the pinned names and hashes from the locked
package itself (`lib/src/hook/asset_hashes.dart`) and checks that the package still has the
lookup it relies on; an update of `sqlite3` that changes it fails here instead of falling back to
the unchecked download silently.

The library type follows `user_defines.sqlite3.source` of the workspace `pubspec.yaml`
(`sqlite3mc` here); a source that is not a prebuilt library of the release (a system library, a
compiled one) needs nothing and prints a SKIP line.

Usage:
  native_assets.py prefetch [--os android|linux|macos|ios|windows ...] [--root <workspace>]

Without `--os` the host system is fetched. When the workspace has no
`.dart_tool/package_config.json` yet, `flutter pub get --enforce-lockfile` runs first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

import yaml

# The Makefile and the workflows run this file as a script, so Python puts only tools/ci on
# sys.path; the downloader lives in tools/bin (pytest finds it through its pythonpath setting).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

import fetch_tools

PACKAGE = "sqlite3"
SHARED = Path(".dart_tool/hooks_runner/shared/sqlite3/build")
URL = "https://github.com/simolus3/sqlite3.dart/releases/download/{tag}/{name}"
# The marks of the target systems in the asset names of the release.
SYSTEMS = {
    "android": (".android.",),
    "linux": (".linux.",),
    "macos": (".macos.",),
    "ios": (".ios.", ".ios_sim."),
    "windows": (".windows.",),
}
# The sources of user_defines.sqlite3.source that the hook downloads from the release.
PREBUILT = {"sqlite3", "sqlite3mc", "sqlcipher"}
# The lookup of the hook this script relies on, as it reads in the package source.
HOOK_MARKS = {
    "lib/src/hook/assets.dart": "'download-${contentSha256Hash.substring(0, 8)}'",
    "lib/src/hook/compile/description.dart": "input.outputDirectoryShared.resolve(library.dirname)",
}
ATTEMPTS = 3
PAUSE_S = 5.0

_HASH = re.compile(r"^\s*'([^']+)':\s*'([0-9a-f]{64})',\s*$", re.MULTILINE)
_TAG = re.compile(r"^const String\? releaseTag = '([^']+)';$", re.MULTILINE)

_sleep = time.sleep


class AssetError(Exception):
    """The locked package or its assets are not what this script relies on."""


def host_system() -> str:
    """The target system name of this host."""
    return {"Darwin": "macos", "Windows": "windows"}.get(platform.system(), "linux")


def package_root(root: Path) -> Path:
    """The directory of the locked `sqlite3` package, from the workspace's package config."""
    config = root / ".dart_tool" / "package_config.json"
    for entry in json.loads(config.read_text(encoding="utf-8"))["packages"]:
        if entry["name"] == PACKAGE:
            uri = str(entry["rootUri"])
            if uri.startswith("file:"):
                return Path(urllib.request.url2pathname(urllib.parse.urlsplit(uri).path))
            return (config.parent / uri).resolve()
    raise AssetError(f"{config} names no package {PACKAGE}")


def library_type(root: Path, system: str) -> str:
    """The `source` of user_defines.sqlite3 for `system` (a string or a map with `default`)."""
    data = yaml.safe_load((root / "pubspec.yaml").read_text(encoding="utf-8")) or {}
    value = ((data.get("hooks") or {}).get("user_defines") or {}).get(PACKAGE, {}).get("source")
    if isinstance(value, dict):
        value = value.get(system, value.get("default"))
    return value or "sqlite3"


def pinned_assets(package: Path) -> tuple[str, dict[str, str]]:
    """The release tag and the SHA-256 of every asset the package pins; checks the hook lookup."""
    for rel, mark in HOOK_MARKS.items():
        if mark not in (package / rel).read_text(encoding="utf-8"):
            raise AssetError(f"{package / rel} no longer has {mark}; check the cache layout")
    text = (package / "lib/src/hook/asset_hashes.dart").read_text(encoding="utf-8")
    tag = _TAG.search(text)
    hashes = dict(_HASH.findall(text))
    if tag is None or not hashes:
        raise AssetError(f"{package}: no release tag or no asset hashes")
    return tag.group(1), hashes


def wanted(hashes: dict[str, str], library: str, system: str) -> list[str]:
    """The asset names of `library` (for example sqlite3mc) for the target `system`."""
    names = []
    for name in sorted(hashes):
        stem = name.split(".", 1)[0]
        if stem in (library, f"lib{library}") and any(m in name for m in SYSTEMS[system]):
            names.append(name)
    return names


def cache_path(root: Path, name: str, digest: str) -> Path:
    """Where the hook looks: `download-<8 hex>/<library file name of the target system>`."""
    parts = name.split(".")
    return root / SHARED / f"download-{digest[:8]}" / f"{parts[0]}.{parts[-1]}"


def _matches(path: Path, digest: str) -> bool:
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest


def fetch(root: Path, url: str, name: str, digest: str, download: Callable[[str], bytes]) -> str:
    """Put one asset into the hook's cache; returns what was done."""
    target = cache_path(root, name, digest)
    if _matches(target, digest):
        return "present"
    for attempt in range(1, ATTEMPTS + 1):
        data = download(url)
        got = hashlib.sha256(data).hexdigest()
        if got == digest:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".prefetch")
            tmp.write_bytes(data)
            tmp.replace(target)
            return "fetched"
        print(
            f"native_assets: {name} has SHA-256 {got}, expected {digest} "
            f"(attempt {attempt} of {ATTEMPTS})",
            file=sys.stderr,
        )
        if attempt < ATTEMPTS:
            _sleep(PAUSE_S)
    raise AssetError(f"{name}: no download matched the pinned SHA-256 {digest}")


def prefetch(
    root: Path,
    systems: list[str],
    download: Callable[[str], bytes] = fetch_tools.download,
) -> list[str]:
    """Fetch the assets of `systems` into the hook's cache; returns one line per asset."""
    package = package_root(root)
    tag, hashes = pinned_assets(package)
    lines = []
    for system in systems:
        library = library_type(root, system)
        if library not in PREBUILT:
            lines.append(f"SKIP {system}: source {library} is no prebuilt library")
            continue
        names = wanted(hashes, library, system)
        if not names:
            raise AssetError(f"{package}: no {library} asset for {system}")
        for name in names:
            done = fetch(root, URL.format(tag=tag, name=name), name, hashes[name], download)
            lines.append(f"{done} {name}")
    return lines


def locked(root: Path) -> bool:
    """Whether the workspace lock file of `root` resolves the package `sqlite3`."""
    lock = root / "pubspec.lock"
    return lock.is_file() and f"\n  {PACKAGE}:\n" in lock.read_text(encoding="utf-8")


def ensure(root: Path, systems: list[str]) -> int:
    """Run `pub get` when nothing is resolved yet, then prefetch; prints the result, 1 on error."""
    if not (root / ".dart_tool" / "package_config.json").is_file():
        # shutil.which finds flutter.bat on Windows, which a bare name does not run.
        flutter = shutil.which("flutter") or "flutter"
        try:
            got = subprocess.run(
                [flutter, "pub", "get", "--enforce-lockfile"], cwd=root, check=False
            )
        except OSError as exc:
            print(f"native_assets: flutter pub get failed ({exc})", file=sys.stderr)
            return 1
        if got.returncode != 0:
            print(f"native_assets: flutter pub get failed ({got.returncode})", file=sys.stderr)
            return 1
    try:
        for line in prefetch(root, systems):
            print(f"native_assets: {line}")
    except (AssetError, OSError, ValueError) as exc:
        print(f"native_assets: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module documentation."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("prefetch")
    cmd.add_argument("--os", dest="systems", nargs="+", choices=sorted(SYSTEMS))
    cmd.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    return ensure(args.root.resolve(), args.systems or [host_system()])


if __name__ == "__main__":
    sys.exit(main())
