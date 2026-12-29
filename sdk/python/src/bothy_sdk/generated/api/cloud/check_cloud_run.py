from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_run_check import CloudRunCheck
from ...models.problem import Problem
from ...types import Response


def _get_kwargs(
    run_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/cloud/runs/{run_id}".format(
            run_id=quote(str(run_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudRunCheck | Problem:
    if response.status_code == 200:
        response_200 = CloudRunCheck.from_dict(response.json())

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
) -> Response[CloudRunCheck | Problem]:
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
) -> Response[CloudRunCheck | Problem]:
    """Check the run an order names

     For the cloud service, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.6).
    200 means that an active owner of the instance, judged now, triggered this run; `active` tells
    whether it still runs. A run that does not exist, one that nobody or somebody else triggered, one
    whose person is no owner any more, and one in a deleted thread or channel get the same 404. The
    service accepts an order only for 200 with `active: true`.

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunCheck | Problem]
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
) -> CloudRunCheck | Problem | None:
    """Check the run an order names

     For the cloud service, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.6).
    200 means that an active owner of the instance, judged now, triggered this run; `active` tells
    whether it still runs. A run that does not exist, one that nobody or somebody else triggered, one
    whose person is no owner any more, and one in a deleted thread or channel get the same 404. The
    service accepts an order only for 200 with `active: true`.

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudRunCheck | Problem
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[CloudRunCheck | Problem]:
    """Check the run an order names

     For the cloud service, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.6).
    200 means that an active owner of the instance, judged now, triggered this run; `active` tells
    whether it still runs. A run that does not exist, one that nobody or somebody else triggered, one
    whose person is no owner any more, and one in a deleted thread or channel get the same 404. The
    service accepts an order only for 200 with `active: true`.

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunCheck | Problem]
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
) -> CloudRunCheck | Problem | None:
    """Check the run an order names

     For the cloud service, as an app with the scope `cloud:report` (docs/spec/28-cloud-agents.md 17.6).
    200 means that an active owner of the instance, judged now, triggered this run; `active` tells
    whether it still runs. A run that does not exist, one that nobody or somebody else triggered, one
    whose person is no owner any more, and one in a deleted thread or channel get the same 404. The
    service accepts an order only for 200 with `active: true`.

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudRunCheck | Problem
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
        )
    ).parsed
