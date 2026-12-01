# SPDX-License-Identifier: Apache-2.0
"""Tests for the pinned binary fetcher (no network: the download boundary is replaced)."""

from __future__ import annotations

import contextlib
import hashlib
import http.server
import importlib
import io
import json
import random
import stat
import tarfile
import threading
import urllib.error
import zipfile
from pathlib import Path

import fetch_tools
import pytest

REPO_LOCK = Path(__file__).resolve().parents[1] / "tools.lock.json"


def _tar_gz(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _zip(members: dict[str, tuple[bytes, int]]) -> bytes:
    """Zip archive whose entries carry the given Unix mode (file type bits included)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, (data, mode) in members.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = mode << 16
            zf.writestr(info, data)
    return buf.getvalue()


def _lock(asset: str, member: str, payload: bytes, version: str = "1.2.3") -> dict:
    return {
        "schema": 1,
        "tools": {
            "demo": {
                "version": version,
                "repo": "example/demo",
                "tag": "v{version}",
                "license": "MIT",
                "binary": "demo",
                "assets": {
                    "linux-amd64": {
                        "asset": asset,
                        "member": member,
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                },
            }
        },
    }


class FakeNet:
    """Replaces the network boundary: serves registered URLs and records calls."""

    def __init__(self) -> None:
        self.store: dict[str, bytes] = {}
        self.calls: list[str] = []

    def __setitem__(self, url: str, data: bytes) -> None:
        self.store[url] = data

    def download(self, url: str) -> bytes:
        self.calls.append(url)
        return self.store[url]


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> FakeNet:
    net = FakeNet()
    monkeypatch.setattr(fetch_tools, "download", net.download)
    return net


def test_repository_lock_is_valid() -> None:
    lock = fetch_tools.load_lock(REPO_LOCK)
    assert set(lock["tools"]) >= {"actionlint", "gitleaks", "lychee", "osv-scanner", "trivy"}
    # Validators of `make ops-check` (tools/opscheck).
    assert set(lock["tools"]) >= {
        "otelcol-contrib",
        "promtool",
        "amtool",
        "loki",
        "tempo",
        "sloth",
        "tofu",
    }
    for tool in lock["tools"].values():
        assert set(tool["assets"]) == set(fetch_tools.PLATFORMS)


def test_repository_lock_entries_keep_the_renovate_key_order() -> None:
    """The Renovate regex manager reads `"<name>": {"version": ..., "repo": ...}` in this order."""
    lock = json.loads(REPO_LOCK.read_text(encoding="utf-8"))
    for name, tool in lock["tools"].items():
        keys = [k for k in tool if k != "hold"]
        assert keys == ["version", "repo", "tag", "license", "binary", "assets"], name


def test_repository_lock_has_the_refresh_layout() -> None:
    """`make tools-lock` rewrites the file with json.dumps(indent=2); any other layout would
    turn every refresh into a whole-file diff and hide the changed sha256 lines."""
    text = REPO_LOCK.read_text(encoding="utf-8")
    assert text == json.dumps(json.loads(text), indent=2) + "\n"


def test_lock_rejects_missing_sha(tmp_path: Path) -> None:
    lock = _lock("demo.tar.gz", "demo", b"x")
    del lock["tools"]["demo"]["assets"]["linux-amd64"]["sha256"]
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock))
    with pytest.raises(fetch_tools.LockError, match="sha256"):
        fetch_tools.load_lock(path)


def test_lock_rejects_member_with_parent_reference(tmp_path: Path) -> None:
    lock = _lock("demo.tar.gz", "../demo", b"x")
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock))
    with pytest.raises(fetch_tools.LockError, match="member"):
        fetch_tools.load_lock(path)


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Darwin", "arm64", "darwin-arm64"),
        ("Darwin", "x86_64", "darwin-amd64"),
        ("Linux", "aarch64", "linux-arm64"),
        ("Linux", "x86_64", "linux-amd64"),
    ],
)
def test_platform_key(system: str, machine: str, expected: str) -> None:
    assert fetch_tools.platform_key(system, machine) == expected


def test_platform_key_rejects_windows() -> None:
    with pytest.raises(fetch_tools.LockError, match="WSL"):
        fetch_tools.platform_key("Windows", "AMD64")


def test_ensure_extracts_member_and_caches(tmp_path: Path, downloads: FakeNet) -> None:
    payload = _tar_gz({"demo-1.2.3/demo": b"#!/bin/sh\necho demo\n", "demo-1.2.3/README": b"r"})
    lock = _lock("demo-{version}.tar.gz", "demo-{version}/demo", payload)
    url = "https://github.com/example/demo/releases/download/v1.2.3/demo-1.2.3.tar.gz"
    downloads[url] = payload

    path = fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)

    assert path.read_bytes() == b"#!/bin/sh\necho demo\n"
    assert path.stat().st_mode & stat.S_IXUSR
    assert path == tmp_path / "demo" / "1.2.3" / "demo"
    fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert downloads.calls == [url]  # second call served from the cache


def test_ensure_extracts_member_of_xz_tar(tmp_path: Path, downloads: FakeNet) -> None:
    """ShellCheck publishes its release binaries only as xz-compressed tar archives."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:xz") as tf:
        info = tarfile.TarInfo("demo-v1.2.3/demo")
        info.size = 5
        info.mode = 0o755
        tf.addfile(info, io.BytesIO(b"demo\n"))
    payload = buf.getvalue()
    lock = _lock("demo-v{version}.linux.x86_64.tar.xz", "demo-v{version}/demo", payload)
    url = "https://github.com/example/demo/releases/download/v1.2.3/demo-v1.2.3.linux.x86_64.tar.xz"
    downloads[url] = payload
    path = fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert path.read_bytes() == b"demo\n"


