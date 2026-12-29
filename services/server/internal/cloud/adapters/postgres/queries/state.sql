-- SPDX-License-Identifier: Apache-2.0
-- Queries of cloud_accounts, cloud_account_usage, cloud_sessions, cloud_log_entries,
-- cloud_account_tasks and cloud_services (docs/spec/28-cloud-agents.md 17).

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
    seven_day_percent, seven_day_resets_at, login_expires_at, next_account, updated_at)
VALUES (@id, @label, @cloud_enabled, @local_login, @local_login_since, sqlc.narg(usage_read_at), sqlc.narg(five_hour_percent), sqlc.narg(five_hour_resets_at),
    sqlc.narg(seven_day_percent), sqlc.narg(seven_day_resets_at), sqlc.narg(login_expires_at),
    COALESCE(sqlc.narg(next_account)::boolean, false), @updated_at)
ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label, cloud_enabled = EXCLUDED.cloud_enabled, local_login = EXCLUDED.local_login,
    local_login_since = EXCLUDED.local_login_since,
    next_account = COALESCE(sqlc.narg(next_account)::boolean, a.next_account),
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

-- name: EndNextAccount :exec
UPDATE cloud_accounts SET next_account = false WHERE next_account AND id <> @id;

-- name: DeleteAccount :exec
DELETE FROM cloud_accounts WHERE id = @id AND NOT paused;

-- A paused account keeps its ID and the pause, nothing else.
-- name: KeepPauseOfAccount :exec
UPDATE cloud_accounts SET removed_at = @removed_at, label = 'removed', cloud_enabled = false, local_login = 'none',
    usage_read_at = NULL, five_hour_percent = NULL, five_hour_resets_at = NULL, seven_day_percent = NULL,
    seven_day_resets_at = NULL, login_expires_at = NULL, next_account = false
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

-- An entry that is older than the stored one is skipped. state_since moves with the state, and in a
-- state that ended or waits for the owner with every later change too: the service reports only the last
-- state, so the same name can be a new end or a new need. An
-- answer holds only for its message. An end takes a stop away unless the stop is newer: that one means
-- work of after the end. The mark that the owner put an end away holds for that end only.
-- name: UpsertSession :exec
INSERT INTO cloud_sessions AS s (id, state, state_since, thread_id, account_id, branch, session_ref, pull_request_url, unclear_message_id, changed_at, created_at, updated_at)
VALUES (@id, @state, @changed_at, sqlc.narg(thread_id), sqlc.narg(account_id), sqlc.narg(branch), sqlc.narg(session_ref), sqlc.narg(pull_request_url), sqlc.narg(unclear_message_id), @changed_at,
    @now, @now)
ON CONFLICT (id) DO UPDATE SET state = EXCLUDED.state,
    state_since = CASE WHEN s.state = EXCLUDED.state AND (s.changed_at = EXCLUDED.changed_at OR NOT (@ended::boolean OR @owner_acts::boolean)) THEN s.state_since ELSE EXCLUDED.state_since END,
    thread_id = EXCLUDED.thread_id, account_id = EXCLUDED.account_id, branch = EXCLUDED.branch,
    send_again = CASE WHEN EXCLUDED.unclear_message_id = s.unclear_message_id THEN s.send_again END,
    unclear_message_id = EXCLUDED.unclear_message_id,
    stop_requested_at = CASE WHEN @ended::boolean AND s.stop_requested_at <= EXCLUDED.changed_at THEN NULL ELSE s.stop_requested_at END,
    dismissed_at = CASE WHEN s.state = EXCLUDED.state AND s.changed_at = EXCLUDED.changed_at THEN s.dismissed_at END,
    session_ref = EXCLUDED.session_ref, pull_request_url = EXCLUDED.pull_request_url, changed_at = EXCLUDED.changed_at, updated_at = EXCLUDED.updated_at
WHERE EXCLUDED.changed_at >= s.changed_at;

-- The last wish counts: its time tells the service which work it means.
-- name: StopSession :exec
UPDATE cloud_sessions SET stop_requested_at = @at WHERE id = @id AND state = ANY(@states::text[]);

-- The owner saw state_since with the precision of the API. A repetition keeps the first time.
-- name: DismissSession :execrows
UPDATE cloud_sessions SET dismissed_at = COALESCE(dismissed_at, @at) WHERE id = @id AND state = ANY(@states::text[])
  AND date_trunc('milliseconds', state_since) = date_trunc('milliseconds', @state_since::timestamptz);

