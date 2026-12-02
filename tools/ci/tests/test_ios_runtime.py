# SPDX-License-Identifier: Apache-2.0
"""tools/ci/ios_runtime.py installs the iOS runtime of apps-ios-minimum (plan row V3-86).

Every command goes through a fake of `ios_runtime._run` that plays xcrun, curl, hdiutil, pkgutil
and sudo installer on files under tmp_path and records the argument lists.
"""

from __future__ import annotations

import json
import plistlib
import subprocess
from collections import namedtuple
from pathlib import Path
from typing import Any

import ios_runtime
import pytest

RUNTIME_ID = "com.apple.CoreSimulator.SimRuntime.iOS-15-0"
TYPE_ID = "com.apple.CoreSimulator.SimDeviceType.iPhone-13"
SOURCE = "https://devimages-cdn.apple.com/downloads/xcode/simulators/com.apple.pkg.iPhoneSimulatorSDK15_0-15.0.1.1633542405.dmg"
IMAGE = b"0123456789"
PACKAGE_INFO = (
    '<?xml version="1.0"?>\n<pkg-info format-version="2" identifier="x" version="1">\n</pkg-info>\n'
)


def _index(**changes: Any) -> bytes:
    entry = {
        "name": "iOS 15.0 Simulator",
        "platform": "com.apple.platform.iphoneos",
        "source": SOURCE,
        "contentType": "package",
        "fileSize": len(IMAGE),
        "simulatorVersion": {"buildUpdate": "19A339", "version": "15.0"},
    }
    entry.update(changes)
    other = {**entry, "name": "iOS 15.2 Simulator"}
    return plistlib.dumps({"downloadables": [other, entry]})


Usage = namedtuple("Usage", "total used free")


class Fake:
    """The commands of a macOS runner, enough for one install."""

    def __init__(
        self, installed: bool, index: bytes = b"", signed: bool = True, image: bytes = IMAGE
    ):
        self.installed = installed
        self.index = index or _index()
        self.signed = signed
        self.image = image
        self.calls: list[list[str]] = []
        self.devices: list[dict[str, Any]] = []
        self.package_info = ""

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        out, code = "", 0
        if argv[:4] == ["xcrun", "simctl", "list", "runtimes"]:
            runtimes = [{"name": "iOS 26.2", "identifier": "x", "isAvailable": True}]
            if self.installed:
                runtimes.append(
                    {
                        "name": "iOS 15.0",
                        "identifier": RUNTIME_ID,
                        "isAvailable": True,
                        "buildversion": "19A339",
                        "supportedDeviceTypes": [
                            {"name": "iPhone 8", "identifier": "t8"},
                            {"name": "iPhone 13", "identifier": TYPE_ID},
                        ],
                    }
                )
            out = json.dumps({"runtimes": runtimes})
        elif argv[:4] == ["xcrun", "simctl", "list", "devices"]:
            out = json.dumps({"devices": {RUNTIME_ID: self.devices}})
        elif argv[:3] == ["xcrun", "simctl", "create"]:
            self.devices.append({"name": argv[3], "udid": "NEW-UDID", "isAvailable": True})
            out = "NEW-UDID\n"
        elif argv[0] == "curl":
            target = Path(argv[argv.index("--output") + 1])
            target.write_bytes(self.index if argv[-1] == ios_runtime.INDEX_URL else self.image)
        elif argv[:2] == ["hdiutil", "attach"]:
            (Path(argv[-2]) / "iPhoneSimulatorSDK15_0.pkg").write_bytes(b"pkg")
        elif argv[:2] == ["pkgutil", "--check-signature"]:
            out = "Status: signed Apple Software\n" if self.signed else "Status: no signature\n"
            code = 0 if self.signed else 1
        elif argv[:2] == ["pkgutil", "--expand"]:
            Path(argv[3]).mkdir()
            (Path(argv[3]) / "PackageInfo").write_text(PACKAGE_INFO, encoding="utf-8")
        elif argv[:2] == ["pkgutil", "--flatten"]:
            self.package_info = (Path(argv[2]) / "PackageInfo").read_text(encoding="utf-8")
            Path(argv[3]).write_bytes(b"flat")
        elif argv[:2] == ["sudo", "installer"]:
            self.installed = True
        return subprocess.CompletedProcess(argv, code, out, "")

    def ran(self, *prefix: str) -> bool:
        return any(c[: len(prefix)] == list(prefix) for c in self.calls)


