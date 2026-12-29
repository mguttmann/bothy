from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_usage_window_report import CloudUsageWindowReport


T = TypeVar("T", bound="CloudUsageReport")


@_attrs_define
class CloudUsageReport:
    """A reading of the usage of an account in a report.

    Attributes:
        read_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        five_hour (CloudUsageWindowReport | Unset): One usage window of an account in a report.
        seven_day (CloudUsageWindowReport | Unset): One usage window of an account in a report.
    """

    read_at: datetime.datetime
    five_hour: CloudUsageWindowReport | Unset = UNSET
    seven_day: CloudUsageWindowReport | Unset = UNSET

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
        from ..models.cloud_usage_window_report import CloudUsageWindowReport

        d = dict(src_dict)
        read_at = datetime.datetime.fromisoformat(d.pop("read_at"))

        _five_hour = d.pop("five_hour", UNSET)
        five_hour: CloudUsageWindowReport | Unset
        if isinstance(_five_hour, Unset):
            five_hour = UNSET
        else:
            five_hour = CloudUsageWindowReport.from_dict(_five_hour)

        _seven_day = d.pop("seven_day", UNSET)
        seven_day: CloudUsageWindowReport | Unset
        if isinstance(_seven_day, Unset):
            seven_day = UNSET
        else:
            seven_day = CloudUsageWindowReport.from_dict(_seven_day)

        cloud_usage_report = cls(
            read_at=read_at,
            five_hour=five_hour,
            seven_day=seven_day,
        )

        return cloud_usage_report
