// SPDX-License-Identifier: Apache-2.0

package builtin_test

import (
	"context"
	"encoding/json"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The query helpers of the world, the same as in the tests of package records.

// text runs a query as the database owner and returns its single text value.
func (w *world) text(query string, args ...any) string {
	w.t.Helper()
	var s string
	if err := w.owner.QueryRow(context.Background(), query, args...).Scan(&s); err != nil {
		w.t.Fatalf("%s: %v", query, err)
	}
	return s
}

// updates counts the agent.updated events of id.
func (w *world) updates(id ids.ID) string {
	w.t.Helper()
	return w.text(`SELECT count(*)::text FROM event_log WHERE type = 'agent.updated' AND resource_id = $1`, id.String())
}

// auditDetails returns the details of the allow entries of action on resource (empty for the
// instance), oldest first.
func (w *world) auditDetails(action string, resource ids.ID) []map[string]any {
	w.t.Helper()
	rows, err := w.owner.Query(context.Background(), `SELECT details::text FROM audit_events WHERE action = $1 AND decision = 'allow'
		AND coalesce(resource_id::text, '') = $2 ORDER BY seq`, action, idText(resource))
	if err != nil {
		w.t.Fatal(err)
	}
	defer rows.Close()
	var out []map[string]any
	for rows.Next() {
		var raw string
		if err := rows.Scan(&raw); err != nil {
			w.t.Fatal(err)
		}
		var d map[string]any
		if err := json.Unmarshal([]byte(raw), &d); err != nil {
			w.t.Fatal(err)
		}
		out = append(out, d)
	}
	return out
}

// idText is the text of id, empty for the zero id.
func idText(id ids.ID) string {
	if id.IsZero() {
		return ""
	}
	return id.String()
}

// runner creates a Claude Code runner as o; a ceiling other than "" is stored as the capability
// hosts_agents of its last heartbeat, with both billing modes supported.
func (w *world) runner(o actor.Actor, handle, ceiling string) agents.Agent {
	w.t.Helper()
	a, err := w.svc.Create(context.Background(), o, agents.CreateCmd{Handle: handle, DisplayName: handle, AdapterKind: "code_runner"})
	if err != nil {
		w.t.Fatal(err)
	}
	if ceiling != "" {
		w.sql(`UPDATE agents SET reported_details = jsonb_build_object('capabilities', jsonb_build_object('hosts_agents', $2::text),
			'billing_modes_supported', '["organization","personal"]'::jsonb), last_heartbeat_at = now() WHERE principal_id = $1`,
			a.ID.String(), ceiling)
	}
	return a
}
