from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_run_place import CloudRunPlace
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    run_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/runs/{run_id}/cloud-place".format(
            run_id=quote(str(run_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudRunPlace | Problem:
    if response.status_code == 200:
        response_200 = CloudRunPlace.from_dict(response.json())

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
) -> Response[CloudRunPlace | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudRunPlace | Problem]:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts a session (docs/spec/28-cloud-agents.md
    16.3): an existing session keeps its place (`source: session`), a run that no active owner triggered
    works `local` (`source: run`), otherwise the switch of the thread, of the channel or the default
    applies. A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunPlace | Problem]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudRunPlace | Problem | None:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts a session (docs/spec/28-cloud-agents.md
    16.3): an existing session keeps its place (`source: session`), a run that no active owner triggered
    works `local` (`source: run`), otherwise the switch of the thread, of the channel or the default
    applies. A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudRunPlace | Problem
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudRunPlace | Problem]:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts a session (docs/spec/28-cloud-agents.md
    16.3): an existing session keeps its place (`source: session`), a run that no active owner triggered
    works `local` (`source: run`), otherwise the switch of the thread, of the channel or the default
    applies. A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunPlace | Problem]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> CloudRunPlace | Problem | None:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts a session (docs/spec/28-cloud-agents.md
    16.3): an existing session keeps its place (`source: session`), a run that no active owner triggered
    works `local` (`source: run`), otherwise the switch of the thread, of the channel or the default
    applies. A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudRunPlace | Problem
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
        )
    ).parsed
