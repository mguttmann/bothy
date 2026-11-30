// SPDX-License-Identifier: Apache-2.0

package app

import (
	"time"

	"github.com/OWNER/bothy/services/server/internal/gateway/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// NewTestConnection returns a ready connection on conn with the actor a, for the tests of the hub.
func NewTestConnection(conn Conn, a actor.Actor) (*Connection, *Session) {
	s := &Session{ID: ids.New(), PrincipalID: a.ID, PrincipalKind: a.Kind, DeviceID: a.DeviceID, AuthSessionID: a.SessionID, TokenID: a.TokenID}
	return &Connection{id: ids.New(), conn: conn, state: domain.StateReady, session: s, actor: a}, s
}

// PhaseOf returns the delivery phase of c in h; closing when c is not registered.
func (h *Hub) PhaseOf(c *Connection) domain.Phase {
	h.mu.Lock()
	m := h.members[c]
	h.mu.Unlock()
	if m == nil {
		return domain.PhaseClosing
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.phase
}

// FocusOf returns the focused thread ids of c in the hub index; nil when c is not registered.
func (h *Hub) FocusOf(c *Connection) []ids.ID {
	h.mu.Lock()
	defer h.mu.Unlock()
	m := h.members[c]
	if m == nil {
		return nil
	}
	out := make([]ids.ID, 0, len(m.focus))
	for _, e := range m.focus {
		out = append(out, e.ThreadID)
	}
	return out
}

// ForceFocus puts thread into the focus index of c without any check, so a test can prove that
// admission still refuses a reader without permission.
func (h *Hub) ForceFocus(c *Connection, thread ids.ID) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if m := h.members[c]; m != nil {
		h.setFocusLocked(m, append(m.focus, domain.FocusEntry{ThreadID: thread}))
	}
}

// SessionOf returns the session of c, or nil before identify or resume.
func (g *Gateway) SessionOf(c *Connection) *Session {
	s, _ := c.current()
	return s
}

// FocusState returns the stored focus of the session.
func (s *Session) FocusState() domain.Focus { return s.focusState() }

// KeyLocks returns the number of per-key locks the engine holds, so a test can prove that they go
// with their last user.
func (e *ConsumerEngine) KeyLocks() int {
	e.mu.Lock()
	defer e.mu.Unlock()
	return len(e.locks)
}

// Sweep runs the REST window sweeper of e at now, for the tests of the engine.
func (e *ConsumerEngine) Sweep(now time.Time) { e.sweep(now) }

// LiveBoxState returns the number of runs, sent versions, snapshot marks and connections with
// pending focus snapshots the coalescer holds, so a test can prove that its state goes.
func (c *Coalescer) LiveBoxState() (runs, sent, marks, focused int) {
	c.mu.Lock()
	defer c.mu.Unlock()
	for _, inner := range c.sent {
		sent += len(inner)
	}
	for _, inner := range c.marks {
		marks += len(inner)
	}
	return len(c.runs), sent, marks, len(c.focused)
}

// LiveBoxIndexConsistent reports whether the run index of the coalescer holds exactly the
// connections and runs that have a sent version or a mark, so a test can prove that the index
// goes with the state it indexes.
func (c *Coalescer) LiveBoxIndexConsistent() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	want := map[sentKey]bool{}
	for m, inner := range c.sent {
		for run := range inner {
			want[sentKey{m: m, run: run}] = true
		}
	}
	for m, inner := range c.marks {
		for run := range inner {
			want[sentKey{m: m, run: run}] = true
		}
	}
	n := 0
	for run, set := range c.byRun {
		for m := range set {
			if !want[sentKey{m: m, run: run}] {
				return false
			}
			n++
		}
	}
	return n == len(want)
}
