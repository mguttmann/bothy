from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.cloud_account_task_kind import CloudAccountTaskKind
from ..models.cloud_account_task_state import CloudAccountTaskState
from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudAccountTask")


@_attrs_define
class CloudAccountTask:
    """An account task (docs/spec/28-cloud-agents.md 17.8).

    Attributes:
        id (UUID): UUIDv7 (RFC 9562), lowercase canonical form.
        kind (CloudAccountTaskKind): What the owner wants done: switch the local machines to an account, remove it, sign
            it in again, or add a new one.
        state (CloudAccountTaskState): `waiting` for the service, `link`: the owner signs in at the link and enters the
            code, `checking`: the service took the code, `done`, or `refused` with a code.
        answer_ready (bool): A code waits for the service. False again when the service took it, when it became too old
            and after a restart of the server; the owner can then enter it again.
        created_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        expires_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        updated_at (datetime.datetime): RFC 3339 timestamp in UTC with millisecond precision and suffix `Z`.
        account_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        label (str | Unset): Name for the new account; only for `add`.
        service_id (UUID | Unset): UUIDv7 (RFC 9562), lowercase canonical form.
        code (str | Unset): Why it was refused: a code of the service, or `replaced`, `expired` or `too_many_answers` of
            the server. Only with `refused`.
        link (str | Unset): Where the owner signs in, https. Only with the state `link` and only for the owner. The
            server cannot judge the address: the app shows its host before it opens it, and a host in punycode (`xn--`) as
            it stands here, not translated.
        link_expires_at (datetime.datetime | Unset): RFC 3339 timestamp in UTC with millisecond precision and suffix
            `Z`.
    """

    id: UUID
    kind: CloudAccountTaskKind
    state: CloudAccountTaskState
    answer_ready: bool
    created_at: datetime.datetime
    expires_at: datetime.datetime
    updated_at: datetime.datetime
    account_id: UUID | Unset = UNSET
    label: str | Unset = UNSET
    service_id: UUID | Unset = UNSET
    code: str | Unset = UNSET
    link: str | Unset = UNSET
    link_expires_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        kind = self.kind.value

        state = self.state.value

        answer_ready = self.answer_ready

        created_at = self.created_at.isoformat()

        expires_at = self.expires_at.isoformat()

        updated_at = self.updated_at.isoformat()

        account_id: str | Unset = UNSET
        if not isinstance(self.account_id, Unset):
            account_id = str(self.account_id)

        label = self.label

        service_id: str | Unset = UNSET
        if not isinstance(self.service_id, Unset):
            service_id = str(self.service_id)

        code = self.code

        link = self.link

        link_expires_at: str | Unset = UNSET
        if not isinstance(self.link_expires_at, Unset):
            link_expires_at = self.link_expires_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
                "state": state,
                "answer_ready": answer_ready,
                "created_at": created_at,
                "expires_at": expires_at,
                "updated_at": updated_at,
            }
        )
        if account_id is not UNSET:
            field_dict["account_id"] = account_id
        if label is not UNSET:
            field_dict["label"] = label
        if service_id is not UNSET:
            field_dict["service_id"] = service_id
        if code is not UNSET:
            field_dict["code"] = code
        if link is not UNSET:
            field_dict["link"] = link
        if link_expires_at is not UNSET:
            field_dict["link_expires_at"] = link_expires_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        kind = CloudAccountTaskKind(d.pop("kind"))

        state = CloudAccountTaskState(d.pop("state"))

        answer_ready = d.pop("answer_ready")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        expires_at = datetime.datetime.fromisoformat(d.pop("expires_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        _account_id = d.pop("account_id", UNSET)
        account_id: UUID | Unset
        if isinstance(_account_id, Unset):
            account_id = UNSET
        else:
            account_id = UUID(_account_id)

        label = d.pop("label", UNSET)

        _service_id = d.pop("service_id", UNSET)
        service_id: UUID | Unset
        if isinstance(_service_id, Unset):
            service_id = UNSET
        else:
            service_id = UUID(_service_id)

        code = d.pop("code", UNSET)

        link = d.pop("link", UNSET)

        _link_expires_at = d.pop("link_expires_at", UNSET)
        link_expires_at: datetime.datetime | Unset
        if isinstance(_link_expires_at, Unset):
            link_expires_at = UNSET
        else:
            link_expires_at = datetime.datetime.fromisoformat(_link_expires_at)

        cloud_account_task = cls(
            id=id,
            kind=kind,
            state=state,
            answer_ready=answer_ready,
            created_at=created_at,
            expires_at=expires_at,
            updated_at=updated_at,
            account_id=account_id,
            label=label,
            service_id=service_id,
            code=code,
            link=link,
            link_expires_at=link_expires_at,
        )

        cloud_account_task.additional_properties = d
        return cloud_account_task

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
