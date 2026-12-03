# SPDX-License-Identifier: Apache-2.0
"""Tests for native_lint: the pinned ktlint and SwiftLint over the tracked native sources.

The first tests replace the linter run and check the file selection, the commands and the
error paths. The last ones run the real pinned linters (fetched on first use through
tools/bin/fetch_tools.py) with the repository's own `.editorconfig` and `.swiftlint.yml` over a
temporary repository: a clean file passes, and one planted finding per language fails, which is
the acceptance test of plan row V3-81. ktlint needs a JDK: CI has Temurin 17 in every job that
runs these tests, a host without one fails here, as `make lint` does.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import native_lint as nl
import pytest

REPO = Path(__file__).resolve().parents[3]

CLEAN_KOTLIN = """\
// SPDX-License-Identifier: Apache-2.0

package example

/** The sum of two values. */
fun sum(first: Int, second: Int): Int = first + second
"""
# Planted: the import is not in lexicographic order (standard:import-ordering), and the body of
# the function is indented by two spaces instead of four (standard:indent).
PLANTED_KOTLIN = """\
// SPDX-License-Identifier: Apache-2.0

package example

import kotlin.text.Regex
import kotlin.collections.List

/** The words of a text. */
fun words(text: String): List<String> {
  return text.split(Regex(" "))
}
"""
CLEAN_SWIFT = """\
// SPDX-License-Identifier: Apache-2.0

/// The sum of two values.
func sum(_ first: Int, _ second: Int) -> Int {
    first + second
}
"""
# Planted: a force cast (force_cast), an error by default and with --strict anyway.
PLANTED_SWIFT = """\
// SPDX-License-Identifier: Apache-2.0

