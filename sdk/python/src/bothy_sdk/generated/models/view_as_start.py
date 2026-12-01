from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

T = TypeVar("T", bound="ViewAsStart")


@_attrs_define
class ViewAsStart:
    """The person whose view `startViewAs` stores on the console session.

    Attributes:
        user_id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    user_id: UUID

    def to_dict(self) -> dict[str, Any]:
        user_id = str(self.user_id)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "user_id": user_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        user_id = UUID(d.pop("user_id"))

        view_as_start = cls(
            user_id=user_id,
        )

        return view_as_start
