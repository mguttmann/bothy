# SPDX-License-Identifier: Apache-2.0
"""``tools/hermes-compat`` against fake Hermes checkouts (D-HERMES-FAST-UPDATE-1; the pin: fake_hermes).

The command is run as the operator runs it, with this test's interpreter as ``--python``: a
checkout that lacks Hermes internals is reported broken (exit 1) with module, name, reason and
the public flag from the checkout's own plugin API list; usage and environment errors exit 2;
the checkout is never written to.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

COMPONENT = Path(__file__).resolve().parents[2]
COMMAND = COMPONENT / "tools" / "hermes-compat"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "hermes_compat", COMPONENT / "tools" / "hermes_compat.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _canary(root: Path) -> Path:
    """A Hermes checkout with ``hermes_cli`` and ``gateway.config``, nothing else."""
    canary = root / "hermes"
    (canary / "hermes_cli" / "data").mkdir(parents=True)
    (canary / "hermes_cli" / "__init__.py").write_text('__version__ = "1.0.6"\n', encoding="utf-8")
    (canary / "hermes_cli" / "data" / "plugin_api.json").write_text(
        json.dumps({"groups": [{"entries": ["gateway.config"]}]}), encoding="utf-8"
    )
    (canary / "gateway").mkdir()
    (canary / "gateway" / "__init__.py").write_text("", encoding="utf-8")
    (canary / "gateway" / "config.py").write_text("PlatformConfig = object\n", encoding="utf-8")
    return canary


def _snapshot(root: Path) -> dict[str, float]:
    return {str(p): p.stat().st_mtime for p in sorted(root.rglob("*"))}


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(COMMAND), *args], capture_output=True, text=True, check=False, timeout=120
    )


def test_a_checkout_without_internals_is_broken_with_the_list(tmp_path: Path) -> None:
    canary = _canary(tmp_path)
    before = _snapshot(canary)
    out = tmp_path / "handoff" / "v9" / "bothy.json"
    result = _run("--canary", str(canary), "--python", sys.executable, "--out", str(out))
    assert result.returncode == 1, result.stdout + result.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["result"] == "broken"
    assert report["adapter_path"] == str(COMPONENT.parents[1])
    assert report["adapter_commit"]
    assert report["hermes_version"] == "1.0.6"
    assert report["version_tested"] is True
    broken = {(b["module"], b["name"]): b for b in report["broken"]}
    assert ("gateway.config", "PlatformConfig") not in broken
    platform = broken[("gateway.config", "Platform")]
    assert platform["public"] is True
    assert platform["reason"].startswith("required; not found as gateway.config:Platform")
    assert broken[("hermes_cli.config", "save_config")]["public"] is False
    assert "gateway.config:Platform" in result.stdout
    assert _snapshot(canary) == before  # nothing written into the checkout


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--canary", "/nonexistent", "--python", sys.executable, "--out", "x.json"],
        ["--canary", ".", "--python", "/nonexistent/python", "--out", "x.json"],
        ["--canary", ".", "--python", sys.executable],
        ["--bogus"],
    ],
)
def test_usage_errors_exit_2(args: list[str]) -> None:
    assert _run(*args).returncode == 2


def test_a_directory_that_is_no_checkout_is_an_error(tmp_path: Path) -> None:
    out = tmp_path / "bothy.json"
    result = _run("--canary", str(tmp_path), "--python", sys.executable, "--out", str(out))
    assert result.returncode == 2
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["result"] == "error"
    assert "no Hermes checkout" in report["error"]


def test_additive_signature_changes_do_not_break() -> None:
    compat = _load()
    stub = {"params": ["self", "text"], "kwonly": ["_a"], "varkw": False, "async": False}

    def real(params: list[str], kwonly: list[str], optional: list[str]) -> dict[str, object]:
        return {**stub, "params": params, "kwonly": kwonly, "optional": optional}

    # v1.0.7 added the keyword-only `_goal_round` (with a default) to MessageEvent.
    assert compat.additive(stub, real(["self", "text"], ["_g", "_a"], ["_g"]))
    assert compat.additive(stub, real(["self", "text", "x"], ["_a"], ["x"]))
    assert not compat.additive(stub, real(["self", "text", "x"], ["_a"], []))  # no default
    assert not compat.additive(stub, real(["self", "x", "text"], ["_a"], ["x"]))  # moved
    assert not compat.additive(stub, real(["self", "text"], [], []))  # removed
    assert not compat.additive(stub, {**real(["self", "text"], ["_a"], []), "async": True})