def test_ensure_raw_binary(tmp_path: Path, downloads: FakeNet) -> None:
    payload = b"\x7fELFbinary"
    lock = _lock("demo_linux_amd64", "", payload)
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"] = payload
    path = fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert path.read_bytes() == payload


def test_ensure_rejects_checksum_mismatch(tmp_path: Path, downloads: FakeNet) -> None:
    lock = _lock("demo_linux_amd64", "", b"expected")
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"] = b"evil"
    with pytest.raises(fetch_tools.FetchError, match="sha256 mismatch"):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert not (tmp_path / "demo" / "1.2.3" / "demo").exists()


def test_ensure_rejects_missing_member(tmp_path: Path, downloads: FakeNet) -> None:
    payload = _tar_gz({"other": b"x"})
    lock = _lock("demo.tar.gz", "demo", payload)
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo.tar.gz"] = payload
    with pytest.raises(fetch_tools.FetchError, match="not in archive"):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)


ZIP_URL = "https://github.com/example/demo/releases/download/v1.2.3/demo-linux-amd64.zip"


def test_ensure_extracts_zip_member(tmp_path: Path, downloads: FakeNet) -> None:
    """Loki publishes only zip assets; the member is read like a tar member."""
    payload = _zip(
        {
            "demo-linux-amd64": (b"#!/bin/sh\necho zip\n", stat.S_IFREG | 0o755),
            "README": (b"r", stat.S_IFREG | 0o644),
        }
    )
    lock = _lock("demo-linux-amd64.zip", "demo-linux-amd64", payload)
    downloads[ZIP_URL] = payload

    path = fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)

    assert path.read_bytes() == b"#!/bin/sh\necho zip\n"
    assert path.stat().st_mode & stat.S_IXUSR


@pytest.mark.parametrize("mode", [0, 0o644])
def test_ensure_extracts_zip_member_without_file_type(
    tmp_path: Path, downloads: FakeNet, mode: int
) -> None:
    """Zip tools on other systems leave the file type bits empty; such an entry still counts."""
    payload = _zip({"demo-linux-amd64": (b"bin", mode)})
    lock = _lock("demo-linux-amd64.zip", "demo-linux-amd64", payload)
    downloads[ZIP_URL] = payload
    assert fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path).read_bytes() == b"bin"


def test_ensure_rejects_missing_zip_member(tmp_path: Path, downloads: FakeNet) -> None:
    payload = _zip({"other": (b"x", stat.S_IFREG | 0o755)})
    lock = _lock("demo-linux-amd64.zip", "demo-linux-amd64", payload)
    downloads[ZIP_URL] = payload
    with pytest.raises(fetch_tools.FetchError, match="not in archive"):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)


