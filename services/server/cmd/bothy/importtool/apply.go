// SPDX-License-Identifier: Apache-2.0

package importtool

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"maps"
	"net/http"
	"sync"
	"time"

	"github.com/OWNER/bothy/services/server/api/restclient"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
)

// cursorVersion is the version of the cursor object the tool owns (22 7.3; docs/DECISIONS.md
// D-M8-04-8).
const cursorVersion = 1

// cursorDoc is the cursor object of a source: the highest fully taken-over message per Discord
// channel (main thread) and thread, the run lease (22 7.3, 7.4) and, per thread, the fingerprint
// of the name and done state last posted (threadFingerprint), so a read mirror round re-posts a
// thread item only when Discord shows it differently (22 12.2 item 3).
type cursorDoc struct {
	Version  int               `json:"version"`
	Run      *leaseDoc         `json:"run,omitempty"`
	Channels map[string]string `json:"channels"`
	Threads  map[string]string `json:"threads"`
	Mirrored map[string]string `json:"mirrored,omitempty"`
}

// leaseDoc is the run lease: the ID of the writing run and the time of its last renewal.
type leaseDoc struct {
	ID        string `json:"id"`
	RenewedAt string `json:"renewed_at"`
}

// decodeCursor reads the stored cursor; an empty object is a fresh cursor. A cursor this tool
// cannot read (another version, another layout) is a finding (exit 2, srv-import-16): starting
// over would replace it, with every position of the run that wrote it, at the next write.
func decodeCursor(raw *restclient.JsonObject) (cursorDoc, error) {
	c := freshCursor()
	if raw == nil || len(*raw) == 0 {
		return c, nil
	}
	b, err := json.Marshal(*raw)
	if err != nil {
		return c, err
	}
	var d cursorDoc
	if err := json.Unmarshal(b, &d); err != nil {
		return c, finding("the cursor of the import source is not the cursor of this tool (%v); the run writes nothing", err)
	}
	if d.Version != cursorVersion {
		return c, finding("the cursor of the import source has version %d, this tool reads version %d: "+
			"the run writes nothing; use the version of the tool that wrote it", d.Version, cursorVersion)
	}
	if d.Channels == nil {
		d.Channels = map[string]string{}
	}
	if d.Threads == nil {
		d.Threads = map[string]string{}
	}
	return d, nil
}

// freshCursor is the cursor of a source nothing was taken over from yet.
func freshCursor() cursorDoc {
	return cursorDoc{Version: cursorVersion, Channels: map[string]string{}, Threads: map[string]string{}}
}

// threadFingerprint is the mirrored state of a thread in the cursor: "c:" or "o:" for done or open
// and the start of the SHA-256 of its name, so the cursor never holds a thread name.
func threadFingerprint(name string, closed bool) string {
	sum := sha256.Sum256([]byte(name))
	state := "o:"
	if closed {
		state = "c:"
	}
	return state + hex.EncodeToString(sum[:8])
}

// mirrored returns the stored fingerprint of a thread; ok is false when none is stored.
func (c cursorDoc) mirrored(id string) (string, bool) {
	fp, ok := c.Mirrored[id]
	return fp, ok
}

// object returns the cursor as the JSON object of setImportCursor.
func (c cursorDoc) object() (restclient.JsonObject, error) {
	b, err := json.Marshal(c)
	if err != nil {
		return nil, err
	}
	var out restclient.JsonObject
	return out, json.Unmarshal(b, &out)
}

// newRunID returns a random run ID for the lease.
func newRunID() string {
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

// writer holds the cursor and the run lease of an --apply run and sends every write of the run.
// One mutex serializes the lease renewal and the cursor writes of the batches (brief design note
// 8), so a renewal never overwrites a newer cursor and a lost lease stops both.
type writer struct {
	api    bothyAPI
	reads  bothyReads
	src    restclient.Uuid
	clk    clock.Clock
	runID  string
	stale  time.Duration
	mu     sync.Mutex
	cur    cursorDoc
	stats  map[string]any
	server time.Time // the server time of the lease write, from its Date header
}

// acquire reads the source and its cursor and takes the lease: a lease of another run renewed
// less than import.lease_stale_after ago ends the run with exit 3 unless takeover (22 7.4).
func (w *writer) acquire(ctx context.Context, takeover bool) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	src, err := w.reads.source(ctx, w.src)
	if err != nil {
		return err
	}
	if w.cur, err = decodeCursor(src.Cursor); err != nil {
		return err
	}
	if l := w.cur.Run; l != nil && l.ID != w.runID && !takeover {
		at, err := time.Parse(time.RFC3339Nano, l.RenewedAt)
		if err == nil && w.clk.Now().Sub(at) < w.stale {
			return &leaseError{msg: "another run holds the lease of the source (renewed less than import.lease_stale_after ago); " +
				"wait for it or use --takeover"}
		}
	}
	return w.write(ctx)
}

// check re-reads the lease: when another run took it over, the run stops writing at once (22 7.4).
// The caller holds w.mu.
func (w *writer) check(ctx context.Context) error {
	src, err := w.reads.source(ctx, w.src)
	if err != nil {
		return err
	}
	if src.State != restclient.ImportSourceStateRunning {
		return &APIError{Op: "getImport", Status: http.StatusConflict, Code: "conflict", Reason: reasonNotRunning}
	}
	cur, err := decodeCursor(src.Cursor)
	if err != nil {
		return err
	}
	if l := cur.Run; l == nil || l.ID != w.runID {
		return &leaseError{msg: "another run took over the lease of the source (--takeover); this run stopped writing"}
	}
	return nil
}

