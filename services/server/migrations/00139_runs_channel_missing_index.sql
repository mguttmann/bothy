-- +goose NO TRANSACTION
-- SPDX-License-Identifier: Apache-2.0
-- The runs without a channel (V3-79): runs.channel_backfill reads them in keyset pages by id, and
-- the history and active-run reads add them to the rows of the visible channels until they are
-- filled. The set is small once the backfill ran (the runs of the last pass). Built CONCURRENTLY
-- outside a transaction (upgrade.md rule M4). Additive only.

-- +goose Up
DROP INDEX CONCURRENTLY IF EXISTS runs_channel_missing_idx;
CREATE INDEX CONCURRENTLY runs_channel_missing_idx ON runs (id) WHERE channel_id IS NULL;

-- +goose Down
DROP INDEX CONCURRENTLY IF EXISTS runs_channel_missing_idx;
