# SPDX-License-Identifier: Apache-2.0
"""infra/compose/lib.sh, the functions smoke.sh, e2e.sh and demo.sh share (issue #739).

The default image comes from `make print-image`, not from parsing the Makefile; every script sources
the library and defines none of its functions again, so a fix lands in one place.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
COMPOSE_DIR = REPO / "infra" / "compose"
LIB = COMPOSE_DIR / "lib.sh"
SCRIPTS = ["smoke.sh", "e2e.sh", "demo.sh"]
_FUNCTION = re.compile(r"^([a-z_]+)\(\) \{", re.MULTILINE)
# make must not inherit the flags of an outer `make test`.
_DROPPED = {"MAKEFLAGS", "MAKELEVEL", "MFLAGS", "IMAGE_NAME", "IMAGE_TAG"}


def _env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in _DROPPED}


def test_default_image_is_what_make_prints() -> None:
    made = subprocess.run(
        ["make", "-s", "--no-print-directory", "print-image"],
        cwd=REPO,
        env=_env(),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    version = (REPO / "services" / "server" / "VERSION").read_text(encoding="utf-8").strip()
    assert made == f"bothy-server:{version}-local"
    sourced = subprocess.run(
        [
            "bash",
            "-c",
            'lib_name=t root="$1"; . "$1/infra/compose/lib.sh"; default_image',
            "-",
            str(REPO),
        ],
        env=_env(),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert sourced.strip() == made


def test_default_image_follows_a_changed_tag() -> None:
    """The tag `make image IMAGE_TAG=...` would write is the one the scripts look for."""
    out = subprocess.run(
        [
            "bash",
            "-c",
            'lib_name=t root="$1"; . "$1/infra/compose/lib.sh"; default_image',
            "-",
            str(REPO),
        ],
        env={**_env(), "IMAGE_TAG": "x-local"},
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert out.strip() == "bothy-server:x-local"


@pytest.mark.parametrize("script", SCRIPTS)
def test_script_sources_the_library_and_redefines_none_of_it(script: str) -> None:
    text = (COMPOSE_DIR / script).read_text(encoding="utf-8")
    shared = set(_FUNCTION.findall(LIB.read_text(encoding="utf-8")))
    assert {"say", "default_image", "version_ge", "remove_tmp", "leftovers"} <= shared
    assert '. "$here/lib.sh"' in text
    assert re.search(rf"^lib_name={script.removesuffix('.sh')}$", text, re.MULTILINE)
    assert not shared & set(_FUNCTION.findall(text))
    assert "IMAGE_NAME ?=" not in text


@pytest.mark.parametrize(
    ("a", "b", "ge"),
    [
        ("26.0.0", "26.0.0", True),
        ("v2.26.0-desktop.1", "2.26.0", True),
        ("25.0.5", "26.0.0", False),
    ],
)
def test_version_ge(a: str, b: str, ge: bool) -> None:
    rc = subprocess.run(
        ["bash", "-c", '. "$1"; version_ge "$2" "$3"', "-", str(LIB), a, b], check=False
    ).returncode
    assert (rc == 0) is ge
