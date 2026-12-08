# SPDX-License-Identifier: Apache-2.0
"""How the pin is named in spec 09 17.10 and in the rulings (D-HERMES-V1-1, D-HERMES-MAIN-3).

The pin follows the newest upstream release and names its tag. The pin file names the standing
ruling ``FOLLOW_RELEASE``, a row of the Hermes decision files holds it, and the 17.10 intro
carries the sentence "Current pin: ..." with the tag, ``commit[:12]`` and ``recorded_on``, which
the daily workflow rewrites (``follow_release.py``).
"""

from __future__ import annotations

import re
from pathlib import Path

from follow_release import FOLLOW_RELEASE, current_pin_sentence, release_rank
from hermes_harness.pin import HermesPin

REPO = Path(__file__).resolve().parents[3]
# The Hermes decision files: only they may rule on the pin. The name prefix selects the component
# plugins in tools/ci/components.py, so a pull request that changes one runs these tests.
RULING_FILES = "docs/decisions.d/HERMES-"


def ruling_rows() -> dict[str, str]:
    """Every ruling table row of the Hermes decision files, by its ID."""
    files = sorted(REPO.glob(RULING_FILES + "*.md"))
    rows: dict[str, str] = {}
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"\| (D-[A-Z0-9-]+-[0-9]+) \|", line)
            if match:
                rows[match.group(1)] = line
    return rows


def pin_reference_problems(
    pin: HermesPin, pin_text: str, intro: str, rows: dict[str, str]
) -> list[str]:
    """What the 17.10 intro, the pin file and the rulings miss for ``pin``; empty when none."""
    problems = []
    if pin.tag is None or release_rank(pin.tag) is None:
        problems.append(f"the pin follows the newest upstream release ({FOLLOW_RELEASE}) by tag")
    sentence = current_pin_sentence(pin.tag or "", pin.commit, pin.recorded_on)
    if sentence not in intro.splitlines():
        problems.append(f"17.10 intro lacks the line {sentence!r}")
    if FOLLOW_RELEASE not in pin_text:
        problems.append(f"the pin file does not name {FOLLOW_RELEASE}")
    if FOLLOW_RELEASE not in rows:
        problems.append(f"no Hermes decision file holds the ruling {FOLLOW_RELEASE}")
    return problems
