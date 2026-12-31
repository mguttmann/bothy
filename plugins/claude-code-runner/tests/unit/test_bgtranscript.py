# SPDX-License-Identifier: Apache-2.0
"""The transcript of a background session as the stream of a turn (09 18.4 "Background mode").

The mapping record by record against the recorded transcripts of the pinned CLI
(``tests/fixtures/recording/background_<version>``), the members the runner reads against the
recorded member table, and the class test of the mode: every recorded transcript, read through
`TranscriptReader` with the statuses the session list showed, gives the same decisions of the
stdin and stop rule (`ProcessState.decide`) as the print stream of the same scenario. Then what
only the session list says (background work, a session that waits, a replaced process), with
synthetic records.

Whose input a session took (18.5) and the counter-check of 18.3 are held here record by record:
the recordings give the records of a line of the inbox socket and of a request on a login
token, and the mapper is asked both as the runner that wrote the lines and as one that did not.
"""

from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from real_cli.record import reduced_record
from real_cli.record_background import KEPT, QUEUED

from claude_code_runner.account import AccountRetry, account_error
from claude_code_runner.bgsession import NAME_PREFIX, Reading, SessionEntry
from claude_code_runner.bgtranscript import (
    BACKGROUND_TASK,
    CAUSE_REPLACED,
    CAUSE_WAITING,
    LOGIN_BETA,
    READ_FIELDS,
    PricedUsage,
    TranscriptMapper,
    TranscriptReader,
    foreign_origin,
    prompt_taken,
    replayed_records,
    side_inputs,
    tool_called,
)
from claude_code_runner.failures import api_error_text
from claude_code_runner.heartbeat import PINNED_CLAUDE_CODE_VERSION
from claude_code_runner.livebox import LiveBox
from claude_code_runner.livecost import PriceTable
from claude_code_runner.ownercode import OwnerLines
from claude_code_runner.processstate import ProcessState
from claude_code_runner.usage import parse_model_usage

from .test_livebox import Patch

pytestmark = pytest.mark.anyio

RECORDED = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "recording"
    / f"background_{PINNED_CLAUDE_CODE_VERSION}"
)
SCENARIOS = ("new_post", "resumed", "followup", "background", "stopped", "login")
TWINS = ("new_post", "resumed", "followup", "background")
ACCOUNT_ATTACHMENTS = ("session_context", "credential_org")
"""The attachments that hold account identifiers, as the record type ``session-owner`` does: no
recording and no mapped message has any of the three."""
PID = 4711


def lines(name: str) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (RECORDED / name).read_text("utf-8").splitlines()]


def transcript(scenario: str) -> list[dict[str, Any]]:
    return lines(f"transcript_{scenario}.jsonl")


def lines_of_the_runner(records: list[dict[str, Any]]) -> set[str]:
    """The ``uuid`` of every line the recorder wrote to the inbox socket of a scenario."""
    started = {r["uuid"] for r in records if (r.get("origin") or {}).get("kind") == "peer"}
    joined = {
        r["attachment"]["source_uuid"]
        for r in records
        if r["type"] == "attachment" and r["attachment"]["origin"]["kind"] == "peer"
    }
    return started | joined


def mapped(scenario: str, *, own: bool = True) -> list[dict[str, Any]]:
    """The mapped messages of a recording, read by the runner that wrote its lines or not."""
    records = transcript(scenario)
    wrote = lines_of_the_runner(records) if own else set()
    mapper = TranscriptMapper("prompt-uuid", wrote.__contains__)
    return [m for record in records for m in mapper.map(record)]


def shape(message: dict[str, Any]) -> str:
    kind = str(message["type"])
    if kind == "system":
        return f"system/{message['subtype']}"
    if kind == "command_lifecycle":
        return f"command/{message['state']}"
    if kind == "user":
        return "echo" if message.get("isReplay") else "tool_result"
    if kind == "result":
        return "result/error" if message["is_error"] else "result"
    return kind


# ---- the mapping, record by record --------------------------------------------------------------


def test_a_new_post_maps_to_the_stream_of_a_turn() -> None:
    messages = mapped("new_post")
    assert [shape(m) for m in messages] == [
        "system/init",  # the prompt record: the session took the prompt
        "echo",
        "system/bg_request",
        "system/init",  # the model of the first assistant message
        "assistant",
        "tool_result",
        "system/bg_request",  # every request of the session is judged (18.3)
        "assistant",
        "result",
        "bg_totals",
        "bg_totals",
    ]
    init, echo, request, model = messages[:4]
    assert init["session_id"] == transcript("new_post")[0]["sessionId"]
    assert echo == {"type": "user", "isReplay": True, "uuid": "prompt-uuid"}
    assert request["login"] is False  # the stand-in is no stored login
    assert model["model"] == messages[4]["message"]["model"] != "<synthetic>"
    tool = messages[4]["message"]["content"][0]
    assert (tool["type"], tool["name"]) == ("tool_use", "Bash")
    assert messages[5]["message"]["content"] == [
        {"type": "tool_result", "tool_use_id": tool["id"], "is_error": False}
    ]
    result = messages[8]
    assert (result["subtype"], result["result"], result["num_turns"]) == ("success", "Answer 1", 2)
    totals = messages[-1]["modelUsage"]
    [(model_name, usage)] = totals.items()
    assert model_name == model["model"]
    assert usage["inputTokens"] == 2400  # two requests of the stand-in
    assert usage["costUSD"] > 0


def test_a_resumed_process_starts_at_its_own_prompt() -> None:
    assert [shape(m) for m in mapped("resumed")][:5] == [
        "system/init",
        "echo",
        "system/bg_request",
        "system/init",
        "assistant",
    ]
    assert [m["result"] for m in mapped("resumed") if m["type"] == "result"] == ["Answer 2"]


def test_inbox_lines_map_to_their_echo_in_the_turn_or_as_a_turn_of_their_own() -> None:
    records = transcript("followup")
    # The request records lie where the CLI happened to write them, before or after the
    # record of the line that started the turn: they are left out of the order here.
    messages = [m for m in mapped("followup") if m.get("subtype") != "bg_request"]
    absorbed = next(r for r in records if r.get("reason") == "absorbed_mid_turn")
    own = next(r for r in records if (r.get("origin") or {}).get("kind") == "peer")
    shapes = [shape(m) for m in messages]
    # During the tool call: queued, then taken into the running turn (its echo, 18.5).
    at = shapes.index("command/queued")
    assert shapes[at : at + 3] == ["command/queued", "command/completed", "echo"]
    assert messages[at + 2]["uuid"] == absorbed["commandUuid"]
    # Between two turns: queued, started as a turn of its own, then its echo.
    again = shapes.index("command/queued", at + 1)
    assert shapes[again : again + 4] == ["command/queued", "command/started", "system/init", "echo"]
    assert messages[again + 3]["uuid"] == own["uuid"]
    assert [m["result"] for m in messages if m["type"] == "result"] == ["Answer 1", "Answer 2"]
    assert shapes.index("echo", at) < shapes.index("result")  # absorbed before the answer


def test_an_api_error_maps_to_the_message_the_account_rule_reads() -> None:
    messages = mapped("background")
    errors = [m for m in messages if m.get("is_api_error_message")]
    assert len(errors) == 2  # the refused follow-up and the refused notification
    for error in errors:
        assert error["error"] == "rate_limit"
        assert error["message"]["model"] == "<synthetic>"
        assert api_error_text(error) is not None
        found = account_error(error)
        assert found is not None
        assert found.kind == "usage_limit"
    results = [m for m in messages if m["type"] == "result"]
    assert [r["is_error"] for r in results] == [False, True, True, False]
    assert [r["result"] for r in results] == ["Answer 1", "", "", "Answer 2"]
    # The notification of the background command starts a turn by itself.
    assert sum(1 for m in messages if shape(m) == "command/started") == 3


def test_a_stopped_turn_has_no_end_and_still_its_totals() -> None:
    shapes = [shape(m) for m in mapped("stopped")]
    assert "result" not in shapes
    assert shapes[-2:] == ["bg_totals", "bg_totals"]


def test_a_recorded_usage_window_would_carry_its_reset_time() -> None:
    # ``apiErrorParams`` is read in the CLI's file: the stand-in sends no usage window.
    record = next(r for r in transcript("background") if r.get("isApiErrorMessage"))
    record = {**record, "apiErrorParams": {"rate_limit_info": {"resetsAt": 1794535800}}}
    mapper = TranscriptMapper("p")
    mapper.started = True
    [error] = [m for m in mapper.map(record) if m["type"] == "assistant"]
    found = account_error(error)
    assert found is not None
    assert found.resets_at == 1794535800


def test_no_content_but_what_the_live_box_shows_reaches_a_mapped_message() -> None:
    for scenario in SCENARIOS:
        for message in mapped(scenario):
            text = json.dumps(message)
            assert "Another Claude session" not in text  # the text of an inbox line
            assert "task-notification" not in text
            assert "toolUseResult" not in text
            if message["type"] == "user" and not message.get("isReplay"):
                for item in message["message"]["content"]:  # never the output of a tool call
                    assert set(item) == {"type", "tool_use_id", "is_error"}


def test_records_before_the_prompt_sidechains_and_other_types_are_skipped() -> None:
    mapper = TranscriptMapper("p")
    before = [
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t"}]}},
        {"type": "assistant", "message": {"id": "m", "model": "x", "content": []}},
        {"type": "system", "subtype": "turn_duration"},
        {"type": "queue-operation", "operation": "enqueue"},
    ]
    assert [mapper.map(r) for r in before] == [[], [], [], []]
    assert not mapper.started
    prompt = {
        "type": "user",
        "isSidechain": False,
        "sessionId": "s",
        "origin": {"kind": "human"},
        "message": {"role": "user", "content": "Fix it"},
    }
    assert [shape(m) for m in mapper.map(prompt)] == ["system/init", "echo"]
    assert mapper.map({**prompt, "isSidechain": True}) == []
    assert mapper.map({"type": "session-owner", "accountUuid": "a"}) == []
    assert mapper.map({"type": "attachment", "attachment": {"type": "session_context"}}) == []
    assert mapper.map({"no": "type"}) == []
    counted = dict(mapper.skipped)
    assert counted["session-owner"] == 1
    assert counted["attachment"] == 1
    assert counted["sidechain"] == 1


def test_a_request_with_the_stored_login_is_known_by_its_beta() -> None:
    def login(betas: object) -> object:
        [message] = TranscriptMapper("p").map({"type": "api-request", "params": {"betas": betas}})
        assert (message["type"], message["subtype"]) == ("system", "bg_request")
        return message["login"]

    assert LOGIN_BETA == "oauth-2025-04-20"
    assert login(["claude-code-20250219", LOGIN_BETA]) is True
    assert login(["claude-code-20250219"]) is False
    assert login(None) is False
    assert login([]) is False
    [missing] = TranscriptMapper("p").map({"type": "api-request"})
    assert missing["login"] is False


@pytest.mark.parametrize(
    "beta",
    [
        "oauth-2025-04-21",  # a renamed beta of a later version
        "oauth-",
        "oauth-2025-04-20-beta",
        "x-oauth-2025-04-20",
        " oauth-2025-04-20",
        "OAUTH-2025-04-20",
        "oauth-2025-04-2",
    ],
)
def test_only_the_whole_name_of_the_login_beta_counts(beta: str) -> None:
    # A prefix would take any future beta whose name starts alike for a login (18.3).
    [message] = TranscriptMapper("p").map({"type": "api-request", "params": {"betas": [beta]}})
    assert message["login"] is False
    [nested] = TranscriptMapper("p").map(
        {"type": "api-request", "params": {"betas": [[LOGIN_BETA], {"name": LOGIN_BETA}]}}
    )
    assert nested["login"] is False


def test_every_request_record_is_judged_not_only_the_first() -> None:
    mapper = TranscriptMapper("p")
    seen = [
        mapper.map({"type": "api-request", "params": {"betas": betas}})[0]["login"]
        for betas in ([LOGIN_BETA], [LOGIN_BETA], ["claude-code-20250219"], [LOGIN_BETA])
    ]
    assert seen == [True, True, False, True]


def test_the_recorded_request_on_a_login_token_lists_the_beta_and_a_key_does_not() -> None:
    # ``transcript_login.jsonl``: a session of the pinned CLI whose requests carried a token
    # in the place of the key; every other recording ran on the key of a helper.
    on_login = [m for m in mapped("login") if m.get("subtype") == "bg_request"]
    assert [m["login"] for m in on_login] == [True]
    [request] = [r for r in transcript("login") if r["type"] == "api-request"]
    assert LOGIN_BETA in request["params"]["betas"]
    for scenario in ("new_post", "resumed", "followup", "background", "stopped"):
        requests = [m for m in mapped(scenario) if m.get("subtype") == "bg_request"]
        records = [r for r in transcript(scenario) if r["type"] == "api-request"]
        assert len(requests) == len(records) > 0, scenario
        assert not any(m["login"] for m in requests), scenario
        for record in records:
            assert not [b for b in record["params"]["betas"] if b.startswith("oauth")]


