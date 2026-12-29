from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ...client import AuthenticatedClient, Client
from ...models.cloud_run_place import CloudRunPlace
from ...models.problem import Problem
from ...types import UNSET, Response, Unset


def _get_kwargs(
    run_id: UUID,
    *,
    message_id: UUID | Unset = UNSET,
    interaction_id: UUID | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_message_id: str | Unset = UNSET
    if not isinstance(message_id, Unset):
        json_message_id = str(message_id)
    params["message_id"] = json_message_id

    json_interaction_id: str | Unset = UNSET
    if not isinstance(interaction_id, Unset):
        json_interaction_id = str(interaction_id)
    params["interaction_id"] = json_interaction_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/runs/{run_id}/cloud-place".format(
            run_id=quote(str(run_id), safe=""),
        ),
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CloudRunPlace | Problem:
    if response.status_code == 200:
        response_200 = CloudRunPlace.from_dict(response.json())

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
    message_id: UUID | Unset = UNSET,
    interaction_id: UUID | Unset = UNSET,
) -> Response[CloudRunPlace | Problem]:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts or resumes a session
    (docs/spec/28-cloud-agents.md 16.3). The first that applies: a run that no active owner triggered,
    judged at the time of the question, works `local` (`source: run`), also when its thread has a cloud
    session, which it then must not resume: it starts a new local session. An existing session keeps its
    place (`source: session`). Otherwise the switch of the thread, of the channel or the default
    applies.

    Before the runner passes a person's input into a session that already runs in the cloud, it asks
    again with `message_id` (a follow-up) or `interaction_id` (16.4). Then the author of that input must
    be an active owner too. Any answer but `place: cloud` means: do not pass it on. 404 for an input
    that does not belong to the run.

    A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        message_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        interaction_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunPlace | Problem]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        message_id=message_id,
        interaction_id=interaction_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    message_id: UUID | Unset = UNSET,
    interaction_id: UUID | Unset = UNSET,
) -> CloudRunPlace | Problem | None:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts or resumes a session
    (docs/spec/28-cloud-agents.md 16.3). The first that applies: a run that no active owner triggered,
    judged at the time of the question, works `local` (`source: run`), also when its thread has a cloud
    session, which it then must not resume: it starts a new local session. An existing session keeps its
    place (`source: session`). Otherwise the switch of the thread, of the channel or the default
    applies.

    Before the runner passes a person's input into a session that already runs in the cloud, it asks
    again with `message_id` (a follow-up) or `interaction_id` (16.4). Then the author of that input must
    be an active owner too. Any answer but `place: cloud` means: do not pass it on. 404 for an input
    that does not belong to the run.

    A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        message_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        interaction_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CloudRunPlace | Problem
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
        message_id=message_id,
        interaction_id=interaction_id,
    ).parsed


async def asyncio_detailed(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    message_id: UUID | Unset = UNSET,
    interaction_id: UUID | Unset = UNSET,
) -> Response[CloudRunPlace | Problem]:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts or resumes a session
    (docs/spec/28-cloud-agents.md 16.3). The first that applies: a run that no active owner triggered,
    judged at the time of the question, works `local` (`source: run`), also when its thread has a cloud
    session, which it then must not resume: it starts a new local session. An existing session keeps its
    place (`source: session`). Otherwise the switch of the thread, of the channel or the default
    applies.

    Before the runner passes a person's input into a session that already runs in the cloud, it asks
    again with `message_id` (a follow-up) or `interaction_id` (16.4). Then the author of that input must
    be an active owner too. Any answer but `place: cloud` means: do not pass it on. 404 for an input
    that does not belong to the run.

    A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        message_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        interaction_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CloudRunPlace | Problem]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        message_id=message_id,
        interaction_id=interaction_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    message_id: UUID | Unset = UNSET,
    interaction_id: UUID | Unset = UNSET,
) -> CloudRunPlace | Problem | None:
    """Read where the session of a run works

     Only the agent of the run. The runner asks before it starts or resumes a session
    (docs/spec/28-cloud-agents.md 16.3). The first that applies: a run that no active owner triggered,
    judged at the time of the question, works `local` (`source: run`), also when its thread has a cloud
    session, which it then must not resume: it starts a new local session. An existing session keeps its
    place (`source: session`). Otherwise the switch of the thread, of the channel or the default
    applies.

    Before the runner passes a person's input into a session that already runs in the cloud, it asks
    again with `message_id` (a follow-up) or `interaction_id` (16.4). Then the author of that input must
    be an active owner too. Any answer but `place: cloud` means: do not pass it on. 404 for an input
    that does not belong to the run.

    A runner works locally when the server does not know this operation (404).

    Args:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        message_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        interaction_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.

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
            message_id=message_id,
            interaction_id=interaction_id,
        )
    ).parsed
