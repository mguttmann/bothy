# SPDX-License-Identifier: Apache-2.0
"""The parts of the job apps (iOS) run every iOS entry (CI-APPS-SPLIT/3).

ci.yml runs `apps_platform.py --system ios --part <part>` once per part of its matrix. The checks
read the real `platform-tests.json` files and the real workflow, so an entry that no part runs, one
that two parts run and a part without a job fail here. That each integration test file has an entry
is held by test_integration_tests_run.py.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import apps_platform
import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
Commands = list[list[str]]


def _ios_entries() -> dict[str, Commands]:
    entries = {
        file.parent.relative_to(REPO).as_posix(): apps_platform.load(file).get("ios", [])
        for file in apps_platform._members(REPO)
    }
    return {member: commands for member, commands in entries.items() if commands}


def _job() -> dict[str, Any]:
    text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = yaml.safe_load(text)["jobs"]["apps-ios"]
    assert isinstance(job, dict)
    return job


def _parts() -> list[str]:
    parts = _job()["strategy"]["matrix"]["part"]
    assert isinstance(parts, list)
    return parts


def problems(entries: dict[str, Commands], parts: list[str]) -> list[str]:
    """What the jobs of `parts` do not run exactly once of `entries` (member -> commands)."""
    found = []
    for member, commands in entries.items():
        count = Counter(
            tuple(c) for part in parts for c in apps_platform.part_commands(commands, part)
        )
        for command in commands:
            wanted = len(parts) if tuple(command) in apps_platform.EVERY_PART else 1
            if count[tuple(command)] != wanted:
                found.append(f"{member}: {' '.join(command)}: in {count[tuple(command)]} parts")
    return found


def test_the_parts_run_every_ios_entry_once() -> None:
    entries = _ios_entries()
    assert {"apps/client", "packages/device_key"} <= set(entries), "the scan finds the entries"
    assert problems(entries, _parts()) == []


def test_the_job_runs_every_part_at_the_same_time() -> None:
    job = _job()
    assert sorted(_parts()) == sorted([apps_platform.OTHERS, *apps_platform.IOS_PARTS])
    assert job["name"] == "apps (iOS, ${{ matrix.part }})"
    assert job["strategy"]["fail-fast"] is False
    [step] = [s for s in job["steps"] if "apps_platform.py" in str(s.get("run"))]
    assert step["env"]["PART"] == "${{ matrix.part }}"


def test_every_command_a_part_names_is_an_entry() -> None:
    # A renamed script would leave its part empty and move to `others` unseen.
    entries = {tuple(c) for commands in _ios_entries().values() for c in commands}
    named = {c for own in apps_platform.IOS_PARTS.values() for c in own}
    assert named | set(apps_platform.EVERY_PART) <= entries


def test_each_part_checks_the_swift_package_lock_around_its_builds() -> None:
    commands = _ios_entries()["apps/client"]
    for part in _parts():
        own = [tuple(c) for c in apps_platform.part_commands(commands, part)]
        assert (own[0], own[-1]) == apps_platform.EVERY_PART, part
        assert len(own) > 2, part


def test_the_check_of_the_extensions_follows_the_build_it_reads() -> None:
    # check_extension_links.py reads the app that the phone suite built, so both are in one part.
    commands = apps_platform.part_commands(_ios_entries()["apps/client"], apps_platform.OTHERS)
    text = [" ".join(c) for c in commands]
    [suite] = [i for i, c in enumerate(text) if "run_ios_integration_tests.sh" in c]
    [links] = [i for i, c in enumerate(text) if "check_extension_links.py" in c]
    assert suite < links


def test_a_new_entry_runs_without_a_change_of_the_parts() -> None:
    entries = {"apps/client": [["sh", "tool/new.sh"], *_ios_entries()["apps/client"]]}
    assert problems(entries, _parts()) == []
    assert ["sh", "tool/new.sh"] in apps_platform.part_commands(
        entries["apps/client"], apps_platform.OTHERS
    )


def test_an_entry_without_a_part_is_reported() -> None:
    entries = {"packages/a": [["sh", "tool/new.sh"]]}
    assert problems(entries, ["share"]) == ["packages/a: sh tool/new.sh: in 0 parts"]


def test_a_part_runs_its_commands_and_no_part_runs_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    member = tmp_path / "apps" / "client"
    member.mkdir(parents=True)
    (member / "pubspec.yaml").write_text("name: x\n", encoding="utf-8")
    source = (REPO / "apps/client/platform-tests.json").read_text(encoding="utf-8")
    (member / "platform-tests.json").write_text(source, encoding="utf-8")
    ran: list[Commands] = []

    def record(_name: str, _folder: Path, system: str, commands: Commands, _root: Path) -> bool:
        if system == "ios" and commands:
            ran.append(commands)
        return True

    monkeypatch.setattr(apps_platform, "_run", record)
    monkeypatch.setattr(apps_platform, "host_system", lambda: "macos")
    base = ["--root", str(tmp_path), "--system", "ios"]
    assert apps_platform.main(base) == 0
    assert apps_platform.main([*base, "--part", "share"]) == 0
    every = _ios_entries()["apps/client"]
    assert ran == [every, apps_platform.part_commands(every, "share")]


def test_a_part_needs_the_ios_system(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        apps_platform.main(["--system", "macos", "--part", "share"])
    assert raised.value.code == 2
    assert "--part needs --system ios" in capsys.readouterr().err
