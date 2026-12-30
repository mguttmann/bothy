from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.cloud_place_value import CloudPlaceValue
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudSettingsPut")


@_attrs_define
class CloudSettingsPut:
    """Request of `cloud.settings.set`: all wishes. An absent `max_sessions` means no total limit, an absent
    `max_sessions_per_account` 15, and an absent limit of orders the own value of the cloud service.

        Attributes:
            starts_paused (bool): No new cloud session starts while true.
            default_place (CloudPlaceValue): Where a session works.
            max_sessions (int | Unset): Most cloud sessions at the same time on all accounts together. Absent: no total
                limit.
            max_sessions_per_account (int | Unset): Most cloud sessions at the same time on one account; 15 when the owner
                sets nothing. Default: 15.
            max_orders_per_run (int | Unset): Most orders of one run.
            max_orders_per_day (int | Unset): Most orders of one day.
    """

    starts_paused: bool
    default_place: CloudPlaceValue
    max_sessions: int | Unset = UNSET
    max_sessions_per_account: int | Unset = 15
    max_orders_per_run: int | Unset = UNSET
    max_orders_per_day: int | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        starts_paused = self.starts_paused

        default_place = self.default_place.value

        max_sessions = self.max_sessions

        max_sessions_per_account = self.max_sessions_per_account

        max_orders_per_run = self.max_orders_per_run

        max_orders_per_day = self.max_orders_per_day

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "starts_paused": starts_paused,
                "default_place": default_place,
            }
        )
        if max_sessions is not UNSET:
            field_dict["max_sessions"] = max_sessions
        if max_sessions_per_account is not UNSET:
            field_dict["max_sessions_per_account"] = max_sessions_per_account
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

        max_sessions = d.pop("max_sessions", UNSET)

        max_sessions_per_account = d.pop("max_sessions_per_account", UNSET)

        max_orders_per_run = d.pop("max_orders_per_run", UNSET)

        max_orders_per_day = d.pop("max_orders_per_day", UNSET)

        cloud_settings_put = cls(
            starts_paused=starts_paused,
            default_place=default_place,
            max_sessions=max_sessions,
            max_sessions_per_account=max_sessions_per_account,
            max_orders_per_run=max_orders_per_run,
            max_orders_per_day=max_orders_per_day,
        )

        return cloud_settings_put