@pytest.mark.parametrize(
    ("member", "mode"),
    [
        ("demo-linux-amd64/", stat.S_IFDIR | 0o755),  # directory entry as zip writes it
        ("demo-linux-amd64/", 0),  # directory entry without mode bits: only the slash tells
        ("demo-linux-amd64", stat.S_IFDIR | 0o755),  # directory by its mode only
        ("demo-linux-amd64", stat.S_IFLNK | 0o777),  # symbolic link
    ],
)
def test_ensure_rejects_zip_member_that_is_not_a_regular_file(
    tmp_path: Path, downloads: FakeNet, member: str, mode: int
) -> None:
    payload = _zip({member: (b"", mode)})
    lock = _lock("demo-linux-amd64.zip", member, payload)
    downloads[ZIP_URL] = payload
    with pytest.raises(fetch_tools.FetchError, match="not a regular file"):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert not (tmp_path / "demo" / "1.2.3" / "demo").exists()


def _corrupt_zip_member() -> bytes:
    """A zip archive whose member data no longer matches its CRC."""
    data = bytearray(_zip({"demo": (b"binary " * 64, stat.S_IFREG | 0o755)}))
    offset = data.index(b"demo") + len(b"demo") + 4  # inside the compressed member data
    data[offset] ^= 0xFF
    return bytes(data)


def _codec(module: str) -> bool:
    """Does this Python have the optional compression module (CPython builds may lack it)?

    The module is imported, not only found: the Python wrappers `lzma`, `bz2` and
    `compression.zstd` exist even when their C extension is missing, and then fail on import.
    """
    try:
        importlib.import_module(module)
    except ImportError:
        return False
    return True


# Zip methods with the optional module their codec needs; a method of a missing module or a
# Python without the constant is not a kind this interpreter can write or read.
_ZIP_CODECS = {
    "ZIP_STORED": None,
    "ZIP_DEFLATED": "zlib",
    "ZIP_BZIP2": "bz2",
    "ZIP_LZMA": "lzma",
    "ZIP_ZSTANDARD": "compression.zstd",
}
ARCHIVE_KINDS = [
    "targz",
    *(
        kind
        for kind, module in _ZIP_CODECS.items()
        if hasattr(zipfile, kind) and (module is None or _codec(module))
    ),
]


