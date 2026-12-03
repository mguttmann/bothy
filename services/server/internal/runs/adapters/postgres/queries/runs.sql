-- SPDX-License-Identifier: Apache-2.0
-- runs (docs/spec/03-data-model.md section 4.8, M2-05). runs.channel_id is a copy of the channel
-- of the run's thread that runs keeps (V3-79), NULL until runs.channel_backfill filled it: every
-- read follows the visibility rule of docs/DECISIONS.md D-M2-05-9 as changed by V3-RUNS-BOUNDS
-- (07 section 7.4 rule 1). It reads the rows of one thread or run whose visibility the use case
-- checked first, the active or finished runs of the visible channels (plus the rows without a
-- channel) whose threads the use case resolves again through the chat port and filters by Scope,
-- or (the gauge) all active runs without a principal. tools/lint/sql_visibility.yaml lists each
-- read.

-- name: InsertRun :one
-- The conflict target names the predicate of runs_thread_active_key: a thread with an active run
-- gets no second one (R-DM-14), and no row comes back.
-- invocation_held_until is the release time of a held agent.invocation, NULL when not held (M3-07);
-- state_reason is then the wait reason invocation_held (09 5.2.1), NULL otherwise.
-- triggering_wake_id is the wake-up of a wake run (AR-04), NULL otherwise.
INSERT INTO runs (id, thread_id, agent_id, trigger_kind, triggering_message_id, triggering_command_id, triggering_interaction_id,
    triggering_wake_id, triggered_by, state, state_reason, version, billing_mode_expected, invocation_jti, queued_at, invocation_held_until)
VALUES (sqlc.arg(id), sqlc.arg(thread_id), sqlc.arg(agent_id), sqlc.arg(trigger_kind), sqlc.narg(triggering_message_id),
    sqlc.narg(triggering_command_id), sqlc.narg(triggering_interaction_id), sqlc.narg(triggering_wake_id), sqlc.arg(triggered_by), 'queued',
    sqlc.narg(state_reason), 1, sqlc.arg(billing_mode_expected), sqlc.arg(invocation_jti), sqlc.arg(queued_at),
    sqlc.narg(invocation_held_until))
ON CONFLICT (thread_id) WHERE state IN ('queued', 'running', 'waiting_input') DO NOTHING
RETURNING *;

-- name: GetRun :one
SELECT * FROM runs WHERE id = sqlc.arg(id);

-- name: ActiveRunOfThread :one
-- The partial unique index runs_thread_active_key serves this; at most one row exists.
SELECT * FROM runs
WHERE thread_id = sqlc.arg(thread_id) AND state IN ('queued', 'running', 'waiting_input');

-- name: CompletedRunOfAgent :one
-- Whether the agent completed a run in the thread: a fixed thread operator that is no longer the
-- channel's operator keeps triggering only then (09 3.4 step 4a, addendum of 2026-10-30). The
-- thread prefix of runs_thread_queued_idx serves the lookup; only the boolean leaves.
SELECT EXISTS (
    SELECT 1 FROM runs
    WHERE thread_id = sqlc.arg(thread_id) AND agent_id = sqlc.arg(agent_id) AND state = 'completed'
);

