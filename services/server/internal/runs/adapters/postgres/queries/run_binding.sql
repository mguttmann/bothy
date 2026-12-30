-- SPDX-License-Identifier: Apache-2.0
-- The acting-for binding of a request (07 guard rule SR9, M2-14). This read
-- carries no visible-channel predicate: the authentication of a request with the Invocation-Token
-- header loads the one run named by the verified token by primary key, before any authorize, to
-- bind the request to the person who triggered the run, and nothing of the row leaves the server
-- (07 section 7.4 rule 1, exception "resolution for authorize"; tools/lint/sql_visibility.yaml).
-- It runs on the pool, outside a unit of work and without a lock.

-- name: GetRunBinding :one
SELECT id, agent_id, triggered_by, thread_id, state FROM runs WHERE id = sqlc.arg(id);

-- name: OldestRunInUseSince :one
-- When the oldest run was queued that is active or ended after ended_after, NULL without one: the
-- signing key of the invocation tokens stays published while such a run may still present a token it
-- signed (09 section 4.5 "Keys and rotation" point 2), an ended one for its result (CA-TEAM-RESULT). The job instance.key_rotation reads the one time and no content.
SELECT least(
    (SELECT min(queued_at) FROM runs WHERE state IN ('queued', 'running', 'waiting_input')),
    (SELECT min(queued_at) FROM runs WHERE state IN ('completed', 'failed', 'cancelled') AND finished_at > sqlc.arg(ended_after)::timestamptz)
)::timestamptz AS since;
