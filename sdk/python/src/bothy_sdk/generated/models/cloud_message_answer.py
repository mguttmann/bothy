from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CloudMessageAnswer")


@_attrs_define
class CloudMessageAnswer:
    """The answer of the owner about a message in doubt.

    Attributes:
        session_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        message_id (str): The message, as the service reported it.
        send_again (bool): True: send it again. False: leave it.
    """

    session_id: UUID
    message_id: str
    send_again: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        session_id = str(self.session_id)

        message_id = self.message_id

        send_again = self.send_again

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "session_id": session_id,
                "message_id": message_id,
                "send_again": send_again,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        session_id = UUID(d.pop("session_id"))

        message_id = d.pop("message_id")

        send_again = d.pop("send_again")

        cloud_message_answer = cls(
            session_id=session_id,
            message_id=message_id,
            send_again=send_again,
        )

        cloud_message_answer.additional_properties = d
        return cloud_message_answer

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
