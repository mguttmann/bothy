-- SPDX-License-Identifier: Apache-2.0
-- Queries of the gateway across several api nodes (M7-17, R-DM-51): the shared presence state
-- gateway_presence with the liveness of its nodes gateway_presence_nodes (AUD-Q12), which only this
-- module reads and writes (03 principle 12), and the signals on
-- the channel ephemeral. None appends an event, so none takes event_seq (02 section 11.7).

-- name: TouchPresenceNode :one
-- The liveness of one node (gateway_presence_nodes), refreshed at every flush. created reports a
-- row this statement inserted (xmax = 0): the first flush, a row lost with the UNLOGGED table or
-- deleted as stale; the node then writes all its rows instead of the changed ones.
INSERT INTO gateway_presence_nodes (node_id, updated_at)
VALUES (@node_id, @at)
ON CONFLICT (node_id) DO UPDATE SET updated_at = EXCLUDED.updated_at
RETURNING (xmax = 0)::boolean AS created;

-- name: UpsertPresence :exec
-- The new or changed rows of the live connections of one node, with updated_at = @at, the time of
-- the change; the liveness of the rows is that of their node. focus is one uuid[] literal per row,
-- because an array of arrays must be rectangular; the five arrays have one entry per row and
-- unnest in the select list zips them.
INSERT INTO gateway_presence (gateway_session_id, node_id, principal_id, device_id, focus_thread_ids, idle, updated_at)
SELECT r.session_id, @node_id::uuid, r.principal_id, r.device_id, r.focus::uuid[], r.idle, @at::timestamptz
FROM (
    SELECT unnest(@session_ids::uuid[]) AS session_id, unnest(@principal_ids::uuid[]) AS principal_id,
        unnest(@device_ids::uuid[]) AS device_id, unnest(@focus::text[]) AS focus, unnest(@idle::boolean[]) AS idle
) AS r
ON CONFLICT (gateway_session_id) DO UPDATE
    SET node_id = EXCLUDED.node_id, principal_id = EXCLUDED.principal_id, device_id = EXCLUDED.device_id,
        focus_thread_ids = EXCLUDED.focus_thread_ids, idle = EXCLUDED.idle, updated_at = EXCLUDED.updated_at;

-- name: DeleteGonePresence :exec
-- The rows of one node whose connection ended since the last flush.
DELETE FROM gateway_presence WHERE node_id = @node_id AND gateway_session_id = ANY(@session_ids::uuid[]);

-- name: DeleteOtherPresence :exec
-- The rows of one node whose session is not in @session_ids, when the node writes all its rows
-- again (its node row was missing).
DELETE FROM gateway_presence WHERE node_id = @node_id AND gateway_session_id <> ALL(@session_ids::uuid[]);

-- name: DeleteStaleNodes :many
-- The node rows of every node that stopped refreshing (cluster.presence_ttl).
DELETE FROM gateway_presence_nodes WHERE updated_at < @stale_before RETURNING node_id;

-- name: DeleteOrphanPresence :exec
-- The rows without a node row not written since @stale_before: rows of a node of an older server
-- version (before gateway_presence_nodes) that stopped, deleted at a full flush.
DELETE FROM gateway_presence AS p
WHERE p.updated_at < @stale_before
    AND NOT EXISTS (SELECT 1 FROM gateway_presence_nodes AS n WHERE n.node_id = p.node_id);

-- name: DeleteNodesPresence :exec
-- The rows of the nodes @node_ids (stopped refreshing).
DELETE FROM gateway_presence WHERE node_id = ANY(@node_ids::uuid[]);

-- name: DeleteNodePresence :exec
-- Every row of one node, at its orderly shutdown.
DELETE FROM gateway_presence WHERE node_id = @node_id;

-- name: DeletePresenceNode :exec
-- The node row of one node, at its orderly shutdown.
DELETE FROM gateway_presence_nodes WHERE node_id = @node_id;

-- name: PresenceOf :many
-- The rows of the requested people on nodes refreshed since @fresh_after, the newest first per
-- person, so the first row of a device wins (its newest connection). A row without a node row is
-- one of a node of an older server version during a rolling update, which refreshes every row; it
-- counts while its own updated_at is fresh.
SELECT p.gateway_session_id, p.principal_id, p.device_id, p.focus_thread_ids, p.idle
FROM gateway_presence AS p
LEFT JOIN gateway_presence_nodes AS n ON n.node_id = p.node_id
WHERE p.principal_id = ANY(@principal_ids::uuid[])
    AND (n.updated_at >= @fresh_after OR (n.node_id IS NULL AND p.updated_at >= @fresh_after))
ORDER BY p.principal_id, p.updated_at DESC, p.gateway_session_id DESC;

-- name: NotifyEphemeral :exec
-- One gateway signal on the channel ephemeral (03 section 6.6): kind, node and IDs only, sent in
-- its own statement.
SELECT pg_notify('ephemeral', sqlc.arg(payload)::text);