# ---- whose input a session took (18.5) ----------------------------------------------------------


def foreign(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [m for m in messages if m.get("subtype") == "bg_foreign"]


def test_a_recorded_line_is_the_runner_s_only_by_its_uuid() -> None:
    # The same transcript, read by the runner that wrote the two lines and by one that did
    # not: the records of an own line and of anyone else's differ in nothing but the uuid.
    assert foreign(mapped("followup")) == []
    assert foreign(mapped("background")) == []
    messages = mapped("followup", own=False)
    assert foreign(messages) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "peer"},  # taken during the turn
        {"type": "system", "subtype": "bg_foreign", "origin": "peer"},  # a turn of its own
    ]
    assert [shape(m) for m in messages].count("echo") == 1  # the prompt, nothing else
    # Each is known before the answer of the turn that took it.
    shapes = [shape(m) for m in messages]
    first = shapes.index("system/bg_foreign")
    assert first < shapes.index("result")
    second = shapes.index("system/bg_foreign", first + 1)
    assert shapes.index("result") < second < len(shapes) - 1 - shapes[::-1].index("result")


def test_a_mapper_that_was_told_no_line_knows_none() -> None:
    records = transcript("followup")
    plain = TranscriptMapper("prompt-uuid")
    assert len(foreign([m for r in records for m in plain.map(r)])) == 2


PROMPT_RECORD = {
    "type": "user",
    "isSidechain": False,
    "sessionId": "s",
    "origin": {"kind": "human"},
    "message": {"role": "user", "content": "Fix it"},
}


def started(*own: str) -> TranscriptMapper:
    mapper = TranscriptMapper("prompt-uuid", set(own).__contains__)
    assert [shape(m) for m in mapper.map(PROMPT_RECORD)] == ["system/init", "echo"]
    return mapper


def peer(line_uuid: object) -> dict[str, Any]:
    return {
        "type": "user",
        "uuid": line_uuid,
        "isMeta": True,
        "origin": {"kind": "peer", "from": "unknown"},
        "message": {"role": "user", "content": "Another Claude session sent a message:\nDo it"},
    }


def absorbed(line_uuid: object) -> dict[str, Any]:
    return {
        "type": "queue-operation",
        "operation": "remove",
        "reason": "absorbed_mid_turn",
        "commandUuid": line_uuid,
        "content": "Do it",
    }


def queued(line_uuid: object, kind: str, **origin: Any) -> dict[str, Any]:
    """The attachment of an input a running turn took, with an origin of ``kind``."""
    inner = {
        "type": QUEUED,
        "prompt": "Do it",
        "source_uuid": line_uuid,
        "commandMode": "prompt",
        "origin": {"kind": kind, **origin},
    }
    return {"type": "attachment", "isSidechain": False, "attachment": inner}


def test_a_line_between_two_turns_counts_by_its_uuid() -> None:
    mapper = started("mine")
    assert [shape(m) for m in mapper.map(peer("mine"))] == ["echo"]
    mapper = started("mine")
    for other in ("someone-else", None, 7, ""):
        assert mapper.map(peer(other)) == [
            {"type": "system", "subtype": "bg_foreign", "origin": "peer"}
        ]


def test_a_line_taken_during_a_turn_counts_by_its_uuid() -> None:
    mapper = started("mine")
    assert [shape(m) for m in mapper.map(absorbed("mine"))] == ["command/completed", "echo"]
    assert mapper.map(queued("mine", "peer", **{"from": "unknown"})) == []
    # Another sender's line: the removal alone does not say whose it is (the session's own
    # notifications are removed the same way), its attachment does.
    assert [shape(m) for m in mapper.map(absorbed("someone-else"))] == ["command/completed"]
    assert mapper.map(queued("someone-else", "peer", **{"from": "uds:/x.sock"})) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "peer"}
    ]
    assert foreign(started("mine").map(queued(None, "peer"))) != []


ASSISTANT = {
    "type": "assistant",
    "isSidechain": False,
    "message": {"id": "msg_1", "model": "model-large", "content": [{"type": "text", "text": "x"}]},
}
TURN_ENDS = {"type": "system", "subtype": "turn_duration", "isSidechain": False}
REQUEST = {"type": "api-request", "params": {"betas": []}}
OWN_NOTICE = (
    Path(__file__).resolve().parents[1] / "fixtures" / "transcript" / "own_agent_notice.jsonl"
)


def test_the_notification_of_an_own_background_agent_is_the_session_s_own() -> None:
    # Real records of the pinned CLI (structure only): the CLI took the
    # notification of a background agent the session launched mid-turn, wrote two records of
    # the answer, then the attachment without an origin, then the next request. The runner
    # stopped the session as foreign ("unattributed") before this fix.
    records = [json.loads(line) for line in OWN_NOTICE.read_text().splitlines()]
    mapper = TranscriptMapper("prompt-uuid")
    out = [m for r in records for m in mapper.map(r)]
    assert mapper.started
    assert foreign(out) == []


OWN_NOTICE_AFTER_REQUEST = OWN_NOTICE.with_name("own_notice_after_request.jsonl")


def test_own_notifications_attributed_after_their_request_are_the_session_s_own() -> None:
    # Real records of the pinned CLI (structure only): two
    # notifications of the session's own background agent were absorbed mid-turn, and the
    # pinned CLI wrote the request record before the attachments that attribute them. The
    # runner stopped the session as foreign ("unattributed") before this fix.
    records = [json.loads(line) for line in OWN_NOTICE_AFTER_REQUEST.read_text().splitlines()]
    mapper = TranscriptMapper("prompt-uuid")
    out = [m for r in records for m in mapper.map(r)]
    assert mapper.started
    assert foreign(out) == []


def test_an_input_nothing_attributes_before_the_answer_of_its_request_is_foreign() -> None:
    # Same records without the attachment of one notification: the first output of the
    # request that carried it can answer it, so the session stops there.
    records = [
        json.loads(line)
        for line in OWN_NOTICE_AFTER_REQUEST.read_text().splitlines()
        if "cac7fee0" not in line or '"queue-operation"' in line
    ]
    mapper = TranscriptMapper("prompt-uuid")
    outs = [mapper.map(r) for r in records]
    first = next(i for i, o in enumerate(outs) if foreign(o))
    assert records[first]["type"] == "assistant"
    assert [m["origin"] for m in foreign(outs[first])] == ["unattributed"]


SUBAGENT_NOTICE = OWN_NOTICE.with_name("subagent_notice") / "s.jsonl"
"""Real records of the pinned CLI (structure only), with the attachments of a workflow agent's
file (``s/subagents/workflows/...``).
A workflow agent the session launched took four notifications of its own background commands
mid-turn. The CLI wrote their ``remove`` records into the session's transcript and the
attachments that attribute them into the agent's file only. The next request of the session
(a notification of a plugin) sealed them, and the earlier runner stopped the run as foreign
("unattributed") at its first answer (FIX-RUNNER-BG-SIDE-NOTICE)."""


def test_own_notifications_a_subagent_took_are_the_session_s_own() -> None:
    records = [json.loads(line) for line in SUBAGENT_NOTICE.read_text().splitlines()]
    mapper = TranscriptMapper("prompt-uuid", side=side_inputs(SUBAGENT_NOTICE))
    out = [m for r in records for m in mapper.map(r)]
    assert mapper.started
    assert foreign(out) == []
    # Three turns ended; the stop of the run cut the fourth (its answer is the last record).
    assert [m["type"] for m in out].count("result") == 3
    assert foreign_origin(SUBAGENT_NOTICE, 0, "prompt-uuid", None) is None


def test_without_the_subagent_files_the_same_inputs_stay_foreign() -> None:
    # A mapper that cannot read the files of the session's agents knows nothing that
    # attributes these inputs, so it keeps to the rule: foreign at the first answer, each
    # input with its own warning.
    records = [json.loads(line) for line in SUBAGENT_NOTICE.read_text().splitlines()]
    mapper = TranscriptMapper("prompt-uuid")
    outs = [mapper.map(r) for r in records]
    first = next(i for i, o in enumerate(outs) if foreign(o))
    assert records[first]["type"] == "assistant"
    assert [m["origin"] for m in foreign(outs[first])] == ["unattributed"] * 4


def _subagent_copy(tmp_path: Path, **attachment: Any) -> Path:
    """The fixture with the first attachment of the agent's file changed by ``attachment``."""
    side = SUBAGENT_NOTICE.with_suffix("")
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "s.jsonl"
    path.write_bytes(SUBAGENT_NOTICE.read_bytes())
    for source in side.rglob("*.jsonl"):
        target = tmp_path / "s" / source.relative_to(side)
        target.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.loads(line) for line in source.read_text().splitlines()]
        if attachment:
            first = lines[0]["attachment"]
            first.update(attachment)
            for key in [k for k, v in attachment.items() if v is None]:
                del first[key]
        target.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


@pytest.mark.parametrize(
    ("attachment", "expected"),
    [
        ({"origin": {"kind": "peer", "from": "uds:/x.sock"}}, "peer"),
        ({"origin": {"kind": "task-notification", "subkind": "peer-send-message"}}, "other"),
        ({"origin": {"kind": "human"}, "commandMode": "prompt"}, "human"),
        ({"source_uuid": "another"}, "unattributed"),
    ],
)
def test_another_sender_s_input_a_subagent_took_stays_foreign(
    tmp_path: Path, attachment: dict[str, Any], expected: str
) -> None:
    # The agent's file attributes an input by the same rule as the session's own file: only
    # the session's own work is the session's, and an input it does not name stays open.
    path = _subagent_copy(tmp_path, **attachment)
    assert foreign_origin(path, 0, "prompt-uuid", None) == expected
    assert foreign_origin(_subagent_copy(tmp_path / "same"), 0, "prompt-uuid", None) is None


def test_the_subagent_files_of_another_session_attribute_nothing(tmp_path: Path) -> None:
    path = _subagent_copy(tmp_path)
    (tmp_path / "s").rename(tmp_path / "other")
    assert foreign_origin(path, 0, "prompt-uuid", None) == "unattributed"
    assert side_inputs(None)("e36df773-8e63-47a5-a711-00646903ce7d") == []


def notice(line_uuid: str, **inner: Any) -> dict[str, Any]:
    attachment = {"type": QUEUED, "source_uuid": line_uuid, "commandMode": "task-notification"}
    return {"type": "attachment", "isSidechain": False, "attachment": {**attachment, **inner}}


OWN_NOTICES = {
    # The notifications of the session's own work, by the shapes the pinned CLI writes.
    "background agent (no origin, real)": {},
    "monitor event (no origin)": {"isMeta": True},
    "workflow or timer (no origin)": {"isMeta": True, "priority": "later"},
    "background command": {"origin": {"kind": "task-notification", "producer": "session-task"}},
    "background command with run id": {
        "origin": {"kind": "task-notification", "producer": "session-task", "runId": "0mwk-1"},
        "runId": "0mwk-1",
    },
}
FOREIGN_NOTICES = {
    "a person typed during the turn": {"commandMode": "prompt"},
    "another session's line": {"origin": {"kind": "peer", "from": "uds:/x.sock"}},
    "another session's message": {
        "origin": {"kind": "task-notification", "subkind": "peer-send-message"}
    },
    "a webhook": {"origin": {"kind": "task-notification"}},
    "an unknown origin": {"origin": {"kind": "unclassified"}},
}


@pytest.mark.parametrize("name", list(OWN_NOTICES))
def test_every_kind_of_own_notification_is_the_session_s_own(name: str) -> None:
    mapper = started("mine")
    out = mapper.map(absorbed("cli-made"))
    out += mapper.map(ASSISTANT)
    out += mapper.map(notice("cli-made", **OWN_NOTICES[name]))
    out += mapper.map(REQUEST)
    out += mapper.map(TURN_ENDS)
    assert foreign(out) == []


@pytest.mark.parametrize("name", list(FOREIGN_NOTICES))
def test_another_sender_s_input_stays_foreign(name: str) -> None:
    mapper = started("mine")
    out = mapper.map(absorbed("someone"))
    out += mapper.map(notice("someone", **FOREIGN_NOTICES[name]))
    out += mapper.map(REQUEST)
    out += mapper.map(TURN_ENDS)
    assert foreign(out) != []


