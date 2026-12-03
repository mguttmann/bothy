# SPDX-License-Identifier: Apache-2.0
"""The check of abandoned packages (tools/ci/discontinued.py, issue #752, plan row V3-85).

A repository with a pubspec.lock and a package-lock.json, and the answers the registries would
give in a JSON file (`--answers`): a planted discontinued pub package or deprecated npm package
fails the run (the dry run of the plan row), an allowed one passes with its reason, a stale
allow entry and a registry without an answer fail. The tracked lock files and the allow list of
this repository parse without the network.
"""

from __future__ import annotations

import json
from pathlib import Path

import discontinued
import pytest
from git_fixtures import commit, init_repo

REPO = Path(__file__).resolve().parents[3]

PUBSPEC_LOCK = """\
packages:
  menu_base:
    dependency: transitive
    description:
      name: menu_base
      sha256: "0000"
      url: "https://pub.dev"
    source: hosted
    version: "0.1.1"
  path:
    dependency: transitive
    description:
      name: path
      sha256: "0000"
      url: "https://pub.dev"
    source: hosted
    version: "1.9.1"
  flutter:
    dependency: "direct main"
    description: flutter
    source: sdk
    version: "0.0.0"
  client:
    dependency: "direct main"
    description:
      path: "apps/client"
      relative: true
    source: path
    version: "0.0.0"
sdks:
  dart: ">=3.13.0 <4.0.0"
"""

PACKAGE_LOCK = {
    "name": "example",
    "lockfileVersion": 3,
    "packages": {
        "": {"name": "example", "devDependencies": {"left-pad": "^1.3.0"}},
        "node_modules/left-pad": {
            "version": "1.3.0",
            "resolved": "https://registry.npmjs.org/left-pad/-/left-pad-1.3.0.tgz",
            "dev": True,
        },
        "node_modules/@scope/kit": {
            "version": "2.0.0",
            "resolved": "https://registry.npmjs.org/@scope/kit/-/kit-2.0.0.tgz",
        },
        "node_modules/@scope/kit/node_modules/left-pad": {
            "version": "1.1.0",
            "resolved": "https://registry.npmjs.org/left-pad/-/left-pad-1.1.0.tgz",
        },
        "node_modules/local": {"resolved": "packages/local", "link": True},
        "node_modules/from-git": {
            "version": "1.0.0",
            "resolved": "git+https://example.com/from-git.git#0000",
        },
    },
}

CLEAN = {
    "pub": {"menu_base": {"isDiscontinued": False}, "path": {}},
    "npm": {"left-pad@1.3.0": {}, "left-pad@1.1.0": {}, "@scope/kit@2.0.0": {}},
}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = init_repo(tmp_path / "repo")
    (root / "pubspec.lock").write_text(PUBSPEC_LOCK, encoding="utf-8")
    (root / "sdk").mkdir()
    (root / "sdk" / "package-lock.json").write_text(json.dumps(PACKAGE_LOCK), encoding="utf-8")
    # An untracked lock file is no input.
    (root / "scratch").mkdir()
    (root / "scratch" / "package-lock.json").write_text("{", encoding="utf-8")
    (root / ".gitignore").write_text("scratch/\n", encoding="utf-8")
    commit(root, "locks")
    return root


def run(repo: Path, tmp_path: Path, answers: dict, allowed: str = "") -> int:
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(answers), encoding="utf-8")
    allow = tmp_path / "allowed.txt"
    allow.write_text(allowed, encoding="utf-8")
    return discontinued.main(["--repo", str(repo), "--answers", str(path), "--allowed", str(allow)])


def test_the_lock_files_are_read_by_their_registry_packages(repo: Path) -> None:
    held = discontinued.read_locks(repo, discontinued.lock_files(repo))
    assert discontinued.lock_files(repo) == ["pubspec.lock", "sdk/package-lock.json"]
    assert sorted(held) == [
        discontinued.Package("npm", "@scope/kit", "2.0.0"),
        discontinued.Package("npm", "left-pad", "1.1.0"),
        discontinued.Package("npm", "left-pad", "1.3.0"),
        discontinued.Package("pub", "menu_base", "0.1.1"),
        discontinued.Package("pub", "path", "1.9.1"),
    ]


