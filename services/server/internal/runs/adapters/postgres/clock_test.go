// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// TestRepository_WritesTheTimeOfTheUseCase: the follow-up statements and the autonomy counts store
// the time the use case passes, not the clock of the adapter or of the database.
func TestRepository_WritesTheTimeOfTheUseCase(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	w := e.world(t)
	t0 := time.Date(2001, 2, 3, 4, 5, 6, 0, time.UTC)
	a := e.insert(t, newRun(w, w.thread, w.robin, t0), true)
	b := e.insert(t, newRun(w, w.other, w.sam, t0), true)
	at := func(sql string, args ...any) time.Time {
		t.Helper()
		var got time.Time
		if err := e.owner.QueryRow(context.Background(), sql, args...).Scan(&got); err != nil {
			t.Fatal(err)
		}
		return got.UTC()
	}
	list := []ids.ID{w.msg}
	e.do(t, func(ctx context.Context) error {
		if err := e.repo.InsertFollowup(ctx, a.ID, w.msg); err != nil {
			return err
		}
		return e.repo.SetFollowupStates(ctx, a.ID, list, lifecycle.FollowupDeferred, t0)
	})
	if got := at(`SELECT updated_at FROM run_followups WHERE message_id = $1`, w.msg.String()); !got.Equal(t0) {
		t.Errorf("SetFollowupStates stored %v, want %v", got, t0)
	}
	t1 := t0.Add(time.Hour)
	e.do(t, func(ctx context.Context) error { return e.repo.MoveFollowups(ctx, a.ID, b.ID, list, t1) })
	if got := at(`SELECT updated_at FROM run_followups WHERE message_id = $1`, w.msg.String()); !got.Equal(t1) {
		t.Errorf("MoveFollowups stored %v, want %v", got, t1)
	}
	t2 := t1.Add(time.Hour)
	e.do(t, func(ctx context.Context) error {
		return e.repo.SaveAutonomy(ctx, w.thread, w.alex, wake.Autonomy{Chain: 1}, t2)
	})
	if got := at(`SELECT updated_at FROM run_autonomy WHERE thread_id = $1`, w.thread.String()); !got.Equal(t2) {
		t.Errorf("SaveAutonomy stored %v, want %v", got, t2)
	}
	t3 := t2.Add(time.Hour)
	e.do(t, func(ctx context.Context) error { return e.repo.ResetAutonomy(ctx, w.thread, w.alex, t3) })
	if got := at(`SELECT updated_at FROM run_autonomy WHERE thread_id = $1`, w.thread.String()); !got.Equal(t3) {
		t.Errorf("ResetAutonomy stored %v, want %v", got, t3)
	}
}

// TestAdapter_HasNoClockOfItsOwn: the adapter takes every time from the use case (the clock of
// runs/app). No production file reads time.Now and no statement calls now().
func TestAdapter_HasNoClockOfItsOwn(t *testing.T) {
	t.Parallel()
	check := func(pattern, banned string) {
		t.Helper()
		files, err := filepath.Glob(pattern)
		if err != nil || len(files) == 0 {
			t.Fatalf("no files for %s: %v", pattern, err)
		}
		for _, f := range files {
			if strings.HasSuffix(f, "_test.go") {
				continue
			}
			raw, err := os.ReadFile(f) // #nosec G304 -- a file of this package
			if err != nil {
				t.Fatal(err)
			}
			if strings.Contains(strings.ToLower(string(raw)), banned) {
				t.Errorf("%s uses %s; pass the time of the use case instead", f, banned)
			}
		}
	}
	check("*.go", "time.now()")
	check(filepath.Join("queries", "*.sql"), "now()")
}
