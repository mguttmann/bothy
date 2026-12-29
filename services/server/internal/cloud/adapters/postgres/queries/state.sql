-- SPDX-License-Identifier: Apache-2.0
-- Queries of cloud_accounts, cloud_account_usage, cloud_sessions and cloud_log_entries
-- (docs/spec/28-cloud-agents.md 17).

-- name: ListAccounts :many
SELECT * FROM cloud_accounts ORDER BY label, id;

-- name: GetAccount :one
SELECT * FROM cloud_accounts WHERE id = @id;

-- name: PausedAccountIDs :many
SELECT id FROM cloud_accounts WHERE paused ORDER BY id;

-- name: SetAccountPaused :one
UPDATE cloud_accounts SET paused = @paused WHERE id = @id RETURNING *;

-- An older reading than the stored one changes nothing of the usage; the wish paused is never touched.
-- name: UpsertAccount :exec
INSERT INTO cloud_accounts AS a (id, label, use, active_local, usage_read_at, five_hour_percent, five_hour_resets_at,
    seven_day_percent, seven_day_resets_at, login_expires_at, updated_at)
VALUES (@id, @label, @use, @active_local, sqlc.narg(usage_read_at), sqlc.narg(five_hour_percent), sqlc.narg(five_hour_resets_at),
    sqlc.narg(seven_day_percent), sqlc.narg(seven_day_resets_at), sqlc.narg(login_expires_at), @updated_at)
ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label, use = EXCLUDED.use, active_local = EXCLUDED.active_local,
    login_expires_at = EXCLUDED.login_expires_at, updated_at = EXCLUDED.updated_at,
    usage_read_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.usage_read_at ELSE a.usage_read_at END,
    five_hour_percent = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.five_hour_percent ELSE a.five_hour_percent END,
    five_hour_resets_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.five_hour_resets_at ELSE a.five_hour_resets_at END,
    seven_day_percent = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.seven_day_percent ELSE a.seven_day_percent END,
    seven_day_resets_at = CASE WHEN EXCLUDED.usage_read_at >= COALESCE(a.usage_read_at, '-infinity') THEN EXCLUDED.seven_day_resets_at ELSE a.seven_day_resets_at END;

-- name: DeleteAccount :exec
DELETE FROM cloud_accounts WHERE id = @id;

-- name: AddUsage :exec
INSERT INTO cloud_account_usage AS u (id, account_id, hour, five_hour_percent, seven_day_percent)
VALUES (@id, @account_id, @hour, sqlc.narg(five_hour_percent), sqlc.narg(seven_day_percent))
ON CONFLICT (account_id, hour) DO UPDATE SET
    five_hour_percent = GREATEST(u.five_hour_percent, EXCLUDED.five_hour_percent),
    seven_day_percent = GREATEST(u.seven_day_percent, EXCLUDED.seven_day_percent);

-- name: ListUsage :many
SELECT hour, five_hour_percent, seven_day_percent FROM cloud_account_usage
WHERE account_id = @account_id AND hour >= @from_hour AND hour < @to_hour ORDER BY hour;

-- An entry that is older than the stored one is skipped; state_since moves only with the state.
-- name: UpsertSession :exec
INSERT INTO cloud_sessions AS s (id, state, state_since, thread_id, account_id, branch, session_ref, changed_at, created_at, updated_at)
VALUES (@id, @state, @changed_at, sqlc.narg(thread_id), sqlc.narg(account_id), sqlc.narg(branch), sqlc.narg(session_ref), @changed_at,
    @now, @now)
ON CONFLICT (id) DO UPDATE SET state = EXCLUDED.state,
    state_since = CASE WHEN s.state = EXCLUDED.state THEN s.state_since ELSE EXCLUDED.state_since END,
    thread_id = EXCLUDED.thread_id, account_id = EXCLUDED.account_id, branch = EXCLUDED.branch,
    session_ref = EXCLUDED.session_ref, changed_at = EXCLUDED.changed_at, updated_at = EXCLUDED.updated_at
WHERE EXCLUDED.changed_at >= s.changed_at;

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
