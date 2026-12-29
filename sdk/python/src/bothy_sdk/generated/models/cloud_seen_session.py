from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

T = TypeVar("T", bound="CloudSeenSession")


@_attrs_define
class CloudSeenSession:
    """A session as the owner saw it.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        state_since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
    """

    id: UUID
    state_since: datetime.datetime

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        state_since = self.state_since.isoformat()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "state_since": state_since,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        state_since = datetime.datetime.fromisoformat(d.pop("state_since"))

        cloud_seen_session = cls(
            id=id,
            state_since=state_since,
        )

        return cloud_seen_session
