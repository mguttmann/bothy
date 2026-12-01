// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"errors"
	"log/slog"
	"slices"
	gosync "sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The log record of a failed write of gateway_presence; never a person, device or thread.
const (
	msgPresenceWrite       = "gateway presence not written, retrying at the next interval"
	errorTypePresenceWrite = "presence_write"
)

// PresenceMetrics counts the failed writes of gateway_presence (bothy.gateway.presence.write_failures,
// signals.md 4.1); adapters/otelmetrics implements it.
type PresenceMetrics interface {
	PresenceWriteFailed(ctx context.Context)
}

// PresenceWriterConfig holds the configuration of the presence writer.
type PresenceWriterConfig struct {
	// Node is the process instance, gateway_presence.node_id.
	Node ids.ID
	// FlushInterval is cluster.presence_flush_interval: the period of the flush.
	FlushInterval time.Duration
	// TTL is cluster.presence_ttl: rows of any node older than it are deleted at a flush.
	TTL time.Duration
	// KickGap is the least time between two extra flushes after ended or new connections; zero
	// means a quarter of FlushInterval. Changes within the gap are written by one flush when it
	// has passed.
	KickGap time.Duration
}

// PresenceWriter writes the counted connections of the hub of this process into gateway_presence
// (M7-17 Design note 2, R-DM-51, docs/decisions.d/M7-17.md D-M7-17-6): every
// cluster.presence_flush_interval one flush refreshes the node row in gateway_presence_nodes,
// writes only the rows that are new or changed since the last successful flush (a connection that
// became live, changed its focus or idle flag) and deletes the rows of its connections that ended
// (AUD-Q12, srv-gateway-sync-7: an unchanged connection costs no write); when the node row was
// missing (the first flush, rows lost with the UNLOGGED tables), and every FullFlushEvery flushes,
// it writes all its rows, so a row lost outside its knowledge (deleted by a node of an older
// version during a rolling update) comes back within that bound. It deletes the nodes that stopped
// refreshing with their rows; a clean shutdown deletes all its rows. A connection that ends starts one extra flush (Hub.OnConnectionGone), so a worker stops
// routing hints to it without waiting for the interval (AUD-Q01/4), and so does a connection that
// goes live (Hub.OnConnectionLive), so a worker routes a hint decided right after the connect to
// it (V3-NOTIFY-FALLBACK): at once when the last extra flush lies at least KickGap back, otherwise
// one flush when the gap has passed, so a burst of ends and connects costs at most one extra
// write per gap. A failed write is logged and counted and never blocks a connection: the hub is only read
// under its own short locks. It is safe for concurrent use.
type PresenceWriter struct {
	cfg     PresenceWriterConfig
	hub     *Hub
	store   PresenceStore
	clk     clock.Clock
	log     *slog.Logger
	metrics PresenceMetrics

	mu     gosync.Mutex
	cancel context.CancelFunc
	done   chan struct{}
	// kick holds at most one pending extra flush after a connection ended.
	kick chan struct{}

	// flushMu serializes Flush and guards written, the rows of the last successful flush by
	// gateway session.
	flushMu gosync.Mutex
	written map[ids.ID]PresenceRow
	// flushes counts the successful flushes since the last full one.
	flushes int
}

// FullFlushEvery is the number of flush intervals after which the presence writer writes all its
// rows again (with cluster.presence_flush_interval 2s once a minute).
const FullFlushEvery = 30

// NewPresenceWriter returns the writer over the hub and store; clk nil means clock.System(), log
// nil slog.Default(), metrics nil counts nothing. Errors: a missing collaborator, a zero node or an
// interval or ttl that is not positive.
func NewPresenceWriter(cfg PresenceWriterConfig, hub *Hub, store PresenceStore, clk clock.Clock, log *slog.Logger,
	metrics PresenceMetrics) (*PresenceWriter, error) {
	if hub == nil || store == nil || cfg.Node.IsZero() || cfg.FlushInterval <= 0 || cfg.TTL <= 0 {
		return nil, errors.New("gateway: the presence writer needs the hub, the store, the node and positive " +
			"cluster.presence_flush_interval and cluster.presence_ttl")
	}
	if clk == nil {
		clk = clock.System()
	}
	if log == nil {
		log = slog.Default()
	}
	if cfg.KickGap <= 0 {
		cfg.KickGap = cfg.FlushInterval / 4
	}
	return &PresenceWriter{cfg: cfg, hub: hub, store: store, clk: clk, log: log, metrics: metrics, kick: make(chan struct{}, 1)}, nil
}

