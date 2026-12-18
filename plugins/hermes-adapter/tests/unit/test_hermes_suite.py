# SPDX-License-Identifier: Apache-2.0
"""The suite step of ``hermes-compat`` (``ops/hermes_suite.py``, D-HERMES-FAST-UPDATE-9).

Its verdict from the test results, without running the suite: the run itself is proven by the
run against a Hermes release before an update.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

COMPONENT = Path(__file__).resolve().parents[2]

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest">
<testcase classname="tests.unit.test_a" name="test_ok"/>
<testcase classname="tests.fake_hermes.test_turns" name="test_error[x]">
<failure message="m"/></testcase>
<testcase classname="tests.unit.test_b" name="test_setup"><error message="e"/></testcase>
<testcase classname="tests.unit.test_c" name="test_skip"><skipped message="s"/></testcase>
</testsuite></testsuites>
"""


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "hermes_suite", COMPONENT / "ops" / "hermes_suite.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failed_tests_reads_failures_errors_and_skips(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT, encoding="utf-8")
    total, skipped, failed = _load().failed_tests(junit)
    assert (total, skipped) == (4, 1)
    assert failed == [
        "tests.fake_hermes.test_turns::test_error[x]",
        "tests.unit.test_b::test_setup",
    ]


@pytest.mark.parametrize(
    ("suite", "code", "result"),
    [
        ({"ran": True, "exit_code": 0, "failed": [], "tests": 3, "duration_s": 1}, 0, "passt"),
        (
            {"ran": True, "exit_code": 1, "failed": ["t::a"], "tests": 3, "duration_s": 1},
            1,
            "broken",
        ),
        ({"ran": True, "exit_code": 1, "failed": [], "tests": 0, "duration_s": 1}, 2, "error"),
        ({"ran": True, "exit_code": 4, "failed": [], "tests": 0, "duration_s": 1}, 2, "error"),
        # PYTEST_ADDOPTS=--collect-only or an empty selection: no test ran, no verdict.
        ({"ran": True, "exit_code": 0, "failed": [], "tests": 0, "duration_s": 1}, 2, "error"),
        ({"ran": False, "error": "OSError: x", "log": "l"}, 2, "error"),
    ],
)
def test_the_suite_sets_the_verdict_of_the_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    suite: dict[str, Any],
    code: int,
    result: str,
) -> None:
    module = _load()
    out = tmp_path / "bothy.json"
    pending = {"result": "error", "error": "pending", "symbol_check": "passt", "broken": []}
    out.write_text(json.dumps(pending), encoding="utf-8")
    monkeypatch.setattr(module, "_dirty", lambda canary: False)
    monkeypatch.setattr(module, "run_suite", lambda canary, python, log: {**suite, "log": str(log)})
    assert module.main(["--canary", str(tmp_path), "--python", "py", "--out", str(out)]) == code
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["result"] == result
    assert report["suite"]["log"] == str(tmp_path / "bothy.json.suite.log")
    assert ("error" in report) is (result == "error")
