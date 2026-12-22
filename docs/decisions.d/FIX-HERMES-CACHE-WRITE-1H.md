# FIX-HERMES-CACHE-WRITE-1H The Hermes adapter reports cache writes with 1 hour

Cause: Hermes' usage summary (plugin hook `post_api_request`) states the granted duration of the
cache writes in `cache_write_by_ttl`, pairs of a duration and a token count. The adapter read only
the sum `cache_write_tokens` and reported it as `tokens_cache_write`, which the server prices with
5 minutes.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-HERMES-CACHE-WRITE-1H-1 | 2026-12-22 | The `1h` pair becomes `tokens_cache_write_1h`, at most the sum of the writes; everything else stays in `tokens_cache_write`. | The price table knows 5 minutes and 1 hour only; an unstated duration counts as 5 minutes (10 12.3). |
| D-FIX-HERMES-CACHE-WRITE-1H-2 | 2026-12-22 | A Hermes without the member reports as before. | The pinned release has it; an older one is no reason to fail. |

A running gateway takes the change with the next update of the adapter.
