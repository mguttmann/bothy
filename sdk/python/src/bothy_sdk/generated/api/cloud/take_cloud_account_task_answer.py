from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_account_task_code import CloudAccountTaskCode
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    account_task_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/cloud/account-tasks/{account_task_id}/take-answer".format(
            account_task_id=quote(str(account_task_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudAccountTaskCode | Problem:
    if response.status_code == 200:
        response_200 = CloudAccountTaskCode.from_dict(response.json())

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

    if response.status_code == 404:
        response_404 = Problem.from_dict(response.json())

        return response_404

    if response.status_code == 409:
        response_409 = Problem.from_dict(response.json())

        return response_409

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudAccountTaskCode | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    account_task_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountTaskCode | Problem]:
    """Take the code of a sign-in once

     For the service that reported the link, as an app with the scope `cloud:report` (docs/spec/28-cloud-
    agents.md 17.8). The code comes once and is gone from the server afterwards; the task becomes
    `checking`. 404 for a task of another service, 409 `conflict` with `reason` `no_answer` when no code
    waits. Audited without the code.

    Args:
        account_task_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTaskCode | Problem]
    """

    kwargs = _get_kwargs(
        account_task_id=account_task_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    account_task_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountTaskCode | Problem | None:
    """Take the code of a sign-in once

     For the service that reported the link, as an app with the scope `cloud:report` (docs/spec/28-cloud-
    agents.md 17.8). The code comes once and is gone from the server afterwards; the task becomes
    `checking`. 404 for a task of another service, 409 `conflict` with `reason` `no_answer` when no code
    waits. Audited without the code.

    Args:
        account_task_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTaskCode | Problem
    """

    return sync_detailed(
        account_task_id=account_task_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    account_task_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountTaskCode | Problem]:
    """Take the code of a sign-in once

     For the service that reported the link, as an app with the scope `cloud:report` (docs/spec/28-cloud-
    agents.md 17.8). The code comes once and is gone from the server afterwards; the task becomes
    `checking`. 404 for a task of another service, 409 `conflict` with `reason` `no_answer` when no code
    waits. Audited without the code.

    Args:
        account_task_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTaskCode | Problem]
    """

    kwargs = _get_kwargs(
        account_task_id=account_task_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    account_task_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountTaskCode | Problem | None:
    """Take the code of a sign-in once

     For the service that reported the link, as an app with the scope `cloud:report` (docs/spec/28-cloud-
    agents.md 17.8). The code comes once and is gone from the server afterwards; the task becomes
    `checking`. 404 for a task of another service, 409 `conflict` with `reason` `no_answer` when no code
    waits. Audited without the code.

    Args:
        account_task_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTaskCode | Problem
    """

    return (
        await asyncio_detailed(
            account_task_id=account_task_id,
            client=client,
        )
    ).parsed
