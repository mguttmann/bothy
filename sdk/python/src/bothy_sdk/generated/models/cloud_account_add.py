from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="CloudAccountAdd")


@_attrs_define
class CloudAccountAdd:
    """Request to add an account (`cloud.account.sign_in`).

    Attributes:
        label (str): Name for the new account; never an email address, so `@` is refused.
    """

    label: str

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        label = d.pop("label")

        cloud_account_add = cls(
            label=label,
        )

        return cloud_account_add
