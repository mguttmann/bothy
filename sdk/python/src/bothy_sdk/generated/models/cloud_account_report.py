from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..models.cloud_local_login import CloudLocalLogin
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_usage import CloudUsage


T = TypeVar("T", bound="CloudAccountReport")


@_attrs_define
class CloudAccountReport:
    """The state of one account in a report.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        label (str): Name the owner chose; never an email address: with an `@` the account is skipped.
        cloud_enabled (bool): The account may take cloud sessions.
        local_login (CloudLocalLogin): `none`: the local machines cannot use this login; `available`: they can switch to
            it; `active`: they use it now. At most one account is `active`.
        local_login_since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        usage (CloudUsage | Unset): A reading of the usage of an account.
        login_expires_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
    """

    id: UUID
    label: str
    cloud_enabled: bool
    local_login: CloudLocalLogin
    local_login_since: datetime.datetime
    usage: CloudUsage | Unset = UNSET
    login_expires_at: datetime.datetime | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        label = self.label

        cloud_enabled = self.cloud_enabled

        local_login = self.local_login.value

        local_login_since = self.local_login_since.isoformat()

        usage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        login_expires_at: str | Unset = UNSET
        if not isinstance(self.login_expires_at, Unset):
            login_expires_at = self.login_expires_at.isoformat()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
                "cloud_enabled": cloud_enabled,
                "local_login": local_login,
                "local_login_since": local_login_since,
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

        local_login_since = datetime.datetime.fromisoformat(d.pop("local_login_since"))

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

        cloud_account_report = cls(
            id=id,
            label=label,
            cloud_enabled=cloud_enabled,
            local_login=local_login,
            local_login_since=local_login_since,
            usage=usage,
            login_expires_at=login_expires_at,
        )

        return cloud_account_report
