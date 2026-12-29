# SPDX-License-Identifier: Apache-2.0
"""The transcript copy and the messages on disk survive a crash at any byte."""

from __future__ import annotations

import stat
from pathlib import Path

import entries as e
import pytest

from bothy_cloud_service.outbox import MessageState, Outbox
from bothy_cloud_service.store import StoreError, TranscriptStore


# CA-T09
def test_rows_that_the_service_dropped_are_kept(tmp_path: Path) -> None:
    path = tmp_path / "transcript.jsonl"
    store = TranscriptStore(path)
    first, second, kept = e.user("one"), e.says("two"), e.says("three")
    assert store.add([first, second, kept]) == 3
    boundary, new = e.compaction(1.0), e.says("four")
    assert store.add([boundary, kept, new]) == 2
    assert store.entries == [first, second, kept, boundary, new]
    assert TranscriptStore(path).entries == store.entries
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_entries_without_an_id_are_kept_once(tmp_path: Path) -> None:
    store = TranscriptStore(tmp_path / "t")
    row = {"type": "last-prompt", "text": "x"}
    assert store.add([row, dict(row)]) == 1
    assert store.add([row]) == 0


def test_a_torn_last_line_is_dropped_and_read_again(tmp_path: Path) -> None:
    path = tmp_path / "t"
    one, two = e.user("one"), e.says("caf\u00e9")
    TranscriptStore(path).add([one, two])
    path.write_bytes(path.read_bytes()[:-9])
    store = TranscriptStore(path)
    assert store.entries == [one]
    assert store.add([one, two]) == 1
    assert TranscriptStore(path).entries == [one, two]


def test_a_broken_line_in_the_middle_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "t"
    path.write_text('{"uuid": "1"}\nbroken\n{"uuid": "2"}\n', encoding="utf-8")
    with pytest.raises(StoreError):
        TranscriptStore(path)


def test_outbox_keeps_order_and_state(tmp_path: Path) -> None:
    outbox = Outbox(tmp_path / "messages")
    one, two = outbox.add("ja"), outbox.add("ja")
    assert one.id != two.id
    outbox.change(one, state=MessageState.SENDING, sent_at=5.0)
    again = Outbox(tmp_path / "messages")
    assert [m.text for m in again.messages] == ["ja", "ja"]
    assert [m.state for m in again.messages] == [MessageState.SENDING, MessageState.STORED]
    assert again.messages[0].sent_at == 5.0
    assert again.add("three").number == 3
    [first, *_] = sorted((tmp_path / "messages").iterdir())
    assert stat.S_IMODE(first.stat().st_mode) == 0o600


def test_a_half_written_message_is_no_message(tmp_path: Path) -> None:
    outbox = Outbox(tmp_path / "messages")
    outbox.add("one")
    (tmp_path / "messages" / "000002.json.new").write_text("{", encoding="utf-8")
    assert len(Outbox(tmp_path / "messages").messages) == 1
    (tmp_path / "messages" / "000001.json").write_text("{", encoding="utf-8")
    with pytest.raises(StoreError):
        Outbox(tmp_path / "messages")
