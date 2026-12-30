# SPDX-License-Identifier: Apache-2.0
"""Known forms of secrets in what goes to the cloud and what comes back (28-cloud-agents.md 18).

A finding names place and kind, never the value: it is logged and shown.
"""

from __future__ import annotations

import hashlib
import re
import zlib
from dataclasses import dataclass

__all__ = ["SECRETS_MAX", "Finding", "secrets_in"]

SECRETS_MAX = 10000
"""Secrets that are kept; whoever finds more has found enough."""

# Each kind with the texts that every match holds. Looking for those first is many times faster.
_KINDS = (
    # With what follows the first line, so that another key is another secret.
    (
        "private key",
        (b"PRIVATE KEY",),
        rb"-----BEGIN (?:[A-Z]+ ){0,3}PRIVATE KEY(?: BLOCK)?-----[^-]{0,16384}",
    ),
    (
        "GitHub token",
        (b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_", b"github_pat_"),
        rb"\b(?:gh[pousr]_[0-9A-Za-z]{36,}|github_pat_[0-9A-Za-z_]{36,})",
    ),
    ("GitLab token", (b"glpat-",), rb"\bglpat-[0-9A-Za-z_-]{20,}"),
    ("Anthropic credential", (b"sk-ant-",), rb"\bsk-ant-[a-z]{2,8}[0-9]{2}-[0-9A-Za-z_-]{20,}"),
    (
        "OpenAI key",
        (b"sk-proj-", b"sk-svcacct-", b"sk-admin-", b"T3BlbkFJ"),
        rb"\bsk-(?:(?:proj|svcacct|admin)-[0-9A-Za-z_-]{20,}|[0-9A-Za-z]{20}T3BlbkFJ[0-9A-Za-z]{20})",
    ),
    ("Hugging Face token", (b"hf_",), rb"\bhf_[A-Za-z]{34}\b"),
    ("Google OAuth secret", (b"GOCSPX-",), rb"\bGOCSPX-[0-9A-Za-z_-]{28}"),
    ("Slack token", (b"xapp-",), rb"\bxapp-[0-9]-[0-9A-Za-z-]{20,}"),
    ("Docker token", (b"dckr_",), rb"\bdckr_[po]at_[0-9A-Za-z_-]{27,}"),
    ("DigitalOcean token", (b"_v1_",), rb"\bdo[opr]_v1_[0-9a-f]{64}\b"),
    ("SendGrid key", (b"SG.",), rb"\bSG\.[0-9A-Za-z_-]{22}\.[0-9A-Za-z_-]{43}"),
    ("PyPI token", (b"pypi-AgEI",), rb"\bpypi-AgEI[0-9A-Za-z_-]{40,}"),
    ("Tailscale key", (b"tskey-",), rb"\btskey-[a-z]{2,10}-[0-9A-Za-z-]{20,}"),
    ("Atlassian token", (b"ATATT3",), rb"\bATATT3[0-9A-Za-z_=-]{40,}"),
    ("Azure storage key", (b"AccountKey=",), rb"\bAccountKey=[0-9A-Za-z+/]{86}=="),
    ("AWS access key", (b"AKIA", b"ASIA"), rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("Google API key", (b"AIza",), rb"\bAIza[0-9A-Za-z_-]{35}"),
    ("Slack token", (b"xox",), rb"\bxox[abeoprs]-[0-9A-Za-z-]{20,}"),
    ("Stripe key", (b"k_live_",), rb"\b[rs]k_live_[0-9A-Za-z]{20,}"),
    ("npm token", (b"npm_",), rb"\bnpm_[0-9A-Za-z]{36}\b"),
    (
        "server API token",
        (b"bothy_",),
        rb"\bbothy_[a-z]{3}_[0-9A-Za-z]{43}_[0-9A-Za-z]{6}\b",
    ),
)

_BASE62 = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


@dataclass(frozen=True, order=True)
class Finding:
    """Where a secret stands and of which kind it is, without its value."""

    path: str
    kind: str


def _is_example(found: bytes) -> bool:
    """Whether a match for a server token is certainly none, as `apitoken.go` of the server reads.

    The last part of a token is a checksum of its random part, so a wrong one opens nothing. The
    examples of the documents with a right one say so at the start of the random part; that a real
    token begins like this has a chance of one to 3.5 trillion.
    """
    if not found.startswith(b"bothy_"):
        return False
    random, checksum = found.split(b"_")[2:]
    rest, digits = zlib.crc32(random), b""
    for _ in checksum:
        rest, digit = divmod(rest, 62)
        digits = _BASE62[digit : digit + 1] + digits
    return digits != checksum or random.startswith(b"EXAMPLE")


def secrets_in(data: bytes) -> dict[bytes, str]:
    """Return the kind of each secret in `data` by its digest, at most one over `SECRETS_MAX`.

    Every pattern reads the data once: it has no part that can try the same text again.
    """
    kinds: dict[bytes, str] = {}
    for kind, parts, rule in _KINDS:
        if any(part in data for part in parts):
            for found in re.finditer(rule, data):
                if _is_example(found.group()):
                    continue
                kinds[hashlib.sha256(found.group()).digest()] = kind
                if len(kinds) > SECRETS_MAX:
                    return kinds
    return kinds
