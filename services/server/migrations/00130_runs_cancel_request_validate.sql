-- SPDX-License-Identifier: Apache-2.0
-- Validates the check of the cancel request that 00129 added NOT VALID (AUD-PKG-Q01-server-runs-agents,
-- docs/operations/upgrade.md rule M5), under migrate.lock_timeout (rule M6), without blocking
-- writes for the scan. Every row written before 00129 has both columns NULL.

-- +goose Up
ALTER TABLE runs VALIDATE CONSTRAINT runs_cancel_request_check;

-- +goose Down
-- A validated constraint cannot become NOT VALID again; the down step of 00129 drops it.
SELECT 1;
