# SPDX-License-Identifier: Apache-2.0
"""Lint the hand-written Kotlin and Swift of the Dart packages with pinned linters.

Plan row V3-81 (docs/decisions.d/V3-CI-MANIFESTS.md): the native sources of the app and the
plugins pass one pinned linter per language in `make lint`.

- Kotlin (`*.kt`, `*.kts`): ktlint, run as `java -jar <ktlint>` with the JDK of `JAVA_HOME`, or
  the `java` on the PATH without it. The rules and their exceptions are the `[*.{kt,kts}]`
  section of the root `.editorconfig`.
- Swift (`*.swift`): SwiftLint with `--strict` (every warning fails) and the root
  `.swiftlint.yml`. It runs with `SWIFTLINT_DISABLE_SOURCEKIT=1` on every host, because the Linux
  gates job has no SourceKit and a rule that needs it would otherwise run on a Mac only.

Both binaries come from tools/bin/tools.lock.json (fetched and checked against their sha256 on
first use) unless `--ktlint` or `--swiftlint` names another one (the tests). Only tracked files
count; generated sources (GENERATED, the Pigeon output) are skipped, because their style comes
from the generator. A language without a file prints a SKIP line; a missing linter or JDK is an
error, never a skip (R-QA-02).

Usage: python tools/lint/native_lint.py [--root DIR] [--ktlint PATH] [--swiftlint PATH] PKG...
Exit codes: 0 clean, 1 a finding or a linter that could not run, 2 usage.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

# The Makefile runs this file as a script; the pin reader lives in tools/bin (pytest finds it
# through its pythonpath setting).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

import fetch_tools

REPO = Path(__file__).resolve().parents[2]
KOTLIN = ("*.kt", "*.kts")
SWIFT = ("*.swift",)
# Generated sources: Pigeon writes `*.g.kt` and `*.g.swift`; the plugin registrants of Flutter
# and the ephemeral folders are untracked, but a copy that was added by mistake is skipped too.
GENERATED = (
    "*.g.kt",
    "*.g.swift",
    "*/GeneratedPluginRegistrant.*",
    "*/ephemeral/*",
)
SWIFTLINT_CONFIG = ".swiftlint.yml"
EDITORCONFIG = ".editorconfig"

Runner = Callable[[list[str], Path, dict[str, str]], int]


def tracked(root: Path, packages: Sequence[str], patterns: Sequence[str]) -> list[str]:
    """Return the tracked, hand-written files below `packages` that match `patterns`.

    Args:
        root: the repository root.
        packages: package folders relative to `root`, for example `apps/client`.
        patterns: file name patterns such as `*.kt`.

    Returns:
        Sorted paths relative to `root`, without the files of GENERATED.

    Raises:
        subprocess.CalledProcessError: git fails, for example outside a repository.
    """
    specs = [f"{package.rstrip('/')}/{pattern}" for package in packages for pattern in patterns]
    if not specs:
        return []
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", *specs],
        check=True,
        capture_output=True,
        timeout=60,
    ).stdout
    files = [p for p in out.decode("utf-8").split("\0") if p]
    return sorted(p for p in files if not any(fnmatch.fnmatchcase(p, g) for g in GENERATED))


def java_binary(env: dict[str, str]) -> str | None:
    """Return the `java` of JAVA_HOME, else the one on the PATH, else None.

    A `java` that fails `java -version` counts as none: macOS ships `/usr/bin/java` as a stub
    that only asks to install a JDK, and ktlint would then fail as if it had findings.
    """
    home = env.get("JAVA_HOME")
    if home:
        candidate = Path(home) / "bin" / "java"
        found = str(candidate) if candidate.is_file() else None
    else:
        found = shutil.which("java", path=env.get("PATH"))
    if found is None:
        return None
    # A fixed argument list, the binary found above; no shell.
    probe = subprocess.run(  # nosec B603
        [found, "-version"], env=env, capture_output=True, check=False, timeout=60
    )
    return found if probe.returncode == 0 else None


def pinned(name: str) -> Path:
    """Return the pinned binary `name`, fetched and sha256-checked on first use."""
    lock = fetch_tools.load_lock(fetch_tools.DEFAULT_LOCK)
    return fetch_tools.ensure(lock, name, fetch_tools.platform_key(), fetch_tools.DEFAULT_CACHE)


def _run(command: list[str], cwd: Path, env: dict[str, str]) -> int:
    """Run a linter in `cwd` and return its exit code; its output goes to ours."""
    # The command is the pinned linter with tracked paths, no shell.
    return subprocess.run(command, cwd=cwd, env=env, check=False).returncode  # nosec B603


def lint(
    root: Path,
    packages: Sequence[str],
    ktlint: Path | None = None,
    swiftlint: Path | None = None,
    runner: Runner = _run,
    env: dict[str, str] | None = None,
) -> int:
    """Lint the Kotlin and Swift files of `packages`; return 0 when both languages are clean.

    Args:
        root: the repository root; the linters run there and read its configuration files.
        packages: package folders relative to `root`.
        ktlint: the ktlint jar; None fetches the pin of tools/bin/tools.lock.json.
        swiftlint: the SwiftLint binary; None fetches the pin.
        runner: runs one linter command (the tests replace it).
        env: the environment of the linters; None takes this process's.

    Returns:
        0 when every linted language is clean, 1 on a finding or a linter that cannot run.
    """
    env = dict(os.environ if env is None else env)
    failed = False
    kotlin = tracked(root, packages, KOTLIN)
    if not kotlin:
        print("  SKIP  ktlint         no Kotlin file in the selected packages")
    else:
        java = java_binary(env)
        if java is None:
            print(
                "native-lint: ktlint needs a JDK 17 or later: set JAVA_HOME or put java on the "
                "PATH",
                file=sys.stderr,
            )
            failed = True
        else:
            jar = ktlint if ktlint is not None else pinned("ktlint")
            command = [java, "-jar", str(jar), "--relative", *kotlin]
            if runner(command, root, env) != 0:
                print(
                    f"native-lint: ktlint found problems in the Kotlin files (rules: "
                    f"{EDITORCONFIG}; `java -jar {jar} --format <file>` fixes most)",
                    file=sys.stderr,
                )
                failed = True
    swift = tracked(root, packages, SWIFT)
    if not swift:
        print("  SKIP  swiftlint      no Swift file in the selected packages")
    else:
        binary = swiftlint if swiftlint is not None else pinned("swiftlint")
        config = str(root / SWIFTLINT_CONFIG)
        command = [str(binary), "lint", "--strict", "--quiet", "--no-cache", "--config", config]
        if runner([*command, *swift], root, {**env, "SWIFTLINT_DISABLE_SOURCEKIT": "1"}) != 0:
            print(
                f"native-lint: SwiftLint found problems in the Swift files (rules: "
                f"{SWIFTLINT_CONFIG})",
                file=sys.stderr,
            )
            failed = True
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("--ktlint", type=Path, default=None)
    parser.add_argument("--swiftlint", type=Path, default=None)
    parser.add_argument("packages", nargs="+")
    args = parser.parse_args(argv)
    try:
        return lint(args.root, args.packages, args.ktlint, args.swiftlint)
    except (fetch_tools.LockError, fetch_tools.FetchError) as err:
        print(f"native-lint: linter unavailable: {err}", file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError) as err:
        print(f"native-lint: lint aborted: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
