-- SPDX-License-Identifier: Apache-2.0
-- Queries on agent_consumer_cursors (agents module, M2-07; docs/spec/03-data-model.md). Only this
-- module reads and writes the table (03 principle 12). Each statement touches one row (the
-- restore and the retention batch aside), appends no event and takes no lock beyond its rows, so
-- none of them needs event_seq or NOTIFY (02 section 11.7, 03 section 6.3).

-- name: TakeConsumer :one
-- The takeover of a consumer (04 section 15.1 items 2 and 3): a missing row is created at the
-- head, an existing one keeps acked_seq and gets the new holder. created reports the insert
-- (xmax = 0 only for a row this statement inserted). A missing row is created only while the
-- agent has fewer than @max_consumers rows (agent.max_consumers); otherwise no row comes back.
-- Two first connections of new names at the same moment may both pass the count, so the bound
-- is exceeded at most by the takeovers running at once (each needs rl.gateway_connect).
INSERT INTO agent_consumer_cursors (agent_id, consumer_name, acked_seq, holder_session_id)
SELECT @agent_id::uuid, @consumer_name::text, @head_seq::bigint, @holder_session_id::uuid
WHERE EXISTS (
        SELECT 1 FROM agent_consumer_cursors AS e WHERE e.agent_id = @agent_id::uuid AND e.consumer_name = @consumer_name::text
    )
    OR (SELECT count(*) FROM agent_consumer_cursors AS n WHERE n.agent_id = @agent_id::uuid) < @max_consumers::bigint
ON CONFLICT (agent_id, consumer_name) DO UPDATE
    SET holder_session_id = EXCLUDED.holder_session_id, updated_at = now()
RETURNING acked_seq, (xmax = 0)::boolean AS created;

-- name: SaveConsumerAck :execrows
-- The fenced save of a held acknowledgement (R-SY-23): monotone, and only while the holder still
-- holds the row; no row means another connection took the consumer over.
UPDATE agent_consumer_cursors
SET acked_seq = GREATEST(acked_seq, @acked_seq), updated_at = now()
WHERE agent_id = @agent_id AND consumer_name = @consumer_name AND holder_session_id = @holder_session_id;

-- name: RestartConsumer :execrows
-- The fenced restart of a consumer at the head after resync_required (retention, cursor_ahead).
UPDATE agent_consumer_cursors
SET acked_seq = @acked_seq, updated_at = now()
WHERE agent_id = @agent_id AND consumer_name = @consumer_name AND holder_session_id = @holder_session_id;

-- name: AckConsumer :one
-- ackAgentEvents: monotone and immediate, without holder condition, so an acknowledgement from
-- another process can never lower acked_seq.
UPDATE agent_consumer_cursors
SET acked_seq = GREATEST(acked_seq, @acked_seq), updated_at = now()
WHERE agent_id = @agent_id AND consumer_name = @consumer_name
RETURNING acked_seq;

-- name: GetConsumer :one
SELECT acked_seq FROM agent_consumer_cursors WHERE agent_id = @agent_id AND consumer_name = @consumer_name;

-- name: MoveAllConsumers :execrows
-- bothy restore finalize (M7-04, 03 6.7 item 1): every consumer of every agent to the head of the
-- restored log, in the caller's transaction, so no adapter catches up events of the old timeline.
UPDATE agent_consumer_cursors SET acked_seq = @head_seq, updated_at = now();

-- name: DeleteIdleConsumers :execrows
-- The class job retention.security (03 agent_consumer_cursors, 20 section 4.1): at most @batch
-- rows not written since @cutoff (sync.event_retention before now) whose next event acked_seq + 1
-- has left the event log (acked_seq + 1 < @min_retained, the rule retention of 04 "resync_required").
-- The log drops only whole partitions and never the head partition, so an idle cursor often still
-- points into the log; such a row stays and its consumer catches up from acked_seq. A held consumer
-- is written at least every sync.resume_window and never reaches the cutoff.
DELETE FROM agent_consumer_cursors
WHERE (agent_id, consumer_name) IN (
    SELECT c.agent_id, c.consumer_name FROM agent_consumer_cursors AS c
    WHERE c.updated_at < @cutoff AND c.acked_seq + 1 < @min_retained::bigint
    LIMIT @batch
);
