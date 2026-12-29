# SPDX-License-Identifier: Apache-2.0
"""Send, read, repeat and turn state of one conversation, against the fake client.

All transcripts here are constructed (entries.py, fake_client.py) and not recorded with client
2.1.358; the live proof (CA-07) repeats the crash and the compaction against the real service.
"""

from __future__ import annotations

import dataclasses
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import entries as e
import pytest
from conftest import SESSION, Clock, World

from bothy_cloud_service.conversation import Conversation, Delivery, LaunchPendingError, Turn
from bothy_cloud_service.launch import LaunchOrder
from bothy_cloud_service.marker import marked
from bothy_cloud_service.outbox import MessageState

ORDER = LaunchOrder(
    text="Do it.", title="CA example", model="m", effort="medium", environment="env_example1"
)


def reopened(conversation: Conversation, clock: Clock) -> Conversation:
    """The conversation as a new process finds it."""
    return Conversation(conversation.settings, conversation.folder, wall=clock, steady=clock)


def past_the_limit(conversation: Conversation, clock: Clock) -> None:
    settings = conversation.settings
    clock.now += settings.send_timeout + settings.kill_grace + 1


def test_the_same_text_twice_is_two_messages(world: World, conversation: Conversation) -> None:
    conversation.queue("ja")
    conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.TAKEN
    assert conversation.deliver().kind is Delivery.TAKEN
    assert conversation.deliver().kind is Delivery.NOTHING
    texts = [call["text"] for call in world.calls("send")]
    assert len(set(texts)) == 2
    assert [text.split("\n", 1)[1] for text in texts] == ["ja", "ja"]


