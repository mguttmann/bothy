-- +goose NO TRANSACTION
-- SPDX-License-Identifier: Apache-2.0
-- Index for the runs a person triggered (docs/spec/03-data-model.md runs, plan row V3-80, issue
-- 1067): the privacy export (docs/spec/20-privacy.md section 5.2) reads the runs of the person in
-- keyset pages (queued_at, id), and the foreign key to principals (ON DELETE RESTRICT) checks the
-- same column. Runs are never deleted, so without this index every page reads the whole table.
--
-- Built CONCURRENTLY outside a transaction (upgrade.md rule M4), one index per file; the
-- DROP ... IF EXISTS before the build removes an invalid leftover of an interrupted build.
-- Additive only: the previous binary keeps working.

-- +goose Up
DROP INDEX CONCURRENTLY IF EXISTS runs_triggered_by_idx;
CREATE INDEX CONCURRENTLY runs_triggered_by_idx ON runs (triggered_by, queued_at, id);

-- +goose Down
DROP INDEX CONCURRENTLY IF EXISTS runs_triggered_by_idx;
