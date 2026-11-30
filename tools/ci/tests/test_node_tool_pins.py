# SPDX-License-Identifier: Apache-2.0
"""The shared Node tools have one version across the npm packages (finding deps-13, issue #754).

The pattern of plugins/jira-app/tests/test_project.py for Python, for the four npm packages of the
repository: a package named in more than one `package.json` (dependencies and dev dependencies)
has the same exact pin in each, and the packages of the typescript-eslint project
(`typescript-eslint` and `@typescript-eslint/*`) share one version, because they are released
together. A drift that waits for a ruling stays only in `KNOWN_DRIFT`, with its reason; the test
fails as soon as the drift is gone, so the entry is removed in the change that aligns the pins.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

MANIFESTS = (
    "sdk/typescript/package.json",
    "plugins/github-app/package.json",
    "plugins/grafana-bothy-live/package.json",
    "tools/node/package.json",
)
"""The npm packages whose tool pins are held equal."""

FAMILIES = {"typescript-eslint": re.compile(r"^(typescript-eslint|@typescript-eslint/.+)$")}
"""Packages released together under one version, by family name."""

KNOWN_DRIFT = {
    "typescript-eslint": (
        "Ruling M2-23/11: typescript-eslint from 8.56.1 depends on minimatch 10, licensed "
        "BlueOak-1.0.0, which the license gate of sdk/typescript and plugins/github-app does not "
        "allow; plugins/grafana-bothy-live accepts it per package in its osv-scanner.toml "
        "(D-M7-25-5). Aligning needs a ruling on that license for the SDK and the GitHub app."
    ),
}
"""Families whose drift waits for a ruling, with the reason."""

_EXACT = re.compile(r"^\d+\.\d+\.\d+$")


def _pins() -> dict[str, dict[str, str]]:
    """Map of manifest to its pins (dependencies and dev dependencies)."""
    pins: dict[str, dict[str, str]] = {}
    for manifest in MANIFESTS:
        data = json.loads((REPO / manifest).read_text(encoding="utf-8"))
        pins[manifest] = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    return pins


def _versions(pins: dict[str, dict[str, str]], match: re.Pattern[str]) -> dict[str, set[str]]:
    """Map of manifest to the versions of the packages that `match` names."""
    found: dict[str, set[str]] = {}
    for manifest, entries in pins.items():
        versions = {v for name, v in entries.items() if match.match(name)}
        if versions:
            found[manifest] = versions
    return found


def test_shared_packages_have_one_exact_version() -> None:
    pins = _pins()
    owners: dict[str, list[str]] = {}
    for manifest, entries in pins.items():
        for name in entries:
            owners.setdefault(name, []).append(manifest)
    shared = {name: places for name, places in owners.items() if len(places) > 1}
    # The tools the finding names are among the shared ones, so the check is not vacuous.
    assert {"@types/node", "prettier", "typescript", "eslint", "typescript-eslint"} <= set(shared)
    drift = []
    for name, places in sorted(shared.items()):
        versions = {pins[m][name] for m in places}
        for version in versions:
            assert _EXACT.match(version), f"{name} is not pinned exactly: {version!r}"
        if len(versions) > 1:
            drift.append(f"{name}: " + ", ".join(f"{m} {pins[m][name]}" for m in places))
    assert drift == []


def test_package_families_share_one_version() -> None:
    pins = _pins()
    drift = {}
    for family, match in FAMILIES.items():
        found = _versions(pins, match)
        assert found, f"no manifest names a package of {family}"
        if len(set().union(*found.values())) > 1:
            drift[family] = found
    assert set(drift) == set(KNOWN_DRIFT), (
        f"drift {sorted(drift)} against the recorded drift {sorted(KNOWN_DRIFT)}: align the pins, "
        "or remove an entry of KNOWN_DRIFT whose drift is gone"
    )
