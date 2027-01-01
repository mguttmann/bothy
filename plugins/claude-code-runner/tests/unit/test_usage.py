# SPDX-License-Identifier: Apache-2.0
"""Cost of a run as the difference of cumulative session values (09 18.7, 4.10, note 14)."""

from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Any

from bothy_sdk.generated.models import CostReport

from claude_code_runner.heartbeat import PINNED_CLAUDE_CODE_VERSION
from claude_code_runner.livecost import load_prices
from claude_code_runner.usage import (
    ModelUsage,
    UsageStore,
    add_reports,
    claude_config_dir,
    context_windows,
    cost_reports,
    counters_reset,
    difference,
    find_transcript,
    metrics_totals,
    parse_model_usage,
    subtract_baseline,
    to_micros,
    transcript_totals,
)

# The pinned CLI's transcript of a session and the stream of its resumed turn (RUNNER-RESUME-COST).
RECORDED = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "recording"
    / f"resumed_session_{PINNED_CLAUDE_CODE_VERSION}"
)
RECORDED_REF = "0192d3a0-0000-4000-8000-0000000000b2"


def result(models: dict[str, tuple[int, int, int, int, float]]) -> dict[str, Any]:
    return {
        "type": "result",
        "modelUsage": {
            name: {
                "inputTokens": v[0],
                "outputTokens": v[1],
                "cacheReadInputTokens": v[2],
                "cacheCreationInputTokens": v[3],
                "costUSD": v[4],
                "contextWindow": 200000,
            }
            for name, v in models.items()
        },
    }


def test_first_run_reports_full_values() -> None:
    current = parse_model_usage(result({"model-large": (100, 20, 5, 7, 0.0125)}))
    diff = difference({}, current)
    reports = [r.to_dict() for r in cost_reports(diff)]
    assert reports == [
        {
            "provider": "anthropic",
            "model": "model-large",
            "tokens_in": 100,
            "tokens_out": 20,
            "tokens_cache_read": 5,
            "tokens_cache_write": 7,
            "tokens_cache_write_1h": 0,
            "amount_micros": 12500,
            "currency": "USD",
        }
    ]
    assert metrics_totals(diff) == {
        "tokens_in": 100,
        "tokens_out": 20,
        "tokens_cache_read": 5,
        "tokens_cache_write": 7,
        "tokens_cache_write_1h": 0,
    }


def test_reports_of_two_sources_become_one_per_model() -> None:
    def report(model: str, tokens: int) -> dict[str, ModelUsage]:
        return {model: ModelUsage(tokens, 1, 2, 3, Decimal("0.5"), 1)}

    first = cost_reports({**report("b", 10), **report("c", 1)})
    second = cost_reports({**report("b", 5), **report("a", 7)})
    sums = add_reports(first, second)
    assert [(r.model, r.tokens_in, r.amount_micros) for r in sums] == [
        ("a", 7, 500_000),
        ("b", 15, 1_000_000),
        ("c", 1, 500_000),
    ]
    assert (sums[1].tokens_cache_write, sums[1].tokens_cache_write_1h) == (4, 2)


def test_resumed_run_reports_difference_and_new_model() -> None:
    before = parse_model_usage(result({"model-large": (100, 20, 5, 7, 0.0125)}))
    now = parse_model_usage(
        result({"model-large": (250, 50, 15, 7, 0.0300), "model-small": (10, 2, 0, 0, 0.0001)})
    )
    diff = difference(before, now)
    assert diff["model-large"] == ModelUsage(150, 30, 10, 0, Decimal("0.0175"))
    assert diff["model-small"] == ModelUsage(10, 2, 0, 0, Decimal("0.0001"))


def test_negative_difference_resets() -> None:
    before = parse_model_usage(result({"model-large": (500, 20, 5, 7, 0.5)}))
    now = parse_model_usage(result({"model-large": (40, 30, 5, 7, 0.6)}))
    assert difference(before, now)["model-large"] == now["model-large"]


