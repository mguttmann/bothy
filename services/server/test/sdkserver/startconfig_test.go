// SPDX-License-Identifier: Apache-2.0

//go:build sdkserver

package sdkserver_test

import "testing"

// TestStartConfig_RaisesTheConsumerLimit (AUD-PKG-Q12-server-gateway-notify-terminal): start
// raises agent.max_consumers to its largest value, because the real-server suites give every test
// a consumer name of its own on one agent and the 17th name was refused with 4018
// consumer_limit_reached; a key of the request still wins, and the rate limits stay raised.
func TestStartConfig_RaisesTheConsumerLimit(t *testing.T) {
	t.Parallel()
	cfg := startConfig(nil)
	if got := cfg["agent.max_consumers"]; got != "10000" {
		t.Errorf("agent.max_consumers = %q, want 10000", got)
	}
	if cfg["ratelimit.rl.public_auth.per_minute"] == "" {
		t.Error("the rate limits are not raised")
	}
	if got := startConfig(map[string]string{"agent.max_consumers": "2"})["agent.max_consumers"]; got != "2" {
		t.Errorf("agent.max_consumers of the request = %q, want 2", got)
	}
}
