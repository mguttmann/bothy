# SPDX-License-Identifier: Apache-2.0
r"""Reports without a trigger: Hermes cron jobs and other proactive posts (09 14, 17.9).

Hermes sends a message without an invocation in two ways, and both end here:

* in the gateway process, through the platform's ``send`` (a cron job of the gateway's
  scheduler, a turn Hermes ran while no run was open; the result of background work a run
  holds is a turn of that run, 09 17.12): `bothy_hermes_adapter.handler.HermesHandler` posts
  with the adapter loop's client;
* in another process (``hermes cron run``, ``hermes send``), through the plugin's
  ``standalone_sender_fn``: `standalone_send` opens a client of its own with the profile's
  platform configuration and posts once.

The target is Hermes' ``chat_id`` and optional ``thread_id`` (``deliver=<key>`` takes the
platform's home channel, ``<key>:<channel>`` a channel, ``<key>:<channel>:<thread>`` a fixed
thread). Without a thread the post follows the channel's kind (`post_report`): a forum gets a
new post per report (``createThread`` with the title from the report's first line and the report
as its first message), a text channel gets the report in its main thread.

A cron job's delivery is collected instead (FIX-cron-reports-collect): `cron_job` recognises it by
the ``job_id`` Hermes puts into the metadata of a live send or by the header Hermes wraps the
output in (``Cronjob Response: <name>`` and ``(job_id: ...)``). It goes to the collect channel,
not to the channel Hermes names: the channel of ``hermes_adapter.cron_channel``, or else the
channel named `COLLECT_NAME` that the agent may write in the space of Hermes' target. In a forum
every job keeps one post titled with the job's name, and each run is a new message in it; a text
channel takes every run in its main thread. Without a collect channel all cron runs share one post
titled `COLLECT_NAME` in the target forum (a text channel: its main thread).
``hermes_adapter.cron_channel: off`` keeps the earlier behavior. Every write is the
agent's own (no run, no invocation token) and the server checks it with the agent's rights:
``write`` on the channel and ``rl.message`` (09 14). A refusal comes back as a failure result
with the problem code; nothing is retried by hand, and no log line holds a content.

Examples:
    >>> report_title("## Nightly build\\nAll green")
    'Nightly build'
    >>> parse_target("unassigned", None)
    Traceback (most recent call last):
    ...
    bothy_hermes_adapter.reports.ReportError: no report channel assigned
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from bothy_sdk.auth import Credentials, FileDpopKey
from bothy_sdk.client import Client
from bothy_sdk.errors import ProblemError
from bothy_sdk.generated.api.channels import get_channel, list_space_channels
from bothy_sdk.generated.api.messages import create_message
from bothy_sdk.generated.api.threads import create_thread, list_channel_threads
from bothy_sdk.generated.models import (
    Channel,
    ChannelKind,
    ChannelView,
    ChannelViewList,
    Level,
    Message,
    MessageCreate,
    ThreadCreate,
    ThreadCreated,
    ThreadKind,
    ThreadPage,
)
from bothy_sdk.generated.types import Unset
from bothy_sdk.ids import uuid7

from bothy_hermes_adapter import __version__
from bothy_hermes_adapter.config import ConfigError, load_settings, load_token
from bothy_hermes_adapter.context_format import cut_with_note

__all__ = [
    "COLLECT_NAME",
    "STANDALONE_AGENT",
    "TITLE_MAX",
    "CronJob",
    "ReportError",
    "ReportTarget",
    "SendInThread",
    "cron_job",
    "direct_send",
    "parse_target",
    "post_report",
    "recovered_reply",
    "report_title",
    "standalone_send",
]

_LOG = logging.getLogger("bothy_hermes_adapter")

TITLE_MAX: Final = 200
"""``thread.title_max_chars`` (03): the longest title of a new forum post."""

STANDALONE_AGENT: Final = "hermes-adapter-standalone"
"""The adapter name in the ``User-Agent`` of the standalone sender (06 2)."""

UNASSIGNED: Final = "unassigned"
"""The installer's placeholder home channel (no report channel assigned)."""

