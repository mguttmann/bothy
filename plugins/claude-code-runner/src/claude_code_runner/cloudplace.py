# SPDX-License-Identifier: Apache-2.0
"""The place of a run, cloud or this host, as the server names it (28-cloud-agents.md 16.3, 16.4).

The runner has no turn in the cloud yet: a run that the switch sends there still works on this
host. What it obeys already is the other direction. A run of somebody who is no owner never
continues a cloud session, and an input of somebody else is never passed into one.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from uuid import UUID

import httpx
from bothy_sdk.client import Client
from bothy_sdk.errors import NotFoundError, ProblemError
from bothy_sdk.generated.api.agent_runtime import get_run_cloud_place
from bothy_sdk.generated.models.cloud_run_place import CloudRunPlace

__all__ = ["UNKNOWN", "in_cloud", "input_may_pass", "run_place"]

_LOG = logging.getLogger("claude_code_runner")
_PREFIX = "session_"
_ASK_SECONDS = 30.0
"""The longest wait for the answer; the client repeats a failed request within it."""

UNKNOWN = ("", "")
"""The server gave no place: it cannot say now, or it does not know the question."""


def in_cloud(session_ref: object) -> bool:
    """Whether a session reference names a cloud session.

    >>> in_cloud("session_01ABC"), in_cloud("0192f4a0-7b1c-7c02-8a05-5b6c7d8e9f05")
    (True, False)
    """
    return isinstance(session_ref, str) and session_ref.startswith(_PREFIX)


async def _ask(client: Client, run_id: UUID, **which: Any) -> tuple[str, str]:
    try:
        async with asyncio.timeout(_ASK_SECONDS):
            answer = await client.call_as(
                CloudRunPlace, get_run_cloud_place.asyncio_detailed, run_id=run_id, **which
            )
    except NotFoundError:
        return UNKNOWN  # an older server, or an input that is not of this run
    except (ProblemError, httpx.HTTPError, TimeoutError, TypeError, ValueError, KeyError) as error:
        line = {"event": "cloud_place_unknown", "run_id": str(run_id)}
        _LOG.warning(json.dumps({**line, "error": type(error).__name__}))
        return UNKNOWN
    return str(answer.place.value), str(answer.source.value)


async def run_place(client: Client, run_id: UUID) -> tuple[str, str]:
    """Ask before a session is started or resumed.

    Args:
        client: The client of the run's agent.
        run_id: The run.

    Returns:
        ``place`` and ``source`` of the server, or `UNKNOWN`.
    """
    return await _ask(client, run_id)


async def input_may_pass(
    client: Client,
    run_id: UUID,
    *,
    message_id: UUID | None = None,
    interaction_id: UUID | None = None,
) -> bool:
    """Ask before an input of a person goes into a cloud session that runs.

    Args:
        client: The client of the run's agent.
        run_id: The run.
        message_id: The follow-up; exactly one of the two names the input.
        interaction_id: The interaction with a card.

    Returns:
        True only for the answer ``cloud``.

    Raises:
        ValueError: None or both of the inputs are named.
    """
    if (message_id is None) == (interaction_id is None):
        raise ValueError("one input")
    which = {"interaction_id": interaction_id} if message_id is None else {"message_id": message_id}
    return (await _ask(client, run_id, **which))[0] == "cloud"
