from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_usage_window import CloudUsageWindow


T = TypeVar("T", bound="CloudUsage")


@_attrs_define
class CloudUsage:
    """A reading of the usage of an account.

    Attributes:
        read_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        five_hour (CloudUsageWindow | Unset): One usage window of an account.
        seven_day (CloudUsageWindow | Unset): One usage window of an account.
    """

    read_at: datetime.datetime
    five_hour: CloudUsageWindow | Unset = UNSET
    seven_day: CloudUsageWindow | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        read_at = self.read_at.isoformat()

        five_hour: dict[str, Any] | Unset = UNSET
        if not isinstance(self.five_hour, Unset):
            five_hour = self.five_hour.to_dict()

        seven_day: dict[str, Any] | Unset = UNSET
        if not isinstance(self.seven_day, Unset):
            seven_day = self.seven_day.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "read_at": read_at,
            }
        )
        if five_hour is not UNSET:
            field_dict["five_hour"] = five_hour
        if seven_day is not UNSET:
            field_dict["seven_day"] = seven_day

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_usage_window import CloudUsageWindow

        d = dict(src_dict)
        read_at = datetime.datetime.fromisoformat(d.pop("read_at"))

        _five_hour = d.pop("five_hour", UNSET)
        five_hour: CloudUsageWindow | Unset
        if isinstance(_five_hour, Unset):
            five_hour = UNSET
        else:
            five_hour = CloudUsageWindow.from_dict(_five_hour)

        _seven_day = d.pop("seven_day", UNSET)
        seven_day: CloudUsageWindow | Unset
        if isinstance(_seven_day, Unset):
            seven_day = UNSET
        else:
            seven_day = CloudUsageWindow.from_dict(_seven_day)

        cloud_usage = cls(
            read_at=read_at,
            five_hour=five_hour,
            seven_day=seven_day,
        )

        return cloud_usage
