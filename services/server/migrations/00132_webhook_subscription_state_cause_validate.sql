-- SPDX-License-Identifier: Apache-2.0
-- Validates the check of the subscription cause that 00131 added NOT VALID
-- (AUD-PKG-Q11-server-contract-api, docs/operations/upgrade.md rule M5), under
-- migrate.lock_timeout (rule M6), without blocking writes for the scan. Every row written before
-- 00131 has the three columns NULL.

-- +goose Up
ALTER TABLE webhook_subscriptions VALIDATE CONSTRAINT webhook_subscriptions_state_cause_check;

-- +goose Down
-- A validated constraint cannot become NOT VALID again; the down step of 00131 drops it.
SELECT 1;
