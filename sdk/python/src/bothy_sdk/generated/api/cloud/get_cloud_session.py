from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_session import CloudSession
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    cloud_session_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/cloud/sessions/{cloud_session_id}".format(
            cloud_session_id=quote(str(cloud_session_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudSession | Problem:
    if response.status_code == 200:
        response_200 = CloudSession.from_dict(response.json())

        return response_200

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
) -> Response[CloudSession | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    cloud_session_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudSession | Problem]:
    """Read a cloud session

     One cloud session (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cloud_session_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSession | Problem]
    """

    kwargs = _get_kwargs(
        cloud_session_id=cloud_session_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    cloud_session_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudSession | Problem | None:
    """Read a cloud session

     One cloud session (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cloud_session_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSession | Problem
    """

    return sync_detailed(
        cloud_session_id=cloud_session_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    cloud_session_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudSession | Problem]:
    """Read a cloud session

     One cloud session (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cloud_session_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSession | Problem]
    """

    kwargs = _get_kwargs(
        cloud_session_id=cloud_session_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    cloud_session_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudSession | Problem | None:
    """Read a cloud session

     One cloud session (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cloud_session_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSession | Problem
    """

    return (
        await asyncio_detailed(
            cloud_session_id=cloud_session_id,
            client=client,
        )
    ).parsed