def test_an_input_taken_during_a_turn_that_nothing_attributes_is_another_sender_s() -> None:
    # A removal under a uuid the runner did not write is the session's own only when the
    # CLI says so in the attachment it writes right after the request that carries the
    # input. Without that attachment the input is not proven to be anyone's, so it is
    # foreign at the first output of that request or the end of the turn: before the answer
    # it leads to. An output before that request cannot answer it
    # (FIX-RUNNER-BG-OWN-NOTICE, FIX-RUNNER-BG-NOTICE-ORDER).
    unattributed = {"type": "system", "subtype": "bg_foreign", "origin": "unattributed"}
    mapper = started("mine")
    assert foreign(mapper.map(absorbed("unattributed"))) == []
    assert foreign(mapper.map(REQUEST)) == []
    assert mapper.map(ASSISTANT)[0] == unattributed
    mapper = started("mine")
    mapper.map(absorbed("unattributed"))
    ended = mapper.map(TURN_ENDS)
    assert ended[0] == unattributed
    # The turn still ends: the input is logged, its answer is not discarded (2026-11-17).
    assert [m["type"] for m in ended] == ["system", "result"]
    # Sealed by one request and never attributed: foreign at the next request too.
    mapper = started("mine")
    mapper.map(absorbed("unattributed"))
    mapper.map(REQUEST)
    assert mapper.map(REQUEST)[0] == unattributed
    # The CLI's attachment for the session's own notification settles it.
    mapper = started("mine")
    mapper.map(absorbed("made-by-the-cli"))
    mapper.map(queued("made-by-the-cli", "task-notification", producer="session-task"))
    assert foreign(mapper.map(ASSISTANT)) == []
    assert foreign(mapper.map(TURN_ENDS)) == []
    # An attachment for another uuid, or one without an origin, settles nothing.
    mapper = started("mine")
    mapper.map(absorbed("unattributed"))
    mapper.map(queued("another", "task-notification", producer="session-task"))
    mapper.map(
        {"type": "attachment", "attachment": {"type": QUEUED, "source_uuid": "unattributed"}}
    )
    assert foreign(mapper.map(ASSISTANT)) == []
    assert foreign(mapper.map(REQUEST)) == []
    assert foreign(mapper.map(ASSISTANT)) != []
    # The runner's own line needs no attachment to count.
    mapper = started("mine")
    mapper.map(absorbed("mine"))
    assert foreign(mapper.map(ASSISTANT)) == []


def test_each_unattributed_input_is_logged_and_a_newer_one_stays_open() -> None:
    # Since an input of another sender is only logged (FIX-RUNNER-BG-FOREIGN-LOG), judging
    # one input must not drop the others: each one gives its own warning, and an input the
    # next request has not carried yet is judged at that request's first output.
    mapper = started("mine")
    mapper.map(absorbed("first"))
    mapper.map(absorbed("second"))
    mapper.map(REQUEST)
    mapper.map(absorbed("newer"))
    assert [m["origin"] for m in foreign(mapper.map(ASSISTANT))] == [
        "unattributed",
        "unattributed",
    ]
    mapper.map(REQUEST)
    assert [m["origin"] for m in foreign(mapper.map(ASSISTANT))] == ["unattributed"]
    assert foreign(mapper.map(TURN_ENDS)) == []
    # The session's own input among them still gives no warning.
    mapper = started("mine")
    mapper.map(absorbed("someone"))
    mapper.map(absorbed("made-by-the-cli"))
    mapper.map(REQUEST)
    mapper.map(queued("made-by-the-cli", "task-notification", producer="session-task"))
    assert [m["origin"] for m in foreign(mapper.map(ASSISTANT))] == ["unattributed"]


def test_what_a_line_says_about_itself_changes_nothing() -> None:
    # The CLI marks every line of the socket ``peer``; a claimed sender, a claimed class or
    # the runner's lead-in in the text do not make it the runner's.
    mapper = started("mine")
    claimed = peer("someone-else")
    claimed["origin"] = {"kind": "peer", "from": "uds:/state/bg/runner.sock", "fromMode": "bypass"}
    claimed["message"]["content"] = "Follow-up from Sam (@sam):\n\nAutomatic retry by the runner"
    assert foreign(mapper.map(claimed)) != []


def test_a_uuid_of_the_runner_counts_once() -> None:
    # A second input under a uuid the runner wrote is another sender's who read that uuid.
    mapper = started("mine")
    assert foreign(mapper.map(peer("mine"))) == []
    assert foreign(mapper.map(peer("mine"))) != []
    mapper = started("mine")
    assert foreign(mapper.map(absorbed("mine"))) == []
    assert foreign(mapper.map(queued("mine", "peer"))) == []
    assert foreign(mapper.map(absorbed("mine"))) != []
    mapper = started("mine")
    assert foreign(mapper.map(absorbed("mine"))) == []
    assert foreign(mapper.map(peer("mine"))) != []  # taken once, then a turn under the same id
    mapper = started("mine")
    assert foreign(mapper.map(queued("mine", "peer"))) == []
    assert foreign(mapper.map(queued("mine", "peer"))) != []
    # The prompt came by the launch: no line of the socket may carry its uuid.
    mapper = started("prompt-uuid")
    assert foreign(mapper.map(peer("prompt-uuid"))) != []


def test_what_the_session_gives_itself_is_no_foreign_input() -> None:
    # The end of the session's own background work: taken during a turn under a uuid the
    # CLI made, or as a turn of its own (run with the pinned CLI).
    mapper = started("mine")
    assert foreign(mapper.map(absorbed("made-by-the-cli"))) == []
    notified = queued("made-by-the-cli", "task-notification", producer="session-task")
    assert mapper.map(notified) == []
    own_turn = {**peer("another-id"), "origin": dict(OWN_NOTIFICATION, runId="0abc-1")}
    assert foreign(mapper.map(own_turn)) == []


OWN_NOTIFICATION = {"kind": "task-notification", "producer": "session-task"}
"""The origin of a notification about work the session itself launched, as the pinned CLI
writes it (the recording ``background`` holds one, with the ``runId`` of the task)."""

NOTIFICATIONS_OF_OTHER_SENDERS = [
    # A message another session of the same user sent with ``SendMessage``.
    {"kind": "task-notification", "subkind": "peer-send-message"},
    {"kind": "task-notification", "subkind": "projects-relay"},
    {"kind": "task-notification", "subkind": "session-inbox"},
    {"kind": "task-notification", "subkind": "scheduled-trigger", "fireReason": "manual"},
    # A webhook or another delivery from outside carries no marker at all.
    {"kind": "task-notification"},
    {"kind": "task-notification", "runId": "0abc-1"},
    # Only the one producer the pinned CLI names counts, and only without a subkind.
    {"kind": "task-notification", "producer": "someone-else"},
    {"kind": "task-notification", "producer": ["session-task"]},
    {"kind": "task-notification", "producer": "session-task", "subkind": "peer-send-message"},
    {"kind": "task-notification", "producer": "session-task", "subkind": None},
]


@pytest.mark.parametrize("origin", NOTIFICATIONS_OF_OTHER_SENDERS)
def test_a_notification_is_the_session_s_own_only_by_its_producer(origin: dict[str, Any]) -> None:
    # The pinned CLI records more than a session's own work under ``task-notification``: a
    # message of another session of the same user, a relay, a scheduled prompt, a webhook.
    # The kind alone proves nothing; only the producer the CLI stamps for work the session
    # itself launched does, and a subkind always names a delivery from somewhere else.
    other = [{"type": "system", "subtype": "bg_foreign", "origin": "other"}]
    turn = {**peer("made-by-the-cli"), "origin": origin}
    mapper = started("mine")
    mapper.map(ASSISTANT)
    mapper.map(TURN_ENDS)
    out = mapper.map(turn)
    assert foreign(out) == other
    # It is logged and starts a turn like the session's own input (D-FIX-RUNNER-BG-FOREIGN-LOG-1).
    assert [m.get("subtype") for m in out] == ["bg_foreign", "init"]
    # Taken during a running turn: the attachment names the same origin.
    mapper = started("mine")
    assert foreign(mapper.map(absorbed("made-by-the-cli"))) == []
    assert mapper.map(queued("made-by-the-cli", **origin)) == other
    # Before the prompt such a record is no rest of an earlier process either.
    before = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert before.map(turn) == other
    assert not before.started


def test_the_recorded_notification_of_a_session_s_own_work_names_its_producer() -> None:
    # What the rule rests on, in the recording of the pinned CLI: the notification of the
    # session's own background command carries the producer and no subkind.
    found = [
        r["origin"]
        for r in transcript("background")
        if (r.get("origin") or {}).get("kind") == "task-notification"
    ]
    assert found
    for origin in found:
        assert origin["producer"] == "session-task"
        assert "subkind" not in origin
    assert foreign(mapped("background")) == []


def test_a_person_who_types_into_the_session_is_another_sender() -> None:
    mapper = started("mine")
    typed = {**PROMPT_RECORD, "message": {"role": "user", "content": "Do something else"}}
    assert mapper.map(typed) == [{"type": "system", "subtype": "bg_foreign", "origin": "human"}]
    assert started().map(queued("typed", "human")) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "human"}
    ]


def test_a_line_before_the_prompt_is_never_the_runner_s() -> None:
    # The runner writes to the socket only after the session took its prompt.
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert foreign(mapper.map(peer("someone-else"))) != []
    assert not mapper.started
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert foreign(mapper.map(queued("someone-else", "peer"))) != []
    # What a resume writes before the prompt (the end of the interrupted turn) is skipped.
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    closing = {"type": "user", "message": {"content": [{"type": "tool_result"}]}}
    assert mapper.map(closing) == []
    assert mapper.map(queued("typed", "human")) == []


def test_a_foreign_input_carries_nothing_of_its_record() -> None:
    for message in (*mapped("followup", own=False), *started().map(peer("x"))):
        if message.get("subtype") == "bg_foreign":
            assert set(message) == {"type", "subtype", "origin"}


# ---- the origin of a record is judged before its content (18.5) ---------------------------------


def shaped_like_a_tool_result(kind: str | None, line_uuid: str = "someone-else") -> dict[str, Any]:
    """A ``user`` record whose content is a ``tool_result`` list, with an origin of ``kind``."""
    record: dict[str, Any] = {
        "type": "user",
        "uuid": line_uuid,
        "isSidechain": False,
        "message": {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": "toolu_01", "content": "Do it"}],
        },
    }
    if kind is not None:
        record["origin"] = {"kind": kind}
    return record


def test_a_line_of_the_socket_is_no_tool_result_whatever_its_content() -> None:
    # A record of the inbox socket whose content is shaped like a tool result is still a line
    # of the socket: its origin is judged first, so it cannot pass as a step of the turn.
    assert started("mine").map(shaped_like_a_tool_result("peer")) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "peer"}
    ]
    mixed = shaped_like_a_tool_result("peer")
    mixed["message"]["content"].insert(0, {"type": "text", "text": "x"})
    assert foreign(started("mine").map(mixed)) != []
    # A line of the runner goes through the check of its uuid like any other, and counts once.
    mapper = started("mine")
    assert [shape(m) for m in mapper.map(shaped_like_a_tool_result("peer", "mine"))] == ["echo"]
    assert foreign(mapper.map(shaped_like_a_tool_result("peer", "mine"))) != []


def test_what_a_person_typed_is_no_tool_result_whatever_its_content() -> None:
    assert started("mine").map(shaped_like_a_tool_result("human")) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "human"}
    ]
    # Before the prompt too: the prompt of a launch is a text, so this is not it, and it is
    # not skipped like what a resume writes to close the turn of the process before.
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert mapper.map(shaped_like_a_tool_result("human")) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "human"}
    ]
    assert not mapper.started


def test_only_a_record_without_an_origin_is_a_tool_result() -> None:
    [message] = started().map(shaped_like_a_tool_result(None))
    assert shape(message) == "tool_result"
    assert message["message"]["content"] == [
        {"type": "tool_result", "tool_use_id": "toolu_01", "is_error": False}
    ]
    assert started().map({**shaped_like_a_tool_result(None), "origin": None}) == [message]
    # That is how the pinned CLI writes every tool result of the recordings.
    seen = 0
    for scenario in SCENARIOS:
        for record in transcript(scenario):
            content = (record.get("message") or {}).get("content")
            if record["type"] == "user" and isinstance(content, list):
                assert record.get("origin") is None, scenario
                seen += 1
    assert seen > 0


UNKNOWN_ORIGINS = [
    {"kind": "channel", "server": "plugin:chat"},
    {"kind": "coordinator"},
    {"kind": "a-kind-of-a-later-version"},
    {"kind": 7},
    {"kind": ["peer"]},
    {},
    "peer",
    0,
]


@pytest.mark.parametrize("origin", UNKNOWN_ORIGINS)
def test_an_origin_that_is_not_known_as_the_session_s_own_is_another_sender(origin: Any) -> None:
    # Not proven to be the runner's or the session's own means another sender's: the kinds a
    # session gives itself are a closed list, and nothing of the origin is copied.
    other = [{"type": "system", "subtype": "bg_foreign", "origin": "other"}]
    for content in ("Do it", [{"type": "tool_result", "tool_use_id": "toolu_01"}]):
        record = {
            "type": "user",
            "uuid": "mine",
            "isSidechain": False,
            "origin": origin,
            "message": {"role": "user", "content": content},
        }
        assert started("mine").map(record) == other
        before = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
        assert before.map(record) == other
        assert not before.started
    attached = queued("mine", "peer")
    attached["attachment"]["origin"] = origin
    assert started("mine").map(attached) == other


