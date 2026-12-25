# SPDX-License-Identifier: Apache-2.0
"""Accepted image findings are time-limited, named and bound to one third-party image.

`make trivy-image` passes `tools/ci/trivy-ignore/<repository>.yaml` to Trivy when the scanned
image's repository has such a file (docs/quality/gates.md "Advisories", ruling
RED-RUNS-2026-12-01/3). Trivy skips an entry after its `expired_at`, so the scan fails again
and forces a new check. The test holds every entry to one advisory id, the packages it accepts
the advisory for (`purls`, without a version), a statement and an expiry date at most 92 days
ahead (MAX_AHEAD), every file to a third-party image of the Compose
stack or to the scan image bothy-postgres of images.yml, and the recipe to pass the file of the
scanned repository only, so the registry references of the release scan get none.
"""

from __future__ import annotations

import datetime
import os
import re
import subprocess
from pathlib import Path

import compose_images
import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
IGNORES = REPO / "tools" / "ci" / "trivy-ignore"
ADVISORY_ID = re.compile(
    r"^(GHSA(-[23456789cfghjmpqrvwx]{4}){3}|CVE-\d{4}-\d{4,}|GO-\d{4}-\d{4,})$"
)


def ignore_files() -> list[Path]:
    return sorted(IGNORES.rglob("*.yaml"))


# The local name images.yml gives the scanned bothy-postgres (its base image packages only).
SCAN_IMAGES = {"bothy-postgres"}


def third_party_repositories() -> set[str]:
    listed: set[str] = set()
    for name in compose_images.COMPOSE_FILES:
        listed.update(compose_images.images((REPO / name).read_text(encoding="utf-8"), name))
    return {image.rsplit(":", 1)[0] for image in listed}


# A package URL without a version, qualifiers or wildcard: Trivy then matches every version of it.
PACKAGE = re.compile(r"^pkg:(golang|apk/alpine|deb/debian)/[^@?#*\s]+$")

# How far ahead an expiry may lie: an entry must be checked again within this time.
MAX_AHEAD = datetime.timedelta(days=92)


def check_entry(where: str, entry: dict, today: datetime.date) -> None:
    """Fails unless [entry] is one advisory id with packages, a statement and a near expiry."""
    assert set(entry) == {"id", "purls", "statement", "expired_at"}, (
        f"{where}: keys {sorted(entry)}"
    )
    assert ADVISORY_ID.match(str(entry["id"])), f"{where}: id must be one advisory id"
    purls = entry["purls"]
    assert isinstance(purls, list), f"{where}: purls must be a list"
    assert purls, f"{where}: purls must name the accepted packages"
    for purl in purls:
        assert PACKAGE.match(str(purl)), f"{where}: {purl} is no package URL without a version"
    assert isinstance(entry["expired_at"], datetime.date), f"{where}: expired_at must be a date"
    statement = entry["statement"]
    assert isinstance(statement, str), f"{where}: statement must be text"
    assert statement.strip(), f"{where}: statement is missing"
    assert entry["expired_at"] <= today + MAX_AHEAD, (
        f"{where}: expired_at more than {MAX_AHEAD.days} days ahead; a maintainer checks sooner"
    )


def entries() -> list[tuple[str, dict]]:
    found = []
    for path in ignore_files():
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for entry in data.get("vulnerabilities", []):
            found.append((f"{path.relative_to(IGNORES)}:{entry.get('id', '?')}", entry))
    return found


def test_every_file_belongs_to_a_third_party_image_or_the_postgres_scan_image() -> None:
    files = ignore_files()
    assert files, "no accepted image finding is left: remove this test with the directory"
    repositories = third_party_repositories() | SCAN_IMAGES
    for path in files:
        repository = path.relative_to(IGNORES).with_suffix("").as_posix()
        assert repository in repositories, f"{repository} is no third-party image of the stack"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert set(data) == {"vulnerabilities"}, f"{path.name}: only vulnerabilities are accepted"
        assert data["vulnerabilities"], f"{path.name}: empty"


@pytest.mark.parametrize(("where", "entry"), entries(), ids=[w for w, _ in entries()])
def test_entry_is_one_advisory_with_statement_and_expiry(where: str, entry: dict) -> None:
    check_entry(where, entry, datetime.date.today())


ENTRY = {
    "id": "CVE-2026-124709",
    "purls": ["pkg:apk/alpine/libssl3"],
    "statement": "reason",
    "expired_at": datetime.date(2026, 12, 1),
}


def test_an_entry_without_a_package_is_refused() -> None:
    today = ENTRY["expired_at"]
    check_entry("ok", ENTRY, today)
    without = {key: value for key, value in ENTRY.items() if key != "purls"}
    with pytest.raises(AssertionError, match="keys"):
        check_entry("missing", without, today)
    with pytest.raises(AssertionError, match="must name the accepted packages"):
        check_entry("empty", {**ENTRY, "purls": []}, today)
    for purl in ("libssl3", "pkg:apk/alpine/libssl3@3.5.9-r0", "pkg:golang/*"):
        with pytest.raises(AssertionError, match="no package URL without a version"):
            check_entry("form", {**ENTRY, "purls": [purl]}, today)


def test_an_expiry_far_in_the_future_is_refused() -> None:
    today = datetime.date(2026, 12, 1)
    entry = {**ENTRY, "expired_at": today}
    check_entry("near", {**entry, "expired_at": today + MAX_AHEAD}, today)
    with pytest.raises(AssertionError, match="expired_at more than"):
        check_entry("far", {**entry, "expired_at": datetime.date(2099, 1, 1)}, today)


def _recipe_arguments(tmp_path: Path, image: str) -> list[str]:
    """The arguments the recipe of `make trivy-image` passes to Trivy (a fake through FETCH)."""
    log = tmp_path / "args"
    trivy = tmp_path / "trivy"
    trivy.write_text(f'#!/bin/sh\nfor a in "$@"; do echo "$a"; done > {log}\n', encoding="utf-8")
    fetch = tmp_path / "fetch"
    fetch.write_text(f"#!/bin/sh\necho {trivy}\n", encoding="utf-8")
    for exe in (trivy, fetch):
        exe.chmod(0o755)
    subprocess.run(
        ["make", "-s", "-C", str(REPO), "trivy-image", f"IMAGE={image}", f"FETCH={fetch}"],
        env=dict(os.environ),
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return log.read_text(encoding="utf-8").splitlines()


def test_the_recipe_passes_the_file_of_the_scanned_repository(tmp_path: Path) -> None:
    args = _recipe_arguments(tmp_path, "prom/prometheus:v3.17.0@sha256:" + "0" * 64)
    assert args[args.index("--ignorefile") + 1] == "tools/ci/trivy-ignore/prom/prometheus.yaml"
    assert args[-1] == "prom/prometheus:v3.17.0@sha256:" + "0" * 64


@pytest.mark.parametrize(
    "image",
    [
        "bothy-server:scan",
        "ghcr.io/example/bothy-postgres:pg18-1.2.3@sha256:" + "0" * 64,
        "ghcr.io/example/bothy-server@sha256:" + "0" * 64,
    ],
)
def test_the_server_image_and_the_release_references_get_no_ignore_file(
    tmp_path: Path, image: str
) -> None:
    args = _recipe_arguments(tmp_path, image)
    assert "--ignorefile" not in args
    assert args[-1] == image
