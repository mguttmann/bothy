from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_place_value import CloudPlaceValue
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_place_setting import CloudPlaceSetting


T = TypeVar("T", bound="CloudPlacePage")


@_attrs_define
class CloudPlacePage:
    """One page of switches.

    Attributes:
        default_place (CloudPlaceValue): Where a session works.
        items (list[CloudPlaceSetting]): The switches.
        next_cursor (str | Unset): Opaque pagination cursor. Clients must not parse or build cursors.
    """

    default_place: CloudPlaceValue
    items: list[CloudPlaceSetting]
    next_cursor: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        default_place = self.default_place.value

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        next_cursor = self.next_cursor

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "default_place": default_place,
                "items": items,
            }
        )
        if next_cursor is not UNSET:
            field_dict["next_cursor"] = next_cursor

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_place_setting import CloudPlaceSetting

        d = dict(src_dict)
        default_place = CloudPlaceValue(d.pop("default_place"))

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = CloudPlaceSetting.from_dict(items_item_data)

            items.append(items_item)

        next_cursor = d.pop("next_cursor", UNSET)

        cloud_place_page = cls(
            default_place=default_place,
            items=items,
            next_cursor=next_cursor,
        )

        cloud_place_page.additional_properties = d
        return cloud_place_page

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
