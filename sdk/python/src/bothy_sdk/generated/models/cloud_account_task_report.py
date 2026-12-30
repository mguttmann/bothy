from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudAccountTaskReport")


@_attrs_define
class CloudAccountTaskReport:
    """News of an account task in a report.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        state (str): `link` with a new link, `done`, or `refused` with a code. Another one is skipped.
        code (str | Unset): Why it was refused: lower case, digits and `_`, at most 64 characters; never free text.
        link (str | Unset): Where the owner signs in: https, without a user name, at most 2048 characters, with a valid
            host and port and not this device (`localhost`, loopback). Each link once: one whose code was taken changes
            nothing.
        link_expires_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    id: UUID
    state: str
    code: str | Unset = UNSET
    link: str | Unset = UNSET
    link_expires_at: datetime.datetime | Unset = UNSET
    account_id: UUID | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        state = self.state

        code = self.code

        link = self.link

        link_expires_at: str | Unset = UNSET
        if not isinstance(self.link_expires_at, Unset):
            link_expires_at = self.link_expires_at.isoformat()

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "state": state,
            }
        )
        if code is not UNSET:
            field_dict["code"] = code
        if link is not UNSET:
            field_dict["link"] = link
        if link_expires_at is not UNSET:
            field_dict["link_expires_at"] = link_expires_at
        if account_id is not UNSET:
            field_dict["account_id"] = account_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        state = d.pop("state")

        code = d.pop("code", UNSET)

        link = d.pop("link", UNSET)

        _link_expires_at = d.pop("link_expires_at", UNSET)
        link_expires_at: datetime.datetime | Unset
        if isinstance(_link_expires_at, Unset):
            link_expires_at = UNSET
        else:
            link_expires_at = datetime.datetime.fromisoformat(_link_expires_at)

        _account_id = d.pop("account_id", UNSET)
        account_id: UUID | Unset
        if isinstance(_account_id, Unset):
            account_id = UNSET
        else:
            account_id = UUID(_account_id)

        cloud_account_task_report = cls(
            id=id,
            state=state,
            code=code,
            link=link,
            link_expires_at=link_expires_at,
            account_id=account_id,
        )

        return cloud_account_task_report
