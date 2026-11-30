// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	gosync "sync"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/terminal/app"
	"github.com/OWNER/bothy/services/server/internal/terminal/domain"
)

// countsRelay is a relay whose slot holds live counts: Counters reads them, Consumed takes them.
type countsRelay struct {
	app.NoRelay
	mu   gosync.Mutex
	live app.Counts
	// consumed are the counts of every Consumed call.
	consumed []app.Counts
}

func (r *countsRelay) Counters(ids.ID) app.Counts {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.live
}

func (r *countsRelay) Consumed(_ ids.ID, c app.Counts) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.consumed = append(r.consumed, c)
	r.live.In -= c.In
	r.live.Out -= c.Out
}

// TestFinish_CountsSurviveARolledBackUnit (srv-terminal-7, D-M2-46-22): the end reads the live
// counts of the relay inside its unit of work and the relay gives them up only after the commit.
// A unit that fails after the end (phase 3.1, the audit, a retry of platform/pg) leaves them in the
// slot, so the next attempt writes them; the committed end carries them in terminal.terminate.
func TestFinish_CountsSurviveARolledBackUnit(t *testing.T) {
	t.Parallel()
	ctx := context.Background()
	w := newSWorld(t, nil)
	g, err := w.open()
	if err != nil {
		t.Fatal(err)
	}
	relay := &countsRelay{live: app.Counts{In: 10, Out: 5}}
	w.svc.BindRelay(relay)
	sel := app.SessionSelector{SessionID: g.Session.ID}
	end := domain.ServerEnd(domain.CloseAccessRevoked)

	// The first attempt ends the session and then rolls back: nothing runs its registrations.
	h, ses := w.store.snapshot()
	u, _ := txn.NewControlledUnit(nil, txn.Options{})
	if n, err := w.svc.EndSessions(txn.WithUnit(ctx, u), sel, end); err != nil || n != 1 {
		t.Fatalf("first attempt: %d, %v", n, err)
	}
	w.store.restore(h, ses)
	if len(relay.consumed) != 0 || relay.live != (app.Counts{In: 10, Out: 5}) {
		t.Fatalf("a rolled-back end took the counts: consumed %+v, live %+v", relay.consumed, relay.live)
	}

	// The second attempt commits: the counts are written once and only then taken.
	u, ctrl := txn.NewControlledUnit(nil, txn.Options{})
	if n, err := w.svc.EndSessions(txn.WithUnit(ctx, u), sel, end); err != nil || n != 1 {
		t.Fatalf("second attempt: %d, %v", n, err)
	}
	if len(relay.consumed) != 0 {
		t.Fatalf("taken before the commit: %+v", relay.consumed)
	}
	ctrl.Committed()
	if len(relay.consumed) != 1 || relay.consumed[0] != (app.Counts{In: 10, Out: 5}) || relay.live != (app.Counts{}) {
		t.Fatalf("after the commit: consumed %+v, live %+v", relay.consumed, relay.live)
	}
	last := w.audit.entries[len(w.audit.entries)-1]
	if last.Attrs["bytes_in"].Data() != auditing.Int(10).Data() || last.Attrs["bytes_out"].Data() != auditing.Int(5).Data() {
		t.Fatalf("terminal.terminate carries %+v, want bytes_in 10 and bytes_out 5", last.Attrs)
	}
}
