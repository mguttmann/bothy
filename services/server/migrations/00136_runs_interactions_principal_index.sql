-- +goose NO TRANSACTION
-- SPDX-License-Identifier: Apache-2.0
-- Index for the interactions a person submitted in time order (docs/spec/03-data-model.md
-- interactions, plan row V3-80, issue 1067): the privacy export (docs/spec/20-privacy.md section
-- 5.2) reads them in keyset pages (created_at, id). The unique key (principal_id,
-- client_interaction_id) finds the rows of the person but not in this order, so every page would
-- read and sort all of them.
--
-- Built CONCURRENTLY outside a transaction (upgrade.md rule M4), one index per file; the
-- DROP ... IF EXISTS before the build removes an invalid leftover of an interrupted build.
-- Additive only: the previous binary keeps working.

-- +goose Up
DROP INDEX CONCURRENTLY IF EXISTS interactions_principal_created_idx;
CREATE INDEX CONCURRENTLY interactions_principal_created_idx ON interactions (principal_id, created_at, id);

-- +goose Down
DROP INDEX CONCURRENTLY IF EXISTS interactions_principal_created_idx;
