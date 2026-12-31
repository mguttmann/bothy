# SPDX-License-Identifier: Apache-2.0
"""The steps a workflow job runs, with its local composite actions expanded in place.

The make jobs of ci.yml install their toolchains through the local composite action
`.github/actions/toolchain` (plan row V3-82, docs/decisions.d/V3-CI-MANIFESTS.md). The guard
tests that check a job's toolchain (versions, conditions, order) read the steps through
`job_steps`, so they hold the steps that really run, wherever they are written.

A step `uses: ./.github/actions/<name>` is replaced by the steps of
`.github/actions/<name>/action.yml`. An inner step whose `if` starts with
`inputs.<input> == 'true' &&` runs only when the job passes "true" for that input (or the
input's default is "true"); the expansion drops it otherwise and keeps the rest of the
condition, the part the runner evaluates on the job.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import check_runners

LOCAL_ACTION = "./.github/actions/"
_INPUT_GUARD = re.compile(r"^inputs\.([A-Za-z0-9_-]+) == 'true'(?: && (.*))?$", re.DOTALL)


def load_action(repo: Path, uses: str) -> dict[str, Any]:
    """Return the parsed metadata of the local action `uses` (`./.github/actions/<name>`)."""
    path = repo / uses.removeprefix("./") / "action.yml"
    data = check_runners.load_yaml(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("runs", {}).get("using") != "composite":
        raise ValueError(f"{path}: not a composite action")
    return data


def _inputs(action: dict[str, Any], given: dict[str, Any] | None) -> dict[str, str]:
    values = {name: str(spec.get("default", "")) for name, spec in action["inputs"].items()}
    for name, value in (given or {}).items():
        if name not in values:
            raise ValueError(f"unknown input {name!r} of the action")
        values[name] = str(value).lower() if isinstance(value, bool) else str(value)
    return values


def expand(repo: Path, step: dict[str, Any]) -> list[dict[str, Any]]:
    """Return `step`, or the steps of its local composite action with the inputs applied."""
    uses = str(step.get("uses", ""))
    if not uses.startswith(LOCAL_ACTION):
        return [step]
    action = load_action(repo, uses)
    values = _inputs(action, step.get("with"))
    out: list[dict[str, Any]] = []
    for inner in action["runs"]["steps"]:
        condition = inner.get("if")
        match = _INPUT_GUARD.match(str(condition)) if condition is not None else None
        if match:
            # An input set by an expression (a matrix part) may be true, so its steps stay.
            if values[match.group(1)] != "true" and not values[match.group(1)].startswith("${{"):
                continue
            kept = {k: v for k, v in inner.items() if k != "if"}
            if match.group(2):
                kept["if"] = match.group(2)
            out.append(kept)
            continue
        out.append(inner)
    return out


def job_steps(repo: Path, job: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the steps of `job` with every local composite action expanded."""
    return [s for step in job.get("steps", []) for s in expand(repo, step)]
