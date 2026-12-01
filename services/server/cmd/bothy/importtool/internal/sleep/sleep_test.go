// SPDX-License-Identifier: Apache-2.0

package sleep

import (
	"context"
	"errors"
	"testing"
	"time"
)

// TestContextEndsWithTheContext: a wait ends with the context error when the context ends first
// and with nil when the time is up.
func TestContextEndsWithTheContext(t *testing.T) {
	t.Parallel()
	if err := Context(t.Context(), time.Millisecond); err != nil {
		t.Errorf("an elapsed wait = %v, want nil", err)
	}
	ctx, cancel := context.WithCancel(t.Context())
	cancel()
	if err := Context(ctx, time.Hour); !errors.Is(err, context.Canceled) {
		t.Errorf("a cancelled wait = %v, want context.Canceled", err)
	}
}
