from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.problem import Problem
from ...models.start_view_as_x_console_request import StartViewAsXConsoleRequest
from ...models.view_as_snapshot import ViewAsSnapshot
from ...models.view_as_start import ViewAsStart
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: ViewAsStart,
    idempotency_key: UUID | Unset = UNSET,
    x_console_request: StartViewAsXConsoleRequest | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(idempotency_key, Unset):
        headers["Idempotency-Key"] = str(idempotency_key)

    if not isinstance(x_console_request, Unset):
        headers["X-Console-Request"] = str(x_console_request)

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/console/session/view-as",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Problem | ViewAsSnapshot:
    if response.status_code == 200:
        response_200 = ViewAsSnapshot.from_dict(response.json())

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
) -> Response[Problem | ViewAsSnapshot]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: ViewAsStart,
    idempotency_key: UUID | Unset = UNSET,
    x_console_request: StartViewAsXConsoleRequest | Unset = UNSET,
) -> Response[Problem | ViewAsSnapshot]:
    """Start the stored view as person

     Console session only (any other session or credential gets 403). Owner only, with step-up and audit,
    as `viewAsUser`: stores the view of `user_id` with its start on the own console session, so every
    later request of the session carries it until `endViewAs` or until `authz.view_as_max_duration` has
    passed, and answers the same snapshot as `viewAsUser`. Starting a view while one is stored is
    denied; end it first (07, 9.2; R-AZ-32).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        x_console_request (StartViewAsXConsoleRequest | Unset):
        body (ViewAsStart): The person whose view `startViewAs` stores on the console session.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | ViewAsSnapshot]
    """

    kwargs = _get_kwargs(
        body=body,
        idempotency_key=idempotency_key,
        x_console_request=x_console_request,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: ViewAsStart,
    idempotency_key: UUID | Unset = UNSET,
    x_console_request: StartViewAsXConsoleRequest | Unset = UNSET,
) -> Problem | ViewAsSnapshot | None:
    """Start the stored view as person

     Console session only (any other session or credential gets 403). Owner only, with step-up and audit,
    as `viewAsUser`: stores the view of `user_id` with its start on the own console session, so every
    later request of the session carries it until `endViewAs` or until `authz.view_as_max_duration` has
    passed, and answers the same snapshot as `viewAsUser`. Starting a view while one is stored is
    denied; end it first (07, 9.2; R-AZ-32).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        x_console_request (StartViewAsXConsoleRequest | Unset):
        body (ViewAsStart): The person whose view `startViewAs` stores on the console session.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | ViewAsSnapshot
    """

    return sync_detailed(
        client=client,
        body=body,
        idempotency_key=idempotency_key,
        x_console_request=x_console_request,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: ViewAsStart,
    idempotency_key: UUID | Unset = UNSET,
    x_console_request: StartViewAsXConsoleRequest | Unset = UNSET,
) -> Response[Problem | ViewAsSnapshot]:
    """Start the stored view as person

     Console session only (any other session or credential gets 403). Owner only, with step-up and audit,
    as `viewAsUser`: stores the view of `user_id` with its start on the own console session, so every
    later request of the session carries it until `endViewAs` or until `authz.view_as_max_duration` has
    passed, and answers the same snapshot as `viewAsUser`. Starting a view while one is stored is
    denied; end it first (07, 9.2; R-AZ-32).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        x_console_request (StartViewAsXConsoleRequest | Unset):
        body (ViewAsStart): The person whose view `startViewAs` stores on the console session.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | ViewAsSnapshot]
    """

    kwargs = _get_kwargs(
        body=body,
        idempotency_key=idempotency_key,
        x_console_request=x_console_request,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: ViewAsStart,
    idempotency_key: UUID | Unset = UNSET,
    x_console_request: StartViewAsXConsoleRequest | Unset = UNSET,
) -> Problem | ViewAsSnapshot | None:
    """Start the stored view as person

     Console session only (any other session or credential gets 403). Owner only, with step-up and audit,
    as `viewAsUser`: stores the view of `user_id` with its start on the own console session, so every
    later request of the session carries it until `endViewAs` or until `authz.view_as_max_duration` has
    passed, and answers the same snapshot as `viewAsUser`. Starting a view while one is stored is
    denied; end it first (07, 9.2; R-AZ-32).

    Args:
        idempotency_key (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        x_console_request (StartViewAsXConsoleRequest | Unset):
        body (ViewAsStart): The person whose view `startViewAs` stores on the console session.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | ViewAsSnapshot
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
            idempotency_key=idempotency_key,
            x_console_request=x_console_request,
        )
    ).parsed
