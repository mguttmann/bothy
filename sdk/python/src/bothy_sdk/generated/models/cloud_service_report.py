from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CloudServiceReport")


@_attrs_define
class CloudServiceReport:
    """What a service says about itself.

    Attributes:
        version (str | Unset): Version of the program: letters, digits, `.`, `+`, `_` and `-`. Another form is skipped.
        report_interval_seconds (int | Unset): How often it reports, 1 to 86400, so a missing report can be seen.
            Another number is skipped.
    """

    version: str | Unset = UNSET
    report_interval_seconds: int | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        report_interval_seconds = self.report_interval_seconds

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if version is not UNSET:
            field_dict["version"] = version
        if report_interval_seconds is not UNSET:
            field_dict["report_interval_seconds"] = report_interval_seconds

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        version = d.pop("version", UNSET)

        report_interval_seconds = d.pop("report_interval_seconds", UNSET)

        cloud_service_report = cls(
            version=version,
            report_interval_seconds=report_interval_seconds,
        )

        return cloud_service_report
