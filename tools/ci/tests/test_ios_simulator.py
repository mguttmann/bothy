# SPDX-License-Identifier: Apache-2.0
"""tools/ci/ios_simulator.sh picks the named simulator on the named runtime (plan row V3-86).

The iOS scripts took the first available iPhone of the runner, so a new image or Xcode changed
the device of the tests unnoticed. The helper runs here with a fake `xcrun` on PATH that prints
a listing in the form of `xcrun simctl list devices available`.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
HELPER = REPO / "tools" / "ci" / "ios_simulator.sh"
OLD = "11111111-1111-4111-8111-111111111111"
PRO = "22222222-2222-4222-8222-222222222222"
NEW = "33333333-3333-4333-8333-333333333333"
LISTING = f"""== Devices ==
-- iOS 18.5 --
    iPhone 16 ({OLD}) (Shutdown)
-- iOS 26.2 --
    iPhone 16 Pro ({PRO}) (Shutdown)
    iPhone 16 ({NEW}) (Booted)
-- iOS 15.0 --
-- watchOS 26.2 --
    Apple Watch Series 11 (46mm) (44444444-4444-4444-8444-444444444444) (Shutdown)
"""


def _run(
    tmp_path: Path, env: dict[str, str], listing: str = LISTING, code: int = 0
) -> subprocess.CompletedProcess[str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (tmp_path / "listing.txt").write_text(listing, encoding="utf-8")
    xcrun = bin_dir / "xcrun"
    xcrun.write_text(
        '#!/bin/sh\n[ "$*" = "simctl list devices available" ] || exit 9\n'
        f'cat "{tmp_path / "listing.txt"}"\nexit {code}\n',
        encoding="utf-8",
    )
    xcrun.chmod(xcrun.stat().st_mode | stat.S_IXUSR)
    base = {k: v for k, v in os.environ.items() if not k.startswith("IOS_SIMULATOR_")}
    full = {**base, **env, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(
        ["sh", str(HELPER), "label"], env=full, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    ("device", "runtime", "udid"),
    [
        ("iPhone 16", "iOS 26.2", NEW),
        ("iPhone 16 Pro", "iOS 26.2", PRO),
        ("iPhone 16", "iOS 18.5", OLD),
    ],
)
def test_the_named_device_on_the_named_runtime(
    tmp_path: Path, device: str, runtime: str, udid: str
) -> None:
    env = {"IOS_SIMULATOR_DEVICE": device, "IOS_SIMULATOR_RUNTIME": runtime}
    result = _run(tmp_path, env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{udid}\n"


def test_the_defaults_are_the_simulator_of_the_pinned_xcode(tmp_path: Path) -> None:
    result = _run(tmp_path, {})
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{NEW}\n"


@pytest.mark.parametrize(
    ("device", "runtime"),
    [("iPhone 13", "iOS 15.0"), ("iPhone 16", "iOS 17.5"), ("iPhone", "iOS 26.2")],
)
def test_a_missing_device_fails_and_names_it(tmp_path: Path, device: str, runtime: str) -> None:
    result = _run(tmp_path, {"IOS_SIMULATOR_DEVICE": device, "IOS_SIMULATOR_RUNTIME": runtime})
    assert result.returncode == 1
    assert result.stdout == ""
    assert f'label: no available simulator "{device}" on the runtime "{runtime}"' in result.stderr


def test_a_failing_simctl_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, {}, code=3)
    assert result.returncode == 1
    assert "label: xcrun simctl list devices available failed" in result.stderr
