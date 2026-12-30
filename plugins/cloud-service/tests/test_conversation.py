# SPDX-License-Identifier: Apache-2.0
"""Send, read, repeat and turn state of one conversation, against the fake client.

All transcripts here are constructed (entries.py, fake_client.py) and not recorded with client
2.1.358; recordings are in test_recorded.py. The live proofs (CA-07) repeated the crash, not the
compaction, against the real service.
"""

from __future__ import annotations

import dataclasses
import errno
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import entries as e
import pytest
from conftest import SESSION, Clock, World

from bothy_cloud_service.conversation import Conversation, Delivery, LaunchPendingError, Turn
from bothy_cloud_service.launch import LaunchOrder
from bothy_cloud_service.marker import marked
from bothy_cloud_service.outbox import Message, MessageState, Outbox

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
    world.finish_turn(clock)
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
    if step == "hang":
        assert after.deliver().kind is Delivery.WAIT  # it may stand in the queue of the session
        assert len(world.calls("send")) == 1
        world.finish_turn(clock)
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
    world.finish_turn(clock)
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 2


# CA-T12
def test_a_message_in_the_queue_of_a_busy_session_is_not_sent_again(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    """The service took it, the client gave no answer, and the session is in a long tool call."""
    world.add(e.user("order"), e.calls("Bash", "b", command="make"))
    world.plan(send=["late", "take"])
    message = conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.UNCONFIRMED
    past_the_limit(conversation, clock)
    waiting = conversation.deliver()
    assert waiting.kind is Delivery.WAIT
    assert waiting.retry_after > 0
    world.add(e.returns("b", "ok"), e.says("Next."))
    clock.now += 300
    assert conversation.deliver().kind is Delivery.WAIT
    world.release()
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 1
    assert sum(message.id in str(entry) for entry in world.entries()) == 1


# CA-T12
def test_the_owner_decides_when_the_session_never_comes_to_its_queue(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["late", "take"])
    conversation.queue("ja")
    conversation.deliver()
    clock.now += conversation.settings.arrival_timeout - 1
    assert conversation.deliver().kind is Delivery.WAIT
    clock.now += 2
    assert conversation.deliver().kind is Delivery.UNCLEAR
    assert len(world.calls("send")) == 1
    world.release()  # later than that is still found
    assert conversation.deliver().kind is Delivery.TAKEN


# CA-T12
def test_a_turn_that_ended_before_the_client_was_gone_proves_nothing(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    """The client may have delivered the message after that turn, into the next one."""
    world.plan(send=["late", "take"])
    conversation.queue("ja")
    conversation.deliver()
    end = clock.now + conversation.settings.send_timeout + conversation.settings.kill_grace
    world.add(e.says("Done."), e.stop(timestamp=e.moment(end - 1)))
    clock.now += 600
    assert conversation.deliver().kind is Delivery.WAIT
    assert len(world.calls("send")) == 1


# CA-T12
def test_a_turn_that_ended_just_now_proves_nothing_yet(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["late", "take"])
    conversation.queue("ja")
    conversation.deliver()
    past_the_limit(conversation, clock)
    world.finish_turn(clock)
    clock.now -= 30
    assert conversation.deliver().kind is Delivery.WAIT
    assert len(world.calls("send")) == 1


def test_the_wait_does_not_grow_when_the_clock_is_set_back(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["refuse"])
    steady = Clock(1000.0)
    settings = conversation.settings
    limit = settings.send_timeout + settings.kill_grace
    first = Conversation(settings, conversation.folder, wall=clock, steady=steady)
    first.queue("ja")
    first.deliver()
    clock.now -= 7200
    steady.now += limit - 10
    assert first.deliver().retry_after == pytest.approx(10)
    after = Conversation(settings, conversation.folder, wall=clock, steady=steady)
    assert after.deliver().retry_after == pytest.approx(limit)
    steady.now += limit + 1
    world.plan(read={"mode": "error"})
    assert after.deliver().kind is Delivery.UNREADABLE


# CA-T13
def test_a_full_disk_loses_no_entry(
    world: World, conversation: Conversation, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.plan(send=["take-silent", "take"])
    conversation.queue("ja")
    conversation.deliver()
    past_the_limit(conversation, clock)

    def full(_descriptor: int) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", full)
        with pytest.raises(OSError, match="No space"):
            conversation.deliver()
    assert conversation.entries == []
    assert conversation.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 1


# CA-T18
def test_an_unreadable_transcript_does_not_hold_a_message_for_ever(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["refuse"], read={"mode": "error"})
    conversation.queue("ja")
    conversation.deliver()
    clock.now += conversation.settings.arrival_timeout - 1
    assert conversation.deliver().kind is Delivery.UNREADABLE
    clock.now += 2
    assert conversation.deliver().kind is Delivery.UNREADABLE
    answer = conversation.deliver()  # the third failed read in a row
    assert answer.kind is Delivery.UNCLEAR
    assert answer.detail
    assert len(world.calls("send")) == 1


def test_one_failed_read_after_a_long_pause_does_not_ask_the_owner(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["refuse"], read={"mode": "error"})
    conversation.queue("ja")
    conversation.deliver()
    clock.now += 10 * conversation.settings.arrival_timeout
    assert [conversation.deliver().kind for _ in range(2)] == [Delivery.UNREADABLE] * 2
    world.plan()
    assert conversation.refresh().complete  # begins the count anew
    world.plan(read={"mode": "error"})
    assert conversation.deliver().kind is Delivery.UNREADABLE


def test_withdrawn_messages_are_never_sent(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    world.plan(send=["take", "refuse"])
    conversation.queue("first")
    conversation.deliver()
    conversation.queue("under way")
    conversation.deliver()
    conversation.queue("not sent")
    assert conversation.withdraw(wait=True) > 0
    clock.now += 60
    assert conversation.withdraw(wait=True) == 0
    states = [message.state for message in conversation.messages]
    assert states == [MessageState.TAKEN, MessageState.DOUBT, MessageState.DROPPED]
    again = Conversation(conversation.settings, conversation.folder, wall=clock, steady=clock)
    assert again.deliver().kind is Delivery.NOTHING
    assert len(world.calls("send")) == 2


# CA-T17
def test_a_client_that_never_started_leaves_the_message_stored(
    world: World, conversation: Conversation, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = dataclasses.replace(conversation.settings, client=tmp_path / "missing")
    broken = Conversation(missing, conversation.folder)
    broken.queue("ja")
    answer = broken.deliver()
    assert answer.kind is Delivery.NOT_STARTED
    assert answer.retry_after > 0
    assert "missing" in answer.detail
    assert Conversation(missing, conversation.folder).messages[0].state is MessageState.STORED

    def full(*_: object, **__: object) -> None:
        raise OSError(errno.EAGAIN, "Resource temporarily unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", full)
        assert broken.deliver().kind is Delivery.NOT_STARTED
    again = Conversation(world.settings, conversation.folder)
    assert again.deliver().kind is Delivery.TAKEN
    assert len(world.calls("send")) == 1


# CA-T17
@pytest.mark.parametrize("code", [124, 127])
def test_the_exit_code_of_a_client_that_ran_proves_nothing(
    world: World, conversation: Conversation, code: int
) -> None:
    world.plan(send=[f"take-exit-{code}"])
    conversation.queue("ja")
    assert conversation.deliver().kind is Delivery.UNCONFIRMED
    assert conversation.messages[0].state is MessageState.SENDING


def at_once(clock: Clock, *rows: dict[str, Any]) -> list[dict[str, Any]]:
    """The entries with the time of the test."""
    return [row | {"timestamp": e.moment(clock.now)} for row in rows]


def sent(world: World, conversation: Conversation, clock: Clock, text: str) -> None:
    """Deliver a message that enters the transcript with the time of the test."""
    conversation.queue(text)
    conversation.deliver()
    *before, message = world.entries()
    world.write([*before, *at_once(clock, message)])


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


# CA-T14
def test_a_follow_up_while_agents_run_ends_nothing(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("start agents")
    conversation.deliver()
    started = e.returns("a1", "Async agent launched.", status="async_launched", agentId="g1")
    rows = [e.calls("Agent", "a1", prompt="x"), started, e.says("Waiting."), e.stop()]
    world.add(*at_once(clock, *rows))
    assert finish(world, conversation, clock) is Turn.WORKING
    conversation.queue("how far?")
    conversation.deliver()
    world.add(*at_once(clock, e.says("Still running."), e.stop()))
    assert finish(world, conversation, clock) is Turn.WORKING
    world.add(e.notice("a1", "g1"), e.says("All done."), e.stop())
    assert finish(world, conversation, clock) is Turn.ENDED


# CA-T14
def test_a_stopped_workflow_does_not_keep_later_turns_open(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("start the workflow")
    conversation.deliver()
    world.add(
        e.calls("Workflow", "w", script="x"),
        e.returns("w", "Workflow launched", status="async_launched", taskId="t1"),
        e.calls("TaskStop", "s", task_id="t1"),
        e.returns("s", "x", task_id="t1", task_type="local_workflow"),
        e.says("Stopped."),
        e.stop(),
    )
    assert finish(world, conversation, clock) is Turn.ENDED
    conversation.queue("and now?")
    conversation.deliver()
    world.add(e.says("Nothing runs."), e.stop())
    assert finish(world, conversation, clock) is Turn.ENDED


# CA-T10
def test_a_report_that_nobody_answers_ends_the_turn_later(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    started = e.returns("b", "x", backgroundTaskId="t1")
    world.add(e.calls("Bash", "b", command="x"), started, e.says("Waiting."), e.stop())
    world.add(e.notice("b", "t1", "stopped"))
    assert finish(world, conversation, clock) is Turn.SETTLING
    clock.now += conversation.settings.report_timeout
    conversation.refresh()
    assert conversation.turn().state is Turn.ENDED
    world.add(e.says("It was stopped."))
    conversation.refresh()
    assert conversation.turn().state is Turn.WORKING


# CA-T94
@pytest.mark.parametrize(
    ("call", "result", "kind"),
    [
        (e.calls("Monitor", "b"), {"taskId": "t1"}, "watch"),
        (e.calls("Bash", "b"), {"backgroundTaskId": "t1"}, "command"),
        (e.calls("Agent", "b"), {"status": "async_launched", "agentId": "t1"}, "agent"),
        (e.calls("Workflow", "b"), {"status": "async_launched", "taskId": "t1"}, "workflow"),
    ],
)
def test_work_without_a_sign_of_life_holds_no_turn_for_ever(
    world: World,
    conversation: Conversation,
    clock: Clock,
    call: dict[str, Any],
    result: dict[str, Any],
    kind: str,
) -> None:
    limits = conversation.settings.silence
    limit = limits.command if kind in ("watch", "command") else limits.agent
    conversation.queue("go")
    conversation.deliver()
    rows = [call, e.returns("b", "x", **result), e.says("I wait."), e.stop()]
    world.add(*at_once(clock, *rows), e.entry("system", subtype="turn_duration", timestamp=None))
    clock.now += limit - 30
    assert finish(world, conversation, clock) is Turn.WORKING
    clock.now += 30
    assert finish(world, conversation, clock) is Turn.ENDED
    lost = conversation.turn().waits_for
    assert lost is not None
    assert lost.kind == kind
    assert lost.age is not None
    assert lost.age > limit
    sent(world, conversation, clock, "and now?")
    world.add(*at_once(clock, e.says("Done."), e.stop()))
    assert finish(world, conversation, clock) is Turn.ENDED
    named = conversation.turn().waits_for
    assert named is not None
    assert (named.kind, named.since) == (kind, lost.since)
    world.add(*at_once(clock, e.notice("b", "t1"), e.says("It came.")))
    conversation.refresh()
    assert conversation.turn().state is Turn.WORKING
    world.add(*at_once(clock, e.stop()))
    assert finish(world, conversation, clock) is Turn.ENDED
    assert conversation.turn().waits_for is None


# CA-T94
def test_silence_ends_no_turn_that_did_not_stop(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    world.add(e.calls("Monitor", "b"), e.returns("b", "x", taskId="t1"), e.says("I go on."))
    clock.now += 10 * conversation.settings.silence.agent
    assert finish(world, conversation, clock) is Turn.WORKING


# CA-T94
def test_work_that_holds_the_turn_is_named_before_given_up_work(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    begin = [e.calls("Bash", "b"), e.returns("b", "x", backgroundTaskId="t1")]
    world.add(*at_once(clock, *begin, e.says("I wait."), e.stop()))
    clock.now += conversation.settings.silence.command + 1
    assert finish(world, conversation, clock) is Turn.ENDED
    sent(world, conversation, clock, "next")
    agent = e.returns("a", "x", status="async_launched", agentId="g1")
    rows = [e.calls("Agent", "a", prompt="x"), agent, e.says("I wait."), e.stop()]
    world.add(*at_once(clock, *rows))
    assert finish(world, conversation, clock) is Turn.WORKING
    waits_for = conversation.turn().waits_for
    assert waits_for is not None
    assert waits_for.kind == "agent"


def test_the_turn_names_its_oldest_open_work(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    conversation.queue("go")
    conversation.deliver()
    conversation.refresh()
    assert conversation.turn().waits_for is None
    started = e.returns("a", "x", status="async_launched", agentId="g1")
    started["timestamp"] = e.moment(clock.now - 90)
    begin = [e.calls("Agent", "a", prompt="x"), started]
    world.add(*begin, *at_once(clock, e.says("Waiting."), e.stop()))
    conversation.refresh()
    reading = conversation.turn()
    assert reading.state is Turn.WORKING
    assert reading.waits_for is not None
    assert reading.waits_for.kind == "agent"
    assert reading.waits_for.age == pytest.approx(90, abs=0.01)
    assert reading.waits_for.since == pytest.approx(clock.now - 90, abs=0.01)
    world.add(e.notice("a", "g1"), e.says("Done."), e.stop())
    conversation.refresh()
    assert conversation.turn().waits_for is None


# CA-T16
def test_two_follow_ups_in_one_prompt(
    world: World, conversation: Conversation, clock: Clock
) -> None:
    """Two messages waited in the queue, and the client made one prompt of them."""
    one, two = conversation.queue("one"), conversation.queue("two")
    conversation.deliver()
    conversation.deliver()
    joined = e.user(marked(one.id, "one") + "\n" + marked(two.id, "two"))
    world.write([e.user("order"), e.says("x"), e.stop(), joined, e.says("Done."), e.stop()])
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


# CA-T12
def test_a_crash_after_the_session_was_named(
    world: World, clock: Clock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The session exists, so its first message arrived; it is never sent into it again."""
    created = Path(__file__).with_name("fixtures") / "created.txt"
    world.plan(launch={"steps": [{"draw": str(created), "file": True}]})
    made = Conversation(world.settings, tmp_path / "c", wall=clock, steady=clock)
    real = Outbox.change

    def crash(outbox: Outbox, message: Message, **change: Any) -> Message:
        if change["state"] is MessageState.TAKEN:
            raise KeyboardInterrupt
        return real(outbox, message, **change)

    with monkeypatch.context() as patch:
        patch.setattr(Outbox, "change", crash)
        with pytest.raises(KeyboardInterrupt):
            made.launch(ORDER, tmp_path)
    after = reopened(made, clock)
    assert after.session == SESSION
    assert after.messages[0].state is MessageState.TAKEN
    past_the_limit(after, clock)
    assert after.deliver().kind is Delivery.NOTHING
    assert world.calls("send") == []


def test_a_launch_without_its_folder_stores_nothing(
    world: World, clock: Clock, tmp_path: Path
) -> None:
    made = Conversation(world.settings, tmp_path / "c", wall=clock, steady=clock)
    with pytest.raises(NotADirectoryError):
        made.launch(ORDER, tmp_path / "missing")
    assert made.messages == []


def test_a_conversation_stays_on_its_account(
    world: World, conversation: Conversation, tmp_path: Path
) -> None:
    other = dataclasses.replace(world.settings, config_dir=tmp_path / "other-login")
    with pytest.raises(ValueError, match="account"):
        Conversation(other, conversation.folder)


def test_a_new_login_folder_is_taken_only_for_the_same_account(
    world: World, clock: Clock, tmp_path: Path
) -> None:
    def load(folder: str, account: str) -> Conversation:
        settings = dataclasses.replace(world.settings, config_dir=tmp_path / folder)
        return Conversation(settings, tmp_path / "c", wall=clock, steady=clock, account=account)

    load("login", "id-1").adopt(SESSION)
    assert load("new-login", "id-1").session == SESSION
    for folder, account in (("login", "id-2"), ("new-login", "id-2"), ("new-login", "")):
        with pytest.raises(ValueError, match="account"):
            load(folder, account)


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
