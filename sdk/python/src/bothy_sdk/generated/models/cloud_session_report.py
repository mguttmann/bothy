from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..models.cloud_session_state import CloudSessionState
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudSessionReport")


@_attrs_define
class CloudSessionReport:
    """The whole current state of one cloud session in a report.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        state (CloudSessionState): State of a cloud session (docs/spec/28-cloud-agents.md 10).
        changed_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        branch (str | Unset): Branch with the result.
        session_ref (str | Unset): ID of the session at the provider; absent until it is known.
    """

    id: UUID
    state: CloudSessionState
    changed_at: datetime.datetime
    thread_id: UUID | Unset = UNSET
    account_id: UUID | Unset = UNSET
    branch: str | Unset = UNSET
    session_ref: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        state = self.state.value

        changed_at = self.changed_at.isoformat()

        thread_id: str | Unset = UNSET
        if not isinstance(self.thread_id, Unset):
            thread_id = str(self.thread_id)

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        branch = self.branch

        session_ref = self.session_ref

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "state": state,
                "changed_at": changed_at,
            }
        )
        if thread_id is not UNSET:
            field_dict["thread_id"] = thread_id
        if account_id is not UNSET:
            field_dict["account_id"] = account_id
        if branch is not UNSET:
            field_dict["branch"] = branch
        if session_ref is not UNSET:
            field_dict["session_ref"] = session_ref

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        state = CloudSessionState(d.pop("state"))

        changed_at = datetime.datetime.fromisoformat(d.pop("changed_at"))

        _thread_id = d.pop("thread_id", UNSET)
        thread_id: UUID | Unset
        if isinstance(_thread_id, Unset):
            thread_id = UNSET
        else:
            thread_id = UUID(_thread_id)

        _account_id = d.pop("account_id", UNSET)
        account_id: UUID | Unset
        if isinstance(_account_id, Unset):
            account_id = UNSET
        else:
            account_id = UUID(_account_id)

        branch = d.pop("branch", UNSET)

        session_ref = d.pop("session_ref", UNSET)

        cloud_session_report = cls(
            id=id,
            state=state,
            changed_at=changed_at,
            thread_id=thread_id,
            account_id=account_id,
            branch=branch,
            session_ref=session_ref,
        )

        return cloud_session_report