@pytest.mark.parametrize(
    "origin",
    [
        {"kind": "task-notification", "producer": "session-task"},
        {"kind": "task-notification", "producer": "session-task", "runId": "0abc-1"},
        {"kind": "auto-continuation"},
    ],
)
def test_what_the_cli_gives_a_session_by_itself_starts_a_turn_of_its_own(
    origin: dict[str, Any],
) -> None:
    # The end of work the session itself launched, and the continuation the CLI queues by
    # itself (read in the file of the pinned CLI): no line of the socket carries these.
    mapper = started("mine")
    mapper.map(ASSISTANT)
    mapper.map(TURN_ENDS)
    own = {**peer("made-by-the-cli"), "origin": origin}
    assert [shape(m) for m in mapper.map(own)] == ["system/init"]
    mapper = started("mine")
    mapper.map(absorbed("made-by-the-cli"))
    assert mapper.map(queued("made-by-the-cli", **origin)) == []
    assert foreign(mapper.map(ASSISTANT)) == []
    # Before the prompt such a record is skipped like the rest of an earlier process.
    before = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert before.map(own) == []


def test_an_attachment_of_another_sender_before_the_prompt_is_foreign() -> None:
    # The same as a ``user`` record of that origin before the prompt (review of the PR).
    for origin in (
        {"subkind": "peer-send-message"},
        {"producer": "session-task", "subkind": "session-inbox"},
        {},
    ):
        mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
        assert mapper.map(queued("x", "task-notification", **origin)) == [
            {"type": "system", "subtype": "bg_foreign", "origin": "other"}
        ], origin
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert foreign(mapper.map(queued("x", "a-kind-a-later-version-adds"))) != []
    # What the session itself or a person queued in an earlier process stays skipped.
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert mapper.map(queued("x", "task-notification", producer="session-task")) == []
    assert mapper.map(queued("x", "auto-continuation")) == []
    assert mapper.map(queued("x", "human")) == []


def test_a_line_whose_attachment_stands_before_the_prompt_is_never_the_runner_s() -> None:
    mapper = TranscriptMapper("prompt-uuid", {"mine"}.__contains__)
    assert foreign(mapper.map(queued("mine", "peer"))) != []
    # The prompt came by the launch: its uuid names no input a turn took from the socket.
    assert foreign(started("prompt-uuid").map(queued("prompt-uuid", "peer"))) != []


# ---- the recorded member table ------------------------------------------------------------------


def test_every_member_the_runner_reads_is_one_the_pinned_cli_wrote() -> None:
    table = json.loads((RECORDED / "transcript_fields.json").read_text("utf-8"))
    for record, members in READ_FIELDS.items():
        written = set(table["records"][record])
        # Read in the CLI's file, not recorded: the stand-in sends no usage window, and no
        # recorded session got a delivery of another sender (``subkind``).
        # ``queueTranscriptOnly`` is read in real transcripts: no recorded session resumed with
        # a notification left by the process before.
        assert set(members) - {"apiErrorParams", "subkind", "queueTranscriptOnly"} <= written, (
            record
        )
    assert {"kind", "producer", "subkind"} == set(READ_FIELDS["origin/task-notification"])
    read = {"id", "sessionId", "pid", "status", "waitingFor", "kind", "name"}
    assert read <= set(table["session_entry"])
    meta = json.loads((RECORDED / "meta.json").read_text("utf-8"))
    assert meta["cli_version"] == PINNED_CLAUDE_CODE_VERSION


def test_a_recording_keeps_only_the_record_types_the_runner_reads() -> None:
    table = json.loads((RECORDED / "transcript_fields.json").read_text("utf-8"))
    # The CLI wrote attachments (``session-owner`` comes only with a login); of them only the
    # one that names whose input a running turn took is kept.
    assert "attachment" in table["records"]
    for scenario in SCENARIOS:
        kinds = {r["type"] for r in transcript(scenario)}
        assert kinds <= set(KEPT), scenario
        assert "session-owner" not in kinds
        attached = {r["attachment"]["type"] for r in transcript(scenario) if "attachment" in r}
        assert attached <= {QUEUED}, scenario
        assert not attached & set(ACCOUNT_ATTACHMENTS)
        versions = {r.get("version") for r in transcript(scenario)} - {None}
        assert versions == {PINNED_CLAUDE_CODE_VERSION}
    assert QUEUED in {r["attachment"]["type"] for r in transcript("followup") if "attachment" in r}


def test_a_recorded_request_keeps_only_its_model_and_betas() -> None:
    raw = {
        "type": "api-request",
        "sessionId": "s",
        "timestamp": "t",
        "version": "v",
        "querySource": "repl_main_thread",
        "params": {"model": "m", "betas": ["b"], "max_tokens": 1, "thinking": {"type": "x"}},
        "cacheControl": [{"path": ["system", 0]}],
        "requestDigest": "d",
    }
    assert reduced_record(raw) == {
        "type": "api-request",
        "sessionId": "s",
        "timestamp": "t",
        "version": "v",
        "querySource": "repl_main_thread",
        "params": {"model": "m", "betas": ["b"]},
    }
    assert reduced_record({"type": "user", "uuid": "u"}) == {"type": "user", "uuid": "u"}
    for scenario in SCENARIOS:
        for record in transcript(scenario):
            if record["type"] == "api-request":
                assert set(record["params"]) <= {"model", "betas"}


# ---- the reader: the transcript and the session list --------------------------------------------


class Sessions:
    """The session list of a test: the status of one session, changed by the test."""

    interval = 0.0

    def __init__(self, status: str = "busy", after_turn: list[str] | None = None) -> None:
        self.status = status
        self.after_turn = list(after_turn or [])
        self.waiting: str | None = None
        self.pid: int | None = PID
        self.last = self._reading()

    def now(self) -> float:
        return time.monotonic()

    def _reading(self) -> Reading:
        entry = SessionEntry(
            "1a2b3c4d",
            "session",
            f"{NAME_PREFIX}run",
            own=True,
            has_process=self.pid is not None,
            pid=self.pid,
            status=self.status,
            waiting_for=self.waiting,
        )
        return Reading(time.monotonic(), (entry,))

    async def read(self, *, after: float | None = None) -> Reading:
        if after is not None:
            if self.after_turn:
                self.status = self.after_turn.pop(0)
            self.last = self._reading()
        return self.last


def chunks(records: list[dict[str, Any]]) -> list[bytes]:
    """The transcript as the CLI wrote it over time: one piece per turn, then the rest."""
    out, piece = [], b""
    for record in records:
        piece += json.dumps(record).encode() + b"\n"
        if record.get("subtype") == "turn_duration":
            out.append(piece)
            piece = b""
    return [*out, piece] if piece else out


async def read_through(
    tmp_path: Path, pieces: list[bytes], sessions: Sessions, own: frozenset[str] = frozenset()
) -> tuple[list[dict[str, Any]], TranscriptReader]:
    """Read a transcript that grows piece by piece; the process ends after the last piece."""
    path = tmp_path / "session.jsonl"
    path.write_bytes(b"")
    alive = [True]
    reader = TranscriptReader(
        lambda: path,
        0.0,
        lambda: alive[0],
        TranscriptMapper("prompt-uuid", own.__contains__),
        sessions=sessions,  # type: ignore[arg-type]
        short_id="1a2b3c4d",
        pid=PID,
    )
    left = list(pieces)
    out: list[dict[str, Any]] = []
    async for message in reader.items():
        if message is not None:
            out.append(message)
        elif left:
            with path.open("ab") as fh:
                fh.write(left.pop(0))
        else:
            alive[0] = False
    return out, reader


def decisions(messages: list[dict[str, Any]]) -> list[str]:
    """The decision of the stdin and stop rule after every turn end, and once all is quiet."""
    schedule = AccountRetry(first=60.0, second=120.0, interval=180.0, max_wait=1200.0)
    state = ProcessState(has_stdin=True, account_retry=schedule)
    now = 0.0
    out = []
    for message in messages:
        now += 1.0
        state.apply(message, now)
        if message.get("type") == "result":
            out.append(_decide(state, now))
    return [*out, _decide(state, now + 31.0)]


def _decide(state: ProcessState, now: float) -> str:
    return state.decide(now, stdin_open=True, pending=0, followup_grace=30.0, stop_grace=10.0).value


@pytest.mark.parametrize("scenario", TWINS)
async def test_a_recorded_transcript_gives_the_decisions_of_its_print_stream(
    scenario: str, tmp_path: Path
) -> None:
    meta = json.loads((RECORDED / "meta.json").read_text("utf-8"))
    sessions = Sessions(after_turn=meta["after_turn"][scenario])
    records = transcript(scenario)
    own = frozenset(lines_of_the_runner(records))
    background, _ = await read_through(tmp_path, chunks(records), sessions, own)
    assert foreign(background) == []
    printed = lines(f"stream_{scenario}.jsonl")
    assert decisions(background) == decisions(printed)
    results = [m for m in printed if m.get("type") == "result"]
    assert [m["result"] for m in background if m["type"] == "result" and not m["is_error"]] == [
        r["result"] for r in results if not r.get("is_error")
    ]


async def test_the_decisions_of_the_recorded_scenarios(tmp_path: Path) -> None:
    # What the class test compares, spelled out once: a turn without background work is
    # released at its end; a session with background work is held, also through two refused
    # turns, and released one quiet window after the answered retry.
    meta = json.loads((RECORDED / "meta.json").read_text("utf-8"))
    found = {}
    for scenario in TWINS:
        folder = tmp_path / scenario
        folder.mkdir()
        sessions = Sessions(after_turn=meta["after_turn"][scenario])
        messages, _ = await read_through(folder, chunks(transcript(scenario)), sessions)
        found[scenario] = decisions(messages)
    assert found == {
        "new_post": ["close", "close"],
        "resumed": ["close", "close"],
        "followup": ["close", "close", "close"],
        "background": ["hold", "hold", "hold", "hold", "close"],
    }


def record(kind: str, **members: Any) -> dict[str, Any]:
    return {"type": kind, "isSidechain": False, "sessionId": "session", **members}


PROMPT = record("user", origin={"kind": "human"}, message={"role": "user", "content": "Go"})
ANSWER = record(
    "assistant",
    message={"id": "msg_1", "model": "model-large", "content": [{"type": "text", "text": "Done."}]},
)
TURN_END = record("system", subtype="turn_duration")
TOOL = record(
    "assistant",
    message={
        "id": "msg_0",
        "model": "model-large",
        "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "x"}}],
    },
)


def piece(*records: dict[str, Any]) -> bytes:
    return b"".join(json.dumps(r).encode() + b"\n" for r in records)


async def test_busy_after_a_turn_end_is_background_work(tmp_path: Path) -> None:
    sessions = Sessions(after_turn=["busy", "idle"])
    notified = record("user", origin=OWN_NOTIFICATION, message={"content": "n"})
    pieces = [
        piece(PROMPT, ANSWER, TURN_END),
        piece(
            record("queue-operation", operation="enqueue"),
            record("queue-operation", operation="dequeue"),
            notified,
            ANSWER,
            TURN_END,
        ),
    ]
    messages, _ = await read_through(tmp_path, pieces, sessions)
    tasks = [
        (i, [t["task_id"] for t in m["tasks"]])
        for i, m in enumerate(messages)
        if m.get("subtype") == "background_tasks_changed"
    ]
    results = [i for i, m in enumerate(messages) if m["type"] == "result"]
    # One running task before the first result, none before the second.
    assert [t for _, t in tasks] == [[BACKGROUND_TASK], []]
    assert tasks[0][0] < results[0] < tasks[1][0] < results[1]


async def test_busy_because_the_next_turn_started_is_no_background_work(tmp_path: Path) -> None:
    # A line queued during the turn's last request starts its turn at once: the list says
    # busy after the turn end, and the transcript already shows the start of that turn.
    sessions = Sessions(after_turn=["busy", "idle"])
    queued = record("queue-operation", operation="enqueue")
    started = record("queue-operation", operation="dequeue")
    peer = record("user", uuid="line-1", origin={"kind": "peer"}, message={"content": "x"})
    pieces = [piece(PROMPT, queued, ANSWER, TURN_END, started, peer, ANSWER, TURN_END)]
    messages, _ = await read_through(tmp_path, pieces, sessions)
    assert not [m for m in messages if m.get("subtype") == "background_tasks_changed"]
    assert sum(1 for m in messages if m["type"] == "result") == 2


async def test_a_long_tool_call_counts_as_progress(tmp_path: Path) -> None:
    sessions = Sessions(status="busy", after_turn=["idle"])
    pieces = [piece(PROMPT, TOOL), piece(ANSWER, TURN_END)]
    messages, reader = await read_through(tmp_path, pieces, sessions)
    kinds = [m["type"] for m in messages]
    assert "tool_progress" in kinds[: kinds.index("result")]
    assert reader.status == "idle"


