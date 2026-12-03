// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"strings"
	"testing"

	authzapp "github.com/OWNER/bothy/services/server/internal/authz/app"
	chatapp "github.com/OWNER/bothy/services/server/internal/chat/app"
	messagingapp "github.com/OWNER/bothy/services/server/internal/messaging/app"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/runstest"
	runsapp "github.com/OWNER/bothy/services/server/internal/runs/app"
)

// threadsWithoutOperators is a thread port of runs that cannot change the operator of a thread.
type threadsWithoutOperators struct{ runsapp.ThreadPort }

// TestWithContext_RequiresThreadOperators: a thread port without runsapp.ThreadOperators is
// refused when runs is built, instead of leaving the port nil until the first retrigger fails
// with an internal error (srv-wire-13); the chat use cases pass.
func TestWithContext_RequiresThreadOperators(t *testing.T) {
	t.Parallel()
	az := (*authzapp.Authorizer)(nil)
	var out runsapp.Deps
	err := withContext(&out, az, RunsDeps{Messages: (*messagingapp.Service)(nil), Threads: threadsWithoutOperators{}})
	if err == nil || !strings.Contains(err.Error(), "operator of a thread") {
		t.Fatalf("withContext = %v, want the refusal of the thread port", err)
	}
	if err := withContext(&out, az, RunsDeps{Messages: (*messagingapp.Service)(nil), Threads: (*chatapp.Service)(nil),
		Sessions: runstest.NoSessions{}}); err != nil || out.ThreadOperators == nil {
		t.Fatalf("withContext with the chat use cases = %v, ThreadOperators set %v", err, out.ThreadOperators != nil)
	}
}
