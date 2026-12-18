# SPDX-License-Identifier: Apache-2.0
"""``tools/hermes-compat`` against the pinned Hermes (D-HERMES-FAST-UPDATE-1, D-HERMES-FAST-UPDATE-2).

The operator's command, with the pinned installation's Python and its read-only checkout as the
canary: every declared Hermes internal resolves under its current name, every stub signature
matches, the platform imports, and nothing is written into the checkout (its write bits are off,
so a write would fail the run).
"""

from __future__ import annotations

import json
import subprocess

from fake_hermes_kit import COMPONENT, HermesWorld

from bothy_hermes_adapter.hermes_internals import TESTED_HERMES_VERSIONS


def test_compat_check_passes_against_the_pin(world: HermesWorld) -> None:
    out = world.root / "handoff" / "bothy.json"
    result = subprocess.run(
        [
            str(COMPONENT / "tools" / "hermes-compat"),
            "--canary",
            str(world.install.checkout),
            "--python",
            str(world.python),
            "--out",
            str(out),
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
    assert report["stub_drift"] == []
    assert report["fallbacks_used"] == {}
    assert report["tested_versions"] == list(TESTED_HERMES_VERSIONS)
