-- SPDX-License-Identifier: Apache-2.0
-- runs.channel_id (V3-79, docs/spec/03-data-model.md runs, docs/decisions.d/V3-RUNS-BOUNDS.md):
-- the channel of the run's thread, kept by runs so the run history and the active-run lists
-- filter by channel in SQL instead of passing every thread of the visible channels. runs writes
-- it in the transaction of thread.move (chat.ThreadMoved) for every run of the moved thread and
-- fills the rows that have none (new runs and the rows written before this migration) in batches
-- in runs.channel_backfill. NULL means "not filled yet"; every read keeps NULL rows and still
-- resolves each thread through chat, so a NULL or old value never widens what a caller sees.
--
-- Expand only (upgrade.md rules M1 and M3): a nullable column without a default, which the
-- previous binary never reads, added without a table rewrite. No backfill here (rule M7).

-- +goose Up
ALTER TABLE runs ADD COLUMN channel_id uuid;

-- +goose Down
ALTER TABLE runs DROP COLUMN channel_id;
