from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_place_value import CloudPlaceValue
from ..models.cloud_run_place_source import CloudRunPlaceSource

T = TypeVar("T", bound="CloudRunPlace")


@_attrs_define
class CloudRunPlace:
    """Where the session of a run works.

    Attributes:
        place (CloudPlaceValue): Where a session works.
        source (CloudRunPlaceSource): What decided the place of a run: the run itself (no active owner triggered it or
            gave the named input), its existing session, or a switch.
    """

    place: CloudPlaceValue
    source: CloudRunPlaceSource
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        place = self.place.value

        source = self.source.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "place": place,
                "source": source,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        place = CloudPlaceValue(d.pop("place"))

        source = CloudRunPlaceSource(d.pop("source"))

        cloud_run_place = cls(
            place=place,
            source=source,
        )

        cloud_run_place.additional_properties = d
        return cloud_run_place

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
