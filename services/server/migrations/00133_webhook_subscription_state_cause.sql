-- SPDX-License-Identifier: Apache-2.0
-- The system cause of the state of an outgoing subscription becomes stored state
-- (AUD-PKG-Q11-server-contract-api, issue 803; docs/spec/03-data-model.md section 4.11,
-- docs/api/webhooks.md section 5): state_cause names why the server disabled or paused the
-- subscription (gone, max_consecutive_failures, retry_max_age, gap, max_pending, app_uninstalled),
-- and gap_from_seq and gap_to_seq the lost range of a gap. The owner's pause or resume clears all
-- three, so WebhookSubscription shows the cause instead of a guess of the client.
--
-- Expand only (upgrade.md rules M3, M5 and M8): three nullable columns without a default rewrite
-- nothing, and the check is added NOT VALID; 00134 validates it without blocking writes. A server
-- of the previous release neither reads nor writes the columns; its subscriptions keep NULL.

-- +goose Up
ALTER TABLE webhook_subscriptions ADD COLUMN state_cause text;
ALTER TABLE webhook_subscriptions ADD COLUMN gap_from_seq bigint;
ALTER TABLE webhook_subscriptions ADD COLUMN gap_to_seq bigint;
ALTER TABLE webhook_subscriptions ADD CONSTRAINT webhook_subscriptions_state_cause_check
    CHECK ((state_cause IS NULL OR state_cause IN
            ('gone', 'max_consecutive_failures', 'retry_max_age', 'gap', 'max_pending', 'app_uninstalled'))
        AND (gap_from_seq IS NULL) = (gap_to_seq IS NULL)
        AND (gap_from_seq IS NULL OR state_cause = 'gap')) NOT VALID;

-- +goose Down
ALTER TABLE webhook_subscriptions DROP CONSTRAINT webhook_subscriptions_state_cause_check;
ALTER TABLE webhook_subscriptions DROP COLUMN gap_to_seq;
ALTER TABLE webhook_subscriptions DROP COLUMN gap_from_seq;
ALTER TABLE webhook_subscriptions DROP COLUMN state_cause;
