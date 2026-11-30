# SPDX-License-Identifier: Apache-2.0
"""Every example in a docstring of the hand-written SDK runs (doctest).

The list of modules is not kept by hand: every module of ``bothy_sdk`` outside the generated
core whose source holds ``>>>`` is a case, so an outdated example in a new module fails here as
well (audit finding comments-9). A module may be left out only in `EXCLUDED`, with its reason.
"""

from __future__ import annotations

import doctest
import importlib
from pathlib import Path

import pytest

import bothy_sdk

SRC = Path(bothy_sdk.__file__).resolve().parent

EXCLUDED: dict[str, str] = {}
"""Modules whose examples do not run here, by dotted name, each with the reason."""


def _modules_with_examples() -> list[str]:
    names: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC.parent).with_suffix("")
        if "generated" in rel.parts or ">>>" not in path.read_text(encoding="utf-8"):
            continue
        parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
        names.append(".".join(parts))
    return names


MODULES = _modules_with_examples()


def test_the_discovery_finds_the_modules() -> None:
    assert {"bothy_sdk", "bothy_sdk.tolerance", "bothy_sdk.webhooks"} <= set(MODULES)
    assert set(EXCLUDED) <= set(MODULES), "an exclusion names a module without examples"


@pytest.mark.parametrize("name", [m for m in MODULES if m not in EXCLUDED])
def test_doc_examples_run(name: str) -> None:
    module = importlib.import_module(name)
    result = doctest.testmod(module, optionflags=doctest.ELLIPSIS)
    assert result.attempted > 0, f"{name} holds '>>>' but doctest found no example"
    assert result.failed == 0
