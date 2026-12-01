# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/catalog/native_copies.py, the check of the hand-kept copies in the apps.

The failure class (finding client-native-7): the server changes its histogram bounds or a
notification kind enters `NotificationKind`, and a copy in Swift, Kotlin or Dart does not
follow (`wake_ended` was missing in both native preview kind lists). The tests run over the real
repository files: the repository passes, and a changed bound or a dropped kind in each copy is
reported for that copy.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "native_copies_tool", Path(__file__).resolve().parents[1] / "native_copies.py"
)
assert _SPEC is not None
assert _SPEC.loader is not None
nc = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = nc
_SPEC.loader.exec_module(nc)

REPO = Path(__file__).resolve().parents[3]

FILES = (
    nc.OPENAPI,
    nc.GO_KINDS,
    nc.GO_BOUNDS,
    nc.SIGNALS,
    nc.DART_BOUNDS,
    nc.DART_KINDS,
    nc.SWIFT_BOUNDS,
    nc.SWIFT_KINDS,
    nc.SWIFT_PREVIEW_KINDS,
    nc.KOTLIN_BOUNDS,
    nc.KOTLIN_KINDS,
    nc.KOTLIN_BODIES,
    nc.KOTLIN_PREVIEW_KINDS,
)


def _copy_repo(tmp_path: Path) -> Path:
    for rel in FILES:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, tmp_path / rel)
    return tmp_path


def _edit(root: Path, rel: Path, old: str, new: str) -> None:
    text = (root / rel).read_text(encoding="utf-8")
    assert old in text, f"{rel} no longer holds {old!r}"
    (root / rel).write_text(text.replace(old, new, 1), encoding="utf-8")


def test_the_repository_copies_are_equal() -> None:
    assert nc.check(REPO) == []
    assert nc.main(["--root", str(REPO)]) == 0


def test_the_sources_are_read() -> None:
    found = nc.bounds(REPO)
    assert found[str(nc.GO_BOUNDS)][0] == 0.005
    assert len(set(map(tuple, found.values()))) == 1
    kinds, without_thread = nc.kinds(REPO)
    assert {"message", "wake_ended"} <= set(kinds)
    assert without_thread == {"security", "admin"}


@pytest.mark.parametrize(
    ("rel", "old", "new"),
    [
        (nc.SIGNALS, "| 0.005, 0.01, 0.025,", "| 0.005, 0.02, 0.025,"),
        (nc.DART_BOUNDS, "  7.5,\n", "  8,\n"),
        (nc.SWIFT_BOUNDS, ", 7.5, 10]", ", 10]"),
        (nc.KOTLIN_BOUNDS, ", 7.5, 10.0)", ", 7.5, 10.0, 30.0)"),
    ],
)
def test_a_changed_bound_is_reported(tmp_path: Path, rel: Path, old: str, new: str) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, rel, old, new)
    problems = nc.check(root)
    assert len(problems) == 1
    assert problems[0].startswith(f"{rel}: bounds ")


def test_a_changed_server_bound_reports_every_copy(tmp_path: Path) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, nc.GO_BOUNDS, "{0.005, 0.01,", "{0.001, 0.005, 0.01,")
    assert len(nc.check(root)) == 4


@pytest.mark.parametrize(
    ("rel", "old", "new", "name"),
    [
        (nc.GO_KINDS, ", KindWakeEnded}", "}", "kinds"),
        (nc.DART_KINDS, "  wakeEnded('wake_ended'),\n", "", "HintKind"),
        (nc.SWIFT_KINDS, ', "admin", "wake_ended"]', ', "admin"]', "PushPreview.kinds"),
        (nc.KOTLIN_KINDS, ', "admin", "wake_ended")', ', "admin")', "PushPreview.KINDS"),
        (
            nc.KOTLIN_BODIES,
            '"wake_ended" to r.getString(R.string.push_body_wake_ended),',
            "",
            "PushTexts bodies",
        ),
        (
            nc.SWIFT_PREVIEW_KINDS,
            ', "input_needed", "wake_ended"]',
            ', "input_needed"]',
            "PushPayload.previewKinds",
        ),
        (
            nc.KOTLIN_PREVIEW_KINDS,
            ', "input_needed", "wake_ended")',
            ', "input_needed")',
            "PushPayload.PREVIEW_KINDS",
        ),
    ],
)
def test_a_dropped_kind_is_reported(
    tmp_path: Path, rel: Path, old: str, new: str, name: str
) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, rel, old, new)
    assert nc.check(root) == [f"{rel} {name}: missing wake_ended"]


def test_a_preview_kind_without_a_thread_is_reported(tmp_path: Path) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, nc.KOTLIN_PREVIEW_KINDS, '"wake_ended")', '"wake_ended", "security")')
    assert nc.check(root) == [
        f"{nc.KOTLIN_PREVIEW_KINDS} PushPayload.PREVIEW_KINDS: unknown security"
    ]


def test_a_new_kind_of_the_schema_is_missing_everywhere(tmp_path: Path) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, nc.OPENAPI, "admin, wake_ended]", "admin, wake_ended, later]")
    problems = nc.check(root)
    assert len(problems) == 7
    assert all(p.endswith(": missing later") for p in problems)


def test_a_missing_list_fails_with_its_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _copy_repo(tmp_path)
    _edit(root, nc.SWIFT_BOUNDS, "bounds: [Double] = [", "limits: [Double] = [")
    assert nc.main(["--root", str(root)]) == 1
    assert f"native-copies: {nc.SWIFT_BOUNDS}: no DisplayCounters.bounds" in capsys.readouterr().err
