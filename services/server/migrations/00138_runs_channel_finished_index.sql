-- +goose NO TRANSACTION
-- SPDX-License-Identifier: Apache-2.0
-- The run history by channel (V3-79, listRunHistory, docs/spec/25-visualization.md 6.7): the
-- finished runs of the visible channels, newest end first. The partial index serves the keyset
-- (finished_at DESC, id DESC) per channel. Built CONCURRENTLY outside a transaction (upgrade.md
-- rule M4); the DROP ... IF EXISTS before the build removes an invalid leftover of an interrupted
-- build. Additive only.

-- +goose Up
DROP INDEX CONCURRENTLY IF EXISTS runs_channel_finished_idx;
CREATE INDEX CONCURRENTLY runs_channel_finished_idx ON runs (channel_id, finished_at DESC, id DESC)
    WHERE state IN ('completed', 'failed', 'cancelled');

-- +goose Down
DROP INDEX CONCURRENTLY IF EXISTS runs_channel_finished_idx;