-- name: AnswerMessage :execrows
UPDATE cloud_sessions SET send_again = @send_again::boolean WHERE id = @id AND unclear_message_id = @message_id::text;

-- name: ListStopRequests :many
SELECT id, stop_requested_at FROM cloud_sessions WHERE stop_requested_at IS NOT NULL ORDER BY id;

-- name: ListMessageAnswers :many
SELECT id, unclear_message_id, send_again FROM cloud_sessions WHERE send_again IS NOT NULL ORDER BY id;

-- name: GetSession :one
SELECT * FROM cloud_sessions WHERE id = @id;

-- Nobody has to act about a dismissed session, so it is looked for among other states.
-- name: ListSessions :many
SELECT * FROM cloud_sessions
WHERE state = ANY(CASE WHEN dismissed_at IS NULL THEN @states::text[] ELSE @dismissed_states::text[] END)
  AND (sqlc.narg(thread_id)::uuid IS NULL OR thread_id = sqlc.narg(thread_id)::uuid)
  AND (sqlc.narg(before_at)::timestamptz IS NULL OR (created_at, id) < (sqlc.narg(before_at)::timestamptz, sqlc.narg(before_id)::uuid))
ORDER BY created_at DESC, id DESC LIMIT @row_limit;

-- name: InsertLogEntry :exec
INSERT INTO cloud_log_entries (id, occurred_at, action, subject, subject_id, code)
VALUES (@id, @occurred_at, @action, @subject, sqlc.narg(subject_id), @code) ON CONFLICT (id) DO NOTHING;

-- name: ListLog :many
SELECT * FROM cloud_log_entries
WHERE (sqlc.narg(before_at)::timestamptz IS NULL OR (occurred_at, id) < (sqlc.narg(before_at)::timestamptz, sqlc.narg(before_id)::uuid))
  AND (sqlc.narg(subject_id)::uuid IS NULL OR subject_id = sqlc.narg(subject_id)::uuid)
ORDER BY occurred_at DESC, id DESC LIMIT @row_limit;

-- A new task ends the open one it takes the place of: one switch and one new account at a time, and
-- one removal and one sign-in per account. One past its time is over already.
-- name: ReplaceAccountTask :exec
UPDATE cloud_account_tasks SET state = 'refused', code = 'replaced', link = NULL, link_expires_at = NULL, updated_at = @at
WHERE state IN ('waiting', 'link', 'checking') AND expires_at > @at AND kind = @kind
  AND (kind IN ('activate', 'add') OR account_id = sqlc.narg(account_id)::uuid);

-- name: InsertAccountTask :exec
INSERT INTO cloud_account_tasks (id, kind, account_id, label, created_at, expires_at, updated_at)
VALUES (@id, @kind, sqlc.narg(account_id), sqlc.narg(label), @created_at, @expires_at, @created_at);

-- name: GetAccountTask :one
SELECT * FROM cloud_account_tasks WHERE id = @id;

-- name: ListAccountTasks :many
SELECT * FROM cloud_account_tasks ORDER BY created_at DESC, id DESC LIMIT @row_limit;

-- name: ListOpenAccountTasks :many
SELECT * FROM cloud_account_tasks
WHERE state IN ('waiting', 'link', 'checking') AND expires_at > @now AND (service_id IS NULL OR service_id = @service_id::uuid)
ORDER BY created_at, id;

-- name: UpdateAccountTask :exec
UPDATE cloud_account_tasks SET state = @state, code = sqlc.narg(code), link = sqlc.narg(link), link_expires_at = sqlc.narg(link_expires_at),
    service_id = sqlc.narg(service_id), account_id = sqlc.narg(account_id), answers = @answers, used_links = @used_links::bytea[], updated_at = @updated_at
WHERE id = @id;

-- Absent members keep what the service said before.
-- name: UpsertService :exec
INSERT INTO cloud_services AS s (id, version, report_interval_seconds, alerts, updated_at)
VALUES (@id, sqlc.narg(version), sqlc.narg(report_interval_seconds), COALESCE(sqlc.narg(alerts)::jsonb, '[]'), @updated_at)
ON CONFLICT (id) DO UPDATE SET version = COALESCE(EXCLUDED.version, s.version),
    report_interval_seconds = COALESCE(EXCLUDED.report_interval_seconds, s.report_interval_seconds),
    alerts = COALESCE(sqlc.narg(alerts)::jsonb, s.alerts), updated_at = EXCLUDED.updated_at;

-- name: ListServices :many
SELECT * FROM cloud_services ORDER BY id;