COLLECT_NAME: Final = "Cronjobs"
"""The channel that collects cron deliveries by name, and the title of the one post they share in
a forum when no such channel exists (09 17.9)."""

_CRON_HEADER: Final = re.compile(r"Cronjob Response: (?P<name>[^\n]*)\n\(job_id: [^)\n]*\)")
"""The header Hermes wraps a cron job's output in (``cron.wrap_response``, on by default)."""

SendInThread = Callable[[UUID, str], Awaitable[UUID | None]]
"""Posts a text into a thread as the agent; returns the message ID once it is stored."""


class ReportError(Exception):
    """A report that was not posted; the text is the reason Hermes shows (never a content)."""


@dataclass(frozen=True)
class ReportTarget:
    """Where a report goes.

    Attributes:
        channel_id: The channel (Hermes' ``chat_id``).
        thread_id: A fixed thread, or ``None`` to follow the channel's kind.
    """

    channel_id: UUID
    thread_id: UUID | None = None


RECOVERED_PREFIX = "\u267b\ufe0f Recovered reply"
"""The start of every notice of Hermes' delivery ledger before a reply it sends again."""
_RECOVERED_END = ":\n\n"


def recovered_reply(content: str) -> str | None:
    r"""The reply behind a notice of Hermes' delivery ledger, or ``None`` for any other text.

    Hermes records each final reply before the send and, when the send failed or the gateway
    restarted during it, sends it again with a notice that it may be a duplicate (its
    ``gateway.delivery_ledger``: restart, reconnect and rate limit notices). The notice is one
    line ending with a colon and an empty line.

    Examples:
        >>> recovered_reply("\u267b\ufe0f Recovered reply (restart), may be a duplicate:\n\nDone.")
        'Done.'
        >>> recovered_reply("Done.") is None
        True
    """
    if not content.startswith(RECOVERED_PREFIX):
        return None
    notice, end, reply = content.partition(_RECOVERED_END)
    if not end or "\n" in notice:
        return None
    return reply


@dataclass(frozen=True)
class CronJob:
    """A cron job's delivery.

    Attributes:
        title: The title of the job's post in a collect forum: the job's name.
    """

    title: str


def _one_line(text: str) -> str:
    return " ".join(text.split())


def cron_job(text: str, job_id: object = None) -> CronJob | None:
    r"""The cron job a delivery comes from, or ``None`` for any other report.

    Args:
        text: The delivered text.
        job_id: The ``job_id`` of the send's metadata (a live send of Hermes' scheduler).

    Returns:
        The job, titled with the name from Hermes' header, else ``Cronjob <job_id>``.

    Examples:
        >>> cron_job("Cronjob Response: Disk check\n(job_id: 1f)\n---\n\nok").title
        'Disk check'
        >>> cron_job("Nightly: green") is None
        True
    """
    match = _CRON_HEADER.match(text)
    name = _one_line(match["name"]) if match else ""
    if not name:
        ident = _one_line(str(job_id or ""))
        if not ident:
            return None
        name = f"Cronjob {ident}"
    return CronJob(name[:TITLE_MAX].rstrip())


def parse_target(chat_id: str, thread_id: str | None) -> ReportTarget:
    """Read Hermes' ``chat_id`` and ``thread_id`` as a report target.

    Args:
        chat_id: The channel ID, or the installer's placeholder.
        thread_id: A thread ID, or ``None``/empty.

    Returns:
        The target.

    Raises:
        ReportError: The placeholder (no report channel assigned) or an ID that is no UUID.
    """
    raw = str(chat_id or "").strip()
    if not raw or raw == UNASSIGNED:
        raise ReportError("no report channel assigned")
    try:
        channel = UUID(raw)
        thread = UUID(str(thread_id).strip()) if thread_id else None
    except ValueError:
        raise ReportError("the target is not a channel or thread ID of this server") from None
    return ReportTarget(channel, thread)


