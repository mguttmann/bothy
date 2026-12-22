# FIX-OPUS-5-6 Prices of Claude Opus 5.6

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-OPUS-5-6-1 | 2026-12-22 | The start file and the runner's copy gain the five token rows of `claude-opus-5-6` (USD per million tokens: input 4, cache write 5, cache write 1 h 8, cache read 0.20, output 20, the same as Opus 5.5). Source https://platform.claude.com/docs/en/about-claude/pricing, read 2026-12-22T00:18:02Z (`valid_from` equals `retrieved_at`); the model overview page names the identifier. The rows of the other models stay. | Same rules as D-M2-22-20; a model without a price adds nothing to the live cost of a run. |
| D-FIX-OPUS-5-6-2 | 2026-12-22 | No migration writes the rows into a filled `price_table`. | The start file loads once into an empty table and never touches the owner's prices (10 section 12.3). |
| D-FIX-OPUS-5-6-3 | 2026-12-22 | Examples and documentation name `claude-opus-5-6[1m]`. Recordings and tests that only need a model name keep `claude-opus-5-5`. | A recording states what the recorded CLI wrote. |
