from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_place_value import CloudPlaceValue
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudPlaceSetting")


@_attrs_define
class CloudPlaceSetting:
    """One switch that is not `inherit`. Exactly one of `channel_id` and `thread_id` is set.

    Attributes:
        place (CloudPlaceValue): Where a session works.
        updated_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        channel_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        reason (str | Unset): Why.
    """

    place: CloudPlaceValue
    updated_at: datetime.datetime
    channel_id: UUID | Unset = UNSET
    thread_id: UUID | Unset = UNSET
    reason: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        place = self.place.value

        updated_at = self.updated_at.isoformat()

        channel_id: str | Unset = UNSET
        if not isinstance(self.channel_id, Unset):
            channel_id = str(self.channel_id)

        thread_id: str | Unset = UNSET
        if not isinstance(self.thread_id, Unset):
            thread_id = str(self.thread_id)

        reason = self.reason

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "place": place,
                "updated_at": updated_at,
            }
        )
        if channel_id is not UNSET:
            field_dict["channel_id"] = channel_id
        if thread_id is not UNSET:
            field_dict["thread_id"] = thread_id
        if reason is not UNSET:
            field_dict["reason"] = reason

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        place = CloudPlaceValue(d.pop("place"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        _channel_id = d.pop("channel_id", UNSET)
        channel_id: UUID | Unset
        if isinstance(_channel_id, Unset):
            channel_id = UNSET
        else:
            channel_id = UUID(_channel_id)

        _thread_id = d.pop("thread_id", UNSET)
        thread_id: UUID | Unset
        if isinstance(_thread_id, Unset):
            thread_id = UNSET
        else:
            thread_id = UUID(_thread_id)

        reason = d.pop("reason", UNSET)

        cloud_place_setting = cls(
            place=place,
            updated_at=updated_at,
            channel_id=channel_id,
            thread_id=thread_id,
            reason=reason,
        )

        cloud_place_setting.additional_properties = d
        return cloud_place_setting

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
