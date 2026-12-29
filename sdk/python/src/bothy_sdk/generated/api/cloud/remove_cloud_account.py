from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_account_task import CloudAccountTask
from ...models.problem import Problem
from ...types import UNSET, Response, Unset


def _get_kwargs(
    account_id: UUID,
    *,
    idempotency_key: UUID | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(idempotency_key, Unset):
        headers["Idempotency-Key"] = str(idempotency_key)

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/cloud/accounts/{account_id}/remove".format(
            account_id=quote(str(account_id), safe=""),
        ),
    }

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudAccountTask | Problem:
    if response.status_code == 201:
        response_201 = CloudAccountTask.from_dict(response.json())

        return response_201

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
) -> Response[CloudAccountTask | Problem]:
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
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudAccountTask | Problem]:
    """Ask to remove an account

     Starts an account task (docs/spec/28-cloud-agents.md 17.8): the service takes the account off its
    list, begins nothing new with its login and reports `done` or `refused`; the account leaves the list
    here with `removed_account_ids`. The login itself stays on the host. The service refuses it for the
    account that is active on the local machines. Audited. Needs a fresh step-up. Only an active owner
    in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTask | Problem]
    """

    kwargs = _get_kwargs(
        account_id=account_id,
        idempotency_key=idempotency_key,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudAccountTask | Problem | None:
    """Ask to remove an account

     Starts an account task (docs/spec/28-cloud-agents.md 17.8): the service takes the account off its
    list, begins nothing new with its login and reports `done` or `refused`; the account leaves the list
    here with `removed_account_ids`. The login itself stays on the host. The service refuses it for the
    account that is active on the local machines. Audited. Needs a fresh step-up. Only an active owner
    in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTask | Problem
    """

    return sync_detailed(
        account_id=account_id,
        client=client,
        idempotency_key=idempotency_key,
    ).parsed


async def asyncio_detailed(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    idempotency_key: UUID | Unset = UNSET,
) -> Response[CloudAccountTask | Problem]:
    """Ask to remove an account

     Starts an account task (docs/spec/28-cloud-agents.md 17.8): the service takes the account off its
    list, begins nothing new with its login and reports `done` or `refused`; the account leaves the list
    here with `removed_account_ids`. The login itself stays on the host. The service refuses it for the
    account that is active on the local machines. Audited. Needs a fresh step-up. Only an active owner
    in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudAccountTask | Problem]
    """

    kwargs = _get_kwargs(
        account_id=account_id,
        idempotency_key=idempotency_key,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    account_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    idempotency_key: UUID | Unset = UNSET,
) -> CloudAccountTask | Problem | None:
    """Ask to remove an account

     Starts an account task (docs/spec/28-cloud-agents.md 17.8): the service takes the account off its
    list, begins nothing new with its login and reports `done` or `refused`; the account leaves the list
    here with `removed_account_ids`. The login itself stays on the host. The service refuses it for the
    account that is active on the local machines. Audited. Needs a fresh step-up. Only an active owner
    in a session (07 2.16).

    Args:
        account_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudAccountTask | Problem
    """

    return (
        await asyncio_detailed(
            account_id=account_id,
            client=client,
            idempotency_key=idempotency_key,
        )
    ).parsed