def test_micros_half_even() -> None:
    assert to_micros(Decimal("0.0000005")) == 0
    assert to_micros(Decimal("0.0000015")) == 2
    assert to_micros(Decimal("0.0000025")) == 2
    assert to_micros(Decimal("1.25")) == 1250000
    # The float of the stream is read as its decimal text, never as a binary fraction.
    assert parse_model_usage(result({"m": (0, 0, 0, 0, 0.1)}))["m"].cost_usd == Decimal("0.1")


def test_context_windows() -> None:
    assert context_windows(result({"m": (0, 0, 0, 0, 0.0)})) == {"m": 200000}
    assert parse_model_usage({"type": "result"}) == {}


def test_store_pending_reused_and_replaced(tmp_path: Path) -> None:
    store = UsageStore(tmp_path / "sessions" / "s")
    assert store.load().values == {}
    first = parse_model_usage(result({"m": (10, 1, 0, 0, 0.001)}))
    reports = cost_reports(difference(store.load().values, first))
    store.record("run-1", first, reports, {"m": 200000})
    assert (tmp_path / "sessions" / "s" / "usage.json").stat().st_mode & 0o777 == 0o600
    again = store.pending_for("run-1")
    assert again is not None
    assert [r.to_dict() for r in again] == [r.to_dict() for r in reports]
    assert store.pending_for("run-2") is None
    assert store.load().values == first
    assert store.load().context_windows == {"m": 200000}
    second = parse_model_usage(result({"m": (30, 3, 0, 0, 0.003)}))
    reports2 = cost_reports(difference(store.load().values, second))
    store.record("run-2", second, reports2, {"m": 200000})
    assert store.pending_for("run-1") is None
    pending = store.pending_for("run-2")
    assert pending is not None
    assert pending[0].tokens_in == 20


def _reports(amounts: dict[str, int]) -> list[Any]:
    return [
        CostReport(provider="anthropic", model=m, currency="USD", tokens_in=7, amount_micros=a)
        for m, a in sorted(amounts.items())
    ]


def test_subtract_baseline_proportional_and_never_negative() -> None:
    out, rest = subtract_baseline(_reports({"model-a": 9000, "model-b": 3000}), 10000)
    assert {r.model: r.amount_micros for r in out} == {"model-a": 1500, "model-b": 500}
    assert rest == 0
    assert [r.tokens_in for r in out] == [7, 7]
    out, rest = subtract_baseline(_reports({"model-a": 1, "model-b": 1, "model-c": 1}), 2)
    assert sum(r.amount_micros for r in out) == 1
    assert all(r.amount_micros >= 0 for r in out)
    assert rest == 0
    out, rest = subtract_baseline(_reports({"model-a": 30}), 50)
    assert (out[0].amount_micros, rest) == (0, 20)
    out, rest = subtract_baseline(_reports({"model-a": 30}), 0)
    assert (out[0].amount_micros, rest) == (30, 0)


def test_counters_reset() -> None:
    before = parse_model_usage(result({"model-large": (500, 20, 5, 7, 0.5)}))
    assert counters_reset(before, parse_model_usage(result({"model-large": (40, 30, 5, 7, 0.6)})))
    assert not counters_reset(
        before, parse_model_usage(result({"model-large": (600, 30, 5, 7, 0.6)}))
    )
    assert not counters_reset({}, before)


def test_store_keeps_the_remaining_baseline(tmp_path: Path) -> None:
    store = UsageStore(tmp_path / "sessions" / "s")
    assert store.load().baseline_remaining is None
    current = parse_model_usage(result({"model-large": (1, 1, 0, 0, 0.001)}))
    store.record("run-1", current, [], {}, 1234)
    assert store.load().baseline_remaining == 1234
    store.record("run-2", current, [], {})
    assert store.load().baseline_remaining is None


# ---- RUNNER-RESUME-COST: the session totals before a resumed turn (09 18.7) -------------------


def _recorded_result() -> dict[str, Any]:
    lines = (RECORDED / "stream_resumed.jsonl").read_text().splitlines()
    return next(m for m in map(json.loads, lines) if m.get("type") == "result")


