# SPDX-License-Identifier: Apache-2.0
"""Step 8: manage a run.

The SDK starts the run with the newest invocation token and calls `execute` only after ``200``.
Every request inside carries that token, so the run can do no more than the person who
triggered it (07 SR9). The live box shows a status line, one step, a text excerpt and metrics;
the answer goes out through the outbox, which never sends it twice; ``finishRun`` reports the
usage.

``run.send`` returns the outbox entry in one of three states: ``sent`` (the server stored the
message), ``failed`` (the server refused it; ``problem_code`` says why) or ``pending`` (stored in
the outbox, but the server did not take it yet). A pending entry goes out later with the same
``client_msg_id``, so `deliver` keeps the run open until it did: the server refuses a message of
a run that has ended (``run_inactive``).
"""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from connect import report
from runtime import TOKENS_IN, Work, usage

from bothy_sdk.adapter import RuntimeFailure
from bothy_sdk.outbox import DELIVER_RETRY_FIRST, OutboxEntry, OutboxState
from bothy_sdk.runs import RunHandle


async def show_progress(run: RunHandle, status_line: str) -> None:
    """Fill the live box and wait until the server stored it.

    Args:
        run: The started run.
        status_line: The status line to show.
    """
    step = run.patch.add_step("status", "read-thread", title="Read the thread")
    run.patch.set_status_line(status_line)
    run.patch.set_last_text_excerpt("Checked the ticket.")
    run.patch.set_metric("tokens_in", TOKENS_IN)
    run.patch.update_step(step, status="completed")
    await run.patch.flush()
    report(8, f"live box updated for run {run.run_id}")


async def deliver(run: RunHandle, text: str, **kwargs: Any) -> OutboxEntry:
    """Send a message of the run and wait while it is pending; return it sent or failed.

    Args:
        run: The started run.
        text: The Markdown text.
        **kwargs: Further arguments of ``run.send``.

    Returns:
        The entry, ``sent`` or ``failed`` (an entry pending longer than the outbox's
        ``max_age`` fails with ``outbox_expired``).
    """
    sent: OutboxEntry = await run.send(text, **kwargs)
    while sent.state is OutboxState.PENDING:
        await asyncio.sleep(DELIVER_RETRY_FIRST)
        # The same client_msg_id: the outbox sends the stored entry again, never a second one.
        sent = await run.send(text, client_msg_id=UUID(sent.key))
    return sent


async def answer(work: Work, run: RunHandle, text: str) -> None:
    """Send the answer and finish the run with its usage.

    Args:
        work: The runtime's state of the run.
        run: The started run.
        text: The answer.

    Raises:
        RuntimeFailure: The server refused the answer; the run ends ``failed``.
    """
    sent = await deliver(run, text)
    if sent.state is OutboxState.FAILED:
        raise RuntimeFailure(f"the answer was refused ({sent.problem_code})")
    report(8, f"answer sent in run {run.run_id}")
    await finish(work, run)


async def finish(work: Work, run: RunHandle) -> None:
    """End the run ``completed`` with a summary and its usage (``finishRun``).

    Args:
        work: The runtime's state of the run.
        run: The started run.
    """
    await run.finish("completed", summary=f"Answered ({work.rule})", costs=[usage()])
    report(8, f"finished run {run.run_id}: completed, usage reported")
