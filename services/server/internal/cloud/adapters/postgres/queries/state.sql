-- SPDX-License-Identifier: Apache-2.0
-- Queries of cloud_accounts, cloud_account_usage, cloud_sessions and cloud_log_entries
-- (docs/spec/28-cloud-agents.md 17).

-- name: ListAccounts :many
SELECT * FROM cloud_accounts WHERE removed_at IS NULL ORDER BY label, id;

-- name: GetAccount :one
SELECT * FROM cloud_accounts WHERE id = @id AND removed_at IS NULL;

-- Also a removed account: when it comes back its pause must hold, even if its report is refused.
-- name: PausedAccountIDs :many
SELECT id FROM cloud_accounts WHERE paused ORDER BY id;

-- name: SetAccountPaused :one
UPDATE cloud_accounts SET paused = @paused WHERE id = @id AND removed_at IS NULL RETURNING *;

-- An older reading than the stored one changes nothing of the usage; the wish paused is never touched.
-- name: UpsertAccount :exec
INSERT INTO cloud_accounts AS a (id, label, cloud_enabled, local_login, local_login_since, usage_read_at, five_hour_percent, five_hour_resets_at,
    seven_day_percent, seven_day_resets_at, login_expires_at, updated_at)
VALUES (@id, @label, @cloud_enabled, @local_login, @local_login_since, sqlc.narg(usage_read_at), sqlc.narg(five_hour_percent), sqlc.narg(five_hour_resets_at),
    sqlc.narg(seven_day_percent), sqlc.narg(seven_day_resets_at), sqlc.narg(login_expires_at), @updated_at)
ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label, cloud_enabled = EXCLUDED.cloud_enabled, local_login = EXCLUDED.local_login,
    local_login_since = EXCLUDED.local_login_since,
    removed_at = NULL,
    login_expires_at = EXCLUDED.login_expires_at, updated_at = EXCLUDED.updated_at,
    usage_read_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.usage_read_at ELSE a.usage_read_at END,
    five_hour_percent = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.five_hour_percent ELSE a.five_hour_percent END,
    five_hour_resets_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.five_hour_resets_at ELSE a.five_hour_resets_at END,
    seven_day_percent = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.seven_day_percent ELSE a.seven_day_percent END,
    seven_day_resets_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.seven_day_resets_at ELSE a.seven_day_resets_at END;

-- One login of the local machines is active: a report that names it ends the one before.
-- name: EndActiveLogin :exec
UPDATE cloud_accounts SET local_login = 'available', local_login_since = @since WHERE local_login = 'active' AND id <> @id;

-- name: DeleteAccount :exec
DELETE FROM cloud_accounts WHERE id = @id AND NOT paused;

-- A paused account keeps its ID and the pause, nothing else.
-- name: KeepPauseOfAccount :exec
UPDATE cloud_accounts SET removed_at = @removed_at, label = 'removed', cloud_enabled = false, local_login = 'none',
    usage_read_at = NULL, five_hour_percent = NULL, five_hour_resets_at = NULL, seven_day_percent = NULL,
    seven_day_resets_at = NULL, login_expires_at = NULL
WHERE id = @id AND paused;

-- name: DeleteUsageOfAccount :exec
DELETE FROM cloud_account_usage WHERE account_id = @id;

-- name: AddUsage :exec
INSERT INTO cloud_account_usage AS u (id, account_id, hour, five_hour_percent, seven_day_percent)
VALUES (@id, @account_id, @hour, sqlc.narg(five_hour_percent), sqlc.narg(seven_day_percent))
ON CONFLICT (account_id, hour) DO UPDATE SET
    five_hour_percent = GREATEST(u.five_hour_percent, EXCLUDED.five_hour_percent),
    seven_day_percent = GREATEST(u.seven_day_percent, EXCLUDED.seven_day_percent);

-- name: ListUsage :many
SELECT hour, five_hour_percent, seven_day_percent FROM cloud_account_usage
WHERE account_id = @account_id AND hour >= @from_hour AND hour < @to_hour ORDER BY hour;

-- An entry that is older than the stored one is skipped; state_since moves only with the state. An
-- answer holds only for its message. An end takes a stop away unless the stop is newer: that one means
-- work of after the end.
-- name: UpsertSession :exec
INSERT INTO cloud_sessions AS s (id, state, state_since, thread_id, account_id, branch, session_ref, unclear_message_id, changed_at, created_at, updated_at)
VALUES (@id, @state, @changed_at, sqlc.narg(thread_id), sqlc.narg(account_id), sqlc.narg(branch), sqlc.narg(session_ref), sqlc.narg(unclear_message_id), @changed_at,
    @now, @now)
ON CONFLICT (id) DO UPDATE SET state = EXCLUDED.state,
    state_since = CASE WHEN s.state = EXCLUDED.state THEN s.state_since ELSE EXCLUDED.state_since END,
    thread_id = EXCLUDED.thread_id, account_id = EXCLUDED.account_id, branch = EXCLUDED.branch,
    send_again = CASE WHEN EXCLUDED.unclear_message_id = s.unclear_message_id THEN s.send_again END,
    unclear_message_id = EXCLUDED.unclear_message_id,
    stop_requested_at = CASE WHEN @ended::boolean AND s.stop_requested_at <= EXCLUDED.changed_at THEN NULL ELSE s.stop_requested_at END,
    session_ref = EXCLUDED.session_ref, changed_at = EXCLUDED.changed_at, updated_at = EXCLUDED.updated_at
WHERE EXCLUDED.changed_at >= s.changed_at;

-- The last wish counts: its time tells the service which work it means.
-- name: StopSession :exec
UPDATE cloud_sessions SET stop_requested_at = @at WHERE id = @id AND state = ANY(@states::text[]);

-- name: AnswerMessage :execrows
UPDATE cloud_sessions SET send_again = @send_again::boolean WHERE id = @id AND unclear_message_id = @message_id::text;

-- name: ListStopRequests :many
SELECT id, stop_requested_at FROM cloud_sessions WHERE stop_requested_at IS NOT NULL ORDER BY id;

-- name: ListMessageAnswers :many
SELECT id, unclear_message_id, send_again FROM cloud_sessions WHERE send_again IS NOT NULL ORDER BY id;

-- name: GetSession :one
SELECT * FROM cloud_sessions WHERE id = @id;

-- name: ListSessions :many
SELECT * FROM cloud_sessions
WHERE state = ANY(@states::text[])
  AND (sqlc.narg(thread_id)::uuid IS NULL OR thread_id = sqlc.narg(thread_id)::uuid)
  AND (sqlc.narg(before_at)::timestamptz IS NULL OR (created_at, id) < (sqlc.narg(before_at)::timestamptz, sqlc.narg(before_id)::uuid))
ORDER BY created_at DESC, id DESC LIMIT @row_limit;

-- name: InsertLogEntry :exec
INSERT INTO cloud_log_entries (id, occurred_at, action, subject, subject_id, code)
VALUES (@id, @occurred_at, @action, @subject, sqlc.narg(subject_id), @code) ON CONFLICT (id) DO NOTHING;

-- name: ListLog :many
SELECT * FROM cloud_log_entries
WHERE sqlc.narg(before_at)::timestamptz IS NULL OR (occurred_at, id) < (sqlc.narg(before_at)::timestamptz, sqlc.narg(before_id)::uuid)
ORDER BY occurred_at DESC, id DESC LIMIT @row_limit;
