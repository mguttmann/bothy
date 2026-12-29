from http import HTTPStatus
from typing import Any

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_account_list import CloudAccountList
from ...models.problem import Problem
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/cloud/accounts",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudAccountList | Problem:
    if response.status_code == 200:
        response_200 = CloudAccountList.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = Problem.from_dict(response.json())

        return response_403

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudAccountList | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountList | Problem]:
    """List the accounts

     The accounts the local services reported, by label, with the used share and reset of both windows
    and the login expiry (docs/spec/28-cloud-agents.md 17.1). Never an email address, an organization,
    an ID of the provider or anything of a login. Only an active owner in a session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountList | Problem]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountList | Problem | None:
    """List the accounts

     The accounts the local services reported, by label, with the used share and reset of both windows
    and the login expiry (docs/spec/28-cloud-agents.md 17.1). Never an email address, an organization,
    an ID of the provider or anything of a login. Only an active owner in a session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountList | Problem
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountList | Problem]:
    """List the accounts

     The accounts the local services reported, by label, with the used share and reset of both windows
    and the login expiry (docs/spec/28-cloud-agents.md 17.1). Never an email address, an organization,
    an ID of the provider or anything of a login. Only an active owner in a session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountList | Problem]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountList | Problem | None:
    """List the accounts

     The accounts the local services reported, by label, with the used share and reset of both windows
    and the login expiry (docs/spec/28-cloud-agents.md 17.1). Never an email address, an organization,
    an ID of the provider or anything of a login. Only an active owner in a session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountList | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
