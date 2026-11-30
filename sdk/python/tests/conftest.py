# SPDX-License-Identifier: Apache-2.0
"""Shared helpers of the SDK tests: the spec, the shared fixtures and a fake transport.

REST calls never leave the process: the generated client gets an `httpx.MockTransport` that
answers every request with one fixture, on the base URL `https://example.com/api/v1`.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from bothy_sdk.generated.client import Client
from bothy_sdk.testing.fakeserver import FakeServer

REPO = Path(__file__).resolve().parents[3]
SPEC_PATH = REPO / "docs" / "api" / "openapi.yaml"
FIXTURES = REPO / "sdk" / "testdata" / "tolerance"
BASE_URL = "https://example.com/api/v1"

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


@cache
def spec() -> dict[str, Any]:
    """docs/api/openapi.yaml, parsed once per test run."""
    with SPEC_PATH.open(encoding="utf-8") as fh:
        loaded: dict[str, Any] = yaml.load(fh, Loader=_Loader)  # noqa: S506 (safe loader)
    return loaded


@cache
def spec_operations() -> dict[str, tuple[str, str, bool, tuple[int, ...]]]:
    """Every operation of the spec: method, path, whether it takes ``Idempotency-Key``, and its
    success statuses (below 400), by operationId."""
    parameters = spec()["components"].get("parameters", {})

    def resolved(parameter: dict[str, Any]) -> dict[str, Any]:
        ref = parameter.get("$ref")
        found: dict[str, Any] = parameters[ref.rsplit("/", 1)[-1]] if ref else parameter
        return found

    out: dict[str, tuple[str, str, bool, tuple[int, ...]]] = {}
    for path, item in spec()["paths"].items():
        shared = item.get("parameters", [])
        for method, op in item.items():
            if not isinstance(op, dict) or "operationId" not in op:
                continue
            params = [resolved(p) for p in [*shared, *op.get("parameters", [])]]
            keyed = any(
                p.get("in") == "header" and p.get("name") == "Idempotency-Key" for p in params
            )
            success = tuple(
                sorted(int(s) for s in op["responses"] if str(s).isdigit() and int(s) < 400)
            )
            out[op["operationId"]] = (method.upper(), path, keyed, success)
    return out


FAKE_ANSWERS: set[tuple[str, int]] = set()
"""Every (operationId, status) the FakeServer answered during this test run."""


def fake_success_statuses(answers: set[tuple[str, int]]) -> list[str]:
    """The answers below 400 whose status the spec does not list for their operation."""
    operations = spec_operations()
    return [
        f"{op} answered {status}, the spec lists {list(operations[op][3])}"
        for op, status in sorted(answers)
        if status < 400 and status not in operations[op][3]
    ]


@pytest.fixture(autouse=True, scope="session")
def _record_fake_answers() -> Iterator[None]:
    """Record the status of every answer of every FakeServer (audit finding sdk-python-11)."""
    original = FakeServer._respond

    def respond(
        self: FakeServer, status: int, body: Any, headers: Mapping[str, str], operation_id: str
    ) -> Any:
        if operation_id:
            FAKE_ANSWERS.add((operation_id, status))
        return original(self, status, body, headers, operation_id)

    FakeServer._respond = respond  # type: ignore[method-assign]
    try:
        yield
    finally:
        FakeServer._respond = original  # type: ignore[method-assign]


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Fail the run when the FakeServer answered with a success status the spec lacks."""
    wrong = fake_success_statuses(FAKE_ANSWERS)
    if wrong:
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is not None:
            reporter.write_line("FakeServer success status outside the spec:", red=True)
            for line in wrong:
                reporter.write_line(f"  {line}", red=True)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def schema(name: str) -> dict[str, Any]:
    """The schema `name` of `components.schemas`."""
    found: dict[str, Any] = spec()["components"]["schemas"][name]
    return found


def fixture(name: str) -> dict[str, Any]:
    """The shared fixture `sdk/testdata/tolerance/<name>.json`."""
    loaded: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return loaded


@pytest.fixture
def answering() -> Callable[[Mapping[str, Any]], tuple[Client, list[httpx.Request]]]:
    """Factory: a generated client whose transport answers every request with `body` (200)."""

    def make(body: Mapping[str, Any]) -> tuple[Client, list[httpx.Request]]:
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, json=body)

        client = Client(base_url=BASE_URL, httpx_args={"transport": httpx.MockTransport(handler)})
        return client, seen

    return make


@pytest.fixture
def anyio_backend() -> str:
    """Async tests of the hand layer run on asyncio (the anyio pytest plugin of httpx)."""
    return "asyncio"


def config_defaults() -> dict[str, str]:
    """The "Default" column of docs/operations/configuration.md by key, backticks removed."""
    out: dict[str, str] = {}
    text = (REPO / "docs" / "operations" / "configuration.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5:  # key, env, place, type, default, ...
            out.setdefault(cells[0].strip("`"), cells[4].strip("`"))
    return out
