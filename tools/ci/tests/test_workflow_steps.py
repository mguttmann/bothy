# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/ci/workflow_steps.py: local composite actions expanded into a job's steps."""

from __future__ import annotations

from pathlib import Path

import pytest
import workflow_steps

REPO = Path(__file__).resolve().parents[3]
ACTION = """\
name: t
description: t
inputs:
  jvm:
    description: x
    default: "true"
  extra:
    description: x
    default: "false"
runs:
  using: composite
  steps:
    - uses: a/uv@0000000000000000000000000000000000000000
    - if: inputs.jvm == 'true' && hashFiles('x') != ''
      uses: a/java@0000000000000000000000000000000000000000
    - if: inputs.extra == 'true'
      shell: bash
      run: echo extra
    - shell: bash
      run: make bootstrap-ci
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".github" / "actions" / "t").mkdir(parents=True)
    (tmp_path / ".github" / "actions" / "t" / "action.yml").write_text(ACTION, encoding="utf-8")
    return tmp_path


def _job(**given: str) -> dict[str, object]:
    step: dict[str, object] = {"uses": "./.github/actions/t"}
    if given:
        step["with"] = given
    return {"steps": [{"uses": "actions/checkout@x"}, step, {"run": "make test"}]}


def test_defaults_keep_the_guarded_step_and_its_rest_condition(repo: Path) -> None:
    steps = workflow_steps.job_steps(repo, _job())
    assert [s.get("uses") or s.get("run") for s in steps] == [
        "actions/checkout@x",
        "a/uv@0000000000000000000000000000000000000000",
        "a/java@0000000000000000000000000000000000000000",
        "make bootstrap-ci",
        "make test",
    ]
    assert steps[2]["if"] == "hashFiles('x') != ''"


def test_inputs_switch_steps_on_and_off(repo: Path) -> None:
    steps = workflow_steps.job_steps(repo, _job(jvm="false", extra="true"))
    runs = [s.get("uses") or s.get("run") for s in steps]
    assert "a/java@0000000000000000000000000000000000000000" not in runs
    [extra] = [s for s in steps if s.get("run") == "echo extra"]
    assert "if" not in extra


def test_an_unknown_input_fails(repo: Path) -> None:
    with pytest.raises(ValueError, match="unknown input"):
        workflow_steps.job_steps(repo, _job(nope="true"))


def test_the_repository_toolchain_action_expands() -> None:
    steps = workflow_steps.job_steps(
        REPO, {"steps": [{"uses": "./.github/actions/toolchain", "with": {"jvm": "false"}}]}
    )
    assert steps[-1]["run"] == "make bootstrap-ci"
    assert not any(str(s.get("uses", "")).startswith("actions/setup-java@") for s in steps)
