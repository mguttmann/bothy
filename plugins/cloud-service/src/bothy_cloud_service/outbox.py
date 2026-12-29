# SPDX-License-Identifier: Apache-2.0
"""The messages to one session on disk (docs/spec/28-cloud-agents.md section 6)."""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from bothy_cloud_service.marker import new_marker
from bothy_cloud_service.store import StoreError, private_folder, write_private

__all__ = ["OPEN", "Message", "MessageState", "Outbox"]


class MessageState(StrEnum):
    """How far a message got."""

    STORED = "stored"
    """On disk, never handed to a client (or proven not to have arrived)."""
    SENDING = "sending"
    """Handed to a client; whether the service took it is not known."""
    TAKEN = "taken"
    """The service took it."""
    DROPPED = "dropped"
    """Never handed over and never to be: its order was stopped before."""
    DOUBT = "doubt"
    """Handed over, and nobody will find out by sending it again: its order was stopped."""


OPEN = (MessageState.STORED, MessageState.SENDING)
"""The states in which a message is still to be brought further."""


@dataclass(frozen=True)
class Message:
    """One message.

    Attributes:
        number: its place in the order of the session, from 1.
        id: its unique marker.
        text: the text without the marker.
        state: how far it got.
        sent_at: Unix time of the last hand-over, 0 before the first.
        attempts: number of hand-overs.
    """

    number: int
    id: str
    text: str
    state: MessageState = MessageState.STORED
    sent_at: float = 0.0
    attempts: int = 0


class Outbox:
    """All messages of one session, oldest first, one file each."""

    def __init__(self, folder: Path) -> None:
        """Load the messages of `folder`.

        Raises:
            StoreError: a file is broken; going on without it could lose or repeat a message.
        """
        self._folder = private_folder(folder)
        self.messages: list[Message] = []
        for path in sorted(folder.glob("*.json")):
            try:
                data = json.loads(path.read_bytes())
                message = Message(**(data | {"state": MessageState(data["state"])}))
            except (ValueError, TypeError, KeyError) as error:
                raise StoreError(f"{path.name} is broken") from error
            self.messages.append(message)

    def add(self, text: str, state: MessageState = MessageState.STORED) -> Message:
        """Store a new message behind all others."""
        message = Message(len(self.messages) + 1, new_marker(), text, state)
        self._write(message)
        self.messages.append(message)
        return message

    def change(
        self,
        message: Message,
        *,
        state: MessageState,
        sent_at: float | None = None,
    ) -> Message:
        """Store a new state; with `sent_at` this is one more hand-over."""
        changed = dataclasses.replace(message, state=state)
        if sent_at is not None:
            changed = dataclasses.replace(changed, sent_at=sent_at, attempts=message.attempts + 1)
        self._write(changed)
        self.messages[message.number - 1] = changed
        return changed

    def withdraw(self) -> None:
        """Close every message behind the first that is still open; none is sent after this."""
        for message in self.messages[1:]:
            if message.state is MessageState.STORED:
                self.change(message, state=MessageState.DROPPED)
            elif message.state is MessageState.SENDING:
                self.change(message, state=MessageState.DOUBT)

    def _write(self, message: Message) -> None:
        path = self._folder / f"{message.number:06d}.json"
        write_private(path, dataclasses.asdict(message))
