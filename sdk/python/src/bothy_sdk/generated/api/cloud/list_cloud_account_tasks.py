from http import HTTPStatus
from typing import Any

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_account_task_list import CloudAccountTaskList
from ...models.problem import Problem
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/cloud/account-tasks",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudAccountTaskList | Problem:
    if response.status_code == 200:
        response_200 = CloudAccountTaskList.from_dict(response.json())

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

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudAccountTaskList | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountTaskList | Problem]:
    """List the account tasks

     The newest tasks with their state, and with the link while the owner can sign in there
    (docs/spec/28-cloud-agents.md 17.8). Never the code the owner entered. Only an active owner in a
    session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTaskList | Problem]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountTaskList | Problem | None:
    """List the account tasks

     The newest tasks with their state, and with the link while the owner can sign in there
    (docs/spec/28-cloud-agents.md 17.8). Never the code the owner entered. Only an active owner in a
    session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTaskList | Problem
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudAccountTaskList | Problem]:
    """List the account tasks

     The newest tasks with their state, and with the link while the owner can sign in there
    (docs/spec/28-cloud-agents.md 17.8). Never the code the owner entered. Only an active owner in a
    session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTaskList | Problem]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
) -> CloudAccountTaskList | Problem | None:
    """List the account tasks

     The newest tasks with their state, and with the link while the owner can sign in there
    (docs/spec/28-cloud-agents.md 17.8). Never the code the owner entered. Only an active owner in a
    session (07 2.16).

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTaskList | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
