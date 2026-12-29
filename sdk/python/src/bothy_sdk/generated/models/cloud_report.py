from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cloud_account_report import CloudAccountReport
    from ..models.cloud_account_task_report import CloudAccountTaskReport
    from ..models.cloud_alert_report import CloudAlertReport
    from ..models.cloud_log_report import CloudLogReport
    from ..models.cloud_service_report import CloudServiceReport
    from ..models.cloud_session_report import CloudSessionReport


T = TypeVar("T", bound="CloudReport")


@_attrs_define
class CloudReport:
    """Report of a local service. Every member is optional.

    Attributes:
        accounts (list[CloudAccountReport] | Unset): Accounts to create or replace. At most one is `active`; it ends the
            active login of every other account.
        removed_account_ids (list[UUID] | Unset): Accounts to remove with their usage history; one that stands in
            `accounts` too is not removed. A pause holds again when the account comes back.
        sessions (list[CloudSessionReport] | Unset): Cloud sessions to create or replace. More than 200 in one report
            are refused as a whole with `400`; the rest goes into the next report, and what is not named stays as it is.
        log (list[CloudLogReport] | Unset): New log entries.
        account_tasks (list[CloudAccountTaskReport] | Unset): News of account tasks. The first one binds the task to
            this service.
        service (CloudServiceReport | Unset): What a service says about itself.
        alerts (list[CloudAlertReport] | Unset): Everything this service warns about now; it replaces its former list.
            Absent keeps it, an empty list ends all.
    """

    accounts: list[CloudAccountReport] | Unset = UNSET
    removed_account_ids: list[UUID] | Unset = UNSET
    sessions: list[CloudSessionReport] | Unset = UNSET
    log: list[CloudLogReport] | Unset = UNSET
    account_tasks: list[CloudAccountTaskReport] | Unset = UNSET
    service: CloudServiceReport | Unset = UNSET
    alerts: list[CloudAlertReport] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        accounts: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.accounts, Unset):
            accounts = []
            for accounts_item_data in self.accounts:
                accounts_item = accounts_item_data.to_dict()
                accounts.append(accounts_item)

        removed_account_ids: list[str] | Unset = UNSET
        if not isinstance(self.removed_account_ids, Unset):
            removed_account_ids = []
            for removed_account_ids_item_data in self.removed_account_ids:
                removed_account_ids_item = str(removed_account_ids_item_data)
                removed_account_ids.append(removed_account_ids_item)

        sessions: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.sessions, Unset):
            sessions = []
            for sessions_item_data in self.sessions:
                sessions_item = sessions_item_data.to_dict()
                sessions.append(sessions_item)

        log: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.log, Unset):
            log = []
            for log_item_data in self.log:
                log_item = log_item_data.to_dict()
                log.append(log_item)

        account_tasks: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.account_tasks, Unset):
            account_tasks = []
            for account_tasks_item_data in self.account_tasks:
                account_tasks_item = account_tasks_item_data.to_dict()
                account_tasks.append(account_tasks_item)

        service: dict[str, Any] | Unset = UNSET
        if not isinstance(self.service, Unset):
            service = self.service.to_dict()

        alerts: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.alerts, Unset):
            alerts = []
            for alerts_item_data in self.alerts:
                alerts_item = alerts_item_data.to_dict()
                alerts.append(alerts_item)

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if accounts is not UNSET:
            field_dict["accounts"] = accounts
        if removed_account_ids is not UNSET:
            field_dict["removed_account_ids"] = removed_account_ids
        if sessions is not UNSET:
            field_dict["sessions"] = sessions
        if log is not UNSET:
            field_dict["log"] = log
        if account_tasks is not UNSET:
            field_dict["account_tasks"] = account_tasks
        if service is not UNSET:
            field_dict["service"] = service
        if alerts is not UNSET:
            field_dict["alerts"] = alerts

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cloud_account_report import CloudAccountReport
        from ..models.cloud_account_task_report import CloudAccountTaskReport
        from ..models.cloud_alert_report import CloudAlertReport
        from ..models.cloud_log_report import CloudLogReport
        from ..models.cloud_service_report import CloudServiceReport
        from ..models.cloud_session_report import CloudSessionReport

        d = dict(src_dict)
        _accounts = d.pop("accounts", UNSET)
        accounts: list[CloudAccountReport] | Unset = UNSET
        if _accounts is not UNSET:
            accounts = []
            for accounts_item_data in _accounts:
                accounts_item = CloudAccountReport.from_dict(accounts_item_data)

                accounts.append(accounts_item)

        _removed_account_ids = d.pop("removed_account_ids", UNSET)
        removed_account_ids: list[UUID] | Unset = UNSET
        if _removed_account_ids is not UNSET:
            removed_account_ids = []
            for removed_account_ids_item_data in _removed_account_ids:
                removed_account_ids_item = UUID(removed_account_ids_item_data)

                removed_account_ids.append(removed_account_ids_item)

        _sessions = d.pop("sessions", UNSET)
        sessions: list[CloudSessionReport] | Unset = UNSET
        if _sessions is not UNSET:
            sessions = []
            for sessions_item_data in _sessions:
                sessions_item = CloudSessionReport.from_dict(sessions_item_data)

                sessions.append(sessions_item)

        _log = d.pop("log", UNSET)
        log: list[CloudLogReport] | Unset = UNSET
        if _log is not UNSET:
            log = []
            for log_item_data in _log:
                log_item = CloudLogReport.from_dict(log_item_data)

                log.append(log_item)

        _account_tasks = d.pop("account_tasks", UNSET)
        account_tasks: list[CloudAccountTaskReport] | Unset = UNSET
        if _account_tasks is not UNSET:
            account_tasks = []
            for account_tasks_item_data in _account_tasks:
                account_tasks_item = CloudAccountTaskReport.from_dict(
                    account_tasks_item_data
                )

                account_tasks.append(account_tasks_item)

        _service = d.pop("service", UNSET)
        service: CloudServiceReport | Unset
        if isinstance(_service, Unset):
            service = UNSET
        else:
            service = CloudServiceReport.from_dict(_service)

        _alerts = d.pop("alerts", UNSET)
        alerts: list[CloudAlertReport] | Unset = UNSET
        if _alerts is not UNSET:
            alerts = []
            for alerts_item_data in _alerts:
                alerts_item = CloudAlertReport.from_dict(alerts_item_data)

                alerts.append(alerts_item)

        cloud_report = cls(
            accounts=accounts,
            removed_account_ids=removed_account_ids,
            sessions=sessions,
            log=log,
            account_tasks=account_tasks,
            service=service,
            alerts=alerts,
        )

        return cloud_report