def _corrupt_lzma_zip_member() -> bytes:
    """A zip archive whose LZMA properties and data are broken, so the decompressor fails."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_LZMA) as zf:
        info = zipfile.ZipInfo("demo")
        info.external_attr = (stat.S_IFREG | 0o755) << 16
        info.compress_type = zipfile.ZIP_LZMA
        zf.writestr(info, b"binary " * 64)
    data = bytearray(buf.getvalue())
    start = (
        data.index(b"demo") + len(b"demo") + 4
    )  # past the 4-byte LZMA header, into the properties
    for i in range(start, start + 16):
        data[i] ^= 0xFF
    return bytes(data)


def _zip_with_header(flag_bits: int = 0, method: int | None = None) -> bytes:
    """A zip archive whose member header says encrypted (flag bit 0) or another method."""
    data = bytearray(_zip({"demo": (b"binary " * 64, stat.S_IFREG | 0o755)}))
    for signature, flags_at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        header = data.index(signature)
        data[header + flags_at] |= flag_bits
        if method is not None:
            data[header + flags_at + 2 : header + flags_at + 4] = method.to_bytes(2, "little")
    return bytes(data)


@pytest.mark.parametrize(
    ("asset", "payload"),
    [
        ("demo.tar.gz", b""),  # empty download
        ("demo.tar.gz", b"<html>not an archive</html>"),
        ("demo.tar.gz", _tar_gz({"demo": b"binary " * 64})[:40]),  # cut off inside the stream
        ("demo.zip", b"PK\x03\x04 broken"),  # zip signature, nothing else
        ("demo.zip", _zip({"demo": (b"binary " * 64, stat.S_IFREG | 0o755)})[:-30]),  # cut off
        ("demo.zip", _corrupt_zip_member()),
        ("demo.zip", _zip_with_header(flag_bits=1)),  # encrypted member
        ("demo.zip", _zip_with_header(method=9)),  # Deflate64, which zipfile cannot read
        *([("demo.zip", _corrupt_lzma_zip_member())] if "ZIP_LZMA" in ARCHIVE_KINDS else []),
    ],
    ids=[
        "empty",
        "not-an-archive",
        "cut-tar",
        "zip-signature-only",
        "cut-zip",
        "corrupt-zip",
        "encrypted-zip",
        "deflate64-zip",
        *(["corrupt-lzma-zip"] if "ZIP_LZMA" in ARCHIVE_KINDS else []),
    ],
)
def test_ensure_reports_an_archive_that_cannot_be_read(
    tmp_path: Path, downloads: FakeNet, asset: str, payload: bytes
) -> None:
    """A broken or empty asset is a FetchError (CLI exit 1), never a traceback."""
    lock = _lock(asset, "demo", payload)
    downloads[f"https://github.com/example/demo/releases/download/v1.2.3/{asset}"] = payload
    with pytest.raises(fetch_tools.FetchError, match=r"^demo: cannot read the archive "):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert not (tmp_path / "demo" / "1.2.3" / "demo").exists()


def _archive(kind: str) -> bytes:
    """A valid archive with the member `demo`, as zip with one compression method or tar.gz."""
    if kind == "targz":
        return _tar_gz({"demo": b"binary " * 64})
    method = getattr(zipfile, kind)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=method) as zf:
        info = zipfile.ZipInfo("demo")
        info.external_attr = (stat.S_IFREG | 0o755) << 16
        info.compress_type = method
        zf.writestr(info, b"binary " * 64)
    return buf.getvalue()


@pytest.mark.parametrize("kind", ARCHIVE_KINDS)
def test_extract_turns_every_corruption_into_a_fetch_error(kind: str) -> None:
    """The class, not single cases: any damage to a supported archive ends in FetchError.

    A fixed-seed run flips, overwrites and cuts bytes of a valid archive of each kind that
    `_extract` reads; `_extract` returns bytes or raises FetchError, never another exception
    (zipfile alone raised ValueError, UnicodeDecodeError, lzma.LZMAError and, on Python 3.14,
    compression.zstd.ZstdError for corrupt input).
    """
    base = _archive(kind)
    rng = random.Random(1)  # noqa: S311  # nosec B311 - test data, not cryptography
    for _ in range(600):
        data = bytearray(base)
        operation = rng.randrange(3)
        if operation == 0:
            for _ in range(rng.randint(1, 4)):
                data[rng.randrange(len(data))] = rng.randrange(256)
        elif operation == 1:
            data = data[: rng.randrange(len(data))]
        else:
            start = rng.randrange(len(data))
            for index in range(start, min(len(data), start + rng.randint(1, 32))):
                data[index] ^= 0xFF
        with contextlib.suppress(fetch_tools.FetchError):
            fetch_tools._extract(bytes(data), "demo", "demo")


def test_ensure_rejects_tar_member_that_is_a_directory(tmp_path: Path, downloads: FakeNet) -> None:
    """Tar behaviour is unchanged by the zip support: a directory member still fails."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        info = tarfile.TarInfo("demo")
        info.type = tarfile.DIRTYPE
        tf.addfile(info)
    payload = buf.getvalue()
    lock = _lock("demo.tar.gz", "demo", payload)
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo.tar.gz"] = payload
    with pytest.raises(fetch_tools.FetchError, match="not a regular file"):
        fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)


def test_ensure_redownloads_when_cached_binary_was_tampered(
    tmp_path: Path, downloads: FakeNet
) -> None:
    payload = b"\x7fELFgood"
    lock = _lock("demo_linux_amd64", "", payload)
    url = "https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"
    downloads[url] = payload
    path = fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    path.write_bytes(b"tampered")
    fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert path.read_bytes() == payload
    assert downloads.calls == [url, url]


def test_refresh_updates_version_and_digests(monkeypatch: pytest.MonkeyPatch) -> None:
    lock = _lock("demo-{version}.tar.gz", "demo", b"old")
    release = {
        "tag_name": "v2.0.0",
        "assets": [
            {"name": "demo-2.0.0.tar.gz", "digest": "sha256:" + "a" * 64},
            {"name": "unrelated.txt", "digest": "sha256:" + "b" * 64},
        ],
    }
    seen: list[str] = []

    def fake_release(repo: str, tag: str) -> dict:
        seen.append(f"{repo}@{tag}")
        return release

    monkeypatch.setattr(fetch_tools, "github_release", fake_release)
    fetch_tools.refresh(lock, "demo", "2.0.0")
    entry = lock["tools"]["demo"]
    assert entry["version"] == "2.0.0"
    assert entry["assets"]["linux-amd64"]["sha256"] == "a" * 64
    assert seen == ["example/demo@v2.0.0"]


def test_refresh_fails_when_asset_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    lock = _lock("demo-{version}.tar.gz", "demo", b"old")
    monkeypatch.setattr(
        fetch_tools, "github_release", lambda repo, tag: {"tag_name": tag, "assets": []}
    )
    with pytest.raises(fetch_tools.FetchError, match=r"demo-2\.0\.0\.tar\.gz"):
        fetch_tools.refresh(lock, "demo", "2.0.0")


