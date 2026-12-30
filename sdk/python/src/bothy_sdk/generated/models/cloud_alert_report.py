from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudAlertReport")


@_attrs_define
class CloudAlertReport:
    """Something a service warns about now. One with a wrong code is skipped.

    Attributes:
        code (str): Stable code, for example `login_expires_soon`: lower case, digits and `_`, at most 64 characters;
            never free text.
        since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    code: str
    since: datetime.datetime
    account_id: UUID | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        code = self.code

        since = self.since.isoformat()

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "code": code,
                "since": since,
            }
        )
        if account_id is not UNSET:
            field_dict["account_id"] = account_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        code = d.pop("code")

        since = datetime.datetime.fromisoformat(d.pop("since"))

        _account_id = d.pop("account_id", UNSET)
        account_id: UUID | Unset
        if isinstance(_account_id, Unset):
            account_id = UNSET
        else:
            account_id = UUID(_account_id)

        cloud_alert_report = cls(
            code=code,
            since=since,
            account_id=account_id,
        )

        return cloud_alert_report
