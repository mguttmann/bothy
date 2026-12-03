# SPDX-License-Identifier: Apache-2.0
"""The Apple jobs resolve the Swift packages from the tracked Package.resolved (plan row V3-84).

`apps/client/tool/swiftpm_locked.sh resolve <system>` is the first command of each Apple list of
`platform-tests.json`, before any build, and `unchanged <system>` follows every build of the list
(only the checks of the built app, which build nothing, may come after it). The script resolves
with `-disableAutomaticPackageResolution`, and both Package.resolved files are tracked and pin
the remote packages by revision (docs/decisions.d/V3-NATIVE-LOCKS.md).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CLIENT = REPO / "apps" / "client"
SCRIPT = ["sh", "tool/swiftpm_locked.sh"]
# Commands that only read the built app.
READ_ONLY = ("../../tools/ci/check_min_os.py", "../../tools/ci/check_extension_links.py")


def _tests() -> dict[str, list[list[str]]]:
    return json.loads((CLIENT / "platform-tests.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("key", "system"), [("macos", "macos"), ("ios", "ios"), ("ios-minimum", "ios")]
)
def test_the_apple_lists_resolve_first_and_check_after_every_build(key: str, system: str) -> None:
    commands = _tests()[key]
    assert commands[0] == [*SCRIPT, "resolve", system]
    unchanged = commands.index([*SCRIPT, "unchanged", system])
    for command in commands[unchanged + 1 :]:
        assert any(part in command for part in READ_ONLY), command


@pytest.mark.parametrize("system", ["ios", "macos"])
def test_the_package_resolved_pins_every_remote_package_by_revision(system: str) -> None:
    lock = CLIENT / system / "Runner.xcworkspace" / "xcshareddata" / "swiftpm" / "Package.resolved"
    pins = json.loads(lock.read_text(encoding="utf-8"))["pins"]
    assert {p["identity"] for p in pins} >= {"sentry-cocoa", "cocoaasyncsocket"}
    for pin in pins:
        assert pin["kind"] == "remoteSourceControl", pin
        assert len(pin["state"].get("revision", "")) == 40, pin
        assert pin["state"].get("version"), f"{pin['identity']} is pinned to a branch"


def test_the_script_resolves_without_automatic_resolution() -> None:
    script = (CLIENT / "tool" / "swiftpm_locked.sh").read_text(encoding="utf-8")
    assert "xcodebuild -resolvePackageDependencies -disableAutomaticPackageResolution" in script
    audit = (CLIENT / "tool" / "run_ios_a11y_audit.sh").read_text(encoding="utf-8")
    assert "-disableAutomaticPackageResolution" in audit
