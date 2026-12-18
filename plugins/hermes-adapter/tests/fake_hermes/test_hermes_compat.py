# SPDX-License-Identifier: Apache-2.0
"""``ops/hermes-compat`` against the pinned Hermes (D-HERMES-FAST-UPDATE-1 and 2).

The operator's command, with the pinned installation's Python and its read-only checkout as the
canary: every declared Hermes internal resolves under its current name, every stub signature
matches, the platform imports, and nothing is written into the checkout (its write bits are off,
so a write would fail the run).
"""

from __future__ import annotations

import json
import subprocess

import pytest
from fake_hermes_kit import COMPONENT, HermesWorld

from bothy_hermes_adapter.hermes_internals import TESTED_HERMES_VERSIONS


def test_compat_check_passes_against_the_pin(
    world: HermesWorld, pytestconfig: pytest.Config
) -> None:
    out = world.root / "handoff" / "bothy.json"
    result = subprocess.run(
        [
            str(COMPONENT / "ops" / "hermes-compat"),
            "--canary",
            str(world.install.checkout),
            "--python",
            str(world.python),
            "--out",
            str(out),
            "--no-suite",  # this test runs inside that suite
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["result"] == "passt", report
    assert report["broken"] == []
    pinned = pytestconfig.getoption("--hermes-version") == "pin" and not pytestconfig.getoption(
        "--hermes-canary"
    )
    if pinned:  # a newer Hermes may add keywords (stub drift) or rename (fallbacks)
        assert report["stub_drift"] == []
        assert report["fallbacks_used"] == {}
    assert report["tested_versions"] == list(TESTED_HERMES_VERSIONS)
