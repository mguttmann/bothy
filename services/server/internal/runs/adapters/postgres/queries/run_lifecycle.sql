-- SPDX-License-Identifier: Apache-2.0
-- The lifecycle of a run after its delivery (M2-09): start, renewal, wait, end, cancellation,
-- revocation and orphans. Every change locks the run row first (LockRun of delivery.sql) and
-- swaps through TransitionRun or RecordDelivery; several runs are locked in ascending id (03
-- section 6.3). runs has no channel_id; the runs are named by the request, the revoking change,
-- the disabled agent or the job (tools/lint/sql_visibility.yaml).

-- name: LockActiveRunsByStarter :many
-- The active runs started by one of the principals whose access changed, locked in ascending id
-- (R-SY-11); the subscriber keeps those whose channel the principal lost.
SELECT * FROM runs
WHERE state IN ('queued', 'running', 'waiting_input') AND triggered_by = ANY (sqlc.arg(principal_ids)::uuid[])
ORDER BY id
FOR UPDATE;

-- name: LockActiveRunsByThreads :many
-- The active runs of the threads of a channel that became read-only (M8-03, 05
-- channel.read_only.set), locked in ascending id; the partial unique index runs_thread_active_key
-- serves it. chat names the threads, because runs has no channel_id.
SELECT * FROM runs
WHERE state IN ('queued', 'running', 'waiting_input') AND thread_id = ANY (sqlc.arg(thread_ids)::uuid[])
ORDER BY id
FOR UPDATE;

-- name: LockActiveRunsByAgent :many
-- The active runs of a disabled agent, locked in ascending id (09 2.1); the index
-- runs_state_agent_active_idx serves it.
SELECT * FROM runs
WHERE state IN ('queued', 'running', 'waiting_input') AND agent_id = sqlc.arg(agent_id)
ORDER BY id
FOR UPDATE;

-- name: OrphanCandidates :many
-- One page of the started active runs for the job runs.stall_check, ascending by id after
-- after_id, with only the columns the job decides on (issue 1067); at most one per thread
-- (R-DM-14). No lock, because each run is decided again under its own lock (LockRun).
SELECT id, thread_id, agent_id, triggered_by, state, version, queued_at, started_at, stall_warned_at, last_progress_at,
    cancel_requested_at
FROM runs
WHERE state IN ('running', 'waiting_input') AND id > sqlc.arg(after_id)::uuid
ORDER BY id
LIMIT sqlc.arg(row_limit);

-- name: OverdueQueuedRuns :many
-- The queued runs whose job of runs.queued_expiry, runs.invocation_hold_timeout or
-- runs.cancel_timeout is overdue, for the reconciliation of runs.stall_check (issue 1048): queued
-- at or before expired_before, held until at or before now, or a cancel request at or before
-- cancel_before. At most row_limit in ascending id; the index runs_state_agent_active_idx serves
-- the state. No lock: each use case locks and decides again.
SELECT id FROM runs
WHERE state = 'queued'
    AND (queued_at <= sqlc.arg(expired_before)::timestamptz
        OR invocation_held_until <= sqlc.arg(now)::timestamptz
        OR cancel_requested_at <= sqlc.arg(cancel_before)::timestamptz)
ORDER BY id
LIMIT sqlc.arg(row_limit);

-- name: RequestRunCancel :one
-- Stores the first cancel request of an active run that keeps its state until the adapter or
-- runs.cancel_timeout ends it (09 section 8, issue 1043): time and reason, without a version step,
-- because the run document does not show it. No row: the run has a request already or has ended.
-- The caller holds the row lock.
UPDATE runs
SET cancel_requested_at = sqlc.arg(at)::timestamptz, cancel_reason = sqlc.arg(reason)::text
WHERE id = sqlc.arg(id) AND cancel_requested_at IS NULL AND state IN ('queued', 'running', 'waiting_input')
RETURNING *;

-- name: MarkRunStalled :one
-- The stall marking of runs.stall_check (09 5.5, M2-51 design note 5): the locked run is still
-- running at the version the job read, made no progress since stalled_before and has no notice
-- yet; it gets the notice and one version step. No row: the run changed in between and is skipped.
UPDATE runs
SET stall_warned_at = sqlc.arg(at)::timestamptz,
    version = version + 1
WHERE id = sqlc.arg(id) AND version = sqlc.arg(version) AND state = 'running'
    AND stall_warned_at IS NULL AND last_progress_at < sqlc.arg(stalled_before)::timestamptz
RETURNING *;

-- name: LockQueuedRunsOfAgent :many
-- The queued runs of one agent for the wait reasons of its heartbeat (09 4.8 and 5.2.1,
-- F-WARTESCHLANGE-GRUND), locked in ascending id; runs_state_agent_active_idx serves it.
SELECT * FROM runs
WHERE state = 'queued' AND agent_id = sqlc.arg(agent_id)
ORDER BY id
FOR UPDATE;

-- name: SetQueuedReason :one
-- The wait reason of a locked queued run (09 5.2.1): an empty reason stores NULL; version rises by
-- one. No row: the run is no longer queued.
UPDATE runs
SET state_reason = NULLIF(sqlc.arg(reason)::text, ''), version = version + 1
WHERE id = sqlc.arg(id) AND state = 'queued'
RETURNING *;