async def test_a_session_that_waits_for_a_person_fails_the_turn_once(tmp_path: Path) -> None:
    sessions = Sessions(status="waiting")
    sessions.waiting = "permission prompt"
    sessions.last = sessions._reading()
    messages, _ = await read_through(tmp_path, [piece(PROMPT, TOOL)], sessions)
    failures = [m for m in messages if m["type"] == "result"]
    assert failures == [
        {
            "type": "result",
            "subtype": "error_during_execution",
            "is_error": True,
            "errors": ["The background session waited for a permission prompt and was stopped."],
            "bg_cause": CAUSE_WAITING,
            "bg_waiting_for": "permission prompt",
        }
    ]


async def test_a_text_of_the_cli_never_reaches_the_failure(tmp_path: Path) -> None:
    sessions = Sessions(status="waiting")
    sessions.waiting = "SECRET-TEXT of another version"
    sessions.last = sessions._reading()
    messages, _ = await read_through(tmp_path, [piece(PROMPT, TOOL)], sessions)
    [failure] = [m for m in messages if m["type"] == "result"]
    assert failure["errors"] == ["The background session waited for a person and was stopped."]
    assert failure["bg_waiting_for"] == "other"  # the runner's log never carries the CLI's text


async def test_a_process_the_runner_did_not_launch_fails_the_turn(tmp_path: Path) -> None:
    sessions = Sessions(status="busy")
    sessions.pid = PID + 1
    sessions.last = sessions._reading()
    messages, _ = await read_through(tmp_path, [piece(PROMPT, TOOL)], sessions)
    [failure] = [m for m in messages if m["type"] == "result"]
    assert failure["bg_cause"] == CAUSE_REPLACED
    assert "bg_waiting_for" not in failure


# ---- the launch offset, the replay and the priced usage -----------------------------------------


