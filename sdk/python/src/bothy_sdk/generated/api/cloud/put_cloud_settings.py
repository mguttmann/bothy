from http import HTTPStatus
from typing import Any

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_settings import CloudSettings
from ...models.cloud_settings_put import CloudSettingsPut
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    *,
    body: CloudSettingsPut,
    if_match: str,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    headers["If-Match"] = if_match

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/cloud/settings",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudSettings | Problem:
    if response.status_code == 200:
        response_200 = CloudSettings.from_dict(response.json())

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

    if response.status_code == 412:
        response_412 = Problem.from_dict(response.json())

        return response_412

    if response.status_code == 428:
        response_428 = Problem.from_dict(response.json())

        return response_428

    if response.status_code == 429:
        response_429 = Problem.from_dict(response.json())

        return response_429

    response_default = Problem.from_dict(response.json())

    return response_default


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CloudSettings | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: CloudSettingsPut,
    if_match: str,
) -> Response[CloudSettings | Problem]:
    """Set the wishes for cloud sessions

     Replaces all wishes. Without a total limit there is none, without a limit per account it is 15, and
    an absent limit of orders means the own value of the cloud service (docs/spec/28-cloud-agents.md
    17.4). Audited. Only an active owner in a session (07 2.16).

    Args:
        if_match (str):
        body (CloudSettingsPut): Request of `cloud.settings.set`: all wishes. An absent
            `max_sessions` means no total limit, an absent `max_sessions_per_account` 15, and an
            absent limit of orders the own value of the cloud service.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSettings | Problem]
    """

    kwargs = _get_kwargs(
        body=body,
        if_match=if_match,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: CloudSettingsPut,
    if_match: str,
) -> CloudSettings | Problem | None:
    """Set the wishes for cloud sessions

     Replaces all wishes. Without a total limit there is none, without a limit per account it is 15, and
    an absent limit of orders means the own value of the cloud service (docs/spec/28-cloud-agents.md
    17.4). Audited. Only an active owner in a session (07 2.16).

    Args:
        if_match (str):
        body (CloudSettingsPut): Request of `cloud.settings.set`: all wishes. An absent
            `max_sessions` means no total limit, an absent `max_sessions_per_account` 15, and an
            absent limit of orders the own value of the cloud service.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSettings | Problem
    """

    return sync_detailed(
        client=client,
        body=body,
        if_match=if_match,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: CloudSettingsPut,
    if_match: str,
) -> Response[CloudSettings | Problem]:
    """Set the wishes for cloud sessions

     Replaces all wishes. Without a total limit there is none, without a limit per account it is 15, and
    an absent limit of orders means the own value of the cloud service (docs/spec/28-cloud-agents.md
    17.4). Audited. Only an active owner in a session (07 2.16).

    Args:
        if_match (str):
        body (CloudSettingsPut): Request of `cloud.settings.set`: all wishes. An absent
            `max_sessions` means no total limit, an absent `max_sessions_per_account` 15, and an
            absent limit of orders the own value of the cloud service.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSettings | Problem]
    """

    kwargs = _get_kwargs(
        body=body,
        if_match=if_match,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: CloudSettingsPut,
    if_match: str,
) -> CloudSettings | Problem | None:
    """Set the wishes for cloud sessions

     Replaces all wishes. Without a total limit there is none, without a limit per account it is 15, and
    an absent limit of orders means the own value of the cloud service (docs/spec/28-cloud-agents.md
    17.4). Audited. Only an active owner in a session (07 2.16).

    Args:
        if_match (str):
        body (CloudSettingsPut): Request of `cloud.settings.set`: all wishes. An absent
            `max_sessions` means no total limit, an absent `max_sessions_per_account` 15, and an
            absent limit of orders the own value of the cloud service.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSettings | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
            if_match=if_match,
        )
    ).parsed
