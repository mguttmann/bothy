from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_actor import CloudActor
from ...models.cloud_session_page import CloudSessionPage
from ...models.problem import Problem
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    cursor: str | Unset = UNSET,
    limit: int | Unset = UNSET,
    open_: bool | Unset = UNSET,
    actor: CloudActor | Unset = UNSET,
    thread_id: UUID | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["cursor"] = cursor

    params["limit"] = limit

    params["open"] = open_

    json_actor: str | Unset = UNSET
    if not isinstance(actor, Unset):
        json_actor = actor.value

    params["actor"] = json_actor

    json_thread_id: str | Unset = UNSET
    if not isinstance(thread_id, Unset):
        json_thread_id = str(thread_id)
    params["thread_id"] = json_thread_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/cloud/sessions",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudSessionPage | Problem:
    if response.status_code == 200:
        response_200 = CloudSessionPage.from_dict(response.json())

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
) -> Response[CloudSessionPage | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    cursor: str | Unset = UNSET,
    limit: int | Unset = UNSET,
    open_: bool | Unset = UNSET,
    actor: CloudActor | Unset = UNSET,
    thread_id: UUID | Unset = UNSET,
) -> Response[CloudSessionPage | Problem]:
    """List the cloud sessions

     Newest first (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cursor (str | Unset): Opaque pagination cursor. Clients must not parse or build cursors.
        limit (int | Unset): Page size. Default `api.page_size_default`; larger values than
            `api.page_size_max` are capped.
        open_ (bool | Unset):
        actor (CloudActor | Unset): Who has to act in a state.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSessionPage | Problem]
    """

    kwargs = _get_kwargs(
        cursor=cursor,
        limit=limit,
        open_=open_,
        actor=actor,
        thread_id=thread_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    cursor: str | Unset = UNSET,
    limit: int | Unset = UNSET,
    open_: bool | Unset = UNSET,
    actor: CloudActor | Unset = UNSET,
    thread_id: UUID | Unset = UNSET,
) -> CloudSessionPage | Problem | None:
    """List the cloud sessions

     Newest first (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cursor (str | Unset): Opaque pagination cursor. Clients must not parse or build cursors.
        limit (int | Unset): Page size. Default `api.page_size_default`; larger values than
            `api.page_size_max` are capped.
        open_ (bool | Unset):
        actor (CloudActor | Unset): Who has to act in a state.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSessionPage | Problem
    """

    return sync_detailed(
        client=client,
        cursor=cursor,
        limit=limit,
        open_=open_,
        actor=actor,
        thread_id=thread_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    cursor: str | Unset = UNSET,
    limit: int | Unset = UNSET,
    open_: bool | Unset = UNSET,
    actor: CloudActor | Unset = UNSET,
    thread_id: UUID | Unset = UNSET,
) -> Response[CloudSessionPage | Problem]:
    """List the cloud sessions

     Newest first (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cursor (str | Unset): Opaque pagination cursor. Clients must not parse or build cursors.
        limit (int | Unset): Page size. Default `api.page_size_default`; larger values than
            `api.page_size_max` are capped.
        open_ (bool | Unset):
        actor (CloudActor | Unset): Who has to act in a state.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSessionPage | Problem]
    """

    kwargs = _get_kwargs(
        cursor=cursor,
        limit=limit,
        open_=open_,
        actor=actor,
        thread_id=thread_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    cursor: str | Unset = UNSET,
    limit: int | Unset = UNSET,
    open_: bool | Unset = UNSET,
    actor: CloudActor | Unset = UNSET,
    thread_id: UUID | Unset = UNSET,
) -> CloudSessionPage | Problem | None:
    """List the cloud sessions

     Newest first (docs/spec/28-cloud-agents.md 17.2). Only an active owner in a session (07 2.16).

    Args:
        cursor (str | Unset): Opaque pagination cursor. Clients must not parse or build cursors.
        limit (int | Unset): Page size. Default `api.page_size_default`; larger values than
            `api.page_size_max` are capped.
        open_ (bool | Unset):
        actor (CloudActor | Unset): Who has to act in a state.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSessionPage | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
            cursor=cursor,
            limit=limit,
            open_=open_,
            actor=actor,
            thread_id=thread_id,
        )
    ).parsed
