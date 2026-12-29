-- SPDX-License-Identifier: Apache-2.0
-- Queries of cloud_places and cloud_settings (docs/spec/28-cloud-agents.md 16, 17.4).

-- name: GetChannelPlace :one
SELECT id, channel_id, thread_id, place, reason, updated_at FROM cloud_places WHERE channel_id = @channel_id;

-- name: GetThreadPlace :one
SELECT id, channel_id, thread_id, place, reason, updated_at FROM cloud_places WHERE thread_id = @thread_id;

-- name: ListPlaces :many
SELECT id, channel_id, thread_id, place, reason, updated_at FROM cloud_places
WHERE sqlc.narg(after)::uuid IS NULL OR id > sqlc.narg(after)::uuid
ORDER BY id LIMIT @row_limit;

-- name: UpsertChannelPlace :exec
INSERT INTO cloud_places (id, channel_id, place, reason, updated_at) VALUES (@id, @channel_id, @place, @reason, @updated_at)
ON CONFLICT (channel_id) DO UPDATE SET place = EXCLUDED.place, reason = EXCLUDED.reason, updated_at = EXCLUDED.updated_at;

-- name: UpsertThreadPlace :exec
INSERT INTO cloud_places (id, thread_id, place, reason, updated_at) VALUES (@id, @thread_id, @place, @reason, @updated_at)
ON CONFLICT (thread_id) DO UPDATE SET place = EXCLUDED.place, reason = EXCLUDED.reason, updated_at = EXCLUDED.updated_at;

-- name: DeleteChannelPlace :exec
DELETE FROM cloud_places WHERE channel_id = @channel_id;

-- name: DeleteThreadPlace :exec
DELETE FROM cloud_places WHERE thread_id = @thread_id;

-- name: GetSettings :one
SELECT id, starts_paused, default_place, max_sessions, max_sessions_per_account, max_orders_per_run, max_orders_per_day,
       version, updated_at
FROM cloud_settings;

-- name: LockSettings :one
SELECT version FROM cloud_settings FOR UPDATE;

-- name: UpdateSettings :exec
UPDATE cloud_settings SET starts_paused = @starts_paused, default_place = @default_place, max_sessions = @max_sessions,
    max_sessions_per_account = @max_sessions_per_account, max_orders_per_run = @max_orders_per_run,
    max_orders_per_day = @max_orders_per_day, version = version + 1, updated_at = @updated_at;
