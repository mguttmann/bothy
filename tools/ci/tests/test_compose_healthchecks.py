# SPDX-License-Identifier: Apache-2.0
"""Healthchecks of the Compose stack (issue #1575): every long-running service whose image ships a
probe has one, the exceptions are the services whose image has no shell, no HTTP client and no
health command, and docs/operations/install-compose.md section 4.1 names every service with the
alerts that cover it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[3]
COMPOSE = REPO / "infra" / "compose" / "compose.yaml"
GUIDE = REPO / "docs" / "operations" / "install-compose.md"
# One-off runs end on their own; their exit code is what Compose and the scripts check.
ONE_OFF = {"secrets-init", "migrate", "restore"}
# The images hold only their binary (the collector) or have no health command (Loki).
WITHOUT_PROBE = {"otel-collector", "loki"}


def services() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    return data["services"]


def test_long_running_services_have_a_healthcheck_unless_the_image_has_no_probe() -> None:
    without = {name for name, svc in services().items() if "healthcheck" not in svc}
    assert without == ONE_OFF | WITHOUT_PROBE


def test_postgres_pings_the_pgbackrest_server() -> None:
    test = services()["postgres"]["healthcheck"]["test"]
    assert test[0] == "CMD-SHELL"
    assert "pg_isready" in test[1]
    assert "pgbackrest server-ping" in test[1]


def test_install_guide_names_every_long_running_service() -> None:
    text = GUIDE.read_text(encoding="utf-8")
    section = text.split("### 4.1 Who reacts on `unhealthy`", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    named = {name.strip("` ") for row in rows for name in row.split("|")[1].split(",")}
    assert named == set(services()) - ONE_OFF
