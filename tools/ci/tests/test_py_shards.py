# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/ci/py_shards.py: the shards of a Python project's tests and their merge."""

from __future__ import annotations

import json
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import py_shards
import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
ADAPTER = "plugins/hermes-adapter"
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"


def _shards_in_ci() -> int:
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    shards = jobs["test-hermes-adapter"]["strategy"]["matrix"]["shard"]
    assert shards == list(range(1, len(shards) + 1))
    return len(shards)


def _project(root: Path, *files: str) -> Path:
    for name in files:
        path = root / "plugins" / "demo" / "tests" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("def test_x(): pass\n", encoding="utf-8")
    return root


# --- the split ---------------------------------------------------------------------------------


def test_every_test_file_of_the_adapter_is_in_exactly_one_shard() -> None:
    total = _shards_in_ci()
    shards = [py_shards.shard_files(REPO, ADAPTER, i, total) for i in range(1, total + 1)]
    assert all(shards)
    ran = [f for shard in shards for f in shard]
    # Counted without the tool: every file pytest collects by its name.
    names = subprocess.run(  # nosec B603 B607 - fixed arguments
        ["find", "tests", "-name", "test_*.py", "-o", "-name", "*_test.py"],
        cwd=REPO / ADAPTER,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert sorted(ran) == sorted(names)
    assert len(ran) == len(set(ran))


def test_the_adapter_collects_its_tests_as_the_tool_lists_them() -> None:
    # The tool lists the files of tests/ with pytest's default names.
    config = tomllib.loads((REPO / ADAPTER / "pyproject.toml").read_text(encoding="utf-8"))
    options = config["tool"]["pytest"]["ini_options"]
    assert options["testpaths"] == ["tests"]
    assert "python_files" not in options


def test_a_new_test_file_is_in_a_shard_without_a_list(tmp_path: Path) -> None:
    root = _project(tmp_path, "test_a.py", "unit/test_b.py", "unit/helper.py")

    def split() -> list[str]:
        return sorted(f for i in (1, 2) for f in py_shards.shard_files(root, "plugins/demo", i, 2))

    assert split() == ["tests/test_a.py", "tests/unit/test_b.py"]
    _project(tmp_path, "unit/test_new.py", "unit/more_test.py")
    assert split() == [
        "tests/test_a.py",
        "tests/unit/more_test.py",
        "tests/unit/test_b.py",
        "tests/unit/test_new.py",
    ]


def test_a_shard_keeps_the_order_of_the_whole_run() -> None:
    # test_zz_integrity.py comes after the other files of its directory.
    total = _shards_in_ci()
    for i in range(1, total + 1):
        files = py_shards.shard_files(REPO, ADAPTER, i, total)
        assert files == sorted(files)


def test_the_shards_are_balanced_by_the_measured_durations() -> None:
    timings = json.loads(py_shards.TIMINGS.read_text(encoding="utf-8"))
    total = _shards_in_ci()
    loads = [
        sum(
            timings.get(f"{ADAPTER}/{f}", 0) for f in py_shards.shard_files(REPO, ADAPTER, i, total)
        )
        for i in range(1, total + 1)
    ]
    assert max(loads) < 1.2 * min(loads), loads


def test_the_timings_name_existing_files() -> None:
    timings = json.loads(py_shards.TIMINGS.read_text(encoding="utf-8"))
    assert [f for f in timings if not (REPO / f).is_file()] == []


def test_timings_reads_the_reports_of_the_shards(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        '<testsuites><testsuite><testcase classname="tests.unit.test_b" name="x" time="1.5"/>'
        '<testcase classname="tests.unit.test_b.TestC" name="y" time="2"/>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    root = _project(tmp_path, "test_a.py", "unit/test_b.py")
    args = ["timings", "--root", str(root), "--project", "plugins/demo", str(report)]
    assert py_shards.main(args) == 0
    assert json.loads(capsys.readouterr().out) == {"plugins/demo/tests/unit/test_b.py": 3.5}


# --- a shard and the merge, with a real pytest and coverage -------------------------------------

PYPROJECT = """\
[project]
name = "demo"
version = "0.0.0"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]

[tool.coverage.run]
branch = true
parallel = true
source = ["src"]

[tool.coverage.report]
fail_under = {fail_under}
"""
MODULE = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"


@pytest.fixture
def demo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project whose two test files each cover half of the code, run by this Python."""
    root = tmp_path / "repo"
    project = root / "plugins" / "demo"
    (project / "src").mkdir(parents=True)
    (project / "tests").mkdir()
    (project / "src" / "mod.py").write_text(MODULE, encoding="utf-8")
    (project / "pyproject.toml").write_text(PYPROJECT.format(fail_under=100), encoding="utf-8")
    for name in "ab":
        test = f"import mod\n\n\ndef test_{name}():\n    assert mod.{name}()\n"
        (project / "tests" / f"test_{name}.py").write_text(test, encoding="utf-8")
    monkeypatch.setattr(py_shards, "UV_RUN", [])
    return root


def _run(root: Path, shard: str) -> int:
    return py_shards.main(["test", "--root", str(root), "--project", "plugins/demo", shard])


def _hand_over(root: Path, target: Path, shard: str) -> Path:
    """What the artifact of a shard does: its records in a folder of their own."""
    folder = target / f"py-shard-{shard}"
    shutil.move(str(root / py_shards.RECORDS), folder)
    (root / "plugins" / "demo" / ".coverage").unlink(missing_ok=True)
    return folder


def _merge(root: Path, source: Path) -> int:
    args = ["merge", "--root", str(root), "--project", "plugins/demo", "--from", str(source)]
    return py_shards.main(args)


def test_the_merged_coverage_of_the_shards_is_the_whole_one(demo: Path, tmp_path: Path) -> None:
    shards = tmp_path / "shards"
    for i in (1, 2):
        # Half of the coverage: the threshold is not the shard's to check.
        assert _run(demo, f"{i}/2") == 0
        _hand_over(demo, shards, str(i))
    assert _merge(demo, shards) == 0
    report = (demo / "plugins" / "demo" / "coverage.xml").read_text(encoding="utf-8")
    assert 'line-rate="1"' in report


def test_the_threshold_holds_for_the_merged_coverage(demo: Path, tmp_path: Path) -> None:
    (demo / "plugins/demo/src/mod.py").write_text(
        MODULE + "\n\ndef c():\n    return 3\n", encoding="utf-8"
    )
    for i in (1, 2):
        assert _run(demo, f"{i}/2") == 0
        _hand_over(demo, tmp_path / "shards", str(i))
    assert _merge(demo, tmp_path / "shards") != 0


def test_a_failed_test_fails_its_shard(demo: Path) -> None:
    (demo / "plugins/demo/tests/test_a.py").write_text("def test_a(): assert 0\n", encoding="utf-8")
    assert sorted([_run(demo, "1/2"), _run(demo, "2/2")]) == [0, 1]


def test_the_merge_needs_every_shard_and_every_file_once(
    demo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    shards = tmp_path / "shards"
    assert _merge(demo, shards) == 1
    assert "no shard" in capsys.readouterr().err
    assert _run(demo, "1/2") == 0
    first = _hand_over(demo, shards, "1")
    assert _merge(demo, shards) == 1
    assert "ran shards [1]" in capsys.readouterr().err
    assert _run(demo, "2/2") == 0
    second = _hand_over(demo, shards, "2")
    # A file no shard ran.
    _project(demo, "test_new.py")
    assert _merge(demo, shards) == 1
    assert "tests/test_new.py: in 0 shards" in capsys.readouterr().err
    (demo / "plugins/demo/tests/test_new.py").unlink()
    # A file two shards ran.
    [one] = first.rglob(py_shards.RECORD)
    [two] = second.rglob(py_shards.RECORD)
    record = json.loads(two.read_text(encoding="utf-8"))
    record["files"] += json.loads(one.read_text(encoding="utf-8"))["files"]
    two.write_text(json.dumps(record), encoding="utf-8")
    assert _merge(demo, shards) == 1
    assert "in 2 shards" in capsys.readouterr().err


def test_a_wrong_shard_fails(demo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for spec in ("0/2", "3/2", "x"):
        assert _run(demo, spec) == 1
        assert "shard" in capsys.readouterr().err


def test_more_shards_than_files_fail(demo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # pytest without a file would run every test.
    assert _run(demo, "3/3") == 1
    assert "no test file" in capsys.readouterr().err


# --- make test ---------------------------------------------------------------------------------


def _make(*args: str) -> str:
    make = shutil.which("make")
    assert make
    command: list[Any] = [make, "-n", "--no-print-directory", "test", "COMPONENTS=plugins", *args]
    return subprocess.run(  # nosec B603 - a dry run of the repository's own Makefile
        command, cwd=REPO, capture_output=True, text=True, check=True
    ).stdout


def test_make_test_runs_every_project_whole_and_a_shard_on_request() -> None:
    whole = "uv run --locked pytest --cov --cov-report=xml:coverage.xml)"
    out = _make("AREAS=none")
    assert whole in out
    assert "py_shards.py" not in out
    assert ADAPTER in out
    assert "plugins/claude-code-runner" in out
    one = _make("AREAS=none", f"PY_PROJECTS={ADAPTER}", "PY_TEST_SHARD=1/3")
    assert whole not in one
    assert f"for p in {ADAPTER};" in one
    assert "tools/ci/py_shards.py test --project $p 1/3 || exit 1" in one


def test_make_test_leaves_out_only_the_projects_of_skip_projects() -> None:
    def projects(out: str) -> set[str]:
        [line] = [ln for ln in out.splitlines() if "--cov-report=xml:coverage.xml)" in ln]
        return set(line.split("for p in ")[1].split(";")[0].split())

    every = projects(_make("AREAS=none"))
    assert {ADAPTER, "sdk/python"} < every
    assert projects(_make("AREAS=none", f"SKIP_PROJECTS={ADAPTER}")) == every - {ADAPTER}
