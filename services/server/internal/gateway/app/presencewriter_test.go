// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"errors"
	gosync "sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
)

// flushCall is one Flush of the fake store.
type flushCall struct {
	node            ids.ID
	rows, changed   []app.PresenceRow
	gone            []ids.ID
	at, staleBefore time.Time
	full            bool
}

// fakePresenceStore records the writes of the presence writer; fail makes every write fail.
type fakePresenceStore struct {
	mu      gosync.Mutex
	flushes []flushCall
	deleted []ids.ID
	fail    bool
	flushed chan struct{}
}

func newFakePresenceStore() *fakePresenceStore {
	return &fakePresenceStore{flushed: make(chan struct{}, 64)}
}

func (s *fakePresenceStore) Flush(_ context.Context, f app.PresenceFlush) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.fail {
		return errors.New("database down")
	}
	s.flushes = append(s.flushes, flushCall{node: f.Node, rows: f.Rows, changed: f.Changed, gone: f.Gone, at: f.At, staleBefore: f.StaleBefore,
		full: f.Full})
	select {
	case s.flushed <- struct{}{}:
	default:
	}
	return nil
}

func (s *fakePresenceStore) DeleteNode(_ context.Context, node ids.ID) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.fail {
		return errors.New("database down")
	}
	s.deleted = append(s.deleted, node)
	return nil
}

// countingPresenceMetrics counts the failed writes.
type countingPresenceMetrics struct {
	mu gosync.Mutex
	n  int
}

func (m *countingPresenceMetrics) PresenceWriteFailed(context.Context) {
	m.mu.Lock()
	m.n++
	m.mu.Unlock()
}

func (m *countingPresenceMetrics) count() int {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.n
}

const (
	presenceFlush = time.Hour // the loop never ticks again within a test; Flush is called directly
	presenceTTL   = 10 * time.Second
)

// TestPresenceWriter_FlushWritesTheCountedConnections: a flush writes one row per counted live
// connection of the hub (the human with its device, focus and idle; no agent), with updated_at =
// now of the clock and the stale bound now - cluster.presence_ttl, under the node of the process.
func TestPresenceWriter_FlushWritesTheCountedConnections(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	alex := e.newPerson()
	th := e.w.thread(e.support)
	e.w.grant(alex.ID, th.ChannelID, levelRead)
	cl := e.join(alex)
	e.join(e.newAgent())
	e.focus(cl, true, th.ID)
	store, node := newFakePresenceStore(), ids.New()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: node, FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	if err := w.Flush(context.Background()); err != nil {
		t.Fatal(err)
	}
	if len(store.flushes) != 1 {
		t.Fatalf("%d flushes", len(store.flushes))
	}
	f := store.flushes[0]
	if f.node != node || !f.at.Equal(e.clk.Now()) || !f.staleBefore.Equal(e.clk.Now().Add(-presenceTTL)) || len(f.rows) != 1 {
		t.Fatalf("flush %+v", f)
	}
	r := f.rows[0]
	if r.PrincipalID != alex.ID || r.DeviceID != alex.DeviceID || r.SessionID.IsZero() || !r.Idle || len(r.Focus) != 1 || r.Focus[0] != th.ID {
		t.Fatalf("row %+v", r)
	}
}

// TestPresenceWriter_FailureIsCountedAndNeverBlocks: a failed write is returned, logged and
// counted, and the connections stay open; the next flush after the database came back writes the
// rows again.
func TestPresenceWriter_FailureIsCountedAndNeverBlocks(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	cl := e.join(e.newPerson())
	store, metrics := newFakePresenceStore(), &countingPresenceMetrics{}
	store.fail = true
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, metrics)
	if err != nil {
		t.Fatal(err)
	}
	if err := w.Flush(context.Background()); err == nil || metrics.count() != 1 {
		t.Fatalf("flush %v, failures %d", err, metrics.count())
	}
	wantOpen(t, cl.fc)
	store.mu.Lock()
	store.fail = false
	store.mu.Unlock()
	if err := w.Flush(context.Background()); err != nil || len(store.flushes) != 1 || len(store.flushes[0].rows) != 1 ||
		len(store.flushes[0].changed) != 1 {
		t.Fatalf("flush after recovery %v %+v", err, store.flushes)
	}
}

// TestPresenceWriter_WritesOnlyChangedRows (AUD-Q12, srv-gateway-sync-7): a flush hands the store
// only the rows that are new or changed since the last successful flush and the sessions that
// ended since; an unchanged connection costs no write.
func TestPresenceWriter_WritesOnlyChangedRows(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	alex, sam := e.newPerson(), e.newPerson()
	th := e.w.thread(e.support)
	e.w.grant(alex.ID, th.ChannelID, levelRead)
	cla, cls := e.join(alex), e.join(sam)
	store := newFakePresenceStore()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	flush := func() flushCall {
		t.Helper()
		if err := w.Flush(context.Background()); err != nil {
			t.Fatal(err)
		}
		return store.flushes[len(store.flushes)-1]
	}
	if f := flush(); len(f.changed) != 2 || len(f.gone) != 0 || !f.full {
		t.Fatalf("first flush: %d changed, %d gone, full %v", len(f.changed), len(f.gone), f.full)
	}
	if f := flush(); len(f.changed) != 0 || len(f.gone) != 0 || len(f.rows) != 2 || f.full {
		t.Fatalf("flush without a change: %d changed, %d gone, %d rows, full %v", len(f.changed), len(f.gone), len(f.rows), f.full)
	}
	e.focus(cla, true, th.ID)
	if f := flush(); len(f.changed) != 1 || f.changed[0].PrincipalID != alex.ID || !f.changed[0].Idle {
		t.Fatalf("after Alex's focus: changed %+v", f.changed)
	}
	e.hub.Detach(cls.c)
	if f := flush(); len(f.changed) != 0 || len(f.gone) != 1 {
		t.Fatalf("after Sam's end: %d changed, gone %v", len(f.changed), f.gone)
	}
	// Every app.FullFlushEvery flushes all rows are written again.
	for range app.FullFlushEvery - 4 {
		if f := flush(); f.full {
			t.Fatal("a full flush before app.FullFlushEvery flushes")
		}
	}
	if f := flush(); !f.full || len(f.rows) != 1 {
		t.Fatalf("flush %d: full %v, %d rows", app.FullFlushEvery+1, f.full, len(f.rows))
	}
}