-- name: TransitionRun :one
-- The compare-and-swap of 03 runs: only the row with the expected state and version moves, and
-- the UPDATE holds its row lock until the commit. started_at keeps its first value (waiting_input
-- -> running starts nothing new); an end state stamps finished_at and the milliseconds since
-- started_at, NULL for a run that never started.
UPDATE runs
SET state = sqlc.arg(to_state)::text,
    state_reason = NULLIF(sqlc.arg(reason)::text, ''),
    version = version + 1,
    started_at = CASE WHEN sqlc.arg(to_state)::text = 'running'
        THEN COALESCE(started_at, sqlc.arg(at)::timestamptz) ELSE started_at END,
    finished_at = CASE WHEN sqlc.arg(to_state)::text IN ('completed', 'failed', 'cancelled')
        THEN sqlc.arg(at)::timestamptz ELSE finished_at END,
    duration_ms = CASE WHEN sqlc.arg(to_state)::text IN ('completed', 'failed', 'cancelled') AND started_at IS NOT NULL
        THEN floor(extract(epoch FROM (sqlc.arg(at)::timestamptz - started_at)) * 1000)::bigint ELSE duration_ms END,
    -- The columns a start, a wait or an end of M2-09 store with the same swap; NULL keeps the
    -- column. A start stores started_jti and clears renewed_from_jti (09 4.5.1).
    started_jti = COALESCE(sqlc.narg(started_jti)::uuid, started_jti),
    renewed_from_jti = CASE WHEN sqlc.narg(started_jti)::uuid IS NOT NULL THEN NULL ELSE renewed_from_jti END,
    -- A start or resume (started_jti given) is progress: runs.stall_check measures run.stall_after
    -- from it (09 5.5, M2-51).
    last_progress_at = CASE WHEN sqlc.narg(started_jti)::uuid IS NOT NULL THEN sqlc.arg(at)::timestamptz ELSE last_progress_at END,
    billing_mode_used = COALESCE(sqlc.narg(billing_mode_used)::text, billing_mode_used),
    billing_evidence = COALESCE(sqlc.narg(billing_evidence)::jsonb, billing_evidence),
    model = COALESCE(sqlc.narg(model)::text, model),
    status_line = COALESCE(sqlc.narg(status_line)::text, status_line),
    metrics = COALESCE(sqlc.narg(metrics)::jsonb, metrics),
    summary = COALESCE(sqlc.narg(summary)::text, summary),
    -- The cost columns of a finish that booked costs (M2-22); NULL keeps them, so a finish
    -- without costs leaves what the live /cost patches stored.
    cost_micros = COALESCE(sqlc.narg(cost_micros)::bigint, cost_micros),
    currency = COALESCE(sqlc.narg(currency)::text, currency),
    cost_is_estimate = COALESCE(sqlc.narg(cost_is_estimate)::boolean, cost_is_estimate)
WHERE id = sqlc.arg(id) AND state = sqlc.arg(from_state)::text AND version = sqlc.arg(version)
RETURNING *;