// presenceChanged asks the loop for one extra flush after a connection ended or went live; it
// never blocks, and a request while one is pending is the same request.
func (w *PresenceWriter) presenceChanged() {
	select {
	case w.kick <- struct{}{}:
	default:
	}
}

// Flush writes the current rows of the hub once (see PresenceWriter): the rows that differ from
// the last successful flush and the sessions that ended since. After a failure the next flush
// compares with the same earlier state, so nothing is lost. Errors: those of the store, after they
// were logged and counted.
func (w *PresenceWriter) Flush(ctx context.Context) error {
	now := w.clk.Now()
	rows := w.hub.PresenceRows()
	w.flushMu.Lock()
	defer w.flushMu.Unlock()
	f := PresenceFlush{Node: w.cfg.Node, Rows: rows, At: now, StaleBefore: now.Add(-w.cfg.TTL), Full: w.flushes == 0}
	current := make(map[ids.ID]PresenceRow, len(rows))
	for _, r := range rows {
		current[r.SessionID] = r
		if old, ok := w.written[r.SessionID]; !ok || !samePresence(old, r) {
			f.Changed = append(f.Changed, r)
		}
	}
	for id := range w.written {
		if _, ok := current[id]; !ok {
			f.Gone = append(f.Gone, id)
		}
	}
	if err := w.store.Flush(ctx, f); err != nil {
		w.failed(ctx)
		return err
	}
	w.written = current
	w.flushes = (w.flushes + 1) % FullFlushEvery
	return nil
}

// samePresence reports whether a and b carry the same row (person, device, focus in order, idle).
func samePresence(a, b PresenceRow) bool {
	return a.PrincipalID == b.PrincipalID && a.DeviceID == b.DeviceID && a.Idle == b.Idle && slices.Equal(a.Focus, b.Focus)
}

// failed logs and counts one failed write.
func (w *PresenceWriter) failed(ctx context.Context) {
	w.log.LogAttrs(ctx, slog.LevelWarn, msgPresenceWrite, slog.String(logKeyErrorType, errorTypePresenceWrite))
	if w.metrics != nil {
		w.metrics.PresenceWriteFailed(ctx)
	}
}

// Start runs the flush every cluster.presence_flush_interval until Stop, the first one at once,
// and one more each time a connection of the hub ends or goes live.
func (w *PresenceWriter) Start() {
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan struct{})
	w.mu.Lock()
	w.cancel, w.done = cancel, done
	w.mu.Unlock()
	w.hub.OnConnectionGone(w.presenceChanged)
	w.hub.OnConnectionLive(w.presenceChanged)
	go w.loop(ctx, done)
}

// loop is the goroutine of Start: a flush at once, then one per tick and the extra flushes of
// ended and new connections, at most one per KickGap (the gap is measured on the monotonic clock of the
// ticker, like the interval).
func (w *PresenceWriter) loop(ctx context.Context, done chan struct{}) {
	defer close(done)
	t := time.NewTicker(w.cfg.FlushInterval)
	defer t.Stop()
	var lastKick time.Time
	var deferred <-chan time.Time
	for {
		_ = w.Flush(ctx)
		for wait := true; wait; {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
				wait = false
			case <-deferred:
				deferred, lastKick, wait = nil, time.Now(), false
			case <-w.kick:
				switch since := time.Since(lastKick); {
				case deferred != nil:
					// The flush after the gap writes this end too.
				case since >= w.cfg.KickGap:
					lastKick, wait = time.Now(), false
				default:
					deferred = time.After(w.cfg.KickGap - since)
				}
			}
		}
	}
}

// Stop is the stop step of the writer (after the connections closed, 02 15.3): it ends the loop
// and deletes every row of the node within ctx. Errors: those of the delete, after they were
// logged and counted (the rows expire after cluster.presence_ttl).
func (w *PresenceWriter) Stop(ctx context.Context) error {
	w.mu.Lock()
	cancel, done := w.cancel, w.done
	w.mu.Unlock()
	w.hub.OnConnectionGone(nil)
	w.hub.OnConnectionLive(nil)
	if cancel != nil {
		cancel()
		select {
		case <-done:
		case <-ctx.Done():
			return ctx.Err()
		}
	}
	if err := w.store.DeleteNode(ctx, w.cfg.Node); err != nil {
		w.failed(ctx)
		return err
	}
	w.flushMu.Lock()
	w.written, w.flushes = nil, 0
	w.flushMu.Unlock()
	return nil
}
