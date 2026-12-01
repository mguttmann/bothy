// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/audit/app"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
)

// gateKEK is app.KEKSource that counts its calls and blocks each one until release is closed;
// fail makes every call an error.
type gateKEK struct {
	calls   atomic.Int32
	entered chan struct{}
	release chan struct{}
	fail    bool
	once    sync.Once
}

func newGateKEK(fail bool) *gateKEK {
	return &gateKEK{entered: make(chan struct{}), release: make(chan struct{}), fail: fail}
}

func (g *gateKEK) KEK(context.Context, string) ([]byte, error) {
	g.calls.Add(1)
	g.once.Do(func() { close(g.entered) })
	<-g.release
	if g.fail {
		return nil, errors.New("gate KEK: unavailable")
	}
	return kekHex, nil
}

// within runs fn and fails the test when it does not return within testkit.Patience.
func within(t *testing.T, what string, fn func()) {
	t.Helper()
	done := make(chan struct{})
	go func() { defer close(done); fn() }()
	testkit.Receive(t, what+" returning", (<-chan struct{})(done))
}

// TestKeyring_MissSharesOneLoadAndHonoursTheContext (#1010): while the load of a cache miss waits
// for the key-encryption key, a caller whose context ends returns at once, and every concurrent
// caller gets the key of the one load.
func TestKeyring_MissSharesOneLoadAndHonoursTheContext(t *testing.T) {
	t.Parallel()
	w := newWorld(t, time.Minute, 10)
	kek := newGateKEK(false)
	keyring := app.NewKeyring(w.store, w.uow, kek, kekRef, 30*24*time.Hour)

	const n = 8
	var wg sync.WaitGroup
	got := make([]error, n)
	for i := range n {
		wg.Go(func() { _, _, got[i] = keyring.Current(context.Background(), t0) })
	}
	<-kek.entered
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	within(t, "Current with an ended context during a load", func() {
		if _, _, err := keyring.Current(ctx, t0); err == nil {
			t.Error("Current with an ended context returned a key while the load was blocked")
		}
	})
	close(kek.release)
	within(t, "the waiting callers", wg.Wait)
	for i, err := range got {
		if err != nil {
			t.Fatalf("caller %d: %v", i, err)
		}
	}
	// One load resolves the key-encryption key twice: to seal the new key and to open the row.
	w.store.mu.Lock()
	inserts := w.store.inserts
	w.store.mu.Unlock()
	if c := kek.calls.Load(); c != 2 || inserts != 1 {
		t.Fatalf("KEK calls = %d, key inserts = %d; want one shared load (2, 1)", c, inserts)
	}
}

// TestKeyring_FailedLoadAnswersBriefly (#1010): a failed load answers the callers that follow at
// about the same time, slightly earlier included, with its error, without a new load; a later
// time loads again.
func TestKeyring_FailedLoadAnswersBriefly(t *testing.T) {
	t.Parallel()
	w := newWorld(t, time.Minute, 10)
	kek := newGateKEK(true)
	close(kek.release)
	keyring := app.NewKeyring(w.store, w.uow, kek, kekRef, 30*24*time.Hour)
	for range 3 {
		if _, _, err := keyring.Current(context.Background(), t0); err == nil {
			t.Fatal("Current with a failing KEK returned a key")
		}
	}
	// A caller whose clock reads slightly earlier than the failed load's gets its error too.
	if _, _, err := keyring.Current(context.Background(), t0.Add(-time.Millisecond)); err == nil {
		t.Fatal("Current with a failing KEK returned a key")
	}
	if c := kek.calls.Load(); c != 1 {
		t.Fatalf("KEK calls = %d, want 1", c)
	}
	if _, _, err := keyring.Current(context.Background(), t0.Add(time.Hour)); err == nil {
		t.Fatal("Current with a failing KEK returned a key")
	}
	if c := kek.calls.Load(); c != 2 {
		t.Fatalf("KEK calls after the failure aged = %d, want 2", c)
	}
}
