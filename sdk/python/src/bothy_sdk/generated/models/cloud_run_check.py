from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CloudRunCheck")


@_attrs_define
class CloudRunCheck:
    """A run that an active owner of the instance triggered.

    Attributes:
        run_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        active (bool): True while the run is `queued`, `running` or `waiting_input`; false once it ended.
        thread_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        channel_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    run_id: UUID
    active: bool
    thread_id: UUID
    channel_id: UUID
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        run_id = str(self.run_id)

        active = self.active

        thread_id = str(self.thread_id)

        channel_id = str(self.channel_id)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "run_id": run_id,
                "active": active,
                "thread_id": thread_id,
                "channel_id": channel_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        run_id = UUID(d.pop("run_id"))

        active = d.pop("active")

        thread_id = UUID(d.pop("thread_id"))

        channel_id = UUID(d.pop("channel_id"))

        cloud_run_check = cls(
            run_id=run_id,
            active=active,
            thread_id=thread_id,
            channel_id=channel_id,
        )

        cloud_run_check.additional_properties = d
        return cloud_run_check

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
