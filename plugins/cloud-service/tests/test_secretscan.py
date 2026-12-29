# SPDX-License-Identifier: Apache-2.0
"""CA-T30: every known form of a secret is found (28 section 16.1). All values are invented."""

from __future__ import annotations

import pytest

from bothy_cloud_service.secretscan import secrets_in

LONG = "a1B2" * 12
SECRETS = [
    *(("GitHub token", f"gh{kind}_" + LONG) for kind in "pousr"),
    ("GitHub token", "github_pat_" + LONG),
    ("GitLab token", "glpat-" + LONG),
    ("Anthropic credential", "sk-ant-" + "api03-" + LONG),
    ("AWS access key", "AKIA" + "ABCDEFGH23456789"),
    ("AWS access key", "ASIA" + "ABCDEFGH23456789"),
    ("Google API key", "AIza" + LONG[:35]),
    ("Slack token", "xoxb-" + LONG),
    ("Stripe key", "sk_live_" + LONG),
    ("npm token", "npm_" + LONG[:36]),
    ("API token of Bothy", "bothy_" + "pat_" + LONG[:43] + "_" + LONG[:6]),
    *(
        ("private key", f"-----BEGIN {kind}" + "PRIVATE KEY-----\nAAAA\n")
        for kind in ("", "RSA ", "ENCRYPTED ", "OPENSSH ")
    ),
]


@pytest.mark.parametrize(("kind", "secret"), SECRETS)
def test_every_kind_is_found(kind: str, secret: str) -> None:
    assert secrets_in(f"x = '{secret}".encode()) == {secret.encode(): kind}


def test_plain_text_holds_none() -> None:
    assert secrets_in(b"npm_config bothy_cloud_service ghp_short PRIVATE KEY xox AIza") == {}
