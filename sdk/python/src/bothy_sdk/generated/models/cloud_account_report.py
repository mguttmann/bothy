from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_usage_report import CloudUsageReport


T = TypeVar("T", bound="CloudAccountReport")


@_attrs_define
class CloudAccountReport:
    """The state of one account in a report.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        label (str): Name the owner chose, 1 to 64 characters; never an email address. With an invalid one a known
            account keeps its name, and a new one is skipped.
        cloud_enabled (bool): The account may take cloud sessions.
        local_login (str): A value of `CloudLocalLogin`: whether the local machines can use the login of this account,
            and whether they use it now. Another value keeps the stored one.
        local_login_since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        next_ (bool | Unset): The account the seat service would switch to next. True ends it for every other account,
            absent keeps what is stored; a second one in a report is not stored.
        usage (CloudUsageReport | Unset): A reading of the usage of an account in a report.
        login_expires_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
    """

    id: UUID
    label: str
    cloud_enabled: bool
    local_login: str
    local_login_since: datetime.datetime
    next_: bool | Unset = UNSET
    usage: CloudUsageReport | Unset = UNSET
    login_expires_at: datetime.datetime | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        label = self.label

        cloud_enabled = self.cloud_enabled

        local_login = self.local_login

        local_login_since = self.local_login_since.isoformat()

        next_ = self.next_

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
        if next_ is not UNSET:
            field_dict["next"] = next_
        if usage is not UNSET:
            field_dict["usage"] = usage
        if login_expires_at is not UNSET:
            field_dict["login_expires_at"] = login_expires_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_usage_report import CloudUsageReport

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        label = d.pop("label")

        cloud_enabled = d.pop("cloud_enabled")

        local_login = d.pop("local_login")

        local_login_since = datetime.datetime.fromisoformat(d.pop("local_login_since"))

        next_ = d.pop("next", UNSET)

        _usage = d.pop("usage", UNSET)
        usage: CloudUsageReport | Unset
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = CloudUsageReport.from_dict(_usage)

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
            next_=next_,
            usage=usage,
            login_expires_at=login_expires_at,
        )

        return cloud_account_report
