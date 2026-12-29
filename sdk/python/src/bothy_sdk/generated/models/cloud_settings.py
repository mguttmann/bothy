from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_place_value import CloudPlaceValue
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudSettings")


@_attrs_define
class CloudSettings:
    """The wishes of the owner for cloud sessions. An absent limit of orders means the own value of the cloud service.

    Attributes:
        starts_paused (bool): No new cloud session starts while true.
        default_place (CloudPlaceValue): Where a session works.
        max_sessions_per_account (int): Most cloud sessions at the same time on one account; 15 when the owner sets
            nothing.
        version (int): Version for `If-Match`.
        updated_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        max_sessions (int | Unset): Most cloud sessions at the same time on all accounts together. Absent: no total
            limit.
        max_orders_per_run (int | Unset): Most orders of one run.
        max_orders_per_day (int | Unset): Most orders of one day.
    """

    starts_paused: bool
    default_place: CloudPlaceValue
    max_sessions_per_account: int
    version: int
    updated_at: datetime.datetime
    max_sessions: int | Unset = UNSET
    max_orders_per_run: int | Unset = UNSET
    max_orders_per_day: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        starts_paused = self.starts_paused

        default_place = self.default_place.value

        max_sessions_per_account = self.max_sessions_per_account

        version = self.version

        updated_at = self.updated_at.isoformat()

        max_sessions = self.max_sessions

        max_orders_per_run = self.max_orders_per_run

        max_orders_per_day = self.max_orders_per_day

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "starts_paused": starts_paused,
                "default_place": default_place,
                "max_sessions_per_account": max_sessions_per_account,
                "version": version,
                "updated_at": updated_at,
            }
        )
        if max_sessions is not UNSET:
            field_dict["max_sessions"] = max_sessions
        if max_orders_per_run is not UNSET:
            field_dict["max_orders_per_run"] = max_orders_per_run
        if max_orders_per_day is not UNSET:
            field_dict["max_orders_per_day"] = max_orders_per_day

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        starts_paused = d.pop("starts_paused")

        default_place = CloudPlaceValue(d.pop("default_place"))

        max_sessions_per_account = d.pop("max_sessions_per_account")

        version = d.pop("version")

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        max_sessions = d.pop("max_sessions", UNSET)

        max_orders_per_run = d.pop("max_orders_per_run", UNSET)

        max_orders_per_day = d.pop("max_orders_per_day", UNSET)

        cloud_settings = cls(
            starts_paused=starts_paused,
            default_place=default_place,
            max_sessions_per_account=max_sessions_per_account,
            version=version,
            updated_at=updated_at,
            max_sessions=max_sessions,
            max_orders_per_run=max_orders_per_run,
            max_orders_per_day=max_orders_per_day,
        )

        cloud_settings.additional_properties = d
        return cloud_settings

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