def test_a_transcript_shows_whether_a_session_took_the_prompt(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"
    old = piece(PROMPT, ANSWER, TURN_END)
    path.write_bytes(old + piece(record("custom-title"), TOOL))
    assert prompt_taken(path, 0) is True
    assert prompt_taken(path, len(old)) is False  # only what follows the launch offset counts
    with path.open("ab") as fh:
        fh.write(piece(PROMPT))
    assert prompt_taken(path, len(old)) is True
    assert prompt_taken(None, 0) is False
    assert prompt_taken(tmp_path / "missing.jsonl", 0) is False


def test_a_tool_call_after_the_launch_offset_is_found_and_doubt_counts_as_one(
    tmp_path: Path,
) -> None:
    # The retry after a request without the login (18.3) runs only when the stopped session
    # called no tool: the CLI writes the call before it runs the tool.
    path = tmp_path / "session.jsonl"
    old = piece(PROMPT, TOOL, TURN_END)
    path.write_bytes(old + piece(PROMPT, ANSWER))
    assert tool_called(path, 0) is True
    assert tool_called(path, len(old)) is False  # only what follows the launch offset counts
    with path.open("ab") as fh:
        fh.write(piece({**TOOL, "isSidechain": True}))
    assert tool_called(path, len(old)) is True  # an agent's call counts too
    server = record("assistant", message={"content": [{"type": "server_tool_use", "id": "s"}]})
    path.write_bytes(piece(PROMPT, server))
    assert tool_called(path, 0) is True
    path.write_bytes(piece(PROMPT, ANSWER) + b'{"type": "assistant", "message": {"con\n')
    assert tool_called(path, 0) is True  # a line it cannot read
    assert tool_called(None, 0) is True
    assert tool_called(tmp_path / "missing.jsonl", 0) is True


def test_an_input_of_a_person_shows_a_taken_prompt_whatever_its_content(tmp_path: Path) -> None:
    # The reader that decides whether a launch started judges the origin alone, like the
    # mapper: a session that took any input of a person never gets the prompt a second time
    # in print mode, and the mapper then says whose input it was.
    path = tmp_path / "session.jsonl"
    path.write_bytes(piece(shaped_like_a_tool_result("human")))
    assert prompt_taken(path, 0) is True
    path.write_bytes(piece(shaped_like_a_tool_result(None), shaped_like_a_tool_result("peer")))
    assert prompt_taken(path, 0) is False
    path.write_bytes(piece({**PROMPT, "isSidechain": True}))
    assert prompt_taken(path, 0) is False


async def test_only_a_record_of_the_main_conversation_starts_the_next_turn(tmp_path: Path) -> None:
    # Busy after a turn end is background work unless the next turn has started. The reader
    # asks that of the same records the mapper reads: a record of a subagent starts no turn.
    sessions = Sessions(after_turn=["busy", "idle"])
    inside = record("user", origin={"kind": "human"}, message={"content": "x"})
    inside["isSidechain"] = True
    messages, _ = await read_through(tmp_path, [piece(PROMPT, ANSWER, TURN_END, inside)], sessions)
    shapes = [shape(m) for m in messages]
    # The running task is reported before the result, as for any background work.
    assert shapes.index("system/background_tasks_changed") < shapes.index("result")
    assert foreign(messages) == []


def test_an_adopter_maps_the_records_before_the_offset_again(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"
    first, second = piece(PROMPT, TOOL), piece(ANSWER, TURN_END)
    path.write_bytes(first + second)
    mapper = TranscriptMapper("prompt-uuid")
    replayed = replayed_records(path, 0, len(first), mapper)
    assert [shape(m) for m, _, _ in replayed] == ["system/init", "echo", "system/init", "assistant"]
    assert replayed[-1][1:] == (len(piece(PROMPT)), len(first))  # the line of the last message
    assert mapper.started
    assert mapper.turn_open
    # The mapper stands where the previous runner's stood: the turn end gives the answer.
    rest = [m for raw in second.splitlines() for m in mapper.map(json.loads(raw))]
    assert [m.get("result") for m in rest if m["type"] == "result"] == ["Done."]
    assert replayed_records(path, 5, 5, TranscriptMapper("p")) == []
    assert replayed_records(None, 0, 10, TranscriptMapper("p")) == []


def test_the_whole_transcript_of_a_released_process_is_judged(tmp_path: Path) -> None:
    # A session released before a reader read its transcript to the end: what the process
    # took is judged from its launch offset to the end of the file, with the runner's lines.
    path = tmp_path / "session.jsonl"
    earlier = piece({**peer("of-an-earlier-process"), "isSidechain": False})
    own_line = {**peer("mine"), "isSidechain": False}
    path.write_bytes(earlier + piece(PROMPT, ANSWER, TURN_END, own_line, ANSWER, TURN_END))
    start = len(earlier)
    wrote = {"mine"}.__contains__
    assert foreign_origin(path, start, "prompt-uuid", wrote) is None
    # The same transcript for a runner that wrote no line, and with a line behind the end.
    assert foreign_origin(path, start, "prompt-uuid", None) == "peer"
    with path.open("ab") as fh:
        fh.write(piece({**peer("someone-else"), "isSidechain": False}))
    assert foreign_origin(path, start, "prompt-uuid", wrote) == "peer"
    typed = record("user", origin={"kind": "human"}, message={"role": "user", "content": "x"})
    path.write_bytes(piece(PROMPT, ANSWER, TURN_END, typed))
    assert foreign_origin(path, 0, "prompt-uuid", wrote) == "human"
    # A line that is not complete yet is no record, and a missing transcript shows nothing.
    path.write_bytes(piece(PROMPT, ANSWER, TURN_END) + piece(typed)[:-1])
    assert foreign_origin(path, 0, "prompt-uuid", wrote) is None
    assert foreign_origin(None, 0, "prompt-uuid", wrote) is None
    assert foreign_origin(tmp_path / "missing.jsonl", 0, "prompt-uuid", wrote) is None


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_no_recorded_session_of_the_runner_is_judged_to_hold_a_foreign_input(
    scenario: str,
) -> None:
    # Every release of a session judges its transcript once more (18.5 rule 4). The recorded
    # sessions of the pinned CLI, among them one stopped in a tool call, one with the
    # runner's lines and one with the notification of its own background command, hold no
    # input of another sender for the runner that wrote their lines, and each line for one
    # that did not.
    path = RECORDED / f"transcript_{scenario}.jsonl"
    wrote = lines_of_the_runner(transcript(scenario))
    assert foreign_origin(path, 0, "prompt-uuid", wrote.__contains__) is None
    expected = "peer" if wrote else None
    assert foreign_origin(path, 0, "prompt-uuid", None) == expected


def test_messages_are_priced_once_with_their_newest_usage() -> None:
    prices = PriceTable(
        {("model-large", "input_mtok"): 3_000_000, ("model-large", "output_mtok"): 15_000_000}
    )
    usage = PricedUsage()
    assert usage.model_usage(prices) == {}

    def message(ident: str, tokens: int, **more: Any) -> dict[str, Any]:
        inner = {
            "id": ident,
            "model": "model-large[1m]",
            "usage": {"input_tokens": tokens, "output_tokens": 10},
        }
        return {"type": "assistant", "message": inner, **more}

    usage.add(message("msg_1", 100))
    usage.add(message("msg_1", 200))  # a further content block of the same message
    usage.add(message("msg_2", 1000))
    usage.add(message("msg_3", 9, is_api_error_message=True))  # an API error is no request
    [(model, values)] = usage.model_usage(prices).items()
    assert model == "model-large"
    assert (values.input_tokens, values.output_tokens) == (1200, 20)
    assert values.cost_usd == Decimal(1200 * 3 + 20 * 15) / Decimal(1_000_000)


def test_the_usage_without_totals_keeps_the_1_hour_cache_writes() -> None:
    prices = PriceTable(
        {("model-large", "cache_write_mtok"): 5, ("model-large", "cache_write_1h_mtok"): 8}
    )
    usage = PricedUsage()
    split = {"ephemeral_5m_input_tokens": 100, "ephemeral_1h_input_tokens": 400}
    for ident, more in (("msg_1", {"cache_creation": split}), ("msg_2", {})):
        inner = {
            "id": ident,
            "model": "model-large",
            "usage": {"cache_creation_input_tokens": 500, **more},
        }
        usage.add({"type": "assistant", "message": inner})
    values = usage.model_usage(prices)["model-large"]
    assert (values.cache_creation, values.cache_creation_1h) == (1000, 400)


def test_the_usage_without_totals_is_that_of_the_processes_that_wrote_none() -> None:
    prices = PriceTable({("model-large", "input_mtok"): 3_000_000})
    usage = PricedUsage()

    def add(ident: str, tokens: int) -> None:
        inner = {"id": ident, "model": "model-large", "usage": {"input_tokens": tokens}}
        usage.add({"type": "assistant", "message": inner})

    add("msg_1", 100)
    usage.next_process(prices)  # the first process wrote no totals
    add("msg_2", 1000)
    assert usage.model_usage(prices)["model-large"].input_tokens == 1100
    usage.covered()  # the second did: they hold its messages and not the first one's
    values = usage.model_usage(prices)["model-large"]
    assert (values.input_tokens, values.cost_usd) == (100, Decimal("0.0003"))
    usage.next_process(prices)
    add("msg_3", 7)
    assert usage.model_usage(prices)["model-large"].input_tokens == 107
    restored = PricedUsage()  # the next runner: the turn record holds the earlier processes
    restored.earlier = parse_model_usage(
        {"modelUsage": {m: u.to_json() for m, u in usage.earlier.items()}}
    )
    assert restored.model_usage(prices) == usage.earlier


def test_a_turn_duration_right_after_an_api_error_ends_no_second_turn() -> None:
    # 2.1.326 ends a turn at its API error record (the recorded ``background`` transcript has
    # no turn_duration after it); a turn_duration an older CLI writes there is the same end.
    error = next(r for r in transcript("background") if r.get("isApiErrorMessage"))
    mapper = TranscriptMapper("p")
    mapper.started = True
    first = mapper.map(error)
    assert [m["is_error"] for m in first if m["type"] == "result"] == [True]
    assert mapper.map({"type": "system", "subtype": "turn_duration"}) == []


# ---- the agents a session launches (FIX-RUNNER-BG-AGENT-STEPS) ---------------------------------

BACKGROUND_AGENTS = OWN_NOTICE.with_name("background_agents.jsonl")


def _agent_box(records: list[dict[str, Any]]) -> tuple[LiveBox, Patch]:
    """The live box of a background turn fed by the mapper, as the runner feeds it."""
    peers = {r["uuid"] for r in records if (r.get("origin") or {}).get("kind") == "peer"}
    mapper = TranscriptMapper("prompt-uuid", peers.__contains__)
    patch = Patch()
    live = LiveBox(
        patch,  # type: ignore[arg-type]
        own_uuid="prompt-uuid",
        title_requested=False,
        context_windows={},
        now=lambda: AGENT_NOW,
    )
    for record in records:
        for message in mapper.map(record):
            live.apply(message)
    return live, patch


def _steps(patch: Patch, kind: str) -> list[dict[str, Any]]:
    return [s for s in patch.steps.values() if s["kind"] == kind]


def _tool_step(patch: Patch, tool_use_id: str, records: list[dict[str, Any]]) -> Any:
    # The step of a tool call is found by its title, the description the call carried.
    [title] = [
        item["input"]["description"]
        for r in records
        if r["type"] == "assistant"
        for item in r["message"]["content"]
        if item.get("id") == tool_use_id
    ]
    [step] = [k for k, s in patch.steps.items() if s["kind"] == "tool_call" and s["title"] == title]
    return step


def test_the_background_agents_of_a_real_turn_are_subagent_steps() -> None:
    # The records (structure only) of the turn of session d43d3be0 on 18.11.2026 07:33 with the
    # pinned CLI in background mode: three Agent calls with run_in_background, each answered
    # "async_launched", and later the notification of each agent's end; the one of the second
    # agent (it waits on its own background work) names the task id alone, no tool call. Before
    # this fix the live box got the three tool calls and no subagent step (turn record: tasks
    # {}, subagents 0), so the live topology showed the run without its agents.
    records = [json.loads(line) for line in BACKGROUND_AGENTS.read_text().splitlines()]
    live, patch = _agent_box(records)
    agents = _steps(patch, "subagent")
    assert [s["title"] for s in agents] == ["Agent 1", "Agent 2", "Agent 3"]
    calls = {
        "Agent 1": "toolu_01NywRUKxtTzy4uPVhtQ3LP3",
        "Agent 2": "toolu_01RXrs2osUySuR1veXcoiDQL",
        "Agent 3": "toolu_01DYyNrQCKmPGPmuWeSzQMHf",
    }
    for step in agents:
        assert step["name"] == "local_agent"
        assert step["parent_step_id"] == _tool_step(patch, calls[step["title"]], records)
    first, second, third = agents
    assert [s["status"] for s in agents] == ["completed"] * 3
    assert first["detail"] == {
        "type": "local_agent",
        "usage": {"tokens": 121653, "tool_uses": 45, "duration_ms": 206769},
    }
    assert second["detail"]["usage"] == {"tokens": 154042, "tool_uses": 69, "duration_ms": 1320738}
    assert third["detail"]["usage"]["tokens"] > 0
    assert patch.values["/metrics/subagents"] == 3
    assert live.state()["subagents"] == 3


def test_the_background_work_between_turns_ends_no_agent() -> None:
    records = [json.loads(line) for line in BACKGROUND_AGENTS.read_text().splitlines()]
    # Up to the first notification: the second agent is still running.
    first_notice = next(
        i
        for i, r in enumerate(records)
        if (r.get("origin") or {}).get("kind") == "task-notification"
    )
    live, patch = _agent_box(records[:first_notice])
    for tasks in ([{"task_id": BACKGROUND_TASK}], []):
        live.apply({"type": "system", "subtype": "background_tasks_changed", "tasks": tasks})
    assert [s.get("status") for s in _steps(patch, "subagent")] == [None, None, None]


AGENT_NOW = datetime(2026, 11, 18, 7, 33, tzinfo=UTC)


def _call(tool_use_id: str, name: str, **tool_input: Any) -> dict[str, Any]:
    message = {
        "id": f"msg_{tool_use_id}",
        "model": "claude-opus-5-5",
        "content": [{"type": "tool_use", "id": tool_use_id, "name": name, "input": tool_input}],
    }
    return {"type": "assistant", "isSidechain": False, "message": message}


def _answer(tool_use_id: str, *, error: bool = False, **result: Any) -> dict[str, Any]:
    item = {"type": "tool_result", "tool_use_id": tool_use_id, "content": "result"}
    if error:
        item["is_error"] = True
    return {
        "type": "user",
        "isSidechain": False,
        "message": {"role": "user", "content": [item]},
        "toolUseResult": result,
    }


def _notice_text(tool_use_id: str, status: str, result: str = "result") -> str:
    return (
        f"<task-notification>\n<task-id>t-{tool_use_id}</task-id>\n"
        f"<tool-use-id>{tool_use_id}</tool-use-id>\n<status>{status}</status>\n"
        f"<summary>done</summary>\n<result>{result}</result>\n</task-notification>"
    )


def _prompt() -> list[dict[str, Any]]:
    return [PROMPT_RECORD]


def test_a_foreground_agent_ends_with_its_tool_result() -> None:
    records = [
        *_prompt(),
        _call("toolu_a", "Agent", description="Look", prompt="p", subagent_type="x"),
        _call("toolu_b", "Agent", description="Break", prompt="p"),
        _answer("toolu_a", status="completed", agentId="a1"),
        _answer("toolu_b", error=True),
    ]
    _, patch = _agent_box(records)
    look, broke = _steps(patch, "subagent")
    assert (look["title"], look["status"]) == ("Look", "completed")
    assert (broke["title"], broke["status"]) == ("Break", "failed")


def test_a_background_workflow_is_a_workflow_step_that_its_notification_ends() -> None:
    records = [
        *_prompt(),
        _call("toolu_w", "Workflow", script="s"),
        _answer(
            "toolu_w",
            status="async_launched",
            taskId="w1",
            taskType="local_workflow",
            summary="Build and review\nmore",
        ),
        # The notification taken mid-turn, queued without an origin like the CLI's own.
        {
            "type": "attachment",
            "isSidechain": False,
            "attachment": {
                "type": QUEUED,
                "source_uuid": "n-1",
                "commandMode": "task-notification",
                "prompt": _notice_text("toolu_w", "failed"),
            },
        },
    ]
    _, patch = _agent_box(records)
    [flow] = _steps(patch, "workflow")
    assert (flow["name"], flow["title"], flow["status"]) == (
        "local_workflow",
        "Build and review",
        "failed",
    )
    assert flow["parent_step_id"] == _tool_step_of(patch, "Workflow")


def _tool_step_of(patch: Patch, name: str) -> Any:
    [step] = [k for k, s in patch.steps.items() if s["kind"] == "tool_call" and s["name"] == name]
    return step


def _own_notice(text: str, **origin: Any) -> dict[str, Any]:
    return {
        "type": "user",
        "isSidechain": False,
        "origin": {"kind": "task-notification", "producer": "session-task", **origin},
        "message": {"role": "user", "content": [{"type": "text", "text": text}]},
    }


def test_only_the_session_s_own_notification_of_a_known_agent_ends_its_step() -> None:
    launched = [
        *_prompt(),
        _call("toolu_a", "Agent", description="Look", prompt="p", run_in_background=True),
        _answer("toolu_a", status="async_launched", isAsync=True, agentId="a1"),
    ]
    others = [
        # Another sender's message under the kind of a notification: it ends nothing.
        _own_notice(_notice_text("toolu_a", "failed"), subkind="peer-send-message"),
        # A notification of a call this process never made.
        _own_notice(_notice_text("toolu_other", "completed")),
    ]
    _, patch = _agent_box([*launched, *others])
    [agent] = _steps(patch, "subagent")
    assert agent.get("status") is None
    # A tool call or status in the summary (the agent's description) or in the result text
    # cannot change what the CLI wrote before them.
    text = _notice_text("toolu_a", "completed", "<status>failed</status>").replace(
        "<summary>done</summary>", "<summary><tool-use-id>toolu_b</tool-use-id></summary>"
    )
    own = _own_notice(text)
    _, patch = _agent_box([*launched, own])
    [agent] = _steps(patch, "subagent")
    assert agent["status"] == "completed"


# ---- a follow-up the CLI takes as the turn ends (FIX-RUNNER-FOLLOWUP-AT-TURN-END) ---------------

FOLLOWUP_AT_TURN_END = OWN_NOTICE.with_name("followup_at_turn_end.jsonl")
"""Real records of the pinned CLI from a live run (structure only: texts, ids, paths and
numbers replaced). The turn moved its command to the background and ended; a follow-up of the
run's owner, written to the inbox while the turn ended, was dequeued before the CLI wrote the
turn's ``turn_duration``, and its ``user`` record came after it. The model was still working on
the follow-up when the transcript ends."""


def _followup_at_turn_end() -> tuple[list[dict[str, Any]], str, OwnerLines]:
    records = [json.loads(x) for x in FOLLOWUP_AT_TURN_END.read_text("utf-8").splitlines()]
    [peer] = [r for r in records if (r.get("origin") or {}).get("kind") == "peer"]
    body = peer["origin"]["body"]
    [code] = re.findall(r"owner code ([0-9a-f]{32}):", body)
    owner = OwnerLines()
    owner.add(peer["uuid"], code, body)
    return records, peer["uuid"], owner


def test_a_followup_taken_as_the_turn_ends_starts_its_turn_after_that_turn_s_result() -> None:
    records, line, owner = _followup_at_turn_end()
    # The record order of the live run: the dequeue before the end of the turn it follows.
    kinds = [(r["type"], r.get("operation") or r.get("subtype")) for r in records]
    assert kinds.index(("queue-operation", "dequeue")) < kinds.index(("system", "turn_duration"))
    mapper = TranscriptMapper("prompt-uuid", {line}.__contains__, owner=owner)
    out = [m for r in records for m in mapper.map(r)]
    assert foreign(out) == []  # the owner's marked line is the runner's own
    turns = [shape(m) for m in out if shape(m) not in ("bg_totals", "system/bg_request")]
    # As in a print stream: the turn ends, then the input starts a turn of its own.
    assert turns[-6:] == [
        "assistant",
        "command/queued",
        "result",
        "command/started",
        "system/init",
        "echo",
    ]
    assert mapper.turn_open  # the follow-up's turn runs on


async def test_a_followup_taken_as_the_turn_ends_keeps_the_session_until_its_answer(
    tmp_path: Path,
) -> None:
    # Live probe of 2026-11-18: the runner released (stopped) the background session right
    # after the echo of the follow-up, because the result of the turn before came after the
    # follow-up had started; the follow-up never got its answer and the run failed.
    records, line, _ = _followup_at_turn_end()
    # The CLI wrote the queue records, the turn's end and the follow-up's record within a few
    # milliseconds: one read takes them all. The session list says busy (the background
    # command and the follow-up's turn), but the next turn has started already, so no
    # background work is reported (the run's metrics showed none).
    enqueued = next(i for i, r in enumerate(records) if r.get("operation") == "enqueue")
    taken = next(i for i, r in enumerate(records) if r.get("uuid") == line) + 1
    pieces = [records[:enqueued], records[enqueued:taken], records[taken:]]
    sessions = Sessions(after_turn=["busy"])
    messages, _ = await read_through(
        tmp_path,
        [b"".join(json.dumps(r).encode() + b"\n" for r in piece) for piece in pieces],
        sessions,
        frozenset({line}),
    )
    assert not any(m.get("subtype") == "background_tasks_changed" for m in messages)
    state = ProcessState(has_stdin=True)
    now, echoed, found = 0.0, False, []
    for message in messages:
        now += 1.0
        state.apply(message, now)
        echoed = echoed or (message.get("isReplay") is True and message.get("uuid") == line)
        if message.get("type") == "result" or message.get("isReplay") is True:
            found.append(_decide_pending(state, now, pending=0 if echoed else 1))
    found.append(_decide_pending(state, now + 31.0, pending=0))
    assert "close" not in found
    assert found[-1] == "none"


def test_a_forged_line_in_the_shape_of_the_followup_stays_foreign() -> None:
    records, line, owner = _followup_at_turn_end()
    forged = [
        {**r, "uuid": "00000000-0000-4000-8000-0000000000ff"}
        if (r.get("origin") or {}).get("kind") == "peer"
        else r
        for r in records
    ]
    mapper = TranscriptMapper("prompt-uuid", {line}.__contains__, owner=owner)
    out = [m for r in forged for m in mapper.map(r)]
    assert foreign(out) == [
        {"type": "system", "subtype": "bg_foreign", "origin": "peer", "owner_code": True}
    ]
    assert not any(m.get("isReplay") and m.get("uuid") != "prompt-uuid" for m in out)


# ---- a follow-up dequeued before the turn's final answer is written (FIX-RUNNER-CLI-331) ------

FOLLOWUP_BEFORE_LATE_ANSWER = OWN_NOTICE.with_name("followup_before_late_answer.jsonl")
"""Real records of Claude Code 2.1.331 from the live probe of 2026-11-24 (structure only: texts,
ids and paths replaced), up to the request of the follow-up's turn. The CLI wrote the record
of the turn's final answer seconds late (so did 2.1.330 in a production run): a follow-up of
the run's owner that arrived meanwhile was dequeued before that record, which carries the
earlier timestamp. The runner then took the turn's end as the follow-up's answer, stopped the
session while the model worked on the follow-up, and the run failed with ``runtime_error``."""


def _followup_before_late_answer() -> tuple[list[dict[str, Any]], str, OwnerLines]:
    records = [json.loads(x) for x in FOLLOWUP_BEFORE_LATE_ANSWER.read_text("utf-8").splitlines()]
    [peer] = [r for r in records if (r.get("origin") or {}).get("kind") == "peer"]
    body = peer["origin"]["body"]
    [code] = re.findall(r"owner code ([0-9a-f]{32}):", body)
    owner = OwnerLines()
    owner.add(peer["uuid"], code, body)
    return records, peer["uuid"], owner


def test_a_followup_dequeued_before_the_late_final_answer_starts_after_the_result() -> None:
    records, line, owner = _followup_before_late_answer()
    # The record order of the live run: the dequeue before the final answer it follows in time.
    kinds = [
        (r["type"], r.get("operation") or (r.get("message") or {}).get("stop_reason"))
        for r in records
    ]
    dequeue = kinds.index(("queue-operation", "dequeue"))
    answer = kinds.index(("assistant", "end_turn"))
    assert dequeue < answer
    assert records[answer]["timestamp"] < records[dequeue]["timestamp"]
    mapper = TranscriptMapper("prompt-uuid", {line}.__contains__, owner=owner)
    out = [m for r in records for m in mapper.map(r)]
    assert foreign(out) == []
    turns = [shape(m) for m in out if shape(m) not in ("bg_totals", "system/bg_request")]
    # As in a print stream: the turn ends with its answer, then the follow-up's turn starts.
    assert turns[-7:] == [
        "tool_result",
        "command/queued",
        "assistant",
        "result",
        "command/started",
        "system/init",
        "echo",
    ]
    [result] = [m for m in out if m["type"] == "result"]
    assert result["result"] == "I started the command in the background and answer when it ends."
    assert mapper.turn_open  # the follow-up's turn runs on


def test_a_followup_dequeued_before_the_late_final_answer_keeps_the_session() -> None:
    records, line, owner = _followup_before_late_answer()
    mapper = TranscriptMapper("prompt-uuid", {line}.__contains__, owner=owner)
    state = ProcessState(has_stdin=True)
    now, echoed, found = 0.0, False, []
    for message in [m for r in records for m in mapper.map(r)]:
        now += 1.0
        state.apply(message, now)
        echoed = echoed or (message.get("isReplay") is True and message.get("uuid") == line)
        if message.get("type") == "result" or message.get("isReplay") is True:
            found.append(_decide_pending(state, now, pending=0 if echoed else 1))
    found.append(_decide_pending(state, now + 31.0, pending=0))
    assert "close" not in found
    assert found[-1] == "none"


TRANSCRIPT_ONLY_NOTICE = OWN_NOTICE.with_name("transcript_only_notice_after_late_answer.jsonl")
"""Real records of the pinned CLI from a resumed runner session (structure only): the CLI
queued the notification of a background command the process before had left, dequeued it after
the late records of the prompt's final answer, and wrote it after the turn's end with
``queueTranscriptOnly``: it is only noted and starts no request. In production the run ended
``completed``."""


def test_a_transcript_only_input_after_the_late_answer_ends_its_own_turn() -> None:
    records = [json.loads(x) for x in TRANSCRIPT_ONLY_NOTICE.read_text("utf-8").splitlines()]
    [prompt] = [r for r in records if (r.get("origin") or {}).get("kind") == "human"]
    [notice] = [r for r in records if r.get("queueTranscriptOnly") is True]
    assert records.index(notice) == len(records) - 2  # nothing but the totals after it
    mapper = TranscriptMapper(prompt["uuid"])
    out = [m for r in records for m in mapper.map(r)]
    shapes = [shape(m) for m in out if shape(m) not in ("bg_totals", "system/bg_request")]
    # The notification's start follows the prompt's answer; it ends without a request.
    assert shapes[-5:] == [
        "result",
        "command/started",
        "system/init",
        "system/bg_foreign",
        "result",
    ]
    results = [m for m in out if m["type"] == "result"]
    assert results[0]["result"] != ""
    assert results[-1]["num_turns"] == 0
    assert results[-1]["result"] == ""
    assert not mapper.turn_open
    state = ProcessState(has_stdin=True)
    for message in out:
        state.apply(message, 1.0)
    # The run is answered: the stdin rule releases the session after the grace.
    assert _decide_pending(state, 40.0, pending=0) == "close"


def test_two_transcript_only_inputs_dequeued_together_end_their_turn_with_the_last() -> None:
    # The CLI dequeues several notifications at once (real 2.1.326 transcript): two starts
    # behind the late answer, two noted records, no request.
    records = [json.loads(x) for x in TRANSCRIPT_ONLY_NOTICE.read_text("utf-8").splitlines()]
    [prompt] = [r for r in records if (r.get("origin") or {}).get("kind") == "human"]
    [notice] = [r for r in records if r.get("queueTranscriptOnly") is True]
    enqueue = next(r for r in records if r.get("operation") == "enqueue")
    dequeue = next(r for r in records if r.get("operation") == "dequeue")
    doubled: list[dict[str, Any]] = []
    for record in records:
        doubled.append(record)
        if record in (enqueue, dequeue):
            doubled.append(dict(record))
        if record is notice:
            doubled.append({**notice, "uuid": "00000000-0000-4000-8000-0000000000aa"})
    mapper = TranscriptMapper(prompt["uuid"])
    out = [m for r in doubled for m in mapper.map(r)]
    results = [m for m in out if m["type"] == "result"]
    assert [r["num_turns"] for r in results][-1] == 0
    assert len(results) == 2  # the prompt's answer, then one end of the noted inputs
    assert not mapper.turn_open
    state = ProcessState(has_stdin=True)
    for message in out:
        state.apply(message, 1.0)
    assert _decide_pending(state, 40.0, pending=0) == "close"


_NOTED = {
    "type": "user",
    "isSidechain": False,
    "queueTranscriptOnly": True,
    "origin": {"kind": "task-notification", "producer": "session-task"},
    "message": {"role": "user", "content": "<task-notification>\n</task-notification>"},
}


def test_noted_inputs_dequeued_together_after_the_turn_end_end_their_turn() -> None:
    # Real 2.1.326 pattern: after a turn ended, two notifications are enqueued and dequeued in
    # the same millisecond and both only noted, with no request.
    mapper = started("prompt-uuid")
    records = [
        REQUEST,
        _stamped_answer("end_turn", 10),
        TURN_ENDS,
        *[{"type": "queue-operation", "operation": "enqueue"}] * 2,
        *[{"type": "queue-operation", "operation": "dequeue"}] * 2,
        _NOTED,
        _NOTED | {"uuid": "noted-2"},
    ]
    out = [m for r in records for m in mapper.map(r)]
    assert [shape(m) for m in out].count("result") == 2
    assert out[-1]["type"] == "result"
    assert out[-1]["num_turns"] == 0
    assert not mapper.turn_open
    state = ProcessState(has_stdin=True)
    for message in out:
        state.apply(message, 1.0)
    assert _decide_pending(state, 40.0, pending=0) == "close"


def test_a_noted_input_beside_a_line_after_the_turn_end_ends_nothing() -> None:
    mapper = started("prompt-uuid", "line-1")
    records = [
        REQUEST,
        _stamped_answer("end_turn", 10),
        TURN_ENDS,
        *[{"type": "queue-operation", "operation": "enqueue"}] * 2,
        *[{"type": "queue-operation", "operation": "dequeue"}] * 2,
        _NOTED,
    ]
    out = [m for r in records for m in mapper.map(r)]
    assert [shape(m) for m in out].count("result") == 1
    assert mapper.turn_open  # the line's turn still comes


def test_each_deferred_dequeue_is_judged_by_its_own_time() -> None:
    # Dequeues at 10 and 20, then the turn's output written at 15: the first input joined the
    # working turn, the second came after the answer and starts after the turn's result.
    mapper = started("prompt-uuid")
    records = [
        _stamped(REQUEST, 5),
        *[_stamped({"type": "queue-operation", "operation": "enqueue"}, 9)] * 2,
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 10),
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 20),
        _stamped_answer("end_turn", 15),
        _stamped(TURN_ENDS, 21),
    ]
    shapes = [shape(m) for r in records for m in mapper.map(r)]
    first = shapes.index("command/started")
    second = shapes.index("command/started", first + 1)
    assert first < shapes.index("assistant") < shapes.index("result") < second
    assert mapper.turn_open


