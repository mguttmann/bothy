# SPDX-License-Identifier: Apache-2.0
"""CA-T30: every known form of a secret is found (28 section 18.1). All values are invented."""

from __future__ import annotations

import hashlib
import time

import pytest

from bothy_cloud_service.secretscan import SECRETS_MAX, secrets_in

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
    ("API token of Bothy", "bothy_" + "pat_" + LONG[:43] + "_3mVYlo"),
    *(
        ("private key", f"-----BEGIN {kind}" + "PRIVATE KEY-----\nAAAA\n")
        for kind in ("", "RSA ", "ENCRYPTED ", "OPENSSH ")
    ),
]


@pytest.mark.parametrize(("kind", "secret"), SECRETS)
def test_every_kind_is_found(kind: str, secret: str) -> None:
    assert secrets_in(f"x = '{secret}".encode()) == {hashlib.sha256(secret.encode()).digest(): kind}


# CA-T110
def test_examples_of_a_token_of_bothy_are_none() -> None:
    """The checksum decides; with a right one only the word at the start of the random part."""
    real = "bothy_" + "pat_" + LONG[:43]
    assert secrets_in(f"{real}_3mVYlp".encode()) == {}
    example = "bothy_" + "whi_EXAMPLE" + "0" * 36 + "_2WwD3e"
    assert secrets_in(example.encode()) == {}
    beside = f"{example} {real}_3mVYlo {example}"
    assert list(secrets_in(beside.encode()).values()) == ["API token of Bothy"]


def test_plain_text_holds_none() -> None:
    assert secrets_in(b"npm_config bothy_cloud_service ghp_short PRIVATE KEY xox AIza") == {}


@pytest.mark.parametrize(
    "piece",
    [
        *("a", "-", "A", "-----BEGIN ", "-----BEGIN A ", "gh" + "p_", "github_pat_", "glpat-"),
        *("sk-ant-", "AKIA", "AIza", "xoxb-", "sk_live_", "npm_", "bothy_pat_"),
    ],
)
def test_a_long_line_is_read_once(piece: str) -> None:
    tail = b" PRIVATE KEY ghp_ glpat- sk-ant- AKIA AIza xox k_live_ npm_ bothy_"
    line = piece.encode() * (400000 // len(piece)) + tail
    started = time.process_time()
    secrets_in(line)
    # Trying the line again from each of its signs would take minutes.
    assert time.process_time() - started < 5


def test_no_more_secrets_than_needed_are_kept() -> None:
    many = " ".join("ghp" + f"_{number:036d}" for number in range(SECRETS_MAX + 50))
    assert len(secrets_in(many.encode())) == SECRETS_MAX + 1
