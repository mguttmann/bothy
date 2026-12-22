# FIX-RUNNER-CACHE-WRITE-1H Cache writes with 1 hour have their own count

Cause: the runner reported all of `cacheCreationInputTokens` as `tokens_cache_write`, the count the
server prices with 5 minutes. As long as a model had no prices the server booked the amount of the
CLI; with prices it computes from the tokens (10 12.1), and a 1-hour write costs more than a
5-minute write. The CLI states the split since 2.1.321 (D-FIX-RUNNER-CLI-PIN-321-3 listed the
members as not mapped).

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-CACHE-WRITE-1H-1 | 2026-12-22 | The split comes from `cacheCreationEphemeral1hInputTokens` of `modelUsage`, in a `result` and in a `cost-state` line. The runner does not add up `message.usage` for it. | It is the same cumulative count per model as the other tokens, contains the subagents and needs no protection against counting a request twice. `message.usage` lacks requests that are in no transcript of the session. |
| D-FIX-RUNNER-CACHE-WRITE-1H-2 | 2026-12-22 | A side of the difference without the split counts it as 0, and the 1-hour part of a run is limited to the cache writes of the run. Writes without a stated duration count as 5 minutes. | The CLI itself counts the split from 0 when it resumes a session of an older version. The rule for an unstated duration is the one of 10 12.3. Deriving the split from `costUSD` would turn a price difference into tokens. |
| D-FIX-RUNNER-CACHE-WRITE-1H-3 | 2026-12-22 | A `usage.json` without the split needs no migration. | Before a resume the runner takes the totals from the transcript, which have the split. Only a run that is open while the runner is updated can count earlier 1-hour writes of its session, at most up to its own cache writes. |
| D-FIX-RUNNER-CACHE-WRITE-1H-4 | 2026-12-22 | A run without session totals (its process was killed) takes the split from `message.usage.cache_creation`, as its amount already did. | Tokens and amount come from the same source. |
| D-FIX-RUNNER-CACHE-WRITE-1H-5 | 2026-12-22 | Entries booked before this change stay as they are. | A booking is never recomputed (10 12.1). |

Not covered: `costUSD` contains web search requests and possible surcharges; a report has no count
for them, so the computed amount leaves them out (10 12.3). The largest known case is Claude Haiku
5.5: the CLI prices a request with more than 100,000 prompt tokens at five times the base price,
and the price table has no such tier.

Open minor points for the next change in this area:

- A price tier for long prompts, before Claude Haiku 5.5 runs with long prompts.
- `HAIKU` in `tests/unit/test_usage.py` names a model without the split; the name misleads.
- The Hermes adapter expects pairs in `cache_write_by_ttl`; another form in a later Hermes would
  raise in the hook.
