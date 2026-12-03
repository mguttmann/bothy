-- SPDX-License-Identifier: Apache-2.0
-- The participant of runs in the privacy export (M7-06, docs/spec/20-privacy.md section 5.2): the
-- runs a person triggered and the interactions a person submitted, read by the job privacy.export
-- without a principal. runs and interactions have no channel_id; the rows are named by the
-- person, and only IDs, states, times, costs and the person's own values leave (no agent text).

-- name: PersonalDataRuns :many
-- One keyset page (queued_at, id) of the runs the person triggered, over runs_triggered_by_idx
-- (00135, V3-80); after_at and after_id are both NULL for the first page.
SELECT id, thread_id, agent_id, trigger_kind, state, queued_at, started_at, finished_at,
       cost_micros, currency, cost_is_estimate, metrics
FROM runs
WHERE triggered_by = @subject
  AND (sqlc.narg(after_at)::timestamptz IS NULL
       OR (queued_at, id) > (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
ORDER BY queued_at, id
LIMIT sqlc.arg(row_limit);

-- name: PersonalDataInteractions :many
-- One keyset page (created_at, id) of the interactions the person submitted, over
-- interactions_principal_created_idx (00136, V3-80); after_at and after_id are both NULL for the
-- first page.
SELECT id, component_id, message_id, state, created_at, "values"
FROM interactions
WHERE principal_id = @subject
  AND (sqlc.narg(after_at)::timestamptz IS NULL
       OR (created_at, id) > (sqlc.narg(after_at)::timestamptz, sqlc.narg(after_id)::uuid))
ORDER BY created_at, id
LIMIT sqlc.arg(row_limit);