def test_cli_path_prints_binary(
    tmp_path: Path, downloads: FakeNet, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = b"\x7fELF"
    lock = _lock("demo_linux_amd64", "", payload)
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(lock))
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"] = payload
    rc = fetch_tools.main(
        [
            "--lock",
            str(lock_path),
            "--cache",
            str(tmp_path / "c"),
            "--platform",
            "linux-amd64",
            "path",
            "demo",
        ]
    )
    assert rc == 0
    assert capsys.readouterr().out.strip() == str(tmp_path / "c" / "demo" / "1.2.3" / "demo")


def test_cli_unknown_tool(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(_lock("a", "", b"x")))
    rc = fetch_tools.main(["--lock", str(lock_path), "--platform", "linux-amd64", "path", "nope"])
    assert rc == 2
    assert "unknown tool" in capsys.readouterr().err


def test_download_refuses_plain_http() -> None:
    with pytest.raises(fetch_tools.FetchError, match="non-https"):
        fetch_tools.download("http://example.com/tool.tar.gz")


def _set_schema(lock: dict) -> None:
    lock["schema"] = 2


def _drop_repo(lock: dict) -> None:
    del lock["tools"]["demo"]["repo"]


def _add_windows(lock: dict) -> None:
    lock["tools"]["demo"]["assets"]["windows-amd64"] = {}


def _drop_asset(lock: dict) -> None:
    del lock["tools"]["demo"]["assets"]["linux-amd64"]["asset"]


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (_set_schema, "schema 1"),
        (_drop_repo, "missing 'repo'"),
        (_add_windows, "unknown platform"),
        (_drop_asset, "missing 'asset'"),
    ],
)
def test_lock_validation_errors(tmp_path: Path, mutate, message: str) -> None:
    lock = _lock("demo.tar.gz", "demo", b"x")
    mutate(lock)
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock))
    with pytest.raises(fetch_tools.LockError, match=message):
        fetch_tools.load_lock(path)


def test_cli_list_prints_versions_and_licenses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(_lock("a", "", b"x")))
    assert fetch_tools.main(["--lock", str(lock_path), "list"]) == 0
    assert capsys.readouterr().out.strip() == "demo\t1.2.3\tMIT"


def test_cli_fetch_all(tmp_path: Path, downloads: FakeNet) -> None:
    payload = b"\x7fELF"
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(_lock("demo_linux_amd64", "", payload)))
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"] = payload
    args = ["--lock", str(lock_path), "--cache", str(tmp_path / "c"), "--platform", "linux-amd64"]
    assert fetch_tools.main([*args, "fetch"]) == 0
    assert (tmp_path / "c" / "demo" / "1.2.3" / "demo").is_file()


def test_cli_refresh_rewrites_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(_lock("demo-{version}.tar.gz", "demo", b"old")))
    release = {"assets": [{"name": "demo-3.0.0.tar.gz", "digest": "sha256:" + "c" * 64}]}
    monkeypatch.setattr(fetch_tools, "github_release", lambda repo, tag: release)
    assert fetch_tools.main(["--lock", str(lock_path), "refresh", "demo", "3.0.0"]) == 0
    written = json.loads(lock_path.read_text())["tools"]["demo"]
    assert written["version"] == "3.0.0"
    assert written["assets"]["linux-amd64"]["sha256"] == "c" * 64


def test_cli_reports_fetch_errors(
    tmp_path: Path, downloads: FakeNet, capsys: pytest.CaptureFixture[str]
) -> None:
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(_lock("demo_linux_amd64", "", b"expected")))
    downloads["https://github.com/example/demo/releases/download/v1.2.3/demo_linux_amd64"] = b"bad"
    args = ["--lock", str(lock_path), "--cache", str(tmp_path / "c"), "--platform", "linux-amd64"]
    assert fetch_tools.main([*args, "path", "demo"]) == 1
    assert "sha256 mismatch" in capsys.readouterr().err


