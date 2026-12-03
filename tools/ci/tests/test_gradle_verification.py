# SPDX-License-Identifier: Apache-2.0
"""The app's Android build checks every Maven artifact by sha256 (plan row V3-83).

`apps/client/android/gradle/verification-metadata.xml` turns on Gradle's dependency
verification: an artifact whose sha256 differs from the file, or that the file does not name,
fails the build. The lock files hold the versions, this file the content; every package of the
app's lock files must therefore have a checksum here, so a lock update without new checksums
fails these tests before it fails a build. Only the Flutter engine artifacts (`io.flutter`) are
trusted without one: they follow the pinned Flutter version and its engine revision, and the
lock files ignore them for the same reason (docs/decisions.d/V3-NATIVE-LOCKS.md).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
ANDROID = REPO / "apps" / "client" / "android"
METADATA = ANDROID / "gradle" / "verification-metadata.xml"
NS = {"v": "https://schema.gradle.org/dependency-verification"}
LOCKS = ("gradle.lockfile", "gradle-firebase.lockfile", "settings-gradle.lockfile")
TRUSTED_GROUPS = {"io.flutter"}


def _root() -> ET.Element:
    # A tracked file of this repository, written by Gradle.
    return ET.parse(METADATA).getroot()  # noqa: S314  # nosec B314


def _components() -> dict[tuple[str, str, str], ET.Element]:
    return {
        (c.get("group", ""), c.get("name", ""), c.get("version", "")): c
        for c in _root().iterfind("v:components/v:component", NS)
    }


def test_verification_is_on_with_sha256() -> None:
    config = _root().find("v:configuration", NS)
    assert config is not None
    assert config.findtext("v:verify-metadata", namespaces=NS) == "true"
    components = _components()
    assert components, "the metadata names no component"
    for key, component in components.items():
        artifacts = component.findall("v:artifact", NS)
        assert artifacts, f"{key} has no artifact"
        for artifact in artifacts:
            assert artifact.find("v:sha256", NS) is not None, (
                f"{key} {artifact.get('name')} has no sha256"
            )


def test_only_the_flutter_engine_is_trusted_without_a_checksum() -> None:
    trusted = _root().findall("v:configuration/v:trusted-artifacts/v:trust", NS)
    assert {t.get("group") for t in trusted} == TRUSTED_GROUPS
    for trust in trusted:
        assert set(trust.attrib) <= {"group", "reason"}, trust.attrib


@pytest.mark.parametrize("lock", LOCKS)
def test_every_locked_package_has_a_checksum(lock: str) -> None:
    components = _components()
    missing = []
    for line in (ANDROID / lock).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "empty=")):
            continue
        group, name, version = line.split("=", 1)[0].split(":")
        if group in TRUSTED_GROUPS:
            continue
        if (group, name, version) not in components:
            missing.append(f"{group}:{name}:{version}")
    assert not missing, f"{lock}: no checksum in {METADATA.relative_to(REPO)}: {missing}"


def test_the_ci_step_resolves_both_lock_files() -> None:
    """apps/client/tool/android_locks.sh resolves the release configurations twice."""
    script = (REPO / "apps" / "client" / "tool" / "android_locks.sh").read_text(encoding="utf-8")
    lines = script.splitlines()
    runs = [i for i, line in enumerate(lines) if line.startswith("./gradlew ")]
    assert [lines[i].endswith(":app:resolveReleaseLocks") for i in runs] == [True, True]
    [fixture] = [
        i
        for i, line in enumerate(lines)
        if "fixtures/google-services.json >app/google-services.json" in line
    ]
    assert runs[0] < fixture < runs[1]
    workflow = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "run: sh apps/client/tool/android_locks.sh" in workflow


def test_the_release_lint_and_the_linux_aapt2_have_checksums() -> None:
    """Artifacts outside the locked configurations that the CI builds fetch (review of V3-83).

    A release build runs `lintVitalAnalyzeRelease`, whose lint artifacts come from a detached
    configuration that no lock file names, and the Linux CI jobs fetch the Linux `aapt2`.
    """
    names = {
        artifact.get("name", "")
        for artifact in _root().iterfind("v:components/v:component/v:artifact", NS)
    }
    assert any(n.startswith("lint-gradle-") and n.endswith(".jar") for n in names)
    assert any(n.startswith("aapt2-") and n.endswith("-linux.jar") for n in names)
