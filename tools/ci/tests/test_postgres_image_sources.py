# SPDX-License-Identifier: Apache-2.0
"""The pinned pgBackRest of bothy-postgres stays available and signed (FIX-OSV-1224).

apt.postgresql.org keeps only the newest versions of a package, so an exact pin fails the build
as soon as the version leaves it. The image also reads the archive of the same project, which
keeps every version, and only with the repository key whose fingerprint the build checks.
"""

from __future__ import annotations

import re
from pathlib import Path

DOCKERFILE = (
    Path(__file__).resolve().parents[3] / "services/server/images/bothy-postgres/Dockerfile"
)


def test_the_pinned_version_comes_from_the_signed_archive() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    sources = re.findall(r'"deb (.+?)"', text)
    assert sources == [
        "[ signed-by=$keyring ] https://apt-archive.postgresql.org/pub/repos/apt "
        "trixie-pgdg-archive main"
    ]
    fingerprint_check = text.index('[ "$primaries" = "$PGDG_FINGERPRINT" ]')
    assert fingerprint_check < text.index('"deb ') < text.index("apt-get download -qq")
    for bypass in ("trusted=yes", "allow-unauthenticated", "AllowInsecure", "allow-insecure"):
        assert bypass.lower() not in text.lower()