// TestPresenceWriter_StartAndStop: Start flushes at once; Stop ends the loop and deletes the rows
// of the node once.
func TestPresenceWriter_StartAndStop(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	store, node := newFakePresenceStore(), ids.New()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: node, FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	w.Start()
	testkit.Receive(t, "the first flush", store.flushed)
	if err := w.Stop(testkit.Context(t)); err != nil {
		t.Fatal(err)
	}
	store.mu.Lock()
	defer store.mu.Unlock()
	if len(store.deleted) != 1 || store.deleted[0] != node {
		t.Fatalf("deleted %v", store.deleted)
	}
}

// TestPresenceWriter_EndedConnectionIsWrittenAtOnce (AUD-Q01/4): a connection that ends starts
// one flush at once, without waiting for cluster.presence_flush_interval, and that flush no longer
// holds its row; after Stop an ended connection starts nothing.
func TestPresenceWriter_EndedConnectionIsWrittenAtOnce(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	cl := e.join(e.newPerson())
	store := newFakePresenceStore()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	w.Start()
	testkit.Receive(t, "the first flush", store.flushed)
	e.hub.Detach(cl.c)
	testkit.Receive(t, "the flush after the end of the connection", store.flushed)
	store.mu.Lock()
	n, last := len(store.flushes), store.flushes[len(store.flushes)-1]
	store.mu.Unlock()
	if n != 2 || len(last.rows) != 0 {
		t.Fatalf("%d flushes, last %+v", n, last)
	}
	if err := w.Stop(testkit.Context(t)); err != nil {
		t.Fatal(err)
	}
	e.hub.Detach(e.join(e.newPerson()).c)
	store.mu.Lock()
	defer store.mu.Unlock()
	if len(store.flushes) != 2 {
		t.Fatalf("%d flushes after Stop", len(store.flushes))
	}
}

// TestPresenceWriter_NewConnectionIsWrittenAtOnce (V3-NOTIFY-FALLBACK): a person's connection
// that goes live starts one flush at once, without waiting for cluster.presence_flush_interval,
// and that flush holds its row, so a worker routes a hint decided right after the connect to the
// gateway; after Stop a new connection starts nothing.
func TestPresenceWriter_NewConnectionIsWrittenAtOnce(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	store := newFakePresenceStore()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	w.Start()
	testkit.Receive(t, "the first flush", store.flushed)
	alex := e.newPerson()
	e.join(alex)
	testkit.Receive(t, "the flush after the connection went live", store.flushed)
	store.mu.Lock()
	n, last := len(store.flushes), store.flushes[len(store.flushes)-1]
	store.mu.Unlock()
	if n != 2 || len(last.rows) != 1 || last.rows[0].PrincipalID != alex.ID {
		t.Fatalf("%d flushes, last %+v", n, last)
	}
	if err := w.Stop(testkit.Context(t)); err != nil {
		t.Fatal(err)
	}
	e.join(e.newPerson())
	store.mu.Lock()
	defer store.mu.Unlock()
	if len(store.flushes) != 2 {
		t.Fatalf("%d flushes after Stop", len(store.flushes))
	}
}

// TestPresenceWriter_BurstOfEndsIsBounded (AUD-Q01/4): a burst of ended connections within
// KickGap costs one extra flush, not one per connection.
func TestPresenceWriter_BurstOfEndsIsBounded(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	clients := make([]*client, 0, 20)
	for range 20 {
		clients = append(clients, e.join(e.newPerson()))
	}
	store := newFakePresenceStore()
	w, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL,
		KickGap: presenceFlush}, e.hub, store, e.clk, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	w.Start()
	testkit.Receive(t, "the first flush", store.flushed)
	for _, cl := range clients {
		e.hub.Detach(cl.c)
	}
	testkit.Receive(t, "the flush after the first end", store.flushed)
	if err := w.Stop(testkit.Context(t)); err != nil {
		t.Fatal(err)
	}
	store.mu.Lock()
	defer store.mu.Unlock()
	if len(store.flushes) != 2 {
		t.Fatalf("%d flushes for a burst of 20 ends", len(store.flushes))
	}
}

// TestPresenceWriter_RefusesAnIncompleteConfiguration: the node, the hub, the store and positive
// durations are required.
func TestPresenceWriter_RefusesAnIncompleteConfiguration(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	store := newFakePresenceStore()
	for name, cfg := range map[string]app.PresenceWriterConfig{
		"zero node":     {FlushInterval: presenceFlush, TTL: presenceTTL},
		"zero interval": {Node: ids.New(), TTL: presenceTTL},
		"zero ttl":      {Node: ids.New(), FlushInterval: presenceFlush},
	} {
		if _, err := app.NewPresenceWriter(cfg, e.hub, store, nil, nil, nil); err == nil {
			t.Errorf("%s accepted", name)
		}
	}
	if _, err := app.NewPresenceWriter(app.PresenceWriterConfig{Node: ids.New(), FlushInterval: presenceFlush, TTL: presenceTTL}, nil, store, nil, nil, nil); err == nil {
		t.Error("no hub accepted")
	}
}