/// The value as an integer.
func integer(_ value: Any) -> Int {
    value as! Int
}
"""


def git_repo(root: Path, files: dict[str, str]) -> Path:
    """Create a git repository at `root` with `files` added to its index."""
    root.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    return root


class Recorder:
    """A linter run that records its commands and answers with fixed exit codes."""

    def __init__(self, codes: list[int] | None = None) -> None:
        self.calls: list[tuple[list[str], Path, dict[str, str]]] = []
        self.codes = codes or []

    def __call__(self, command: list[str], cwd: Path, env: dict[str, str]) -> int:
        self.calls.append((command, cwd, env))
        return self.codes.pop(0) if self.codes else 0


@pytest.fixture
def java_home(tmp_path: Path) -> dict[str, str]:
    """An environment whose JAVA_HOME holds an executable `bin/java`."""
    java = tmp_path / "jdk" / "bin" / "java"
    java.parent.mkdir(parents=True)
    java.write_text("#!/bin/sh\n", encoding="utf-8")
    java.chmod(0o755)
    return {"JAVA_HOME": str(tmp_path / "jdk"), "PATH": "/usr/bin:/bin"}


def test_a_java_that_fails_its_version_counts_as_none(tmp_path: Path) -> None:
    # The macOS stub /usr/bin/java exits non-zero and asks to install a JDK.
    java = tmp_path / "jdk" / "bin" / "java"
    java.parent.mkdir(parents=True)
    java.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    java.chmod(0o755)
    assert nl.java_binary({"JAVA_HOME": str(tmp_path / "jdk"), "PATH": "/usr/bin:/bin"}) is None


# ---- file selection ----------------------------------------------------------------------


def test_tracked_files_skip_generated_and_other_packages(tmp_path: Path) -> None:
    root = git_repo(
        tmp_path / "repo",
        {
            "apps/client/android/app/src/main/kotlin/Main.kt": CLEAN_KOTLIN,
            "apps/client/android/app/build.gradle.kts": "plugins {}\n",
            "apps/client/android/app/src/main/kotlin/PlatformApi.g.kt": CLEAN_KOTLIN,
            "apps/client/ios/Runner/AppDelegate.swift": CLEAN_SWIFT,
            "apps/client/ios/Runner/PlatformApi.g.swift": CLEAN_SWIFT,
            "apps/client/ios/Runner/GeneratedPluginRegistrant.swift": CLEAN_SWIFT,
            "apps/client/macos/Flutter/ephemeral/Config.swift": CLEAN_SWIFT,
            "services/host/desktop/macos/Sources/Helper.swift": CLEAN_SWIFT,
        },
    )
    (root / "apps/client/ios/Runner/Untracked.swift").write_text(CLEAN_SWIFT, encoding="utf-8")
    assert nl.tracked(root, ["apps/client"], nl.KOTLIN) == [
        "apps/client/android/app/build.gradle.kts",
        "apps/client/android/app/src/main/kotlin/Main.kt",
    ]
    swift = nl.tracked(root, ["apps/client/"], nl.SWIFT)
    assert swift == ["apps/client/ios/Runner/AppDelegate.swift"]
    assert nl.tracked(root, [], nl.SWIFT) == []


# ---- commands and error paths -------------------------------------------------------------


def test_both_linters_run_over_their_files(tmp_path: Path, java_home: dict[str, str]) -> None:
    root = git_repo(tmp_path / "repo", {"pkg/a.kt": CLEAN_KOTLIN, "pkg/b.swift": CLEAN_SWIFT})
    runner = Recorder()
    code = nl.lint(root, ["pkg"], Path("/k/ktlint"), Path("/s/swiftlint"), runner, java_home)
    assert code == 0
    (kotlin, kotlin_cwd, kotlin_env), (swift, swift_cwd, swift_env) = runner.calls
    assert kotlin == [
        f"{java_home['JAVA_HOME']}/bin/java",
        "-jar",
        "/k/ktlint",
        "--relative",
        "pkg/a.kt",
    ]
    assert swift == [
        "/s/swiftlint",
        "lint",
        "--strict",
        "--quiet",
        "--no-cache",
        "--config",
        str(root / ".swiftlint.yml"),
        "pkg/b.swift",
    ]
    assert kotlin_cwd == swift_cwd == root
    # SourceKit is off on every host, so a Mac runs the same rules as the Linux gates job.
    assert swift_env["SWIFTLINT_DISABLE_SOURCEKIT"] == "1"
    assert "SWIFTLINT_DISABLE_SOURCEKIT" not in kotlin_env


@pytest.mark.parametrize(
    ("codes", "message"), [([1, 0], "ktlint found problems"), ([0, 2], "SwiftLint found problems")]
)
def test_a_finding_of_either_linter_fails(
    tmp_path: Path,
    java_home: dict[str, str],
    capsys: pytest.CaptureFixture[str],
    codes: list[int],
    message: str,
) -> None:
    root = git_repo(tmp_path / "repo", {"pkg/a.kt": CLEAN_KOTLIN, "pkg/b.swift": CLEAN_SWIFT})
    runner = Recorder(codes)
    assert nl.lint(root, ["pkg"], Path("/k"), Path("/s"), runner, java_home) == 1
    # The other linter still runs, so one run shows the findings of both languages.
    assert len(runner.calls) == 2
    assert message in capsys.readouterr().err


def test_a_language_without_files_is_skipped(
    tmp_path: Path, java_home: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    root = git_repo(tmp_path / "repo", {"pkg/README.md": "text\n"})
    runner = Recorder()
    assert nl.lint(root, ["pkg"], Path("/k"), Path("/s"), runner, java_home) == 0
    assert runner.calls == []
    out = capsys.readouterr().out
    assert "SKIP  ktlint" in out
    assert "SKIP  swiftlint" in out


def test_kotlin_without_a_jdk_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = git_repo(tmp_path / "repo", {"pkg/a.kt": CLEAN_KOTLIN})
    runner = Recorder()
    empty = tmp_path / "empty"
    empty.mkdir()
    assert nl.lint(root, ["pkg"], Path("/k"), Path("/s"), runner, {"PATH": str(empty)}) == 1
    assert runner.calls == []
    assert "needs a JDK 17" in capsys.readouterr().err
    # A JAVA_HOME without bin/java is no JDK either; the PATH is not searched then.
    assert nl.java_binary({"JAVA_HOME": str(empty), "PATH": os.environ.get("PATH", "")}) is None


def test_an_unavailable_pin_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = git_repo(tmp_path / "repo", {"pkg/b.swift": CLEAN_SWIFT})

    def broken(name: str) -> Path:
        raise nl.fetch_tools.FetchError(f"{name}: sha256 mismatch")

    monkeypatch.setattr(nl, "pinned", broken)
    assert nl.main(["--root", str(root), "pkg"]) == 1
    assert "linter unavailable: swiftlint: sha256 mismatch" in capsys.readouterr().err


def test_the_pins_are_in_the_lock() -> None:
    lock = nl.fetch_tools.load_lock(nl.fetch_tools.DEFAULT_LOCK)
    assert {"ktlint", "swiftlint"} <= set(lock["tools"])


# ---- the real pinned linters --------------------------------------------------------------


def real_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    """A repository with the real lint configuration of this repository and `files`."""
    configs = {
        name: (REPO / name).read_text(encoding="utf-8")
        for name in (nl.EDITORCONFIG, nl.SWIFTLINT_CONFIG)
    }
    return git_repo(tmp_path / "repo", {**configs, **files})


@pytest.fixture(scope="module")
def java() -> str:
    found = nl.java_binary(dict(os.environ))
    assert found, "ktlint needs a JDK 17 or later: set JAVA_HOME or put java on the PATH"
    return found


def test_real_linters_pass_clean_files(tmp_path: Path, java: str) -> None:
    root = real_repo(tmp_path, {"pkg/Clean.kt": CLEAN_KOTLIN, "pkg/Clean.swift": CLEAN_SWIFT})
    assert java
    assert nl.main(["--root", str(root), "pkg"]) == 0


@pytest.mark.parametrize(
    ("name", "text", "rule"),
    [
        ("pkg/Planted.kt", PLANTED_KOTLIN, "standard:import-ordering"),
        ("pkg/Planted.swift", PLANTED_SWIFT, "force_cast"),
    ],
)
def test_real_linters_fail_a_planted_finding(
    tmp_path: Path, java: str, capfd: pytest.CaptureFixture[str], name: str, text: str, rule: str
) -> None:
    root = real_repo(tmp_path, {name: text})
    assert java
    assert nl.main(["--root", str(root), "pkg"]) == 1
    assert rule in capfd.readouterr().out


def test_real_repository_lint_configs_exist() -> None:
    # The linters read these from the root; without them the defaults would apply silently.
    assert (REPO / nl.SWIFTLINT_CONFIG).is_file()
    assert "[*.{kt,kts}]" in (REPO / nl.EDITORCONFIG).read_text(encoding="utf-8")
    assert shutil.which("git")
