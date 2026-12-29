from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudSessionReport")


@_attrs_define
class CloudSessionReport:
    """The whole current state of one cloud session in a report.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        state (str): A value of `CloudSessionState`; another one is stored as `unknown` and named in `skipped`.
        changed_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        branch (str | Unset): Branch with the result: 1 to 255 characters, none of them a space, a control character,
            `@` or one of `~^:?*[\\`, and not `/`, `.` or `-` as the first.
        session_ref (str | Unset): ID of the session at the provider; absent until it is known.
        pull_request_url (str | Unset): Address of the pull or merge request with the result: `https`, ends in `/pull/`
            or `/merge_requests/` and the number, without a query. Another form is skipped.
        unclear_message_id (str | Unset): With the state `message_unclear`: the random ID of the message in doubt (28
            6.1), 32 hex digits in lower case. The owner answers for exactly this message.
    """

    id: UUID
    state: str
    changed_at: datetime.datetime
    thread_id: UUID | Unset = UNSET
    account_id: UUID | Unset = UNSET
    branch: str | Unset = UNSET
    session_ref: str | Unset = UNSET
    pull_request_url: str | Unset = UNSET
    unclear_message_id: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        state = self.state

        changed_at = self.changed_at.isoformat()

        thread_id: str | Unset = UNSET
        if not isinstance(self.thread_id, Unset):
            thread_id = str(self.thread_id)

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        branch = self.branch

        session_ref = self.session_ref

        pull_request_url = self.pull_request_url

        unclear_message_id = self.unclear_message_id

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
        if pull_request_url is not UNSET:
            field_dict["pull_request_url"] = pull_request_url
        if unclear_message_id is not UNSET:
            field_dict["unclear_message_id"] = unclear_message_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        state = d.pop("state")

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

        pull_request_url = d.pop("pull_request_url", UNSET)

        unclear_message_id = d.pop("unclear_message_id", UNSET)

        cloud_session_report = cls(
            id=id,
            state=state,
            changed_at=changed_at,
            thread_id=thread_id,
            account_id=account_id,
            branch=branch,
            session_ref=session_ref,
            pull_request_url=pull_request_url,
            unclear_message_id=unclear_message_id,
        )

        return cloud_session_report
