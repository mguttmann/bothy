# SPDX-License-Identifier: Apache-2.0
"""The defaults of the code are those of the chapter table (28-cloud-agents.md section 12)."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from bothy_cloud_service.config import Limits
from bothy_cloud_service.process import OUTPUT_MAX
from bothy_cloud_service.settings import SILENCE, ClientSettings
from bothy_cloud_service.workrepo import WorkRepoSettings

CHAPTER = Path(__file__).resolve().parents[3] / "docs" / "spec" / "28-cloud-agents.md"


def test_defaults_are_those_of_the_chapter() -> None:
    row = r"^\| `cloud\.(\w+)` \| Cloud service \| `(\d+)s?` \|"
    table = re.findall(row, CHAPTER.read_text(encoding="utf-8"), re.MULTILINE)
    parts = (ClientSettings, Limits, WorkRepoSettings)
    fields = [f for part in parts for f in dataclasses.fields(part)]
    # The other defaults are a program path and an absent key, no named values.
    code = {f.name: f.default for f in fields if isinstance(f.default, int | float)}
    code |= {f"{kind}_silence": limit for kind, limit in dataclasses.asdict(SILENCE).items()}
    assert {name: float(value) for name, value in table} == code


def test_the_list_of_all_paths_stays_below_the_stated_size() -> None:
    fields = {f.name: f.default for f in dataclasses.fields(WorkRepoSettings)}
    paths = fields["result_max_path_bytes"]
    # `ls-tree`: mode, type, object, tab, NUL; `diff-tree`: two modes and objects, status, NULs.
    listed = paths + 56 * fields["result_max_entries"]
    changed = paths + 100 * fields["result_max_changes"]
    assert max(listed, changed) < 90_000_000 < OUTPUT_MAX
    assert "stays below **90 MB**" in CHAPTER.read_text(encoding="utf-8")