def report_title(text: str) -> str:
    """The title of a new forum post: the first non-empty line without Markdown heading marks.

    Args:
        text: The report.

    Returns:
        At most `TITLE_MAX` characters; ``"Report"`` when the report has no visible line.
    """
    for line in text.splitlines():
        stripped = line.strip().lstrip("#").strip()
        if stripped:
            return stripped[:TITLE_MAX].rstrip()
    return "Report"


async def post_report(
    client: Client,
    target: ReportTarget,
    text: str,
    *,
    max_bytes: int,
    send: SendInThread,
    cron: CronJob | None = None,
    cron_channel: UUID | None = None,
) -> UUID | None:
    """Post a report as the agent, without a run (09 14).

    Args:
        client: The agent's client.
        target: Channel and optional thread.
        text: The report (cut to ``max_bytes`` at a UTF-8 boundary, ending with a note).
        max_bytes: ``hermes_adapter.max_message_bytes``.
        send: Posts into an existing thread.
        cron: The cron job of a delivery to collect; ``None`` posts to ``target``.
        cron_channel: ``hermes_adapter.cron_channel``; ``None`` looks for `COLLECT_NAME`.

    Returns:
        The message ID, or the ID of the new forum post.

    Raises:
        ReportError: An empty report, a dm channel, or a refusal of the server (its code).
    """
    body, was_cut = cut_with_note(text, max_bytes)
    if was_cut:  # the note tells the reader that text is missing (09 17.9)
        _LOG.warning("report cut to the message limit code=report_cut")
    if not body.strip():
        raise ReportError("the report is empty")
    try:
        with client.unbound():
            if cron is not None:
                return await _collect(client, target.channel_id, cron, cron_channel, body, send)
            if target.thread_id is not None:
                return await send(target.thread_id, body)
            view = await client.call_as(
                ChannelView, get_channel.asyncio_detailed, channel_id=target.channel_id
            )
            channel = view.channel
            if channel.kind is ChannelKind.FORUM:
                return await _new_post(client, target.channel_id, body)
            main = channel.main_thread_id
            if channel.kind is not ChannelKind.TEXT or isinstance(main, Unset):
                raise ReportError("reports go to a text channel or a forum")
            return await send(main, body)
    except ProblemError as exc:
        _LOG.info("report refused code=%s", exc.code)
        raise ReportError(f"refused by the server: {exc.code}") from None


async def _channel(client: Client, channel_id: UUID) -> ChannelView:
    return await client.call_as(ChannelView, get_channel.asyncio_detailed, channel_id=channel_id)


async def _named_collect(client: Client, own: Channel) -> Channel | None:
    """The live channel named `COLLECT_NAME` the agent may write in, in the space of ``own``."""
    if isinstance(own.space_id, Unset):
        return None
    listed = await client.call_as(
        ChannelViewList, list_space_channels.asyncio_detailed, space_id=own.space_id
    )
    for view in listed.items:
        channel = view.channel
        if (
            channel.name.casefold() == COLLECT_NAME.casefold()
            and channel.kind in (ChannelKind.FORUM, ChannelKind.TEXT)
            and view.level is not Level.READ
            and not channel.read_only
            and isinstance(channel.archived_at, Unset)
        ):
            return channel
    return None


async def _collect(
    client: Client,
    channel_id: UUID,
    cron: CronJob,
    configured: UUID | None,
    body: str,
    send: SendInThread,
) -> UUID | None:
    """A cron job's delivery into the collect channel, one post per job in a forum (17.9)."""
    title = cron.title
    if configured is not None:
        channel = (await _channel(client, configured)).channel
    else:
        own = (await _channel(client, channel_id)).channel
        found = await _named_collect(client, own)
        channel, title = (found, title) if found is not None else (own, COLLECT_NAME)
    if channel.kind is ChannelKind.FORUM:
        post = await _post_titled(client, channel.id, title)
        if post is not None:
            return await send(post, body)
        return await _new_post(client, channel.id, body, title)
    main = channel.main_thread_id
    if channel.kind is not ChannelKind.TEXT or isinstance(main, Unset):
        raise ReportError("reports go to a text channel or a forum")
    return await send(main, body)


