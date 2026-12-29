from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="CloudSessionAnswer")


@_attrs_define
class CloudSessionAnswer:
    """Request of `cloud.session.answer`.

    Attributes:
        message_id (str): `unclear_message_id` of the session, so an answer never meets a later message.
        send_again (bool): True: send it again. False: leave it.
    """

    message_id: str
    send_again: bool

    def to_dict(self) -> dict[str, Any]:
        message_id = self.message_id

        send_again = self.send_again

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "message_id": message_id,
                "send_again": send_again,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        message_id = d.pop("message_id")

        send_again = d.pop("send_again")

        cloud_session_answer = cls(
            message_id=message_id,
            send_again=send_again,
        )

        return cloud_session_answer