def test_nothing_abandoned_passes(repo: Path, tmp_path: Path, capsys) -> None:
    assert run(repo, tmp_path, CLEAN) == 0
    assert "5 packages, 0 abandoned, 0 without an answer" in capsys.readouterr().out


def test_a_planted_discontinued_pub_package_fails(repo: Path, tmp_path: Path, capsys) -> None:
    answers = json.loads(json.dumps(CLEAN))
    answers["pub"]["menu_base"] = {"isDiscontinued": True, "replacedBy": "nativeapi"}
    assert run(repo, tmp_path, answers) == 1
    out = capsys.readouterr().out
    assert (
        "ABANDONED pub menu_base 0.1.1 (discontinued, replaced by nativeapi) in pubspec.lock" in out
    )


def test_a_deprecated_npm_version_fails_with_its_lock_files(
    repo: Path, tmp_path: Path, capsys
) -> None:
    answers = json.loads(json.dumps(CLEAN))
    answers["npm"]["left-pad@1.1.0"] = {"deprecated": "use String.prototype.padStart"}
    assert run(repo, tmp_path, answers) == 1
    out = capsys.readouterr().out
    assert (
        "ABANDONED npm left-pad 1.1.0 (deprecated: use String.prototype.padStart) "
        "in sdk/package-lock.json" in out
    )
    # The other version of the same package is not deprecated.
    assert "left-pad 1.3.0" not in out


def test_an_allowed_package_passes_with_its_reason(repo: Path, tmp_path: Path, capsys) -> None:
    answers = json.loads(json.dumps(CLEAN))
    answers["pub"]["menu_base"] = {"isDiscontinued": True}
    assert run(repo, tmp_path, answers, "# comment\npub menu_base kept for a test\n") == 0
    assert "allowed   pub menu_base 0.1.1 (discontinued) in pubspec.lock: kept for a test" in (
        capsys.readouterr().out
    )


def test_a_stale_allow_entry_fails(repo: Path, tmp_path: Path, capsys) -> None:
    # Held but no longer abandoned, and not held at all.
    assert run(repo, tmp_path, CLEAN, "pub path no reason left\nnpm gone not in any lock\n") == 1
    out = capsys.readouterr().out
    assert "STALE     pub path" in out
    assert "STALE     npm gone" in out


def test_an_allow_line_without_a_reason_fails(repo: Path, tmp_path: Path, capsys) -> None:
    assert run(repo, tmp_path, CLEAN, "pub menu_base\n") == 1
    assert "want '<pub|npm> <name> <reason>'" in capsys.readouterr().err


def test_a_registry_without_an_answer_fails(repo: Path, tmp_path: Path, capsys) -> None:
    answers = json.loads(json.dumps(CLEAN))
    del answers["npm"]["@scope/kit@2.0.0"]
    assert run(repo, tmp_path, answers) == 1
    assert "no answer from the registry: npm @scope/kit 2.0.0" in capsys.readouterr().err


def test_the_registry_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []

    class Response:
        def __enter__(self) -> Response:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b"{}"

    def urlopen(request, timeout: int) -> Response:
        asked.append(request.full_url)
        assert timeout == discontinued.TIMEOUT_SECONDS
        return Response()

    monkeypatch.setattr(discontinued.urllib.request, "urlopen", urlopen)
    discontinued.http_fetch("pub", "menu_base", "")
    discontinued.http_fetch("npm", "@scope/kit", "2.0.0")
    assert asked == [
        "https://pub.dev/api/packages/menu_base",
        "https://registry.npmjs.org/@scope%2Fkit/2.0.0",
    ]


def test_the_tracked_locks_and_the_allow_list_parse() -> None:
    held = discontinued.read_locks(REPO, discontinued.lock_files(REPO))
    assert any(p.ecosystem == "pub" for p in held)
    assert any(p.ecosystem == "npm" for p in held)
    # #752: the discontinued packages of the desktop app are gone.
    names = {p.name for p in held}
    for gone in ("menu_base", "screen_retriever", "shortid", "tray_manager", "window_manager"):
        assert gone not in names
    allowed = discontinued.read_allowed(REPO / discontinued.DEFAULT_ALLOWED)
    held_names = {(p.ecosystem, p.name) for p in held}
    assert set(allowed) <= held_names, "an allow entry names a package no lock file holds"