async def _post_titled(client: Client, channel_id: UUID, title: str) -> UUID | None:
    """The forum post titled ``title`` (spaces folded), or ``None``."""
    wanted = _one_line(title)
    cursor: str | None = None
    while True:
        extra = {"cursor": cursor} if cursor else {}
        page = await client.call_as(
            ThreadPage, list_channel_threads.asyncio_detailed, channel_id=channel_id, **extra
        )
        for thread in page.items:
            if thread.kind is ThreadKind.THREAD and _one_line(thread.title) == wanted:
                return thread.id
        if isinstance(page.next_cursor, Unset) or not page.next_cursor:
            return None
        cursor = page.next_cursor


async def _new_post(client: Client, channel_id: UUID, body: str, title: str | None = None) -> UUID:
    """A forum post: ``createThread`` with the report as its first message."""
    request = ThreadCreate(
        title=title or report_title(body),
        first_message=MessageCreate(client_msg_id=uuid7(), content_md=body),
    )
    with client.idempotency_key(str(uuid7())):
        created = await client.call_as(
            ThreadCreated, create_thread.asyncio_detailed, channel_id=channel_id, body=request
        )
    return created.thread.id


async def direct_send(client: Client, thread_id: UUID, text: str) -> UUID | None:
    """One ``createMessage`` with a fresh ``client_msg_id`` (the client repeats it on retries).

    Args:
        client: The agent's client (unbound: the message belongs to no run).
        thread_id: The thread.
        text: The Markdown text.

    Returns:
        The message ID.
    """
    body = MessageCreate(client_msg_id=uuid7(), content_md=text)
    message = await client.call_as(
        Message, create_message.asyncio_detailed, thread_id=thread_id, body=body
    )
    return message.id


async def standalone_send(
    pconfig: Any,
    chat_id: str,
    message: str,
    thread_id: str | None = None,
    media_files: Any = None,
    **_: Any,
) -> dict[str, Any]:
    """Hermes' ``standalone_sender_fn``: one report from a process without the gateway (17.9).

    The settings, the token file and the DPoP key come from the platform section Hermes hands
    over (``PlatformConfig.extra``), never from the environment (17.2).

    Args:
        pconfig: Hermes' ``PlatformConfig`` of the platform.
        chat_id: The channel.
        message: The report.
        thread_id: A fixed thread, if any.
        media_files: Attachments; refused (a report carries text only), nothing is sent.

    Returns:
        ``{"success": True, "message_id": ...}`` or ``{"error": <reason>}``.
    """
    if media_files:
        return {"error": "attachments are not supported by this server adapter yet"}
    try:
        target = parse_target(chat_id, thread_id)
        extra: Mapping[str, Any] = dict(getattr(pconfig, "extra", None) or {})
        settings = load_settings(extra)
        credentials = Credentials(
            load_token(settings.token_file),
            FileDpopKey.load(settings.dpop_key_file) if settings.dpop_key_file else None,
        )
    except ReportError as exc:
        return {"error": str(exc)}
    except (ConfigError, OSError, ValueError) as exc:
        _LOG.error("report not sent: configuration %s", type(exc).__name__)
        return {"error": "the platform configuration is not usable"}
    try:
        async with Client(
            settings.server_url,
            credentials,
            settings=settings.sdk,
            user_agent=f"{STANDALONE_AGENT}/{__version__}",
        ) as client:

            async def send(thread: UUID, text: str) -> UUID | None:
                return await direct_send(client, thread, text)

            posted = await post_report(
                client,
                target,
                message,
                max_bytes=settings.max_message_bytes,
                send=send,
                cron=cron_job(message) if settings.cron_collect else None,
                cron_channel=settings.cron_channel,
            )
    except ReportError as exc:
        return {"error": str(exc)}
    except Exception as exc:  # a transport failure after the client's retries
        _LOG.warning("report not sent: %s", type(exc).__name__)
        return {"error": f"the server was not reachable ({type(exc).__name__})"}
    return {"success": True, "message_id": str(posted) if posted else None}
