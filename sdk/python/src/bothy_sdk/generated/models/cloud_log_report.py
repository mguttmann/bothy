from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudLogReport")


@_attrs_define
class CloudLogReport:
    """One new log entry in a report. An entry with a wrong value is skipped.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        occurred_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        action (str): A value of `CloudLogAction`.
        subject (str): A value of `CloudLogSubject`.
        code (str): Machine-readable detail, for example `session_launched`: a lower case letter, then lower case
            letters, digits and `_`, at most 64 characters; never free text.
        subject_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
    """

    id: UUID
    occurred_at: datetime.datetime
    action: str
    subject: str
    code: str
    subject_id: UUID | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        occurred_at = self.occurred_at.isoformat()

        action = self.action

        subject = self.subject

        code = self.code

        subject_id: str | Unset = UNSET
        if not isinstance(self.subject_id, Unset):
            subject_id = str(self.subject_id)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "occurred_at": occurred_at,
                "action": action,
                "subject": subject,
                "code": code,
            }
        )
        if subject_id is not UNSET:
            field_dict["subject_id"] = subject_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        occurred_at = datetime.datetime.fromisoformat(d.pop("occurred_at"))

        action = d.pop("action")

        subject = d.pop("subject")

        code = d.pop("code")

        _subject_id = d.pop("subject_id", UNSET)
        subject_id: UUID | Unset
        if isinstance(_subject_id, Unset):
            subject_id = UNSET
        else:
            subject_id = UUID(_subject_id)

        cloud_log_report = cls(
            id=id,
            occurred_at=occurred_at,
            action=action,
            subject=subject,
            code=code,
            subject_id=subject_id,
        )

        return cloud_log_report
