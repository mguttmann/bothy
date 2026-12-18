# SPDX-License-Identifier: Apache-2.0
"""Static rules of the package (09 17.2; Design note 1; ADR 0022)."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

from hermes_modules import HERMES_TOP_LEVEL

import bothy_hermes_adapter

PACKAGE = Path(bothy_hermes_adapter.__file__).resolve().parent
COMPONENT = PACKAGE.parents[1]
HERMES_IMPORTERS = {"platform.py", "hermes_config.py"}


def _modules() -> list[Path]:
    return sorted(PACKAGE.glob("*.py"))


def _imported_roots(tree: ast.AST) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".", 1)[0])
    return roots


def test_only_two_modules_import_hermes() -> None:
    # Only for the type checker: at run time every Hermes symbol comes through hermes_internals
    # (test_hermes_internals.py holds that and the declaration of each name).
    importers = {
        path.name
        for path in _modules()
        if _imported_roots(ast.parse(path.read_text(encoding="utf-8"))) & HERMES_TOP_LEVEL
    }
    assert importers == HERMES_IMPORTERS


def test_no_environment_access() -> None:
    offenders = []
    for path in _modules():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in ("getenv", "environ", "putenv"):
                offenders.append(f"{path.name}:{node.lineno}")
            if isinstance(node, ast.ImportFrom) and node.module == "os":
                names = {a.name for a in node.names}
                if names & {"getenv", "environ", "putenv"}:
                    offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == []


# The one exception: the MCP server of a run's computer use is a child of the gateway by design
# (27 10.6, D-CU-09-2); every other module, the installer included, starts no process.
PROCESS_STARTERS = {"computer.py"}


def test_no_module_starts_a_process() -> None:
    starters = {
        path.name
        for path in _modules()
        if "subprocess" in _imported_roots(ast.parse(path.read_text(encoding="utf-8")))
    }
    assert starters == PROCESS_STARTERS


def test_version_matches_version_file() -> None:
    version = (COMPONENT / "VERSION").read_text(encoding="utf-8").strip()
    assert bothy_hermes_adapter.__version__ == version


def test_every_module_carries_the_spdx_header() -> None:
    for path in [*_modules(), *sorted((COMPONENT / "typings").rglob("*.pyi"))]:
        first = path.read_text(encoding="utf-8").splitlines()[0]
        assert first == "# SPDX-License-Identifier: Apache-2.0", path.name


def test_one_oldest_python_everywhere() -> None:
    # The oldest Python the adapter admits is the one its checks target and the one its own
    # tests run on (.python-version: the CI's uv picks it). The Fake-Hermes tests run the
    # adapter in the Python of the pinned Hermes environment (hermes_pin.toml).
    data = tomllib.loads((COMPONENT / "pyproject.toml").read_text(encoding="utf-8"))
    oldest = data["project"]["requires-python"].removeprefix(">=")
    assert data["tool"]["ruff"]["target-version"] == "py" + oldest.replace(".", "")
    assert data["tool"]["mypy"]["python_version"] == oldest
    assert (COMPONENT / ".python-version").read_text(encoding="utf-8").strip() == oldest


def _raw_index_reads(tree: ast.AST) -> list[int]:
    """Lines that index or slice ``<x>.model.raw`` (the fake model's request bodies)."""
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "raw"
        and isinstance(node.value.value, ast.Attribute)
        and node.value.value.attr == "model"
    ]


def test_raw_index_reads_are_found() -> None:
    tree = ast.parse(
        "a = rig.model.raw[-1]\nb = rig.model.raw[1:]\nc = [x for x in rig.model.raw]\n"
    )
    assert _raw_index_reads(tree) == [1, 2]


def test_no_fake_hermes_test_reads_a_model_request_by_its_position() -> None:
    # Hermes sends requests of its own beside a turn (the session title, compression), whose
    # order against the turn depends on timing: a test that takes the last or n-th body read
    # the title request under load (FLAKE-HERMES-MEDIA). Tests pick bodies by what they are,
    # for example the ones that offer tools.
    offenders = [
        f"{path.name}:{line}"
        for path in sorted((COMPONENT / "tests").rglob("*.py"))
        for line in _raw_index_reads(ast.parse(path.read_text(encoding="utf-8")))
    ]
    assert offenders == []