def _main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake: Fake, free: int = 10**12) -> int:
    monkeypatch.setattr(ios_runtime, "_run", fake)
    monkeypatch.setattr(ios_runtime.shutil, "disk_usage", lambda _: Usage(0, 0, free))
    monkeypatch.setattr(ios_runtime, "_sleep", lambda _: None)
    args = ["--runtime", "iOS 15.0", "--device", "iPhone 13", "--download-dir", str(tmp_path)]
    return ios_runtime.main(args)


def test_an_installed_runtime_and_device_need_no_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=True)
    fake.devices.append({"name": "iPhone 13", "udid": "OLD-UDID", "isAvailable": True})
    assert _main(tmp_path, monkeypatch, fake) == 0
    assert capsys.readouterr().out == "OLD-UDID\n"
    assert not fake.ran("curl")
    assert not fake.ran("xcrun", "simctl", "create")


def test_a_missing_runtime_is_installed_from_apples_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=False)
    assert _main(tmp_path, monkeypatch, fake) == 0
    assert capsys.readouterr().out == "NEW-UDID\n"
    assert [c[-1] for c in fake.calls if c[0] == "curl"] == [ios_runtime.INDEX_URL, SOURCE]
    order = [c[:2] for c in fake.calls if c[0] in ("pkgutil", "sudo")]
    assert order == [
        ["pkgutil", "--check-signature"],
        ["pkgutil", "--expand"],
        ["pkgutil", "--flatten"],
        ["sudo", "installer"],
    ]
    location = (
        'install-location="/Library/Developer/CoreSimulator/Profiles/Runtimes/iOS 15.0.simruntime"'
    )
    assert f"<pkg-info {location} format-version" in fake.package_info
    assert fake.ran("hdiutil", "detach")
    assert ["xcrun", "simctl", "create", "iPhone 13", TYPE_ID, RUNTIME_ID] in fake.calls
    # Nothing of the download stays behind.
    assert list(tmp_path.iterdir()) == []


def test_a_package_without_apples_signature_is_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=False, signed=False)
    assert _main(tmp_path, monkeypatch, fake) == 1
    assert "is not signed by Apple" in capsys.readouterr().err
    assert not fake.ran("sudo")
    assert fake.ran("hdiutil", "detach")


def test_a_download_of_another_size_than_the_index_names_is_checked_by_its_signature(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Apple's index names a size that is not the served file's (CI run 46780713891); the
    # signature decides.
    fake = Fake(installed=False, image=IMAGE + b"x")
    assert _main(tmp_path, monkeypatch, fake) == 0
    assert fake.ran("pkgutil", "--check-signature")
    unsigned = Fake(installed=False, image=IMAGE + b"x", signed=False)
    assert _main(tmp_path, monkeypatch, unsigned) == 1
    assert not unsigned.ran("sudo")


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        (
            {"source": "https://example.com/x.dmg"},
            "a download outside https://devimages-cdn.apple.com/",
        ),
        ({"contentType": "zip"}, "unknown content type zip"),
        ({"fileSize": 0}, "the index names no file size"),
        ({"name": "iOS 15.1 Simulator"}, "not in Apple's index"),
    ],
)
def test_an_odd_index_entry_downloads_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any],
    reason: str,
) -> None:
    fake = Fake(installed=False, index=_index(**changes))
    assert _main(tmp_path, monkeypatch, fake) == 1
    assert reason in capsys.readouterr().err
    assert [c[-1] for c in fake.calls if c[0] == "curl"] == [ios_runtime.INDEX_URL]


