// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	syncpg "github.com/OWNER/bothy/services/server/internal/sync/adapters/postgres"
)

// TestConsumerCursorQueries holds the statements of agent_consumer_cursors (brief M2-07 notes 2
// and 10): the first take creates the row at the head, a later one keeps acked_seq and writes the
// holder; the save and the restart are fenced by the holder; the acknowledgement of
// ackAgentEvents is monotone without holder; the row ends with its agent.
func TestConsumerCursorQueries(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	ctx := context.Background()
	agent := e.principal(t, "agent", "support-agent")
	if _, err := e.owner.Exec(ctx, `INSERT INTO agents (principal_id, adapter_kind) VALUES ($1, 'custom')`, agent.String()); err != nil {
		t.Fatal(err)
	}
	key := agents.ConsumerKey{AgentID: agent, Consumer: "default"}
	first, second := ids.New(), ids.New()
	if _, found, err := e.repo.GetConsumer(ctx, key); err != nil || found {
		t.Fatalf("before the first take: %v %v", found, err)
	}
	acked, created, limited, err := e.repo.TakeConsumer(ctx, key, first, 40, 2)
	if err != nil || !created || limited || acked != 40 {
		t.Fatalf("first take = %d %v %v", acked, created, err)
	}
	if found, err := e.repo.SaveConsumerAck(ctx, key, first, 45); err != nil || !found {
		t.Fatalf("save of the holder = %v %v", found, err)
	}
	if found, err := e.repo.SaveConsumerAck(ctx, key, first, 42); err != nil || !found {
		t.Fatalf("lower save = %v %v", found, err)
	}
	acked, created, limited, err = e.repo.TakeConsumer(ctx, key, second, 90, 1)
	if err != nil || created || limited || acked != 45 {
		t.Fatalf("second take = %d %v %v", acked, created, err)
	}
	if found, err := e.repo.SaveConsumerAck(ctx, key, first, 50); err != nil || found {
		t.Fatalf("save of the replaced holder = %v %v", found, err)
	}
	if found, err := e.repo.RestartConsumer(ctx, key, first, 90); err != nil || found {
		t.Fatalf("restart of the replaced holder = %v %v", found, err)
	}
	if found, err := e.repo.RestartConsumer(ctx, key, second, 30); err != nil || !found {
		t.Fatalf("restart of the holder = %v %v", found, err)
	}
	if acked, found, err := e.repo.AckConsumer(ctx, key, 35); err != nil || !found || acked != 35 {
		t.Fatalf("ack = %d %v %v", acked, found, err)
	}
	if acked, found, err := e.repo.AckConsumer(ctx, key, 20); err != nil || !found || acked != 35 {
		t.Fatalf("lower ack = %d %v %v", acked, found, err)
	}
	if _, found, err := e.repo.AckConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: "other"}, 1); err != nil || found {
		t.Fatalf("ack of an unknown consumer = %v %v", found, err)
	}
	if acked, found, err := e.repo.GetConsumer(ctx, key); err != nil || !found || acked != 35 {
		t.Fatalf("get = %d %v %v", acked, found, err)
	}
	var holder string
	if err := e.owner.QueryRow(ctx, `SELECT holder_session_id::text FROM agent_consumer_cursors WHERE agent_id = $1`, agent.String()).Scan(&holder); err != nil || holder != second.String() {
		t.Fatalf("holder %q %v", holder, err)
	}
	if _, err := e.owner.Exec(ctx, `DELETE FROM agents WHERE principal_id = $1`, agent.String()); err != nil {
		t.Fatal(err)
	}
	if _, found, err := e.repo.GetConsumer(ctx, key); err != nil || found {
		t.Fatalf("the row outlived its agent: %v %v", found, err)
	}
}

