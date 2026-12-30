from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.cloud_seen_session import CloudSeenSession


T = TypeVar("T", bound="CloudSessionsDismissal")


@_attrs_define
class CloudSessionsDismissal:
    """Request of `cloud.session.dismiss` for several sessions.

    Attributes:
        sessions (list[CloudSeenSession]): The sessions the owner saw.
    """

    sessions: list[CloudSeenSession]

    def to_dict(self) -> dict[str, Any]:
        sessions = []
        for sessions_item_data in self.sessions:
            sessions_item = sessions_item_data.to_dict()
            sessions.append(sessions_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "sessions": sessions,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_seen_session import CloudSeenSession

        d = dict(src_dict)
        sessions = []
        _sessions = d.pop("sessions")
        for sessions_item_data in _sessions:
            sessions_item = CloudSeenSession.from_dict(sessions_item_data)

            sessions.append(sessions_item)

        cloud_sessions_dismissal = cls(
            sessions=sessions,
        )

        return cloud_sessions_dismissal
