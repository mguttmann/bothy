from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_account import CloudAccount
from ...models.cloud_account_pause_put import CloudAccountPausePut
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    account_id: UUID,
    *,
    body: CloudAccountPausePut,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/cloud/accounts/{account_id}/pause".format(
            account_id=quote(str(account_id), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudAccount | Problem:
    if response.status_code == 200:
        response_200 = CloudAccount.from_dict(response.json())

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

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudAccount | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: CloudAccountPausePut,
) -> Response[CloudAccount | Problem]:
    """Pause an account or end its pause

     A wish that the services read with their next report: the account takes no new cloud session.
    Running sessions go on, and the login of the local machines does not move (docs/spec/28-cloud-
    agents.md 17.1). Audited. Only an active owner in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudAccountPausePut): Request of `cloud.account.pause`.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccount | Problem]
    """

    kwargs = _get_kwargs(
        account_id=account_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: CloudAccountPausePut,
) -> CloudAccount | Problem | None:
    """Pause an account or end its pause

     A wish that the services read with their next report: the account takes no new cloud session.
    Running sessions go on, and the login of the local machines does not move (docs/spec/28-cloud-
    agents.md 17.1). Audited. Only an active owner in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudAccountPausePut): Request of `cloud.account.pause`.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccount | Problem
    """

    return sync_detailed(
        account_id=account_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: CloudAccountPausePut,
) -> Response[CloudAccount | Problem]:
    """Pause an account or end its pause

     A wish that the services read with their next report: the account takes no new cloud session.
    Running sessions go on, and the login of the local machines does not move (docs/spec/28-cloud-
    agents.md 17.1). Audited. Only an active owner in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudAccountPausePut): Request of `cloud.account.pause`.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccount | Problem]
    """

    kwargs = _get_kwargs(
        account_id=account_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: CloudAccountPausePut,
) -> CloudAccount | Problem | None:
    """Pause an account or end its pause

     A wish that the services read with their next report: the account takes no new cloud session.
    Running sessions go on, and the login of the local machines does not move (docs/spec/28-cloud-
    agents.md 17.1). Audited. Only an active owner in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudAccountPausePut): Request of `cloud.account.pause`.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccount | Problem
    """

    return (
        await asyncio_detailed(
            account_id=account_id,
            client=client,
            body=body,
        )
    ).parsed
