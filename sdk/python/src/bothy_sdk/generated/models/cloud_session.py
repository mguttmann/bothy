from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_actor import CloudActor
from ..models.cloud_run_state import CloudRunState
from ..models.cloud_session_state import CloudSessionState
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudSession")


@_attrs_define
class CloudSession:
    """A cloud session.

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        state (CloudSessionState): State of a cloud session (docs/spec/28-cloud-agents.md 10). `unknown`: the service
            reported a state that this server does not know.
        run_state (CloudRunState): State of the run that belongs to a state of a cloud session.
        actor (CloudActor): Who has to act in a state.
        state_since (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        created_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        reported_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        thread_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        branch (str | Unset): Branch with the result.
        session_ref (str | Unset): ID of the session at the provider; absent until it is known.
        pull_request_url (str | Unset): Address of the pull or merge request with the result.
        stop_requested_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
        dismissed_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        unclear_message_id (str | Unset): The message of which nobody knows whether it arrived; `answerCloudSession`
            decides about it. Only with the state `message_unclear`.
        send_again (bool | Unset): The answer of the owner about `unclear_message_id`; absent before it.
        url (str | Unset): Address of the session on claude.ai, made from `session_ref`.
    """

    id: UUID
    state: CloudSessionState
    run_state: CloudRunState
    actor: CloudActor
    state_since: datetime.datetime
    created_at: datetime.datetime
    reported_at: datetime.datetime
    thread_id: UUID | Unset = UNSET
    account_id: UUID | Unset = UNSET
    branch: str | Unset = UNSET
    session_ref: str | Unset = UNSET
    pull_request_url: str | Unset = UNSET
    stop_requested_at: datetime.datetime | Unset = UNSET
    dismissed_at: datetime.datetime | Unset = UNSET
    unclear_message_id: str | Unset = UNSET
    send_again: bool | Unset = UNSET
    url: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        state = self.state.value

        run_state = self.run_state.value

        actor = self.actor.value

        state_since = self.state_since.isoformat()

        created_at = self.created_at.isoformat()

        reported_at = self.reported_at.isoformat()

        thread_id: str | Unset = UNSET
        if not isinstance(self.thread_id, Unset):
            thread_id = str(self.thread_id)

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        branch = self.branch

        session_ref = self.session_ref

        pull_request_url = self.pull_request_url

        stop_requested_at: str | Unset = UNSET
        if not isinstance(self.stop_requested_at, Unset):
            stop_requested_at = self.stop_requested_at.isoformat()

        dismissed_at: str | Unset = UNSET
        if not isinstance(self.dismissed_at, Unset):
            dismissed_at = self.dismissed_at.isoformat()

        unclear_message_id = self.unclear_message_id

        send_again = self.send_again

        url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "state": state,
                "run_state": run_state,
                "actor": actor,
                "state_since": state_since,
                "created_at": created_at,
                "reported_at": reported_at,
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
        if stop_requested_at is not UNSET:
            field_dict["stop_requested_at"] = stop_requested_at
        if dismissed_at is not UNSET:
            field_dict["dismissed_at"] = dismissed_at
        if unclear_message_id is not UNSET:
            field_dict["unclear_message_id"] = unclear_message_id
        if send_again is not UNSET:
            field_dict["send_again"] = send_again
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        state = CloudSessionState(d.pop("state"))

        run_state = CloudRunState(d.pop("run_state"))

        actor = CloudActor(d.pop("actor"))

        state_since = datetime.datetime.fromisoformat(d.pop("state_since"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        reported_at = datetime.datetime.fromisoformat(d.pop("reported_at"))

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

        _stop_requested_at = d.pop("stop_requested_at", UNSET)
        stop_requested_at: datetime.datetime | Unset
        if isinstance(_stop_requested_at, Unset):
            stop_requested_at = UNSET
        else:
            stop_requested_at = datetime.datetime.fromisoformat(_stop_requested_at)

        _dismissed_at = d.pop("dismissed_at", UNSET)
        dismissed_at: datetime.datetime | Unset
        if isinstance(_dismissed_at, Unset):
            dismissed_at = UNSET
        else:
            dismissed_at = datetime.datetime.fromisoformat(_dismissed_at)

        unclear_message_id = d.pop("unclear_message_id", UNSET)

        send_again = d.pop("send_again", UNSET)

        url = d.pop("url", UNSET)

        cloud_session = cls(
            id=id,
            state=state,
            run_state=run_state,
            actor=actor,
            state_since=state_since,
            created_at=created_at,
            reported_at=reported_at,
            thread_id=thread_id,
            account_id=account_id,
            branch=branch,
            session_ref=session_ref,
            pull_request_url=pull_request_url,
            stop_requested_at=stop_requested_at,
            dismissed_at=dismissed_at,
            unclear_message_id=unclear_message_id,
            send_again=send_again,
            url=url,
        )

        cloud_session.additional_properties = d
        return cloud_session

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