def test_recorded_transcript_totals_are_what_the_resumed_turn_restored() -> None:
    before = transcript_totals(RECORDED / "transcript.jsonl")
    assert before == {"claude-sonnet-4-5": ModelUsage(1200, 40, 500, 300, Decimal("0.005475"))}
    # The resumed turn's result counts the whole session; the delta is its own turn only.
    current = parse_model_usage(_recorded_result())
    assert current["claude-sonnet-4-5"].cost_usd == Decimal("0.01095")
    diff = difference(before, current)
    assert diff == {"claude-sonnet-4-5": ModelUsage(1200, 40, 500, 300, Decimal("0.005475"))}
    assert metrics_totals(diff)["tokens_in"] == _recorded_result()["usage"]["input_tokens"]


def test_transcript_totals_last_cost_state_wins_and_bad_lines_are_skipped(tmp_path: Path) -> None:
    def state(cost: float, tokens: int) -> str:
        usage = {
            "m": {
                "inputTokens": tokens,
                "outputTokens": 1,
                "cacheReadInputTokens": 0,
                "cacheCreationInputTokens": 0,
                "costUSD": cost,
            }
        }
        return json.dumps({"type": "cost-state", "sessionId": "s", "modelUsage": usage})

    path = tmp_path / "s.jsonl"
    path.write_text(
        "\n".join(
            [
                state(0.5, 10),
                '{"type":"user","message":{"content":"x"}}',
                state(1.25, 20),
                '{"type":"cost-state","modelUsage":"not a mapping"}',
                '{"type":"cost-state", torn',
                "",
            ]
        )
    )
    assert transcript_totals(path) == {"m": ModelUsage(20, 1, 0, 0, Decimal("1.25"))}


def test_transcript_totals_none_without_cost_state_or_file(tmp_path: Path) -> None:
    plain = tmp_path / "plain.jsonl"
    plain.write_text('{"type":"user","message":{"content":"x"}}\n')
    assert transcript_totals(plain) is None
    assert transcript_totals(tmp_path / "missing.jsonl") is None


def test_claude_config_dir_follows_the_turn_environment(tmp_path: Path) -> None:
    assert claude_config_dir({"CLAUDE_CONFIG_DIR": str(tmp_path / "c"), "HOME": "/h"}) == (
        tmp_path / "c"
    )
    assert claude_config_dir({"HOME": str(tmp_path)}) == tmp_path / ".claude"
    assert claude_config_dir({}) is None


def test_find_transcript_in_any_project_folder(tmp_path: Path) -> None:
    ref = RECORDED_REF
    assert find_transcript(tmp_path, ref) is None
    older = tmp_path / "projects" / "-old-folder" / f"{ref}.jsonl"
    newer = tmp_path / "projects" / "-work" / f"{ref}.jsonl"
    for path in (older, newer):
        path.parent.mkdir(parents=True)
        path.write_text("")
    os.utime(older, (1, 1))
    assert find_transcript(tmp_path, ref) == newer
    assert find_transcript(tmp_path, "../x") is None
    assert find_transcript(tmp_path, "*") is None  # a name, never a pattern


def test_store_rebase_replaces_values_and_ends_the_baseline(tmp_path: Path) -> None:
    store = UsageStore(tmp_path)
    old = parse_model_usage(result({"m": (10, 1, 0, 0, 0.01), "gone": (5, 1, 0, 0, 0.002)}))
    report = CostReport(provider="anthropic", model="m", currency="USD", amount_micros=1)
    store.record("run-1", old, [report], {"m": 1000}, baseline_remaining=7000)
    totals = {"m": ModelUsage(50, 2, 0, 0, Decimal("0.05"))}
    store.rebase(totals)
    state = store.load()
    assert state.values == totals
    assert state.baseline_remaining == 0
    assert state.context_windows == {"m": 1000}
    assert store.pending_for("run-1") == [report]


# ---- FIX-RUNNER-CACHE-WRITE-1H: cache writes with 1 hour have their own count (09 18.7) --------

OPUS = "claude-opus-5-6"
HAIKU = "model-without-split"