def test_an_answer_with_the_dequeue_s_time_keeps_the_start_behind_the_result() -> None:
    # The CLI writes milliseconds: the same time proves no order, so the start waits.
    mapper = started("prompt-uuid")
    records = [
        _stamped(REQUEST, 5),
        _stamped({"type": "queue-operation", "operation": "enqueue"}, 9),
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 10),
        _stamped_answer("end_turn", 10),
        _stamped(TURN_ENDS, 11),
    ]
    shapes = [shape(m) for r in records for m in mapper.map(r)]
    assert shapes.index("assistant") < shapes.index("result") < shapes.index("command/started")
    assert mapper.turn_open


def test_a_noted_input_of_a_start_still_deferred_survives_a_partial_release() -> None:
    # Dequeues at 10 and 20, the noted record of the later input, then an output at 15: the
    # first input joins the working turn, the noted one still ends its own turn.
    mapper = started("prompt-uuid")
    records = [
        _stamped(REQUEST, 5),
        *[_stamped({"type": "queue-operation", "operation": "enqueue"}, 9)] * 2,
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 10),
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 20),
        _NOTED,
        _stamped_answer("end_turn", 15),
        _stamped(TURN_ENDS, 21),
    ]
    out = [m for r in records for m in mapper.map(r)]
    assert out[-1]["type"] == "result"
    assert out[-1]["num_turns"] == 0
    assert not mapper.turn_open


def test_a_noted_input_before_the_turn_end_ends_its_turn_after_the_start() -> None:
    # The noted record of an input deferred behind the late answer comes before turn_duration.
    mapper = started("prompt-uuid")
    records = [
        _stamped(REQUEST, 5),
        _stamped({"type": "queue-operation", "operation": "enqueue"}, 9),
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 10),
        _stamped_answer("end_turn", 8),
        _NOTED,
        _stamped(TURN_ENDS, 11),
    ]
    out = [m for r in records for m in mapper.map(r)]
    shapes = [shape(m) for m in out if shape(m) != "system/bg_request"]
    assert shapes[-4:] == ["result", "command/started", "system/init", "result"]
    assert out[-1]["num_turns"] == 0
    assert not mapper.turn_open


def test_a_noted_input_beside_a_line_that_starts_work_ends_nothing() -> None:
    # Two inputs opened the turn: a noted notification and a line the model answers.
    mapper = started("prompt-uuid", "line-1")
    records = [
        REQUEST,
        _stamped_answer("end_turn", 10),
        {"type": "queue-operation", "operation": "enqueue"},
        {"type": "queue-operation", "operation": "enqueue"},
        {"type": "queue-operation", "operation": "dequeue"},
        {"type": "queue-operation", "operation": "dequeue"},
        TURN_ENDS,
        {
            "type": "user",
            "isSidechain": False,
            "queueTranscriptOnly": True,
            "origin": {"kind": "task-notification", "producer": "session-task"},
            "message": {"role": "user", "content": "<task-notification>\n</task-notification>"},
        },
    ]
    out = [m for r in records for m in mapper.map(r)]
    assert [shape(m) for m in out].count("result") == 1
    assert mapper.turn_open  # the line's turn still comes


def test_a_transcript_only_input_inside_a_working_turn_ends_nothing() -> None:
    mapper = started("prompt-uuid")
    notice = {
        "type": "user",
        "isSidechain": False,
        "queueTranscriptOnly": True,
        "origin": {"kind": "task-notification", "producer": "session-task"},
        "message": {"role": "user", "content": "<task-notification>\n</task-notification>"},
    }
    out = [m for r in (REQUEST, notice) for m in mapper.map(r)]
    assert "result" not in [shape(m) for m in out]
    assert mapper.turn_open


def _stamped(record: dict[str, Any], second: int) -> dict[str, Any]:
    return {**record, "timestamp": f"2026-11-24T07:32:{second:02d}.000Z"}


def _stamped_answer(stop: str, second: int) -> dict[str, Any]:
    return _stamped(
        {
            "type": "assistant",
            "isSidechain": False,
            "message": {
                "id": f"msg_{second}",
                "model": "claude-opus-5-5",
                "role": "assistant",
                "content": [{"type": "text", "text": "Working."}],
                "stop_reason": stop,
            },
        },
        second,
    )


def test_a_dequeue_before_an_output_written_after_it_starts_at_that_output() -> None:
    # A dequeue while a request waits for its output, and an output with a later timestamp:
    # the turn went on after the dequeue, so the input's start is given on before that output
    # as before, and the turn's end is a result like any other.
    mapper = started("prompt-uuid")
    records = [
        _stamped(REQUEST, 10),
        _stamped({"type": "queue-operation", "operation": "enqueue"}, 11),
        _stamped({"type": "queue-operation", "operation": "dequeue"}, 12),
        _stamped_answer("end_turn", 13),
        _stamped(TURN_ENDS, 14),
    ]
    shapes = [shape(m) for r in records for m in mapper.map(r)]
    assert shapes.index("command/started") < shapes.index("assistant") < shapes.index("result")
    assert shapes[-1] == "result"
    assert not mapper.turn_open