# CA-T05
def test_a_second_ja_is_not_mistaken_for_the_first(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    """The first "ja" stands in the transcript; the second was refused and must go out again."""
    world.plan(send=["take", "refuse", "take"])
    conversation.queue("ja")
    second = conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.TAKEN
    assert conversation.deliver().kind is Delivery.UNCONFIRMED
    past_the_limit(conversation, clock)
    assert conversation.deliver().kind is Delivery.TAKEN
    texts = [call["text"] for call in world.calls("send")]
    assert texts[1] == texts[2] == marked(second.id, "ja")
    assert texts[0] != texts[1]


def test_send_uses_standard_input_and_an_empty_folder(
    world: World, conversation: Conversation
) -> None:
    conversation.queue("--help")
    conversation.deliver()
    [call] = world.calls("send")
    assert call["argv"] == ["-p", "--cloud", SESSION, "--output-format", "json"]
    assert "--help" in call["text"]
    assert Path(call["cwd"]).parent == world.settings.work_dir.resolve()
    assert list(world.settings.work_dir.iterdir()) == []


@pytest.mark.parametrize("step", ["take-hang", "take-silent"])
def test_taken_without_an_answer_is_not_sent_again(
    world: World, conversation: Conversation, clock: Clock, step: str
) -> None:
    conversation = Conversation(
        dataclasses.replace(conversation.settings, send_timeout=8.0),
        conversation.folder,
        wall=clock,
        steady=clock,
    )
    world.plan(send=[step])
    conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.UNCONFIRMED
    assert conversation.deliver().kind is Delivery.WAIT
    past_the_limit(conversation, clock)
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 1


def test_answer_for_another_session_does_not_count(
    world: World, conversation: Conversation
) -> None:
    world.plan(send=["other-session"])
    conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.UNCONFIRMED


CRASHING = """
import sys
from pathlib import Path
from bothy_cloud_service.conversation import Conversation
from bothy_cloud_service.settings import ClientSettings
client, login, work, folder = map(Path, sys.argv[1:])
Conversation(ClientSettings(client=client, config_dir=login, work_dir=work), folder).deliver()
"""


# CA-T06
@pytest.mark.parametrize(("step", "sends"), [("take-hang", 1), ("hang", 2)])
def test_crash_between_send_and_answer(
    world: World, conversation: Conversation, clock: Clock, step: str, sends: int
) -> None:
    """The service is killed while the client works; what follows depends on the transcript."""
    world.plan(send=[step, "take"])
    message = conversation.queue("ja")
    settings = conversation.settings
    folders = (settings.client, settings.config_dir, settings.work_dir, conversation.folder)
    source = Path(sys.modules[Conversation.__module__].__file__ or "").parents[1]
    service = subprocess.Popen(
        [sys.executable, "-c", CRASHING, *map(str, folders)], env={"PYTHONPATH": str(source)}
    )
    end = time.monotonic() + 40
    ready = world.folder / ("taken" if step == "take-hang" else "calls.jsonl")
    while not ready.exists() and time.monotonic() < end:
        time.sleep(0.05)
    service.kill()
    service.wait(timeout=20)
    assert ready.exists()

    after = reopened(conversation, clock)
    clock.now = time.time()
    assert after.messages[0].state is MessageState.SENDING
    waiting = after.deliver()
    assert waiting.kind is Delivery.WAIT  # its client may have outlived it
    assert waiting.retry_after > settings.kill_grace
    assert len(world.calls("send")) == 1
    clock.now += waiting.retry_after + 1

    world.plan(send=[step, "take"], read={"mode": "error"})
    assert after.deliver().kind is Delivery.UNREADABLE  # nothing is sent blindly
    assert len(world.calls("send")) == 1
    world.plan(send=[step, "take"])
    assert after.deliver().kind is Delivery.TAKEN
    texts = [call["text"] for call in world.calls("send")]
    assert texts == [marked(message.id, "ja")] * sends
    seen = [entry for entry in world.entries() if "ja" in str(entry)]
    assert len(seen) == 1


# CA-T07
@pytest.mark.parametrize("mode", ["error", "exit", "status", "form", "loop", "second-page"])
def test_nothing_is_sent_while_the_transcript_is_unreadable(
    world: World, conversation: Conversation, clock: Clock, mode: str
) -> None:
    world.write([e.user("a"), e.says("b"), e.says("c")])
    world.plan(send=["refuse"], read={"mode": mode, "page": 2})
    conversation.queue("ja")
    conversation.deliver()
    past_the_limit(conversation, clock)
    answer = conversation.deliver()
    assert answer.kind is Delivery.UNREADABLE
    assert answer.detail
    assert len(world.calls("send")) == 1


def test_a_hanging_read_ends(world: World, conversation: Conversation, clock: Clock) -> None:
    settings = dataclasses.replace(conversation.settings, read_timeout=5.0)
    world.plan(read={"mode": "hang"})
    short = Conversation(settings, conversation.folder, wall=clock, steady=clock)
    started = time.monotonic()
    result = short.refresh()
    assert not result.complete
    assert "5" in result.detail
    assert time.monotonic() - started < 30


# CA-T11
def test_a_read_is_free(world: World, conversation: Conversation) -> None:
    """Only control requests reach the client, so no model turn starts."""
    world.write([e.user(str(n)) for n in range(5)])
    world.plan(read={"page": 2})
    result = conversation.refresh()
    assert (result.complete, result.new) == (True, 5)
    assert conversation.entries == world.entries()
    [call] = world.calls("read")
    assert call["files"] == []
    assert call["argv"] == [
        *("-p", "--input-format", "stream-json", "--output-format", "stream-json"),
        *("--verbose", "--setting-sources", "user"),
    ]
    requests = world._lines("requests.jsonl")
    assert len(requests) == 3
    assert {request["type"] for request in requests} == {"control_request"}
    assert {r["request"]["subtype"] for r in requests} == {"get_cloud_session_transcript"}


def test_pages_before_a_failure_are_kept(world: World, conversation: Conversation) -> None:
    world.write([e.user(str(n)) for n in range(4)])
    world.plan(read={"mode": "second-page", "page": 2})
    result = conversation.refresh()
    assert (result.complete, result.new) == (False, 2)
    world.plan()
    assert conversation.refresh().new == 2
    assert conversation.entries == world.entries()


def test_too_large_an_answer_ends_the_read(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.write([e.user("x" * 5000)])
    settings = dataclasses.replace(conversation.settings, transcript_max_bytes=1000)
    small = Conversation(settings, conversation.folder, wall=clock, steady=clock)
    assert "1000" in small.refresh().detail


# CA-T08
def test_compaction_between_send_and_lookup(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    """The marker is gone, but the compaction may have dropped it: nobody guesses."""
    world.plan(send=["take-silent", "take"])
    message = conversation.queue("ja")
    conversation.deliver()
    world.write([e.compaction(clock.now + 5), e.says("still working")])
    past_the_limit(conversation, clock)
    assert conversation.deliver().kind is Delivery.UNCLEAR
    assert conversation.deliver().kind is Delivery.UNCLEAR
    assert len(world.calls("send")) == 1
    with pytest.raises(ValueError, match="doubt"):
        conversation.resolve("unknown", arrived=True)
    conversation.resolve(message.id, arrived=False)
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 2


def test_an_old_compaction_hides_nothing(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.write([e.compaction(clock.now - 3600), e.says("x")])
    world.plan(send=["refuse", "take"])
    conversation.queue("ja")
    conversation.deliver()
    past_the_limit(conversation, clock)
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 2


def finish(world: World, conversation: Conversation, clock: Clock) -> Turn:
    """Read twice with the settle time between."""
    conversation.refresh()
    conversation.turn()
    clock.now += conversation.settings.turn_settle + 1
    conversation.refresh()
    return conversation.turn().state


# CA-T10
def test_turn_from_message_to_end(world: World, conversation: Conversation, clock: Clock) -> None:
    conversation.queue("go")
    conversation.deliver()
    assert conversation.turn().state is Turn.NOT_SEEN
    conversation.refresh()
    assert conversation.turn().state is Turn.WORKING
    world.add(e.says("Done."), e.stop())
    conversation.refresh()
    assert conversation.turn().state is Turn.SETTLING
    conversation.refresh()
    assert conversation.turn().state is Turn.SETTLING  # two reads at one moment prove nothing
    clock.now += conversation.settings.turn_settle + 1
    assert conversation.turn().state is Turn.SETTLING  # time without a read proves nothing
    world.plan(read={"mode": "error"})
    conversation.refresh()
    assert conversation.turn().state is Turn.SETTLING  # nor does a failed read
    world.plan()
    conversation.refresh()
    reading = conversation.turn()
    assert reading.state is Turn.ENDED
    assert reading.text == "Done."
    world.add(e.hook_feedback(), e.says("One more thing."))
    conversation.refresh()
    assert conversation.turn().state is Turn.WORKING


def test_a_second_stop_round_starts_the_settling_again(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    world.add(e.says("Done."), e.stop())
    conversation.refresh()
    clock.now += conversation.settings.turn_settle + 1
    world.add(e.says("Really."), e.stop())
    conversation.refresh()
    assert conversation.turn().state is Turn.SETTLING


def test_a_turn_does_not_end_while_a_follow_up_is_open(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    world.add(e.says("Done."), e.stop())
    conversation.queue("and this")
    assert finish(world, conversation, clock) is Turn.WORKING


# CA-T09
def test_compaction_keeps_the_turn(world: World, conversation: Conversation, clock: Clock) -> None:
    """The message was read before the compaction dropped it; the copy still has it."""
    conversation.queue("go")
    conversation.deliver()
    conversation.refresh()
    world.write([e.compaction(clock.now + 5), e.says("Done."), e.stop()])
    assert finish(world, conversation, clock) is Turn.ENDED


def test_compaction_swallowed_a_taken_message(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    world.write([e.compaction(clock.now + 600), e.says("Done."), e.stop()])
    assert finish(world, conversation, clock) is Turn.ENDED


def test_launch_is_the_first_message(world: World, clock: Clock, tmp_path: Path) -> None:
    created = Path(__file__).with_name("fixtures") / "created.txt"
    steps = [{"take": True, "draw": str(created), "file": True}]
    world.plan(launch={"steps": steps})
    made = Conversation(world.settings, tmp_path / "c", wall=clock, steady=clock)
    result = made.launch(ORDER, tmp_path)
    assert result.session == SESSION == made.session
    assert made.messages[0].state is MessageState.TAKEN
    after = reopened(made, clock)
    assert after.session == SESSION
    after.refresh()
    assert after.turn().state is Turn.WORKING
    with pytest.raises(LaunchPendingError):
        after.launch(ORDER, tmp_path)


def test_a_failed_launch_is_repeated_only_on_purpose(
    world: World, clock: Clock, tmp_path: Path
) -> None:
    world.plan(launch={"steps": [{"draw": "Error\r\n"}], "end": "exit"})
    made = Conversation(world.settings, tmp_path / "c", wall=clock, steady=clock)
    assert made.launch(ORDER, tmp_path).may_exist
    after = reopened(made, clock)
    assert after.deliver().kind is Delivery.NO_SESSION
    with pytest.raises(LaunchPendingError):
        after.launch(ORDER, tmp_path)
    after.launch(ORDER, tmp_path, repeat=True)
    first, second = world.calls("launch")
    assert first["argv"][-1] == second["argv"][-1]  # the same marker, so a double is recognised
    assert after.messages[0].attempts == 2


def test_a_launch_that_never_started_needs_no_decision(
    world: World, clock: Clock, tmp_path: Path
) -> None:
    settings = dataclasses.replace(world.settings, client=tmp_path / "missing")
    made = Conversation(settings, tmp_path / "c", wall=clock, steady=clock)
    assert not made.launch(ORDER, tmp_path).may_exist
    with pytest.raises(ValueError, match="first message"):
        made.launch(dataclasses.replace(ORDER, text="Something else."), tmp_path)
    assert not made.launch(ORDER, tmp_path).may_exist


@pytest.mark.parametrize("text", ["", "  \n", "a\0b", "x" * 48001])
def test_texts_that_no_message_can_carry(conversation: Conversation, text: str) -> None:
    with pytest.raises(ValueError, match="message"):
        conversation.queue(text)
    assert conversation.messages == []


def test_a_session_id_must_have_its_form(world: World, clock: Clock, tmp_path: Path) -> None:
    made = Conversation(world.settings, tmp_path / "c", wall=clock, steady=clock)
    with pytest.raises(ValueError, match="session"):
        made.adopt("--help")
    made.adopt(SESSION)
    with pytest.raises(ValueError, match="session"):
        made.adopt(SESSION[:-1] + "0")


def test_a_killed_client_leaves_no_process(world: World, conversation: Conversation) -> None:
    world.plan(send=["hang"])
    short = Conversation(
        dataclasses.replace(conversation.settings, send_timeout=6.0), conversation.folder
    )
    short.queue("ja")
    short.deliver()
    for call in world.calls("send"):
        with pytest.raises(ProcessLookupError):
            os.kill(call["pid"], signal.SIG_DFL)