def _split(tokens: tuple[int, int, int, int, int], cost: float) -> dict[str, Any]:
    """``modelUsage`` of one model: input, output, cache read, writes of 5 minutes and 1 hour."""
    return {
        "inputTokens": tokens[0],
        "outputTokens": tokens[1],
        "cacheReadInputTokens": tokens[2],
        "cacheCreationInputTokens": tokens[3] + tokens[4],
        "cacheCreationEphemeral5mInputTokens": tokens[3],
        "cacheCreationEphemeral1hInputTokens": tokens[4],
        "costUSD": cost,
    }


def _usage_of(models: dict[str, dict[str, Any]]) -> dict[str, ModelUsage]:
    return parse_model_usage({"type": "result", "modelUsage": models})


def _computed_micros(report: CostReport) -> int:
    """What the server books for ``report`` with the start prices (10 12.1, half up)."""
    prices = load_prices()
    row = report.to_dict()
    total = 0
    for member, unit in (
        ("tokens_in", "input_mtok"),
        ("tokens_out", "output_mtok"),
        ("tokens_cache_read", "cache_read_mtok"),
        ("tokens_cache_write", "cache_write_mtok"),
        ("tokens_cache_write_1h", "cache_write_1h_mtok"),
    ):
        price = prices.price(report.model, unit)
        assert price is not None
        total += row.get(member, 0) * price
    return (total + 500_000) // 1_000_000


def test_computed_amount_equals_the_reported_cost_of_a_mixed_run() -> None:
    # The main session writes with 1 hour, its subagents with 5 minutes; both are in modelUsage.
    before = _usage_of({OPUS: _split((1000, 2000, 300_000, 10_000, 40_000), 0.474)})
    now = _usage_of({OPUS: _split((1500, 5000, 900_000, 70_000, 100_000), 1.436)})
    [report] = cost_reports(difference(before, now))
    assert (report.tokens_cache_write, report.tokens_cache_write_1h) == (60_000, 60_000)
    assert report.amount_micros == 962_000
    assert _computed_micros(report) == report.amount_micros


def test_writes_without_a_stated_duration_count_as_5_minutes() -> None:
    # The first part of the session ran on a CLI without the split, so it covers a part only.
    values = _split((0, 0, 0, 100, 200), 0.0)
    values["cacheCreationInputTokens"] = 1000
    old = {k: v for k, v in values.items() if "Ephemeral" not in k}
    [part, none] = cost_reports(_usage_of({OPUS: values, HAIKU: old}))
    assert (part.tokens_cache_write, part.tokens_cache_write_1h) == (800, 200)
    assert (none.tokens_cache_write, none.tokens_cache_write_1h) == (1000, 0)


def test_the_1_hour_count_never_exceeds_the_writes_of_the_run() -> None:
    # usage.json of an older runner has no split: only this run's writes can count as 1 hour.
    before = _usage_of({OPUS: _split((10, 10, 0, 0, 500), 0.1)})
    unsplit = {OPUS: ModelUsage(10, 10, 0, 500, Decimal("0.1"))}
    now = _usage_of({OPUS: _split((20, 20, 0, 0, 700), 0.2)})
    for stored in (before, unsplit):
        assert difference(stored, now)[OPUS].cache_creation_1h == 200
    # A runtime that states the split no longer (an older CLI took the session over).
    later = {OPUS: ModelUsage(30, 30, 0, 900, Decimal("0.3"))}
    assert difference(now, later)[OPUS] == ModelUsage(10, 10, 0, 200, Decimal("0.1"), 0)


def test_store_and_transcript_keep_the_1_hour_count(tmp_path: Path) -> None:
    models = {OPUS: _split((1, 2, 3, 4, 5), 0.01)}
    path = tmp_path / "s.jsonl"
    path.write_text(json.dumps({"type": "cost-state", "modelUsage": models}) + "\n")
    totals = transcript_totals(path)
    assert totals == {OPUS: ModelUsage(1, 2, 3, 9, Decimal("0.01"), 5)}
    store = UsageStore(tmp_path / "sessions" / "s")
    store.rebase(totals)
    assert store.load().values == totals
    store.record("run-1", totals, cost_reports(totals), {})
    assert store.load().values == totals
    pending = store.pending_for("run-1")
    assert pending is not None
    assert (pending[0].tokens_cache_write, pending[0].tokens_cache_write_1h) == (4, 5)
