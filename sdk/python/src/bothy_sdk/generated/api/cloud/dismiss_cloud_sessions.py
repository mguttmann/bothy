from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_session_page import CloudSessionPage
from ...models.cloud_sessions_dismissal import CloudSessionsDismissal
from ...models.problem import Problem
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: CloudSessionsDismissal,
    idempotency_key: UUID | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(idempotency_key, Unset):
        headers["Idempotency-Key"] = str(idempotency_key)

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/cloud/sessions/dismiss",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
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
    body: CloudSessionsDismissal,
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudSessionPage | Problem]:
    """Mark several ended cloud sessions as settled

     What `dismissCloudSession` does, for all the sessions the owner saw. The answer has those that are
    dismissed now, in no order and without a cursor; an unknown one, one that has not ended and one with
    another `state_since` by now are left out and stay as they are. Audited per session. Only an active
    owner in a session (07 2.16).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudSessionsDismissal): Request of `cloud.session.dismiss` for several sessions.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSessionPage | Problem]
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
    body: CloudSessionsDismissal,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudSessionPage | Problem | None:
    """Mark several ended cloud sessions as settled

     What `dismissCloudSession` does, for all the sessions the owner saw. The answer has those that are
    dismissed now, in no order and without a cursor; an unknown one, one that has not ended and one with
    another `state_since` by now are left out and stay as they are. Audited per session. Only an active
    owner in a session (07 2.16).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudSessionsDismissal): Request of `cloud.session.dismiss` for several sessions.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSessionPage | Problem
    """

    return sync_detailed(
        client=client,
        body=body,
        idempotency_key=idempotency_key,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: CloudSessionsDismissal,
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudSessionPage | Problem]:
    """Mark several ended cloud sessions as settled

     What `dismissCloudSession` does, for all the sessions the owner saw. The answer has those that are
    dismissed now, in no order and without a cursor; an unknown one, one that has not ended and one with
    another `state_since` by now are left out and stay as they are. Audited per session. Only an active
    owner in a session (07 2.16).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudSessionsDismissal): Request of `cloud.session.dismiss` for several sessions.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudSessionPage | Problem]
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
    body: CloudSessionsDismissal,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudSessionPage | Problem | None:
    """Mark several ended cloud sessions as settled

     What `dismissCloudSession` does, for all the sessions the owner saw. The answer has those that are
    dismissed now, in no order and without a cursor; an unknown one, one that has not ended and one with
    another `state_since` by now are left out and stay as they are. Audited per session. Only an active
    owner in a session (07 2.16).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        body (CloudSessionsDismissal): Request of `cloud.session.dismiss` for several sessions.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudSessionPage | Problem
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
            idempotency_key=idempotency_key,
        )
    ).parsed
