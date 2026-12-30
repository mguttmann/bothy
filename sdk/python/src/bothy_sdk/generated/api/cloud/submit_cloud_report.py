from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_report import CloudReport
from ...models.cloud_wishes import CloudWishes
from ...models.problem import Problem
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: CloudReport,
    idempotency_key: UUID | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(idempotency_key, Unset):
        headers["Idempotency-Key"] = str(idempotency_key)

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/cloud/reports",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudWishes | Problem:
    if response.status_code == 200:
        response_200 = CloudWishes.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = Problem.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = Problem.from_dict(response.json())

        return response_403

    if response.status_code == 409:
        response_409 = Problem.from_dict(response.json())

        return response_409

    if response.status_code == 422:
        response_422 = Problem.from_dict(response.json())

        return response_422

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudWishes | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: CloudReport,
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudWishes | Problem]:
    """Report accounts, cloud sessions and log entries

     For the local services, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.5).
    Every member is optional; an empty report only reads the wishes in the answer. An entry replaces the
    stored one unless it is older; a log entry with a known ID is skipped, so a report may be repeated.
    An account or session that is not named stays as it is. A member with an invalid value is not stored
    and named in `skipped`, and everything else is stored, also the rest of its session or account: a
    session without a valid branch still reports its state. A whole session is skipped only without a
    valid `id` or `changed_at`, a whole account without a valid `id` or, when it is new, `label`, and a
    log entry, an alert or news of an account task with any invalid value. A read, change or log time
    ahead of the clock counts as now. 400 is only for a body of a wrong form: no JSON, an unknown or
    missing member, a wrong type, an ID that is no UUID, a time that is none, a text above 1024
    characters (a link: 8192), or a list above its length.

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudReport): Report of a local service. Every member is optional.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudWishes | Problem]
    """

    kwargs = _get_kwargs(
        body=body,
        idempotency_key=idempotency_key,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: CloudReport,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudWishes | Problem | None:
    """Report accounts, cloud sessions and log entries

     For the local services, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.5).
    Every member is optional; an empty report only reads the wishes in the answer. An entry replaces the
    stored one unless it is older; a log entry with a known ID is skipped, so a report may be repeated.
    An account or session that is not named stays as it is. A member with an invalid value is not stored
    and named in `skipped`, and everything else is stored, also the rest of its session or account: a
    session without a valid branch still reports its state. A whole session is skipped only without a
    valid `id` or `changed_at`, a whole account without a valid `id` or, when it is new, `label`, and a
    log entry, an alert or news of an account task with any invalid value. A read, change or log time
    ahead of the clock counts as now. 400 is only for a body of a wrong form: no JSON, an unknown or
    missing member, a wrong type, an ID that is no UUID, a time that is none, a text above 1024
    characters (a link: 8192), or a list above its length.

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudReport): Report of a local service. Every member is optional.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudWishes | Problem
    """

    return sync_detailed(
        client=client,
        body=body,
        idempotency_key=idempotency_key,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: CloudReport,
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudWishes | Problem]:
    """Report accounts, cloud sessions and log entries

     For the local services, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.5).
    Every member is optional; an empty report only reads the wishes in the answer. An entry replaces the
    stored one unless it is older; a log entry with a known ID is skipped, so a report may be repeated.
    An account or session that is not named stays as it is. A member with an invalid value is not stored
    and named in `skipped`, and everything else is stored, also the rest of its session or account: a
    session without a valid branch still reports its state. A whole session is skipped only without a
    valid `id` or `changed_at`, a whole account without a valid `id` or, when it is new, `label`, and a
    log entry, an alert or news of an account task with any invalid value. A read, change or log time
    ahead of the clock counts as now. 400 is only for a body of a wrong form: no JSON, an unknown or
    missing member, a wrong type, an ID that is no UUID, a time that is none, a text above 1024
    characters (a link: 8192), or a list above its length.

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudReport): Report of a local service. Every member is optional.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudWishes | Problem]
    """

    kwargs = _get_kwargs(
        body=body,
        idempotency_key=idempotency_key,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: CloudReport,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudWishes | Problem | None:
    """Report accounts, cloud sessions and log entries

     For the local services, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.5).
    Every member is optional; an empty report only reads the wishes in the answer. An entry replaces the
    stored one unless it is older; a log entry with a known ID is skipped, so a report may be repeated.
    An account or session that is not named stays as it is. A member with an invalid value is not stored
    and named in `skipped`, and everything else is stored, also the rest of its session or account: a
    session without a valid branch still reports its state. A whole session is skipped only without a
    valid `id` or `changed_at`, a whole account without a valid `id` or, when it is new, `label`, and a
    log entry, an alert or news of an account task with any invalid value. A read, change or log time
    ahead of the clock counts as now. 400 is only for a body of a wrong form: no JSON, an unknown or
    missing member, a wrong type, an ID that is no UUID, a time that is none, a text above 1024
    characters (a link: 8192), or a list above its length.

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudReport): Report of a local service. Every member is optional.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudWishes | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
            idempotency_key=idempotency_key,
        )
    ).parsed
