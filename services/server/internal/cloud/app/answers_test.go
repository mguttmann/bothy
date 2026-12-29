// SPDX-License-Identifier: Apache-2.0

package app

import (
	"testing"
	"testing/synctest"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// TestAnswers: a code answers one link and leaves the memory at its end, asked for or not.
func TestAnswers(t *testing.T) {
	t.Parallel()
	synctest.Test(t, func(t *testing.T) {
		var a answers
		task, start := ids.New(), time.Now()
		put := func(link, code string, d time.Duration) {
			a.put(task, heldAnswer{link: link, code: code, until: time.Now().Add(d)}, time.Now())
		}
		put("first", "one", time.Minute)
		if _, ok := a.get(task, "second", start); ok {
			t.Error("a code answered another link")
		}
		if code, ok := a.get(task, "first", start); !ok || code != "one" {
			t.Errorf("code %q, %v", code, ok)
		}
		if _, ok := a.get(task, "first", start.Add(time.Minute)); ok {
			t.Error("a code outlived its time")
		}
		// The end of a former code does not take the later one away.
		time.Sleep(30 * time.Second)
		put("second", "two", time.Minute)
		time.Sleep(45 * time.Second)
		if _, ok := a.get(task, "second", time.Now()); !ok {
			t.Error("the later code went with the former one")
		}
		time.Sleep(time.Minute)
		synctest.Wait()
		if n := len(a.held); n != 0 {
			t.Errorf("%d codes in memory after their end", n)
		}
	})
}
