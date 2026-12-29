from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.cloud_place_choice import CloudPlaceChoice
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudPlacePut")


@_attrs_define
class CloudPlacePut:
    """Request of `cloud.place.set`.

    Attributes:
        place (CloudPlaceChoice): A switch: a place, or the place of the level above.
        reason (str | Unset): Why, for example why this work stays local; not stored for `inherit`.
    """

    place: CloudPlaceChoice
    reason: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        place = self.place.value

        reason = self.reason

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "place": place,
            }
        )
        if reason is not UNSET:
            field_dict["reason"] = reason

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        place = CloudPlaceChoice(d.pop("place"))

        reason = d.pop("reason", UNSET)

        cloud_place_put = cls(
            place=place,
            reason=reason,
        )

        return cloud_place_put
