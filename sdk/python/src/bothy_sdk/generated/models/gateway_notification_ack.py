from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

T = TypeVar("T", bound="GatewayNotificationAck")


@_attrs_define
class GatewayNotificationAck:
    """The client received the hint `notification.created` with this `nid` and can show it (13 4.7). Clients send it for
    every hint with `ack_requested`; it stops the push the server would send for that hint after
    `notify.fallback_push_after` (13 4.7). People only; only a hint with `ack_requested` that the same connection
    received counts, any other `nid` changes nothing.

        Attributes:
            nid (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    nid: UUID

    def to_dict(self) -> dict[str, Any]:
        nid = str(self.nid)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "nid": nid,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        nid = UUID(d.pop("nid"))

        gateway_notification_ack = cls(
            nid=nid,
        )

        return gateway_notification_ack