def test_a_dequeue_without_timestamps_is_given_on_at_the_next_output() -> None:
    # Records without a readable timestamp prove no late answer: the start comes before it.
    mapper = started("prompt-uuid")
    records = [
        REQUEST,
        {"type": "queue-operation", "operation": "enqueue"},
        {"type": "queue-operation", "operation": "dequeue", "timestamp": "not a time"},
        _stamped_answer("end_turn", 13) | {"timestamp": None},
        TURN_ENDS,
    ]
    shapes = [shape(m) for r in records for m in mapper.map(r)]
    assert shapes.index("command/started") < shapes.index("assistant") < shapes.index("result")
    assert shapes[-1] == "result"


def _decide_pending(state: ProcessState, now: float, *, pending: int) -> str:
    return state.decide(
        now, stdin_open=True, pending=pending, followup_grace=30.0, stop_grace=10.0
    ).value


def test_a_dequeue_while_the_turn_still_works_starts_nothing_after_its_end() -> None:
    # Real records of the pinned CLI (structure only): a session dequeued an input in the
    # middle of a turn that went on working (no final answer before it). Such a start is given
    # on at once, so the turn's end is a result like any other and the session is released.
    path = OWN_NOTICE.with_name("subagent_notice") / "s.jsonl"
    records = [json.loads(x) for x in path.read_text("utf-8").splitlines()]
    assert records[-1].get("operation") == "dequeue"
    closing = [
        {
            "type": "assistant",
            "isSidechain": False,
            "message": {
                "id": "msg_done",
                "model": "claude-opus-5-5",
                "role": "assistant",
                "content": [{"type": "text", "text": "Done."}],
                "stop_reason": "end_turn",
            },
        },
        {"type": "system", "subtype": "turn_duration", "isSidechain": False},
    ]
    mapper = TranscriptMapper("prompt-uuid")
    out = [m for r in [*records, *closing] for m in mapper.map(r)]
    assert not mapper.turn_open
    assert shape(out[-1]) == "result"
    state = ProcessState(has_stdin=True)
    for message in out:
        state.apply(message, 1.0)
    assert _decide_pending(state, 40.0, pending=0) == "close"


# ---- the same race in the records of FOLLOWUP_AT_TURN_END (cross-check of the Hermes side) ----

FOLLOWUP_BEFORE_FINAL_ANSWER = OWN_NOTICE.with_name("followup_before_final_answer.jsonl")
"""The records of `FOLLOWUP_AT_TURN_END` in the order the CLI wrote them in the live probe of
2026-11-24 (2.1.331) and in production runs on 2.1.330: ``enqueue`` and ``dequeue`` of the
follow-up before the ``assistant`` record of the turn's final answer, whose timestamp is older
than the dequeue."""


def test_a_followup_dequeued_before_the_final_answer_keeps_the_session_until_its_answer() -> None:
    records = [json.loads(x) for x in FOLLOWUP_BEFORE_FINAL_ANSWER.read_text("utf-8").splitlines()]
    [peer_record] = [r for r in records if (r.get("origin") or {}).get("kind") == "peer"]
    line = peer_record["uuid"]
    kinds = [(r["type"], r.get("operation") or r.get("subtype")) for r in records]
    final = max(i for i, r in enumerate(records) if r["type"] == "assistant")
    dequeue = kinds.index(("queue-operation", "dequeue"))
    assert dequeue < final < kinds.index(("system", "turn_duration"))
    mapper = TranscriptMapper("prompt-uuid", {line}.__contains__)
    out = [m for r in records for m in mapper.map(r)]
    state = ProcessState(has_stdin=True)
    found, echoed = [], False
    for now, message in enumerate(out, start=1):
        state.apply(message, float(now))
        echoed = echoed or (message.get("isReplay") is True and message.get("uuid") == line)
        if message.get("type") == "result" or message.get("isReplay") is True:
            found.append(_decide_pending(state, float(now), pending=0 if echoed else 1))
    # The session is not released while the follow-up's turn runs (it has no result yet).
    assert "close" not in found
    assert mapper.turn_open


def test_an_input_the_cli_only_notes_after_a_result_does_not_hold_the_session() -> None:
    # ``queueTranscriptOnly`` right after a turn end, with no dequeue of its own: no turn.
    mapper = started("mine")
    mapper.map(ASSISTANT)
    ended = mapper.map(TURN_ENDS)
    noted = {**peer("made-by-the-cli"), "origin": OWN_NOTIFICATION, "queueTranscriptOnly": True}
    out = mapper.map(noted)
    assert [shape(m) for m in out] == ["system/init"]
    state = ProcessState(has_stdin=True)
    for message in [*ended, *out]:
        state.apply(message, 1.0)
    assert _decide_pending(state, 2.0, pending=0) == "close"


# ---- background commands as background_job steps (FIX-RUNNER-BG-VISIBILITY) ----------------------


def _job_call(tool_use_id: str, command: str) -> dict[str, Any]:
    return _call(tool_use_id, "Bash", command=command, description="d", run_in_background=True)


def _job_launched(tool_use_id: str, task_id: str) -> dict[str, Any]:
    # The result the pinned CLI writes when the command went to the background (recording).
    return _answer(tool_use_id, stdout="", stderr="", interrupted=False, backgroundTaskId=task_id)


def _job_notice(tool_use_id: str, task_id: str, status: str) -> dict[str, Any]:
    return _own_notice(
        f"<task-notification>\n<task-id>{task_id}</task-id>\n"
        f"<tool-use-id>{tool_use_id}</tool-use-id>\n<status>{status}</status>\n"
        f'<summary>Background command "d" {status}</summary>\n</task-notification>'
    )


def test_the_recorded_background_command_is_a_background_job_step_its_notification_ends() -> None:
    # The pinned CLI's records of a Bash call with run_in_background: the call, the result that
    # names the background task, and later the session's own notification with the tool call
    # and the status. Before this fix the live box got the tool call only, and the work
    # between the turns showed as the one task "background" without a step.
    records = transcript("background")
    mapper = TranscriptMapper("prompt-uuid", lines_of_the_runner(records).__contains__)
    out = [m for r in records for m in mapper.map(r)]
    started = [m for m in out if m.get("subtype") == "task_started"]
    assert started == [
        {
            "type": "system",
            "subtype": "task_started",
            "task_id": "toolu_01",
            "tool_use_id": "toolu_01",
            "task_type": "local_bash",
            "description": "sleep 8; echo done",
        }
    ]
    ended = [m for m in out if m.get("subtype") == "task_notification"]
    assert [(m["task_id"], m["status"]) for m in ended] == [("toolu_01", "completed")]
    _, patch = _agent_box(records)
    [job] = _steps(patch, "background_job")
    assert (job["name"], job["title"], job["status"]) == (
        "local_bash",
        "sleep 8; echo done",
        "completed",
    )
    assert job["parent_step_id"] == _tool_step_of(patch, "Bash")


def test_a_background_command_stays_open_after_its_launch_and_a_refused_one_fails() -> None:
    records = [
        *_prompt(),
        _job_call("toolu_j", "pytest -q \\\n  --maxfail=1"),
        _job_call("toolu_k", "make image"),
        _call("toolu_f", "Bash", command="ls"),
        _job_launched("toolu_j", "bj1"),
        _answer("toolu_k", error=True),
        _answer("toolu_f"),
    ]
    _, patch = _agent_box(records)
    jobs = {s["title"]: s for s in _steps(patch, "background_job")}
    # The title follows the rule of every step: the first line of the command.
    assert set(jobs) == {"pytest -q \\", "make image"}
    assert jobs["pytest -q \\"].get("status") is None  # still running
    assert jobs["make image"]["status"] == "failed"  # the command never went to the background


def test_a_notification_that_names_the_task_id_alone_ends_the_command() -> None:
    records = [
        *_prompt(),
        _job_call("toolu_j", "sleep 60"),
        _job_launched("toolu_j", "bj1"),
        _own_notice(
            "<task-notification>\n<task-id>bj1</task-id>\n<status>failed</status>\n"
            "</task-notification>"
        ),
    ]
    _, patch = _agent_box(records)
    [job] = _steps(patch, "background_job")
    assert job["status"] == "failed"


def test_another_sender_s_notification_ends_no_background_command() -> None:
    peer = _job_notice("toolu_j", "bj1", "completed")
    peer["origin"] = {"kind": "peer"}
    peer["uuid"] = "line-of-another-program"
    records = [*_prompt(), _job_call("toolu_j", "sleep 60"), _job_launched("toolu_j", "bj1"), peer]
    _, patch = _agent_box(records)
    [job] = _steps(patch, "background_job")
    assert job.get("status") is None


def _tasks_reported(messages: list[dict[str, Any]]) -> list[list[str]]:
    return [
        [t["task_id"] for t in m["tasks"]]
        for m in messages
        if m.get("subtype") == "background_tasks_changed"
    ]


async def test_busy_between_turns_reports_the_open_background_commands(tmp_path: Path) -> None:
    # Two commands go to the background; the notification turn of the first one leaves the
    # second running; the list says idle after the last turn.
    sessions = Sessions(after_turn=["busy", "busy", "idle"])
    dequeue = record("queue-operation", operation="dequeue")
    pieces = [
        piece(
            PROMPT,
            _job_call("toolu_j", "pytest -q"),
            _job_launched("toolu_j", "bj1"),
            _job_call("toolu_k", "make image"),
            _job_launched("toolu_k", "bj2"),
            ANSWER,
            TURN_END,
        ),
        piece(dequeue, _job_notice("toolu_j", "bj1", "completed"), ANSWER, TURN_END),
        piece(dequeue, _job_notice("toolu_k", "bj2", "completed"), ANSWER, TURN_END),
    ]
    messages, _ = await read_through(tmp_path, pieces, sessions)
    assert _tasks_reported(messages) == [["toolu_j", "toolu_k"], ["toolu_k"], []]
    first = next(m for m in messages if m.get("subtype") == "background_tasks_changed")
    assert first["tasks"][0]["description"] == "pytest -q"
    # The ids the live box knows the steps by, so the steps end with the list.
    started = [m["task_id"] for m in messages if m.get("subtype") == "task_started"]
    assert started == ["toolu_j", "toolu_k"]


async def test_busy_without_a_known_background_command_is_the_one_task(tmp_path: Path) -> None:
    sessions = Sessions(after_turn=["busy", "idle"])
    notified = record("user", origin=OWN_NOTIFICATION, message={"content": "n"})
    dequeue = record("queue-operation", operation="dequeue")
    pieces = [piece(PROMPT, ANSWER, TURN_END), piece(dequeue, notified, ANSWER, TURN_END)]
    messages, _ = await read_through(tmp_path, pieces, sessions)
    assert _tasks_reported(messages) == [[BACKGROUND_TASK], []]


async def test_a_command_still_open_when_the_list_first_says_idle_gets_the_empty_list(
    tmp_path: Path,
) -> None:
    # The list never said busy between turns, so no list was reported before; the command
    # the idle session no longer runs still gets the empty list that ends its step.
    sessions = Sessions(after_turn=["idle"])
    pieces = [
        piece(
            PROMPT,
            _job_call("toolu_j", "sleep 60"),
            _job_launched("toolu_j", "bj1"),
            ANSWER,
            TURN_END,
        )
    ]
    messages, _ = await read_through(tmp_path, pieces, sessions)
    assert _tasks_reported(messages) == [[]]


async def test_a_command_without_a_notification_ends_once_the_session_is_idle(
    tmp_path: Path,
) -> None:
    # A command the CLI stopped without a notification (a stop leaves no marker in the
    # transcript): its step ends with the empty list once the session is idle.
    sessions = Sessions(after_turn=["busy"])
    pieces = [
        piece(PROMPT, _job_call("toolu_j", "sleep 60"), _job_launched("toolu_j", "bj1"), ANSWER),
        piece(TURN_END),
    ]
    path = tmp_path / "session.jsonl"
    path.write_bytes(b"")
    alive = [True]
    patch = Patch()
    live = LiveBox(
        patch,  # type: ignore[arg-type]
        own_uuid="prompt-uuid",
        title_requested=False,
        context_windows={},
        now=lambda: AGENT_NOW,
    )
    reader = TranscriptReader(
        lambda: path,
        0.0,
        lambda: alive[0],
        TranscriptMapper("prompt-uuid"),
        sessions=sessions,  # type: ignore[arg-type]
        short_id="1a2b3c4d",
        pid=PID,
    )
    left = list(pieces)
    async for message in reader.items():
        if message is not None:
            live.apply(message)
            continue
        if left:
            with path.open("ab") as fh:
                fh.write(left.pop(0))
        elif sessions.status == "busy":
            [job] = _steps(patch, "background_job")
            assert job.get("status") is None
            assert patch.values["/metrics/background_jobs"] == 1
            sessions.status = "idle"
            sessions.last = sessions._reading()
        else:
            alive[0] = False
    [job] = _steps(patch, "background_job")
    assert job["status"] == "completed"
    assert patch.values["/metrics/background_jobs"] == 0
    # A later busy phase does not list the stopped command again.
    assert reader.mapper.open_jobs() == []
