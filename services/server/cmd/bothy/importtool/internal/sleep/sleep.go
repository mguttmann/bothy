// SPDX-License-Identifier: Apache-2.0

// Package sleep holds the one waiting function of the import tool that the tool, its Discord
// client and its server client share (srv-import-14), so every wait of a run (rate limits,
// pairing polls, lease renewals) ends the same way when the run ends.
package sleep

import (
	"context"
	"time"
)

// Sleeper waits d or until ctx ends, whichever comes first, and returns the context error in
// the second case. Tests pass a recording sleeper that never waits.
type Sleeper func(ctx context.Context, d time.Duration) error

// Context is the Sleeper of production: a timer that ends early with the context.
func Context(ctx context.Context, d time.Duration) error {
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-t.C:
		return nil
	}
}
