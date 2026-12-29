from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudUsageHour")


@_attrs_define
class CloudUsageHour:
    """The highest used share of each window in one hour.

    Attributes:
        hour (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        five_hour_percent (int | Unset): Window of five hours; absent without a reading.
        seven_day_percent (int | Unset): Window of seven days; absent without a reading.
    """

    hour: datetime.datetime
    five_hour_percent: int | Unset = UNSET
    seven_day_percent: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        hour = self.hour.isoformat()

        five_hour_percent = self.five_hour_percent

        seven_day_percent = self.seven_day_percent

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "hour": hour,
            }
        )
        if five_hour_percent is not UNSET:
            field_dict["five_hour_percent"] = five_hour_percent
        if seven_day_percent is not UNSET:
            field_dict["seven_day_percent"] = seven_day_percent

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        hour = datetime.datetime.fromisoformat(d.pop("hour"))

        five_hour_percent = d.pop("five_hour_percent", UNSET)

        seven_day_percent = d.pop("seven_day_percent", UNSET)

        cloud_usage_hour = cls(
            hour=hour,
            five_hour_percent=five_hour_percent,
            seven_day_percent=seven_day_percent,
        )

        cloud_usage_hour.additional_properties = d
        return cloud_usage_hour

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
