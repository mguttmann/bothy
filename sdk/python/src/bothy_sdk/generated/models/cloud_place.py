from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_place_choice import CloudPlaceChoice
from ..models.cloud_place_source import CloudPlaceSource
from ..models.cloud_place_value import CloudPlaceValue
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudPlace")


@_attrs_define
class CloudPlace:
    """The switch of one channel or thread and the place that applies to a session that starts now. Exactly one of
    `channel_id` and `thread_id` is set.

        Attributes:
            place (CloudPlaceChoice): A switch: a place, or the place of the level above.
            effective (CloudPlaceValue): Where a session works.
            source (CloudPlaceSource): The level whose switch applies.
            channel_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
            thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
            reason (str | Unset): Reason of the own switch.
            updated_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
    """

    place: CloudPlaceChoice
    effective: CloudPlaceValue
    source: CloudPlaceSource
    channel_id: UUID | Unset = UNSET
    thread_id: UUID | Unset = UNSET
    reason: str | Unset = UNSET
    updated_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        place = self.place.value

        effective = self.effective.value

        source = self.source.value

        channel_id: str | Unset = UNSET
        if not isinstance(self.channel_id, Unset):
            channel_id = str(self.channel_id)

        thread_id: str | Unset = UNSET
        if not isinstance(self.thread_id, Unset):
            thread_id = str(self.thread_id)

        reason = self.reason

        updated_at: str | Unset = UNSET
        if not isinstance(self.updated_at, Unset):
            updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "place": place,
                "effective": effective,
                "source": source,
            }
        )
        if channel_id is not UNSET:
            field_dict["channel_id"] = channel_id
        if thread_id is not UNSET:
            field_dict["thread_id"] = thread_id
        if reason is not UNSET:
            field_dict["reason"] = reason
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        place = CloudPlaceChoice(d.pop("place"))

        effective = CloudPlaceValue(d.pop("effective"))

        source = CloudPlaceSource(d.pop("source"))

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

        _updated_at = d.pop("updated_at", UNSET)
        updated_at: datetime.datetime | Unset
        if isinstance(_updated_at, Unset):
            updated_at = UNSET
        else:
            updated_at = datetime.datetime.fromisoformat(_updated_at)

        cloud_place = cls(
            place=place,
            effective=effective,
            source=source,
            channel_id=channel_id,
            thread_id=thread_id,
            reason=reason,
            updated_at=updated_at,
        )

        cloud_place.additional_properties = d
        return cloud_place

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
