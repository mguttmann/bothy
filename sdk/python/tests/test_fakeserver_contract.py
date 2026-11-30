# SPDX-License-Identifier: Apache-2.0
"""The FakeServer's routes and idempotency list hold the contract of docs/api/openapi.yaml.

`_ROUTES` and `_IDEMPOTENT_KEY_OPS` of ``bothy_sdk.testing.fakeserver`` are hand-kept lists
(audit finding sdk-python-11): every route must be the method, path and operationId of the
spec, and the fake replays a repeated ``Idempotency-Key`` for exactly the served operations
whose spec names that header. The success status of every answer the fake gives during the
whole test run is checked against the spec by ``pytest_sessionfinish`` in ``conftest.py``.
"""

from __future__ import annotations

from conftest import fake_success_statuses, spec, spec_operations

from bothy_sdk.retry import API_PREFIX
from bothy_sdk.testing import fakeserver


def test_every_route_is_an_operation_of_the_spec() -> None:
    assert spec()["servers"][0]["url"] == API_PREFIX
    operations = spec_operations()
    wrong = [
        (method, path, op, operations.get(op, (None, None))[:2])
        for method, path, op in fakeserver._ROUTES
        if operations.get(op, (None, None))[:2] != (method, path)
    ]
    assert wrong == []
    assert len({op for _, _, op in fakeserver._ROUTES}) == len(fakeserver._ROUTES)


def test_idempotency_list_is_every_served_operation_with_the_header() -> None:
    operations = spec_operations()
    served = {op for _, _, op in fakeserver._ROUTES}
    expected = {op for op in served if operations[op][2]}
    assert set(fakeserver._IDEMPOTENT_KEY_OPS) == expected


def test_the_status_check_names_a_status_the_spec_lacks() -> None:
    answers: set[tuple[str, int]] = {("getRun", 200), ("getRun", 201), ("getRun", 404)}
    assert fake_success_statuses(answers) == ["getRun answered 201, the spec lists [200]"]
