from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.cloud_message_answer import CloudMessageAnswer
    from ..models.cloud_open_account_task import CloudOpenAccountTask
    from ..models.cloud_settings import CloudSettings
    from ..models.cloud_stop_request import CloudStopRequest
    from ..models.field_error import FieldError


T = TypeVar("T", bound="CloudWishes")


@_attrs_define
class CloudWishes:
    """What the services have to respect.

    Attributes:
        settings (CloudSettings): The wishes of the owner for cloud sessions. An absent limit of orders means the own
            value of the cloud service.
        paused_account_ids (list[UUID]): Accounts the owner paused.
        stop_session_ids (list[UUID]): Sessions the owner wants to end, without the time of the wish. One stays in the
            list until an end is reported that does not lie before the wish, so it can already have ended. Use
            `stop_requests` and compare `requested_at` with the start of the present work.
        stop_requests (list[CloudStopRequest]): The sessions of `stop_session_ids`, each with the time of the wish. The
            service carries a wish out only when `requested_at` is newer than the start of the present work of the session.
        message_answers (list[CloudMessageAnswer]): Answers of the owner about messages in doubt; each stays until the
            service reports another state or message.
        account_tasks (list[CloudOpenAccountTask]): Open account tasks that nobody does yet and those of this service,
            oldest first, without their link. One that is missing here is over.
        skipped (list[FieldError]): Parts of this report that were not stored because they are invalid, and states that
            were stored as `unknown`. The pointer names the member of the request; everything else was stored.
    """

    settings: CloudSettings
    paused_account_ids: list[UUID]
    stop_session_ids: list[UUID]
    stop_requests: list[CloudStopRequest]
    message_answers: list[CloudMessageAnswer]
    account_tasks: list[CloudOpenAccountTask]
    skipped: list[FieldError]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        settings = self.settings.to_dict()

        paused_account_ids = []
        for paused_account_ids_item_data in self.paused_account_ids:
            paused_account_ids_item = str(paused_account_ids_item_data)
            paused_account_ids.append(paused_account_ids_item)

        stop_session_ids = []
        for stop_session_ids_item_data in self.stop_session_ids:
            stop_session_ids_item = str(stop_session_ids_item_data)
            stop_session_ids.append(stop_session_ids_item)

        stop_requests = []
        for stop_requests_item_data in self.stop_requests:
            stop_requests_item = stop_requests_item_data.to_dict()
            stop_requests.append(stop_requests_item)

        message_answers = []
        for message_answers_item_data in self.message_answers:
            message_answers_item = message_answers_item_data.to_dict()
            message_answers.append(message_answers_item)

        account_tasks = []
        for account_tasks_item_data in self.account_tasks:
            account_tasks_item = account_tasks_item_data.to_dict()
            account_tasks.append(account_tasks_item)

        skipped = []
        for skipped_item_data in self.skipped:
            skipped_item = skipped_item_data.to_dict()
            skipped.append(skipped_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "settings": settings,
                "paused_account_ids": paused_account_ids,
                "stop_session_ids": stop_session_ids,
                "stop_requests": stop_requests,
                "message_answers": message_answers,
                "account_tasks": account_tasks,
                "skipped": skipped,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_message_answer import CloudMessageAnswer
        from ..models.cloud_open_account_task import CloudOpenAccountTask
        from ..models.cloud_settings import CloudSettings
        from ..models.cloud_stop_request import CloudStopRequest
        from ..models.field_error import FieldError

        d = dict(src_dict)
        settings = CloudSettings.from_dict(d.pop("settings"))

        paused_account_ids = []
        _paused_account_ids = d.pop("paused_account_ids")
        for paused_account_ids_item_data in _paused_account_ids:
            paused_account_ids_item = UUID(paused_account_ids_item_data)

            paused_account_ids.append(paused_account_ids_item)

        stop_session_ids = []
        _stop_session_ids = d.pop("stop_session_ids")
        for stop_session_ids_item_data in _stop_session_ids:
            stop_session_ids_item = UUID(stop_session_ids_item_data)

            stop_session_ids.append(stop_session_ids_item)

        stop_requests = []
        _stop_requests = d.pop("stop_requests")
        for stop_requests_item_data in _stop_requests:
            stop_requests_item = CloudStopRequest.from_dict(stop_requests_item_data)

            stop_requests.append(stop_requests_item)

        message_answers = []
        _message_answers = d.pop("message_answers")
        for message_answers_item_data in _message_answers:
            message_answers_item = CloudMessageAnswer.from_dict(
                message_answers_item_data
            )

            message_answers.append(message_answers_item)

        account_tasks = []
        _account_tasks = d.pop("account_tasks")
        for account_tasks_item_data in _account_tasks:
            account_tasks_item = CloudOpenAccountTask.from_dict(account_tasks_item_data)

            account_tasks.append(account_tasks_item)

        skipped = []
        _skipped = d.pop("skipped")
        for skipped_item_data in _skipped:
            skipped_item = FieldError.from_dict(skipped_item_data)

            skipped.append(skipped_item)

        cloud_wishes = cls(
            settings=settings,
            paused_account_ids=paused_account_ids,
            stop_session_ids=stop_session_ids,
            stop_requests=stop_requests,
            message_answers=message_answers,
            account_tasks=account_tasks,
            skipped=skipped,
        )

        cloud_wishes.additional_properties = d
        return cloud_wishes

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
