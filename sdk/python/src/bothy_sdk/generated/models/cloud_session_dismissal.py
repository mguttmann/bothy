from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="CloudSessionDismissal")


@_attrs_define
class CloudSessionDismissal:
    """Request of `cloud.session.dismiss` for one session.

    Attributes:
        state_since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
    """

    state_since: datetime.datetime

    def to_dict(self) -> dict[str, Any]:
        state_since = self.state_since.isoformat()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "state_since": state_since,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        state_since = datetime.datetime.fromisoformat(d.pop("state_since"))

        cloud_session_dismissal = cls(
            state_since=state_since,
        )

        return cloud_session_dismissal
