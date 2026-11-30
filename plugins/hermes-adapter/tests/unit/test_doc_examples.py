# SPDX-License-Identifier: Apache-2.0
"""Every example in a docstring of the adapter runs (doctest).

The list of modules is not kept by hand: every module of ``bothy_hermes_adapter`` whose source
holds a line starting with ``>>>`` is a case, so an outdated example in a new module fails here
as well. A module may be left out only in `EXCLUDED`, with its reason.
"""

from __future__ import annotations

import doctest
import importlib
import re
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "bothy_hermes_adapter"
_EXAMPLE = re.compile(r"^\s*>>> ", re.MULTILINE)

EXCLUDED: dict[str, str] = {}
"""Modules whose examples do not run here, by dotted name, each with the reason."""


def _modules_with_examples() -> list[str]:
    names: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if not _EXAMPLE.search(path.read_text(encoding="utf-8")):
            continue
        rel = path.relative_to(PACKAGE.parent).with_suffix("")
        parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
        names.append(".".join(parts))
    return names


MODULES = _modules_with_examples()


def test_the_discovery_finds_the_modules() -> None:
    assert MODULES
    assert set(EXCLUDED) <= set(MODULES), "an exclusion names a module without examples"


@pytest.mark.parametrize("name", [m for m in MODULES if m not in EXCLUDED])
def test_doc_examples_run(name: str) -> None:
    module = importlib.import_module(name)
    result = doctest.testmod(module, optionflags=doctest.ELLIPSIS)
    assert result.attempted > 0, f"{name} has a '>>>' line but doctest found no example"
    assert result.failed == 0
