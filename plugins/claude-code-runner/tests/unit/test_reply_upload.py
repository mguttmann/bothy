# SPDX-License-Identifier: Apache-2.0
"""Staging, part slices and the record of answer attachments (brief M3-12 notes 5 c, 7, 10)."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import itertools
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from bothy_sdk.uploads import content_digest

from claude_code_runner import reply_upload
from claude_code_runner.reply_attachments import (
    DEFAULT_DENIED_PATTERNS,
    ROOT_NAMES,
    Candidate,
    DeniedPatterns,
    Limits,
    Outcome,
    Rejection,
    allowed_roots,
    check_candidate,
)
from claude_code_runner.reply_upload import (
    AttachmentSetRecord,
    StagedFile,
    _FileState,
    part_slices,
    stage_files,
)

CANARY = b"outside-canary-4711"
RUN = "0192d3a0-0000-7000-8000-00000000b001"


def _candidate(tmp_path: Path, name: str, data: bytes) -> tuple[Candidate, Path]:
    project = tmp_path / "projects" / "website"
    project.mkdir(parents=True, exist_ok=True)
    (project / name).write_bytes(data)
    roots = allowed_roots(
        ROOT_NAMES,
        project_dir=project,
        thread_inbox=tmp_path / "state" / "files" / "t",
        run_temp=tmp_path / "state" / "tmp" / RUN,
        state_dir=tmp_path / "state",
        projects_root=tmp_path / "projects",
    )
    result = check_candidate(name, project, roots, DeniedPatterns.of(DEFAULT_DENIED_PATTERNS))
    assert isinstance(result, Candidate)
    return result, project / name


def test_stage_files_detects_swap(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_bytes(CANARY)
    swapped, path = _candidate(tmp_path, "report.md", b"report")
    kept, _ = _candidate(tmp_path, "notes.md", b"notes")
    path.unlink()
    path.symlink_to(outside)  # swapped for a link between the check and the open
    target = tmp_path / "state" / "outgoing" / RUN / "1"
    result = stage_files([kept, swapped], 1000, target)
    # Best effort (FIX-attach-partial-and-roots): the changed file is refused, the other staged.
    staged_kept, refused = result
    assert isinstance(staged_kept, StagedFile)
    assert staged_kept.path.read_bytes() == b"notes"
    assert refused == Rejection("changed_during_check")
    assert [p.name for p in target.iterdir()] == ["1"]  # nothing of the changed file is left
    # Replaced by another regular file (another inode).
    other, other_path = _candidate(tmp_path, "other.md", b"other")
    # The old file keeps its inode under another name, so the new one gets another inode (a
    # file system such as ext4 hands a freed inode number straight to the next file).
    other_path.rename(tmp_path / "old-other")
    other_path.write_bytes(b"other")
    assert stage_files([other], 1000, target) == [Rejection("changed_during_check")]
    # Grown beyond its checked size, or beyond the server's limit.
    grown, grown_path = _candidate(tmp_path, "grown.md", b"12345")
    with grown_path.open("ab") as fh:
        fh.write(b"678")
    assert stage_files([grown], 1000, target) == [Rejection("changed_during_check")]
    big, _ = _candidate(tmp_path, "big.md", b"x" * 20)
    assert stage_files([big], 10, target) == [Rejection("changed_during_check")]
    # A second link added after the check.
    linked, linked_path = _candidate(tmp_path, "linked.md", b"linked")
    os.link(linked_path, tmp_path / "second-name")
    assert stage_files([linked], 1000, target) == [Rejection("changed_during_check")]


def test_stage_files_copy(tmp_path: Path) -> None:
    data = b"line one\nline two\n"
    candidate, path = _candidate(tmp_path, "report.md", data)
    target = tmp_path / "state" / "outgoing" / RUN / "1"
    (copy,) = stage_files([candidate], 1000, target)
    assert isinstance(copy, StagedFile)
    assert copy == StagedFile(
        "report.md", "report.md", target / "1", len(data), hashlib.sha256(data).hexdigest()
    )
    assert copy.path.read_bytes() == data
    assert copy.path.stat().st_mode & 0o777 == 0o600
    assert target.stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "state" / "outgoing").stat().st_mode & 0o777 == 0o700
    path.write_bytes(b"changed afterwards")
    assert copy.path.read_bytes() == data


def test_part_slices() -> None:
    assert part_slices(30, 10) == [(1, 0, 10), (2, 10, 10), (3, 20, 10)]
    assert part_slices(29, 10) == [(1, 0, 10), (2, 10, 10), (3, 20, 9)]
    assert part_slices(31, 10) == [(1, 0, 10), (2, 10, 10), (3, 20, 10), (4, 30, 1)]
    assert part_slices(1, 10) == [(1, 0, 1)]
    data = b"abc"
    expected = "sha-256=:" + base64.b64encode(hashlib.sha256(data).digest()).decode() + ":"
    assert content_digest(data) == expected


def test_record_keeps_the_locale_of_the_notice(tmp_path: Path) -> None:
    """FIX-operator-upload-grant: the record stores the instance locale, so a notice rebuilt after
    a restart speaks the same language; a record of an older runner has none and stays English."""
    path = AttachmentSetRecord.path_for(tmp_path / "state", "ref", RUN, 1)
    record = AttachmentSetRecord(path=path, answer=1, state="staged", limit=3, locale="de")
    record.refuse(
        1, Outcome("out/review.md", Rejection("upload_refused", "forbidden", "capability_missing"))
    )
    record.save()
    loaded = AttachmentSetRecord.load(path)
    assert loaded is not None
    assert loaded.locale == "de"
    # language-check: off
    assert loaded.notice() == (
        "Anhänge nicht gesendet:\n- `review.md`: Hochladen nicht erlaubt (Recht fehlt)"
    )
    # language-check: on
    doc = json.loads(path.read_text())
    del doc["locale"]
    path.write_text(json.dumps(doc))
    old = AttachmentSetRecord.load(path)
    assert old is not None
    assert old.notice().startswith("Attachments not sent:\n")


def test_record_roundtrip(tmp_path: Path) -> None:
    path = AttachmentSetRecord.path_for(tmp_path / "state", "ref", RUN, 2)
    assert path == tmp_path / "state" / "sessions" / "ref" / f"{RUN}.attach-2.json"
    record = AttachmentSetRecord(path=path, answer=2, state="staged", limit=3, client_msg_id="m")
    record.files = [
        _FileState(
            announced="out/report.md",
            name="report.md",
            staged=str(tmp_path / "staged"),
            size=5,
            sha256="ab" * 32,
            create_key="k1",
            complete_key="k2",
            file_id="f1",
            part_size=2,
            plan=[{"part_number": 1, "headers": {"Content-Type": "application/octet-stream"}}],
            etags={"1": '"e1"'},
            state="created",
        )
    ]
    record.save()
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert not [p for p in path.parent.iterdir() if p.name.startswith(".")]  # atomic, no leftovers
    loaded = AttachmentSetRecord.load(path)
    assert loaded is not None
    assert loaded.files == record.files
    assert (loaded.answer, loaded.state, loaded.limit, loaded.client_msg_id) == (
        2,
        "staged",
        3,
        "m",
    )
    loaded.refuse(
        2, Outcome("out/report.md", Rejection("upload_refused", "conflict", "quota_exceeded"))
    )
    loaded.refuse(1, Outcome("elsewhere/plan.md", Rejection("outside_allowed_roots")))
    loaded.state = "failed"
    loaded.fallback_msg_id = "fb"
    loaded.save()
    again = AttachmentSetRecord.load(path)
    assert again is not None
    assert again.state == "failed"
    # The notice names the refused files in the order of their ATTACH lines.
    assert again.notice() == (
        "Attachments not sent:\n"
        "- `plan.md`: outside_allowed_roots (copy it into TMPDIR and attach the copy)\n"
        "- `report.md`: upload_refused (conflict, quota_exceeded)"
    )
    raw = path.read_text()
    doc = json.loads(raw)
    assert set(doc) == {
        "answer",
        "state",
        "files",
        "outcomes",
        "limit",
        "locale",
        "client_msg_id",
        "fallback_msg_id",
    }
    for word in ("token", "content", "text"):
        assert word not in raw
    assert AttachmentSetRecord.load(tmp_path / "missing.json") is None
    (tmp_path / "broken.json").write_text("{")
    assert AttachmentSetRecord.load(tmp_path / "broken.json") is None


@pytest.mark.anyio
async def test_staging_a_large_attachment_never_blocks_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Issue 1231: the copy and the hash of a reply attachment (up to file.max_upload_bytes) ran
    # on the event loop, so the streams and heartbeats of every other run stood still. A ticker
    # like the heartbeat keeps ticking while a large file is staged; the copy is slowed down so
    # it takes long on every machine.
    data = os.urandom(8 * 1024 * 1024)
    _candidate(tmp_path, "big.bin", data)
    real_copy = reply_upload._copy

    def slow_copy(c: Candidate, target: Path, max_bytes: int) -> tuple[int, str] | None:
        time.sleep(0.4)
        return real_copy(c, target, max_bytes)

    async def limits(_ctx: object) -> Limits:
        return Limits(10, 1 << 30)

    monkeypatch.setattr(reply_upload, "_copy", slow_copy)
    monkeypatch.setattr(reply_upload, "_limits", limits)
    config = SimpleNamespace(
        state_dir=tmp_path / "state",
        projects_root=tmp_path / "projects",
        attach_allowed_roots=ROOT_NAMES,
        attach_denied_patterns=DEFAULT_DENIED_PATTERNS,
    )
    ctx = SimpleNamespace(
        config=config,
        run_id=UUID(RUN),
        thread_id=uuid4(),
        session_ref="0192d3a0-0000-7000-8000-00000000c001",
        cwd=tmp_path / "projects" / "website",
        ids={},
    )
    ticks: list[float] = []

    async def ticker() -> None:
        while True:
            ticks.append(time.monotonic())
            await asyncio.sleep(0.01)

    task = asyncio.ensure_future(ticker())
    await asyncio.sleep(0.02)
    start = time.monotonic()
    record = await reply_upload._prepare(ctx, ["big.bin"], 1, uuid4())  # type: ignore[arg-type]
    took = time.monotonic() - start
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    assert [f.size for f in record.files] == [len(data)]
    assert record.files[0].sha256 == hashlib.sha256(data).hexdigest()
    during = [t for t in ticks if t >= start]
    gaps = [b - a for a, b in itertools.pairwise([start, *during])]
    assert took >= 0.4
    assert len(during) >= 5, "the loop stood still while the file was staged"
    assert max(gaps) < 0.3