// TestConsumerLimitAndIdleCleanup: a new name of an agent at the bound writes nothing and reports
// limited while an existing name is still taken over (agent.max_consumers); the retention
// participant deletes only the cursors not written before the cutoff whose next event has left the
// event log, in batches; an idle cursor that still points into the log keeps acked_seq, so its
// consumer catches up as before (AUD-Q12/4).
func TestConsumerLimitAndIdleCleanup(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	ctx := context.Background()
	agent := e.principal(t, "agent", "batch-agent")
	if _, err := e.owner.Exec(ctx, `INSERT INTO agents (principal_id, adapter_kind) VALUES ($1, 'custom')`, agent.String()); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"host-a", "host-b"} {
		if _, _, limited, err := e.repo.TakeConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: name}, ids.New(), 10, 2); err != nil || limited {
			t.Fatalf("take %s: limited %v, %v", name, limited, err)
		}
	}
	if _, _, limited, err := e.repo.TakeConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: "host-c"}, ids.New(), 10, 2); err != nil || !limited {
		t.Fatalf("third name: limited %v, %v", limited, err)
	}
	if _, found, err := e.repo.GetConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: "host-c"}); err != nil || found {
		t.Fatalf("the refused name has a row: %v %v", found, err)
	}
	if _, _, limited, err := e.repo.TakeConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: "host-a"}, ids.New(), 10, 2); err != nil || limited {
		t.Fatalf("existing name at the bound: limited %v, %v", limited, err)
	}
	// host-c and host-d: a gap like host-a, host-c recently written, host-d idle and still in the log.
	for _, name := range []string{"host-c", "host-d"} {
		if _, _, limited, err := e.repo.TakeConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: name}, ids.New(), 10, 5); err != nil || limited {
			t.Fatalf("take %s: limited %v, %v", name, limited, err)
		}
	}
	if _, err := e.owner.Exec(ctx, `UPDATE agent_consumer_cursors SET updated_at = now() - interval '40 days' WHERE agent_id = $1 AND consumer_name <> 'host-c'`, agent.String()); err != nil {
		t.Fatal(err)
	}
	if _, err := e.owner.Exec(ctx, `UPDATE agent_consumer_cursors SET acked_seq = 19 WHERE agent_id = $1 AND consumer_name IN ('host-b', 'host-d')`, agent.String()); err != nil {
		t.Fatal(err)
	}
	r := postgres.NewConsumerRetention(e.pool, syncpg.NewRepository(e.pool, nil))
	cutoff := time.Now().Add(-30 * 24 * time.Hour)
	if n, more, err := r.Purge(ctx, cutoff, 10); err != nil || n != 0 || more {
		t.Fatalf("purge over an empty log = %d %v %v, want nothing", n, more, err)
	}
	// The log keeps seq 20 to 22: the events up to 19 have left it, 20 is the oldest retained.
	for seq := int64(20); seq <= 22; seq++ {
		if _, err := e.owner.Exec(ctx, "SELECT sync_event_log_ensure_partitions(1000, 1, $1::bigint)", seq); err != nil {
			t.Fatal(err)
		}
		if _, err := e.owner.Exec(ctx, `INSERT INTO event_log (seq, id, type, resource_kind, receive_action, payload, permission_version)
			VALUES ($1::bigint, gen_random_uuid(), 'settings.updated', 'user', 'settings.read', '{}'::jsonb, 0)`, seq); err != nil {
			t.Fatal(err)
		}
	}
	n, more, err := r.Purge(ctx, cutoff, 10)
	if err != nil || n != 1 || more {
		t.Fatalf("purge = %d %v %v, want the one idle cursor whose next event left the log", n, more, err)
	}
	for name, want := range map[string]int64{"host-b": 19, "host-c": 10, "host-d": 19} {
		if acked, found, err := e.repo.GetConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: name}); err != nil || !found || acked != want {
			t.Fatalf("%s: acked %d found %v, want %d kept (%v)", name, acked, found, want, err)
		}
	}
	if _, found, err := e.repo.GetConsumer(ctx, agents.ConsumerKey{AgentID: agent, Consumer: "host-a"}); err != nil || found {
		t.Fatalf("host-a outlived the purge: %v %v", found, err)
	}
}