# A GitHub release download answers with a redirect to a signed, short-lived link on
# release-assets.githubusercontent.com. In CI on 2026-12-01 that second request answered
# "HTTP Error 618: jwt:expired" (jobs postgres-image, server shards 1 and 2, SDKs and plugins).
# The fake server reproduces that chain over a real socket: /asset redirects to /signed?sig=<n>
# with a new signature on every request, and the first signatures are answered with a status
# of the script.
class _SignedRedirectServer:
    def __init__(self, signed_statuses: list[int], asset_status: int = 302) -> None:
        self.signed_statuses = list(signed_statuses)
        self.asset_status = asset_status
        self.paths: list[str] = []
        self.payload = b"\x7fELFsigned"
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                outer.paths.append(self.path)
                if self.path.split("?")[0] == "/asset":
                    if outer.asset_status != 302:
                        self.send_response(outer.asset_status, "Forbidden")
                        self.end_headers()
                        return
                    sig = sum(1 for p in outer.paths if p.split("?")[0] == "/asset")
                    self.send_response(302)
                    self.send_header("Location", f"/signed?sig={sig}")
                    self.end_headers()
                    return
                status = outer.signed_statuses.pop(0) if outer.signed_statuses else 200
                if status == 200:
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(outer.payload)))
                    self.end_headers()
                    self.wfile.write(outer.payload)
                    return
                body = b"jwt:expired"
                self.send_response(status, "jwt:expired")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/asset"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> _SignedRedirectServer:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr(fetch_tools, "_sleep", slept.append)
    return slept


@pytest.mark.parametrize("status", [618, 401, 403])
def test_expired_signed_link_is_fetched_again_with_a_fresh_signature(
    status: int, pauses: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    with _SignedRedirectServer([status]) as srv:
        data = fetch_tools._get_with_fresh_signature(srv.url, {}, 5)
    assert data == srv.payload
    # the retry starts again at the release URL, so the second link carries a new signature
    assert srv.paths == ["/asset", "/signed?sig=1", "/asset", "/signed?sig=2"]
    assert pauses == [fetch_tools._RESIGN_PAUSES_S[0]]
    err = capsys.readouterr().err
    assert f"HTTP {status}" in err
    assert "sig=" not in err  # the signature itself is never logged


def test_retry_log_names_only_the_hosts(
    pauses: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    # Should a source URL ever carry a signed query, neither it nor the path reaches stderr (#1844).
    with _SignedRedirectServer([618]) as srv:
        data = fetch_tools._get_with_fresh_signature(f"{srv.url}?token=secret-value", {}, 5)
    assert data == srv.payload
    err = capsys.readouterr().err
    assert "HTTP 618 from 127.0.0.1" in err
    assert "secret-value" not in err
    assert "/asset" not in err
    assert "sig=" not in err


def test_expired_signed_link_gives_up_after_the_bounded_attempts(pauses: list[float]) -> None:
    attempts = len(fetch_tools._RESIGN_PAUSES_S) + 1
    with (
        _SignedRedirectServer([618] * attempts) as srv,
        pytest.raises(urllib.error.HTTPError) as exc,
    ):
        fetch_tools._get_with_fresh_signature(srv.url, {}, 5)
    exc.value.close()
    assert exc.value.code == 618
    assert srv.paths.count("/asset") == attempts
    assert pauses == list(fetch_tools._RESIGN_PAUSES_S)


def test_forbidden_release_url_without_redirect_is_not_retried(pauses: list[float]) -> None:
    with (
        _SignedRedirectServer([], asset_status=403) as srv,
        pytest.raises(urllib.error.HTTPError) as exc,
    ):
        fetch_tools._get_with_fresh_signature(srv.url, {}, 5)
    exc.value.close()
    assert exc.value.code == 403
    assert srv.paths == ["/asset"]
    assert pauses == []


def test_download_still_refuses_plain_http() -> None:
    with pytest.raises(fetch_tools.FetchError, match="non-https"):
        fetch_tools.download("http://example.invalid/asset")


def test_checksum_still_decides_after_a_fresh_signature(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pauses: list[float]
) -> None:
    lock = _lock("demo_linux_amd64", "", b"\x7fELFpinned")
    with _SignedRedirectServer([618]) as srv:
        monkeypatch.setattr(fetch_tools, "asset_url", lambda tool, plat: srv.url)
        monkeypatch.setattr(
            fetch_tools, "download", lambda url: fetch_tools._get_with_fresh_signature(url, {}, 5)
        )
        with pytest.raises(fetch_tools.FetchError, match="sha256 mismatch"):
            fetch_tools.ensure(lock, "demo", "linux-amd64", tmp_path)
    assert pauses == [fetch_tools._RESIGN_PAUSES_S[0]]
