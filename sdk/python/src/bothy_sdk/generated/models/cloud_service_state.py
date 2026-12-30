from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_alert import CloudAlert


T = TypeVar("T", bound="CloudServiceState")


@_attrs_define
class CloudServiceState:
    """A reporting service.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        reported_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        alerts (list[CloudAlert]): What it warns about.
        version (str | Unset): Version of the program; absent when it does not tell.
        report_interval_seconds (int | Unset): How often it reports; absent when it does not tell.
    """

    id: UUID
    reported_at: datetime.datetime
    alerts: list[CloudAlert]
    version: str | Unset = UNSET
    report_interval_seconds: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        reported_at = self.reported_at.isoformat()

        alerts = []
        for alerts_item_data in self.alerts:
            alerts_item = alerts_item_data.to_dict()
            alerts.append(alerts_item)

        version = self.version

        report_interval_seconds = self.report_interval_seconds

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "reported_at": reported_at,
                "alerts": alerts,
            }
        )
        if version is not UNSET:
            field_dict["version"] = version
        if report_interval_seconds is not UNSET:
            field_dict["report_interval_seconds"] = report_interval_seconds

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_alert import CloudAlert

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        reported_at = datetime.datetime.fromisoformat(d.pop("reported_at"))

        alerts = []
        _alerts = d.pop("alerts")
        for alerts_item_data in _alerts:
            alerts_item = CloudAlert.from_dict(alerts_item_data)

            alerts.append(alerts_item)

        version = d.pop("version", UNSET)

        report_interval_seconds = d.pop("report_interval_seconds", UNSET)

        cloud_service_state = cls(
            id=id,
            reported_at=reported_at,
            alerts=alerts,
            version=version,
            report_interval_seconds=report_interval_seconds,
        )

        cloud_service_state.additional_properties = d
        return cloud_service_state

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
