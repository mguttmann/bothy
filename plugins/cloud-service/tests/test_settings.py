# SPDX-License-Identifier: Apache-2.0
"""The defaults of the code are those of the chapter table (28-cloud-agents.md section 12)."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from bothy_cloud_service.settings import ClientSettings
from bothy_cloud_service.workrepo import WorkRepoSettings

CHAPTER = Path(__file__).resolve().parents[3] / "docs" / "spec" / "28-cloud-agents.md"


def test_defaults_are_those_of_the_chapter() -> None:
    row = r"^\| `cloud\.(\w+)` \| Cloud service \| `(\d+)s?` \|"
    table = re.findall(row, CHAPTER.read_text(encoding="utf-8"), re.MULTILINE)
    fields = (*dataclasses.fields(ClientSettings), *dataclasses.fields(WorkRepoSettings))
    # The other defaults are a program path and an absent key, no named values.
    code = {f.name: f.default for f in fields if isinstance(f.default, int | float)}
    assert {name: float(value) for name, value in table} == code
