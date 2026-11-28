-- SPDX-License-Identifier: Apache-2.0
-- The cancel request of an active run becomes stored state (AUD-PKG-Q01-server-runs-agents, issue
-- 1043; docs/spec/03-data-model.md runs, docs/spec/09-agents.md section 8): cancel_requested_at
-- and cancel_reason are set together by the first request that does not end the run at once, so a
-- repeated request writes no second run.cancel_requested and no second runs.cancel_timeout, the
-- reported reason of an adapter's cancelled is checked against it and runs.stall_check finds a
-- request whose job got lost.
--
-- Expand only (upgrade.md rules M3, M5 and M8): two nullable columns without a default rewrite
-- nothing, and the check is added NOT VALID; 00130 validates it without blocking writes. A server
-- of the previous release neither reads nor writes the columns.

-- +goose Up
ALTER TABLE runs ADD COLUMN cancel_requested_at timestamptz;
ALTER TABLE runs ADD COLUMN cancel_reason text;
ALTER TABLE runs ADD CONSTRAINT runs_cancel_request_check
    CHECK ((cancel_requested_at IS NULL) = (cancel_reason IS NULL)
        AND (cancel_reason IS NULL OR cancel_reason IN
            ('user_cancelled', 'access_revoked', 'agent_disabled', 'channel_read_only', 'user_disabled'))) NOT VALID;

-- +goose Down
ALTER TABLE runs DROP CONSTRAINT runs_cancel_request_check;
ALTER TABLE runs DROP COLUMN cancel_reason;
ALTER TABLE runs DROP COLUMN cancel_requested_at;
