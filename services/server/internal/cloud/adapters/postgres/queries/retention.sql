-- SPDX-License-Identifier: Apache-2.0
-- Queries of the retention participant (docs/spec/20-privacy.md 2, retention.cloud).

-- name: ExpiredUsage :many
SELECT id FROM cloud_account_usage WHERE hour < @cutoff ORDER BY hour, id LIMIT @row_limit;

-- name: DeleteExpiredUsage :execrows
DELETE FROM cloud_account_usage WHERE id = @id AND hour < @cutoff;

-- name: ExpiredSessions :many
SELECT id FROM cloud_sessions WHERE updated_at < @cutoff ORDER BY updated_at, id LIMIT @row_limit;

-- name: DeleteExpiredSession :execrows
DELETE FROM cloud_sessions WHERE id = @id AND updated_at < @cutoff;

-- name: ExpiredLogEntries :many
SELECT id FROM cloud_log_entries WHERE occurred_at < @cutoff ORDER BY occurred_at, id LIMIT @row_limit;

-- name: DeleteExpiredLogEntry :execrows
DELETE FROM cloud_log_entries WHERE id = @id AND occurred_at < @cutoff;

-- name: ExpiredAccountTasks :many
SELECT id FROM cloud_account_tasks WHERE created_at < @cutoff ORDER BY created_at, id LIMIT @row_limit;

-- name: DeleteExpiredAccountTask :execrows
DELETE FROM cloud_account_tasks WHERE id = @id AND created_at < @cutoff;

-- name: ExpiredServices :many
SELECT id FROM cloud_services WHERE updated_at < @cutoff ORDER BY updated_at, id LIMIT @row_limit;

-- name: DeleteExpiredService :execrows
DELETE FROM cloud_services WHERE id = @id AND updated_at < @cutoff;
