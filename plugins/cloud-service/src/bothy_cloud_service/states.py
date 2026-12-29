# SPDX-License-Identifier: Apache-2.0
"""The states of an order: run state, who has to act, sentence (28-cloud-agents.md section 10).

`tests/test_states.py` holds this table and the one of the chapter equal.
"""

from __future__ import annotations

from typing import NamedTuple

__all__ = ["STATES", "State"]


class State(NamedTuple):
    """One row: the run state it means, who has to act, and the sentence for the owner."""

    run_state: str
    actor: str
    sentence: str


STATES = {
    "waiting_place": State("queued", "nobody", "Waits for a free place in the cloud."),
    "waiting_account": State("queued", "nobody", "Waits until an account has room again."),
    "account_blocked": State(
        "queued",
        "owner",
        "The account cannot be used. Sign in again, or switch paid usage off.",
    ),
    "clock_unknown": State(
        "queued", "owner", "The clock of the host is wrong. Set it right to continue."
    ),
    "starts_paused": State("queued", "owner", "Starts are paused. Switch them on to continue."),
    "not_prepared": State(
        "failed", "owner", "The order could not be prepared. Check the order, then order again."
    ),
    "launching": State("running", "nobody", "The cloud session is being started."),
    "launch_failed": State(
        "failed",
        "owner",
        "The cloud session did not start. Look on claude.ai whether one exists, then order again.",
    ),
    "unknown_dialog": State(
        "failed",
        "owner",
        "The Claude client asks something that the cloud service does not answer. "
        "Look at the question in the folder of the order.",
    ),
    "starting": State(
        "running", "nobody", "The cloud session has the order and prepares its machine."
    ),
    "working": State("running", "nobody", "The cloud session works."),
    "sending": State("running", "nobody", "Your message is on its way."),
    "message_unclear": State(
        "running",
        "owner",
        "It is not certain that your message arrived. Say whether to send it again.",
    ),
    "unreadable": State(
        "running",
        "nobody",
        "The cloud session cannot be read at the moment. "
        "The cloud service tries again and sends nothing until then.",
    ),
    "settling": State(
        "running",
        "nobody",
        "The cloud session seems to be finished. The cloud service checks once more.",
    ),
    "importing": State("running", "nobody", "The result is being fetched and checked."),
    "waiting_agent": State(
        "running",
        "nobody",
        "Something that the session started in the background has not reported for a long time.",
    ),
    "client_missing": State(
        "running",
        "owner",
        "The Claude client cannot be started on the host. "
        "Set it right there; your message is kept and goes out afterwards.",
    ),
    "limit_reached": State(
        "running", "nobody", "The account is at its limit. Work goes on after the reset."
    ),
    "login_expired": State(
        "running", "owner", "The login of the account has expired. Sign in again."
    ),
    "paid_usage_on": State(
        "running", "owner", "Paid usage is on for the account. Switch it off to continue."
    ),
    "machine_lost": State(
        "running", "nobody", "The machine is gone. The cloud service goes on in a new session."
    ),
    "finished": State("completed", "nobody", "The cloud session is finished."),
    "finished_without_marker": State(
        "completed",
        "nobody",
        "The cloud session stopped without a final report. This is what it left.",
    ),
    "import_failed": State(
        "failed",
        "owner",
        "The result could not be fetched in time. The commit is named and not checked.",
    ),
    "limit_too_long": State(
        "failed",
        "owner",
        "The account stayed at its limit for too long. Send a new message to go on.",
    ),
    "records_broken": State(
        "failed",
        "owner",
        "What the host stored of this session cannot be read. Look at the session on claude.ai.",
    ),
    "result_refused": State(
        "failed", "owner", "The result did not pass the checks. Look at the session on claude.ai."
    ),
    "stopping": State(
        "cancelled", "nobody", "Stopped. The cloud session may still work for a moment."
    ),
    "stopped": State("cancelled", "nobody", "Stopped."),
    "platform_tools": State(
        "failed",
        "owner",
        "The session had tools that can start other sessions, so it was stopped. "
        "Look at your sessions on claude.ai, then order again.",
    ),
    "out_of_time": State(
        "failed", "owner", "The order took too long and was stopped. Decide whether to go on."
    ),
}
"""Every state by its name."""