// write stores the cursor with a renewed lease and the tool counters. The caller holds w.mu.
func (w *writer) write(ctx context.Context) error {
	w.cur.Run = &leaseDoc{ID: w.runID, RenewedAt: w.clk.Now().UTC().Format(time.RFC3339Nano)}
	return w.put(ctx)
}

// put sends setImportCursor with the current cursor and counters. The caller holds w.mu.
func (w *writer) put(ctx context.Context) error {
	obj, err := w.cur.object()
	if err != nil {
		return err
	}
	body := restclient.SetImportCursorJSONRequestBody{Cursor: obj}
	if w.stats != nil {
		st := restclient.JsonObject(maps.Clone(w.stats))
		body.Stats = &st
	}
	resp, err := w.api.SetImportCursorWithResponse(ctx, w.src, body)
	if err != nil {
		return err
	}
	if resp.JSON200 == nil {
		return apiError("setImportCursor", resp.HTTPResponse, resp.Body)
	}
	if w.server.IsZero() {
		if at, err := http.ParseTime(resp.HTTPResponse.Header.Get("Date")); err == nil {
			w.server = at
		}
	}
	return nil
}

// renew checks and renews the lease (the ticker of the run).
func (w *writer) renew(ctx context.Context) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.check(ctx); err != nil {
		return err
	}
	return w.write(ctx)
}

// beforeBatch checks the lease before a write (22 7.4).
func (w *writer) beforeBatch(ctx context.Context) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.check(ctx)
}

// advance moves the cursor of a main thread (channel true) or thread to last after a successful
// batch, renews the lease and stores the counters in the same setImportCursor call (22 7.3).
func (w *writer) advance(ctx context.Context, channel bool, id, last string, stats map[string]any) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.check(ctx); err != nil {
		return err
	}
	if channel {
		w.cur.Channels[id] = last
	} else {
		w.cur.Threads[id] = last
	}
	w.stats = stats
	return w.write(ctx)
}

// release clears the lease at the end of the run and stores the final counters.
func (w *writer) release(ctx context.Context, stats map[string]any) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.check(ctx); err != nil {
		return err
	}
	w.stats = stats
	w.cur.Run = nil
	return w.put(ctx)
}

// position returns the stored cursor of a main thread or thread ("0" for none).
func (w *writer) position(channel bool, id string) string {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.cur.position(channel, id)
}

// position returns the cursor of a main thread or thread ("0" for none).
func (c cursorDoc) position(channel bool, id string) string {
	m := c.Threads
	if channel {
		m = c.Channels
	}
	if v, ok := m[id]; ok && v != "" {
		return v
	}
	return "0"
}

// mark records the fingerprint of a thread item that was posted; the next cursor write stores it.
func (w *writer) mark(id, fp string) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if w.cur.Mirrored == nil {
		w.cur.Mirrored = map[string]string{}
	}
	w.cur.Mirrored[id] = fp
}

// snapshot returns a copy of the cursor for the reads of a mirror round.
func (w *writer) snapshot() cursorDoc {
	w.mu.Lock()
	defer w.mu.Unlock()
	c := w.cur
	c.Channels, c.Threads, c.Mirrored = maps.Clone(c.Channels), maps.Clone(c.Threads), maps.Clone(c.Mirrored)
	return c
}

// renewLoop renews the lease every import.follow.poll_interval while ctx lives, independent of the
// batches (brief design note 8): long rate-limit waits or uploads never let the lease age past
// import.lease_stale_after. A failed renewal ends the run through stop.
func (w *writer) renewLoop(ctx context.Context, every time.Duration, sleep Sleeper, stop context.CancelCauseFunc) {
	for {
		if err := sleep(ctx, every); err != nil {
			return
		}
		if err := w.renew(ctx); err != nil {
			if ctx.Err() == nil {
				stop(err)
			}
			return
		}
	}
}

// sendBatch sends one batch (applyImportBatch) and returns its items by origin key.
func sendBatch(ctx context.Context, api bothyAPI, src restclient.Uuid, b restclient.ImportBatch) (map[string]restclient.ImportItem, error) {
	resp, err := api.ApplyImportBatchWithResponse(ctx, src, b)
	if err != nil {
		return nil, err
	}
	if resp.JSON200 == nil {
		return nil, batchError(resp.HTTPResponse, resp.Body, b)
	}
	out := make(map[string]restclient.ImportItem, len(resp.JSON200.Items))
	for _, it := range resp.JSON200.Items {
		out[it.OriginKey] = it
	}
	if len(out) != len(b.Items) {
		return nil, fmt.Errorf("bothy: applyImportBatch answered %d items for %d", len(out), len(b.Items))
	}
	return out, nil
}

// object builds an ImportObject from typed data.
func object(key, kind string, data any, sha string) (restclient.ImportObject, error) {
	b, err := json.Marshal(data)
	if err != nil {
		return restclient.ImportObject{}, err
	}
	var obj restclient.JsonObject
	if err := json.Unmarshal(b, &obj); err != nil {
		return restclient.ImportObject{}, err
	}
	o := restclient.ImportObject{OriginKey: key, ItemKind: restclient.ImportObjectItemKind(kind), Data: obj}
	if sha != "" {
		o.ContentSha256 = &sha
	}
	return o, nil
}
