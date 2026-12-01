# SPDX-License-Identifier: Apache-2.0
"""tools/ci/native_assets.py puts the sqlite3 libraries where the build hook takes them.

The CI failures of the class (runs 46603298344 and the one of #1840): the hook hashed a body that
was not the library and failed. The script fetches through `fetch_tools.download`, checks the
pinned SHA-256 and writes the file under the path the hook looks up first; a wrong body is
fetched again and never written there.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import native_assets
import pytest

REPO = Path(__file__).resolve().parents[3]

LIB = b"\x7fELFsqlite3mc-arm64-android"
OTHER = b"\x7fELFsqlite3mc-x64-android"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _workspace(tmp: Path, source: str = "sqlite3mc", relative: bool = True) -> Path:
    """A workspace with a package config and a sqlite3 package of the real file layout."""
    root = tmp / "ws"
    package = tmp / "pub-cache" / "sqlite3-3.7.1"
    hook = package / "lib" / "src" / "hook"
    (hook / "compile").mkdir(parents=True)
    for rel, mark in native_assets.HOOK_MARKS.items():
        (package / rel).write_text(f"// hook\n  x = {mark};\n", encoding="utf-8")
    (hook / "asset_hashes.dart").write_text(
        "const String? releaseTag = 'sqlite3-3.7.1';\n\n"
        "const Map<String, String> assetNameToSha256Hash = {\n"
        f"  'libsqlite3mc.arm64.android.so': '{_sha(LIB)}',\n"
        f"  'libsqlite3mc.x64.android.so': '{_sha(OTHER)}',\n"
        f"  'libsqlite3.arm64.android.so': '{'1' * 64}',\n"
        f"  'libsqlite3mc.x64.linux.so': '{'2' * 64}',\n"
        f"  'sqlite3mc.wasm': '{'3' * 64}',\n"
        "};\n",
        encoding="utf-8",
    )
    (root / ".dart_tool").mkdir(parents=True)
    uri = "../../pub-cache/sqlite3-3.7.1" if relative else package.as_uri()
    (root / ".dart_tool" / "package_config.json").write_text(
        json.dumps({"packages": [{"name": "sqlite3", "rootUri": uri}]}), encoding="utf-8"
    )
    (root / "pubspec.yaml").write_text(
        f"hooks:\n  user_defines:\n    sqlite3:\n      source: {source}\n", encoding="utf-8"
    )
    return root


class _Release:
    """A fake `fetch_tools.download` that answers with a script of bodies per asset."""

    def __init__(self, bodies: dict[str, list[bytes]]) -> None:
        self.bodies = bodies
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        name = url.rsplit("/", 1)[1]
        queue = self.bodies[name]
        return queue.pop(0) if len(queue) > 1 else queue[0]


@pytest.fixture(autouse=True)
def no_pause(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr(native_assets, "_sleep", slept.append)
    return slept


@pytest.mark.parametrize("relative", [True, False])
def test_assets_land_where_the_hook_looks(tmp_path: Path, relative: bool) -> None:
    root = _workspace(tmp_path, relative=relative)
    release = _Release(
        {"libsqlite3mc.arm64.android.so": [LIB], "libsqlite3mc.x64.android.so": [OTHER]}
    )
    lines = native_assets.prefetch(root, ["android"], release)
    assert lines == ["fetched libsqlite3mc.arm64.android.so", "fetched libsqlite3mc.x64.android.so"]
    shared = root / ".dart_tool/hooks_runner/shared/sqlite3/build"
    assert (shared / f"download-{_sha(LIB)[:8]}" / "libsqlite3mc.so").read_bytes() == LIB
    assert (shared / f"download-{_sha(OTHER)[:8]}" / "libsqlite3mc.so").read_bytes() == OTHER
    assert release.urls == [
        "https://github.com/simolus3/sqlite3.dart/releases/download/sqlite3-3.7.1/"
        "libsqlite3mc.arm64.android.so",
        "https://github.com/simolus3/sqlite3.dart/releases/download/sqlite3-3.7.1/"
        "libsqlite3mc.x64.android.so",
    ]


def test_a_wrong_body_is_fetched_again_and_never_written(
    tmp_path: Path, no_pause: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    root = _workspace(tmp_path)
    release = _Release(
        {
            "libsqlite3mc.arm64.android.so": [b"<?xml error page", LIB],
            "libsqlite3mc.x64.android.so": [OTHER],
        }
    )
    native_assets.prefetch(root, ["android"], release)
    assert release.urls.count(release.urls[0]) == 2
    assert no_pause == [native_assets.PAUSE_S]
    assert "attempt 1 of 3" in capsys.readouterr().err


def test_a_body_that_never_matches_fails_without_a_file(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    release = _Release({"libsqlite3mc.arm64.android.so": [b"<?xml error page"]})
    with pytest.raises(native_assets.AssetError, match="no download matched"):
        native_assets.prefetch(root, ["android"], release)
    assert len(release.urls) == native_assets.ATTEMPTS
    target = native_assets.cache_path(root, "libsqlite3mc.arm64.android.so", _sha(LIB))
    assert not target.exists()
    assert not target.parent.exists() or not any(target.parent.iterdir())


def test_a_present_file_with_the_pinned_hash_is_kept(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    for name, data in (
        ("libsqlite3mc.arm64.android.so", LIB),
        ("libsqlite3mc.x64.android.so", OTHER),
    ):
        target = native_assets.cache_path(root, name, _sha(data))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    release = _Release({})
    assert native_assets.prefetch(root, ["android"], release) == [
        "present libsqlite3mc.arm64.android.so",
        "present libsqlite3mc.x64.android.so",
    ]
    assert release.urls == []


def test_a_source_that_is_no_prebuilt_library_is_skipped(tmp_path: Path) -> None:
    root = _workspace(tmp_path, source="system")
    assert native_assets.prefetch(root, ["linux"], _Release({})) == [
        "SKIP linux: source system is no prebuilt library"
    ]


def test_a_changed_hook_lookup_fails(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    (tmp_path / "pub-cache/sqlite3-3.7.1/lib/src/hook/assets.dart").write_text("// other\n")
    with pytest.raises(native_assets.AssetError, match="no longer has"):
        native_assets.prefetch(root, ["android"], _Release({}))


def test_the_locked_package_still_has_the_lookup_and_assets_for_every_system() -> None:
    """The real sqlite3 package of pubspec.lock, from the pub cache of the last `pub get`."""
    config = REPO / ".dart_tool" / "package_config.json"
    if not config.is_file():
        pytest.skip("no flutter pub get in this checkout")
    package = native_assets.package_root(REPO)
    tag, hashes = native_assets.pinned_assets(package)
    assert tag.endswith(package.name.split("-", 1)[1])
    library = native_assets.library_type(REPO, "android")
    assert library == "sqlite3mc"
    for system in native_assets.SYSTEMS:
        assert native_assets.wanted(hashes, library, system), system


def test_a_failed_pub_get_fails_with_a_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    monkeypatch.setattr(
        native_assets.subprocess,
        "run",
        lambda *a, **k: native_assets.subprocess.CompletedProcess(a, 65),
    )
    assert native_assets.ensure(root, ["linux"]) == 1
    assert "flutter pub get failed (65)" in capsys.readouterr().err


def test_a_missing_flutter_fails_with_a_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    monkeypatch.setattr(native_assets.shutil, "which", lambda name: None)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert native_assets.ensure(root, ["linux"]) == 1
    assert "flutter pub get failed" in capsys.readouterr().err
