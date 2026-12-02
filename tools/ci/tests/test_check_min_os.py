# SPDX-License-Identifier: Apache-2.0
"""tools/ci/check_min_os.py: no Mach-O file of a built app asks for a newer system (V3-86).

The Mach-O files here are built by hand: a 64 bit header, one LC_BUILD_VERSION or
LC_VERSION_MIN_* command, and fat files of two slices, the forms the linker writes.
"""

from __future__ import annotations

import plistlib
import struct
from pathlib import Path

import check_min_os
import pytest


def _encode(version: str) -> int:
    major, minor, *rest = (int(p) for p in version.split("."))
    return (major << 16) | (minor << 8) | (rest[0] if rest else 0)


def _macho(minos: str, platform: int = 1, legacy: int | None = None) -> bytes:
    """A thin 64 bit Mach-O image with one version command."""
    if legacy is None:
        command = struct.pack("<IIIIII", 0x32, 24, platform, _encode(minos), _encode("26.2"), 0)
    else:
        command = struct.pack("<IIII", legacy, 16, _encode(minos), _encode("26.2"))
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 1, len(command), 0, 0)
    return header + command


def _with_text(image: bytes, text_size: int) -> bytes:
    """`image` with a `__TEXT` segment that holds a `__text` section of `text_size` bytes."""
    section = struct.pack(
        "<16s16sQQIIIIIIII", b"__text", b"__TEXT", 0, text_size, 0, 0, 0, 0, 0, 0, 0, 0
    )
    segment = struct.pack(
        "<II16sQQQQiiII", 0x19, 72 + len(section), b"__TEXT", 0, 0, 0, 0, 5, 5, 1, 0
    )
    ncmds, sizeofcmds = struct.unpack_from("<II", image, 16)
    header = image[:16] + struct.pack("<II", ncmds + 1, sizeofcmds + len(segment) + len(section))
    return header + image[24:32] + segment + section + image[32:]


def test_an_empty_placeholder_dylib_is_not_judged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Xcode embeds a static Swift package framework (sentry-cocoa) as an empty dylib built for
    # iOS 100.0: no code runs from it (CI run 46801647042).
    placeholder = _fat(_with_text(_macho("100.0", 7), 0), _with_text(_macho("100.0", 7), 0))
    app = _app(
        tmp_path,
        "ios",
        {
            "Runner": _with_text(_macho("15.0", 7), 64),
            "Frameworks/Sentry.framework/Sentry": placeholder,
        },
    )
    assert _run(app, "ios", "15.0") == 0
    assert "1 Mach-O files run on ios 15.0" in capsys.readouterr().out
    with_code = _fat(_with_text(_macho("100.0", 7), 8))
    (app / "Frameworks" / "Sentry.framework" / "Sentry").write_bytes(with_code)
    assert _run(app, "ios", "15.0") == 1
    assert "built for ios 100.0, newer than 15.0" in capsys.readouterr().err


def _fat(*slices: bytes) -> bytes:
    header = struct.pack(">II", 0xCAFEBABE, len(slices))
    offset = 8 + 20 * len(slices)
    arches = b""
    body = b""
    for item in slices:
        arches += struct.pack(">iiIII", 0x0100000C, 0, offset + len(body), len(item), 0)
        body += item
    return header + arches + body


def _app(tmp_path: Path, platform: str, files: dict[str, bytes]) -> Path:
    app = tmp_path / "Runner.app"
    root = app / "Contents" if platform == "macos" else app
    root.mkdir(parents=True)
    (root / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "Runner"}))
    for rel, data in files.items():
        path = (root / "MacOS" if platform == "macos" and rel == "Runner" else root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return app


def _run(app: Path, platform: str, minimum: str) -> int:
    return check_min_os.main(["--app", str(app), "--platform", platform, "--minimum", minimum])


def test_a_macos_app_on_its_minimum_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = _app(
        tmp_path,
        "macos",
        {
            "Runner": _fat(_macho("12.0"), _macho("12.0")),
            "Frameworks/FlutterMacOS.framework/FlutterMacOS": _macho("10.15"),
            "Frameworks/Old.dylib": _macho("10.13", legacy=0x24),
            "Resources/flutter_assets/AssetManifest.bin": b"\xca\xfe\xba\xbe" + b"\0" * 4,
            "Resources/readme.txt": b"text",
        },
    )
    assert _run(app, "macos", "12.0") == 0
    assert "Runner.app: 3 Mach-O files run on macos 12.0" in capsys.readouterr().out


def test_a_framework_for_a_newer_system_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = _app(
        tmp_path,
        "macos",
        {
            "Runner": _macho("12.0"),
            "Frameworks/Sentry.framework/Sentry": _fat(_macho("12.0"), _macho("13.3")),
        },
    )
    assert _run(app, "macos", "12.0") == 1
    err = capsys.readouterr().err
    assert (
        "Contents/Frameworks/Sentry.framework/Sentry: built for macos 13.3, newer than 12.0" in err
    )


def test_an_executable_not_built_for_the_minimum_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = _app(tmp_path, "ios", {"Runner": _macho("14.0", platform=7)})
    assert _run(app, "ios", "15.0") == 1
    assert "Runner: the executable is built for ios 14.0, not 15.0" in capsys.readouterr().err


def test_an_ios_simulator_app_and_its_extensions(tmp_path: Path) -> None:
    app = _app(
        tmp_path,
        "ios",
        {
            "Runner": _macho("15.0", platform=7),
            "PlugIns/ShareExtension.appex/ShareExtension": _macho("15.0", platform=7),
            "Frameworks/App.framework/App": _macho("13.0", legacy=0x25),
        },
    )
    assert _run(app, "ios", "15.0") == 0
    newer = _app(
        tmp_path / "b",
        "ios",
        {"Runner": _macho("15.0", platform=7), "x.dylib": _macho("16.4", platform=2)},
    )
    assert _run(newer, "ios", "15.0") == 1


def test_a_slice_of_another_platform_is_not_judged(tmp_path: Path) -> None:
    # A macOS minimum of 14.0 in a file of an iOS bundle says nothing about iOS.
    app = _app(
        tmp_path, "ios", {"Runner": _macho("15.0", platform=7), "tool": _macho("14.0", platform=1)}
    )
    assert _run(app, "ios", "15.0") == 0


def test_a_missing_bundle_or_executable_is_an_error(tmp_path: Path) -> None:
    assert _run(tmp_path / "none.app", "ios", "15.0") == 2
    app = _app(tmp_path, "ios", {})
    assert _run(app, "ios", "15.0") == 2


def test_the_bundle_may_be_a_glob_of_one_match(tmp_path: Path) -> None:
    _app(tmp_path, "macos", {"Runner": _macho("12.0")})
    assert _run(tmp_path / "*.app", "macos", "12") == 0


def test_a_java_class_file_is_no_fat_file() -> None:
    # 0xCAFEBABE, then minor 0 and major 65 of a class file: 65 arches would not fit.
    assert (
        check_min_os.minimum_versions(b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + b"\0" * 40, "ios")
        is None
    )
