from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudUsageWindow")


@_attrs_define
class CloudUsageWindow:
    """One usage window of an account.

    Attributes:
        used_percent (int): Used share.
        resets_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
    """

    used_percent: int
    resets_at: datetime.datetime | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        used_percent = self.used_percent

        resets_at: str | Unset = UNSET
        if not isinstance(self.resets_at, Unset):
            resets_at = self.resets_at.isoformat()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "used_percent": used_percent,
            }
        )
        if resets_at is not UNSET:
            field_dict["resets_at"] = resets_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        used_percent = d.pop("used_percent")

        _resets_at = d.pop("resets_at", UNSET)
        resets_at: datetime.datetime | Unset
        if isinstance(_resets_at, Unset):
            resets_at = UNSET
        else:
            resets_at = datetime.datetime.fromisoformat(_resets_at)

        cloud_usage_window = cls(
            used_percent=used_percent,
            resets_at=resets_at,
        )

        return cloud_usage_window
