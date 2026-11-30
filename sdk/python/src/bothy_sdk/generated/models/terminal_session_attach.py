from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="TerminalSessionAttach")


@_attrs_define
class TerminalSessionAttach:
    """
    Attributes:
        client_ephemeral_key_hash (str):
        cols (int | Unset): Ignored by the server: the device sends the terminal size in the encrypted `start` frame to
            the host (docs/spec/24-terminal.md section 5.4). Optional; clients may keep sending it until the next major
            version removes it.
        rows (int | Unset): Ignored by the server: the device sends the terminal size in the encrypted `start` frame to
            the host (docs/spec/24-terminal.md section 5.4). Optional; clients may keep sending it until the next major
            version removes it.
        pin_changed (bool | Unset): Same as in `TerminalSessionOpen`; recorded in the audit entry of `terminal.attach`.
            Default: False.
    """

    client_ephemeral_key_hash: str
    cols: int | Unset = UNSET
    rows: int | Unset = UNSET
    pin_changed: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        client_ephemeral_key_hash = self.client_ephemeral_key_hash

        cols = self.cols

        rows = self.rows

        pin_changed = self.pin_changed

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "client_ephemeral_key_hash": client_ephemeral_key_hash,
            }
        )
        if cols is not UNSET:
            field_dict["cols"] = cols
        if rows is not UNSET:
            field_dict["rows"] = rows
        if pin_changed is not UNSET:
            field_dict["pin_changed"] = pin_changed

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        client_ephemeral_key_hash = d.pop("client_ephemeral_key_hash")

        cols = d.pop("cols", UNSET)

        rows = d.pop("rows", UNSET)

        pin_changed = d.pop("pin_changed", UNSET)

        terminal_session_attach = cls(
            client_ephemeral_key_hash=client_ephemeral_key_hash,
            cols=cols,
            rows=rows,
            pin_changed=pin_changed,
        )

        return terminal_session_attach
