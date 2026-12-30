// SPDX-License-Identifier: Apache-2.0

package app

import (
	"sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// answers holds the codes the owner entered for a sign-in, in the memory of this process and nowhere
// else: a restart forgets them, and with several nodes only the one that took a code has it. No
// error, log or audit entry ever gets one. The zero value is ready.
type answers struct {
	mu   sync.Mutex
	held map[ids.ID]*heldAnswer
}

// heldAnswer is one code. It answers one link: when the service sends another, it is void.
type heldAnswer struct {
	link, code string
	until      time.Time
}

// put keeps the code for task until the given time and forgets it then, asked for or not.
func (a *answers) put(task ids.ID, h heldAnswer, now time.Time) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.held == nil {
		a.held = map[ids.ID]*heldAnswer{}
	}
	mine := &h
	a.held[task] = mine
	time.AfterFunc(h.until.Sub(now), func() {
		a.mu.Lock()
		defer a.mu.Unlock()
		if a.held[task] == mine {
			delete(a.held, task)
		}
	})
}

// get returns the code that answers link.
func (a *answers) get(task ids.ID, link string, now time.Time) (code string, ok bool) {
	a.mu.Lock()
	defer a.mu.Unlock()
	h := a.held[task]
	if h == nil || h.link != link || !now.Before(h.until) {
		return "", false
	}
	return h.code, true
}

// drop forgets the code of task.
func (a *answers) drop(task ids.ID) {
	a.mu.Lock()
	defer a.mu.Unlock()
	delete(a.held, task)
}