-- name: ThreadRuns :many
-- Keyset (queued_at DESC, id DESC) over the index runs_thread_queued_idx; after_at and after_id
-- are both NULL for the first page.
SELECT * FROM runs
WHERE thread_id = sqlc.arg(thread_id)
  AND (sqlc.narg(after_at)::timestamptz IS NULL
       OR (queued_at, id) < (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
ORDER BY queued_at DESC, id DESC
LIMIT sqlc.arg(row_limit);

-- name: ActiveRuns :many
-- The active runs, optionally of one agent, in batches for "Running now" and the snapshot: of the
-- channels channel_ids plus the rows without a channel, or of all channels when channel_ids is
-- NULL (the base frame of the live stream). The use case resolves every thread through chat
-- again, keeps only rows whose channel is in its Scope and authorizes each (D-M2-05-9, V3-79).
SELECT * FROM runs
WHERE state IN ('queued', 'running', 'waiting_input')
  AND (sqlc.narg(channel_ids)::uuid[] IS NULL OR channel_id = ANY (sqlc.narg(channel_ids)::uuid[]) OR channel_id IS NULL)
  AND (sqlc.narg(agent_id)::uuid IS NULL OR agent_id = sqlc.narg(agent_id)::uuid)
  AND (sqlc.narg(after_at)::timestamptz IS NULL
       OR (queued_at, id) < (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
ORDER BY queued_at DESC, id DESC
LIMIT sqlc.arg(row_limit);

-- name: HistoryRuns :many
-- The finished runs of the visible channels channel_ids plus the rows without a channel, newest
-- end first, in batches for the run history (listRunHistory, F-LAUFHISTORIE, V3-79), for a caller
-- who sees at most historyPerChannelMax channels (HistoryRunsWide otherwise). Each
-- channel reads at most row_limit rows in keyset order (finished_at DESC, id DESC) over
-- runs_channel_finished_idx, the rows without a channel at most row_limit over runs_finished_idx,
-- and the outer sort keeps row_limit of them: a page reads at most (channels + 1) * row_limit index
-- rows, whatever the number of threads or runs of those channels. The use case resolves every thread through chat
-- again, keeps only threads whose channel is in Scope.ChannelIDs and authorizes each row
-- (D-M2-05-9).
SELECT h.* FROM (
    SELECT r.* FROM unnest(sqlc.arg(channel_ids)::uuid[]) AS c(channel_id)
    CROSS JOIN LATERAL (
        SELECT * FROM runs
        WHERE runs.channel_id = c.channel_id
          AND state IN ('completed', 'failed', 'cancelled')
          AND (sqlc.narg(end_state)::text IS NULL OR state = sqlc.narg(end_state)::text)
          AND (sqlc.narg(agent_id)::uuid IS NULL OR agent_id = sqlc.narg(agent_id)::uuid)
          AND (sqlc.narg(after_at)::timestamptz IS NULL
               OR (finished_at, id) < (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
        ORDER BY finished_at DESC, id DESC
        LIMIT sqlc.arg(row_limit)
    ) AS r
    UNION ALL
    (SELECT * FROM runs
     WHERE channel_id IS NULL
       AND state IN ('completed', 'failed', 'cancelled')
       AND (sqlc.narg(end_state)::text IS NULL OR state = sqlc.narg(end_state)::text)
       AND (sqlc.narg(agent_id)::uuid IS NULL OR agent_id = sqlc.narg(agent_id)::uuid)
       AND (sqlc.narg(after_at)::timestamptz IS NULL
            OR (finished_at, id) < (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
     ORDER BY finished_at DESC, id DESC
     LIMIT sqlc.arg(row_limit))
) AS h
ORDER BY h.finished_at DESC, h.id DESC
LIMIT sqlc.arg(row_limit);

-- name: HistoryRunsWide :many
-- HistoryRuns for a caller who sees many channels (more than historyPerChannelMax, V3-79): the
-- finished runs of channel_ids plus the rows without a channel, read backwards over
-- runs_finished_idx in keyset order (finished_at DESC, id DESC) until row_limit rows match; with
-- most channels visible most rows match, so the scan stops early, where one batch per channel
-- would read channels times row_limit rows. The use case filters and authorizes every row as for
-- HistoryRuns (D-M2-05-9).
SELECT * FROM runs
WHERE (channel_id = ANY (sqlc.arg(channel_ids)::uuid[]) OR channel_id IS NULL)
  AND state IN ('completed', 'failed', 'cancelled')
  AND (sqlc.narg(end_state)::text IS NULL OR state = sqlc.narg(end_state)::text)
  AND (sqlc.narg(agent_id)::uuid IS NULL OR agent_id = sqlc.narg(agent_id)::uuid)
  AND (sqlc.narg(after_at)::timestamptz IS NULL
       OR (finished_at, id) < (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
ORDER BY finished_at DESC, id DESC
LIMIT sqlc.arg(row_limit);

-- name: ActiveCounts :many
-- The gauge bothy.run.active: one grouped count over runs_state_agent_active_idx, no content.
SELECT agent_id, state, count(*)::bigint AS active
FROM runs
WHERE state IN ('queued', 'running', 'waiting_input')
GROUP BY agent_id, state;

-- name: RunningRunsOfAgent :many
-- Maintenance mode (M7-08, ADR 0065 item 4): the runs of one agent in state running, ids and
-- threads only, for the exceptions of the agent at request time; served by
-- runs_state_agent_active_idx.
SELECT id, thread_id FROM runs
WHERE agent_id = sqlc.arg(agent_id) AND state = 'running'
ORDER BY id;

-- name: MoveRunsOfThread :exec
-- The subscriber of chat.ThreadMoved (V3-79): every run of the moved thread gets the target
-- channel in the transaction of the move, which holds the thread row FOR UPDATE; served by
-- runs_thread_queued_idx.
UPDATE runs SET channel_id = sqlc.arg(channel_id) WHERE thread_id = sqlc.arg(thread_id);

-- name: RunsWithoutChannel :many
-- runs.channel_backfill (V3-79): the next page of runs without a channel in ascending id after
-- after_id, id and thread only, over runs_channel_missing_idx.
SELECT id, thread_id FROM runs
WHERE channel_id IS NULL AND id > sqlc.arg(after_id)::uuid
ORDER BY id
LIMIT sqlc.arg(row_limit);

-- name: FillRunChannels :execrows
-- runs.channel_backfill (V3-79): sets the channel of each run of run_ids to the channel at the
-- same position of channel_ids, only where it is still NULL, so a concurrent thread.move that
-- already wrote the new channel wins.
UPDATE runs r SET channel_id = v.channel_id
FROM (SELECT unnest(sqlc.arg(run_ids)::uuid[]) AS id, unnest(sqlc.arg(channel_ids)::uuid[]) AS channel_id) AS v
WHERE r.id = v.id AND r.channel_id IS NULL;