def test_too_little_disk_space_downloads_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=False)
    assert _main(tmp_path, monkeypatch, fake, free=len(IMAGE) * 2) == 1
    assert "GiB free, the runtime needs" in capsys.readouterr().err
    assert [c[-1] for c in fake.calls if c[0] == "curl"] == [ios_runtime.INDEX_URL]


def test_a_runtime_that_never_shows_up_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=False)
    original = fake.__call__

    def never(argv: list[str]) -> subprocess.CompletedProcess[str]:
        result = original(argv)
        fake.installed = False
        return result

    clock = iter(range(0, 10_000, 100))
    monkeypatch.setattr(ios_runtime, "_monotonic", lambda: next(clock))
    monkeypatch.setattr(ios_runtime, "_run", never)
    monkeypatch.setattr(ios_runtime.shutil, "disk_usage", lambda _: Usage(0, 0, 10**12))
    monkeypatch.setattr(ios_runtime, "_sleep", lambda _: None)
    args = ["--runtime", "iOS 15.0", "--device", "iPhone 13", "--download-dir", str(tmp_path)]
    assert ios_runtime.main(args) == 1
    assert "iOS 15.0: not available 300 s after the install" in capsys.readouterr().err


def test_the_simulator_service_rescans_after_a_package_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CoreSimulator reads the runtimes folder when it starts; the first CI install (run
    # 46789505671) was never listed while the running service kept its old list.
    fake = Fake(installed=False)
    assert _main(tmp_path, monkeypatch, fake) == 0
    installer = next(i for i, c in enumerate(fake.calls) if c[:2] == ["sudo", "installer"])
    restart = next(i for i, c in enumerate(fake.calls) if c[:1] == ["killall"])
    assert fake.calls[restart] == ["killall", "-9", "com.apple.CoreSimulator.CoreSimulatorService"]
    assert installer < restart


def test_a_runtime_listed_as_unavailable_names_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=False)
    original = fake.__call__

    def unavailable(argv: list[str]) -> subprocess.CompletedProcess[str]:
        if argv[:4] == ["xcrun", "simctl", "list", "runtimes"] and fake.installed:
            entry = {"name": "iOS 15.0", "isAvailable": False, "availabilityError": "too old"}
            fake.calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, json.dumps({"runtimes": [entry]}), "")
        return original(argv)

    clock = iter(range(0, 10_000, 100))
    monkeypatch.setattr(ios_runtime, "_monotonic", lambda: next(clock))
    monkeypatch.setattr(ios_runtime, "_run", unavailable)
    monkeypatch.setattr(ios_runtime.shutil, "disk_usage", lambda _: Usage(0, 0, 10**12))
    monkeypatch.setattr(ios_runtime, "_sleep", lambda _: None)
    args = ["--runtime", "iOS 15.0", "--device", "iPhone 13", "--download-dir", str(tmp_path)]
    assert ios_runtime.main(args) == 1
    assert "listed as unavailable: too old" in capsys.readouterr().err


def test_a_device_type_the_runtime_lacks_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(installed=True)
    monkeypatch.setattr(ios_runtime, "_run", fake)
    assert ios_runtime.main(["--runtime", "iOS 15.0", "--device", "iPhone 16"]) == 1
    assert "iOS 15.0 has no device type 'iPhone 16'" in capsys.readouterr().err


def test_with_location_replaces_an_existing_location() -> None:
    info = '<pkg-info install-location="/Applications/Xcode.app/x" identifier="a">\n</pkg-info>'
    out = ios_runtime.with_location(info, "iOS 15.0")
    assert out.count("install-location=") == 1
    assert out.startswith(
        '<pkg-info install-location="/Library/Developer/CoreSimulator/Profiles/Runtimes/'
        'iOS 15.0.simruntime" identifier="a">'
    )
