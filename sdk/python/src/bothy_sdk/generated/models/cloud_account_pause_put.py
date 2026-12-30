from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="CloudAccountPausePut")


@_attrs_define
class CloudAccountPausePut:
    """Request of `cloud.account.pause`.

    Attributes:
        paused (bool): Whether the account is paused.
    """

    paused: bool

    def to_dict(self) -> dict[str, Any]:
        paused = self.paused

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "paused": paused,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        paused = d.pop("paused")

        cloud_account_pause_put = cls(
            paused=paused,
        )

        return cloud_account_pause_put
