from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_local_login import CloudLocalLogin
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_usage import CloudUsage


T = TypeVar("T", bound="CloudAccount")


@_attrs_define
class CloudAccount:
    """An account of the owner. Never an email address, an organization, an ID of the provider or anything of a login.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        label (str): Name the owner chose; never an email address, so `@` is refused.
        cloud_enabled (bool): The account may take cloud sessions.
        local_login (CloudLocalLogin): `none`: the local machines cannot use this login; `available`: they can switch to
            it; `active`: they use it now. At most one account is `active`.
        paused (bool): The owner paused the account for new cloud sessions. It does not move the local login.
        next_ (bool): The account the seat service would switch to next; true for at most one.
        reported_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        usage (CloudUsage | Unset): A reading of the usage of an account.
        login_expires_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
    """

    id: UUID
    label: str
    cloud_enabled: bool
    local_login: CloudLocalLogin
    paused: bool
    next_: bool
    reported_at: datetime.datetime
    usage: CloudUsage | Unset = UNSET
    login_expires_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        label = self.label

        cloud_enabled = self.cloud_enabled

        local_login = self.local_login.value

        paused = self.paused

        next_ = self.next_

        reported_at = self.reported_at.isoformat()

        usage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        login_expires_at: str | Unset = UNSET
        if not isinstance(self.login_expires_at, Unset):
            login_expires_at = self.login_expires_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "label": label,
                "cloud_enabled": cloud_enabled,
                "local_login": local_login,
                "paused": paused,
                "next": next_,
                "reported_at": reported_at,
            }
        )
        if usage is not UNSET:
            field_dict["usage"] = usage
        if login_expires_at is not UNSET:
            field_dict["login_expires_at"] = login_expires_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_usage import CloudUsage

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        label = d.pop("label")

        cloud_enabled = d.pop("cloud_enabled")

        local_login = CloudLocalLogin(d.pop("local_login"))

        paused = d.pop("paused")

        next_ = d.pop("next")

        reported_at = datetime.datetime.fromisoformat(d.pop("reported_at"))

        _usage = d.pop("usage", UNSET)
        usage: CloudUsage | Unset
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = CloudUsage.from_dict(_usage)

        _login_expires_at = d.pop("login_expires_at", UNSET)
        login_expires_at: datetime.datetime | Unset
        if isinstance(_login_expires_at, Unset):
            login_expires_at = UNSET
        else:
            login_expires_at = datetime.datetime.fromisoformat(_login_expires_at)

        cloud_account = cls(
            id=id,
            label=label,
            cloud_enabled=cloud_enabled,
            local_login=local_login,
            paused=paused,
            next_=next_,
            reported_at=reported_at,
            usage=usage,
            login_expires_at=login_expires_at,
        )

        cloud_account.additional_properties = d
        return cloud_account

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
