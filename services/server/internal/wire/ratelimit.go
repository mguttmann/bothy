// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/OWNER/bothy/services/server/api/routes"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/httpserver"
	"github.com/OWNER/bothy/services/server/internal/platform/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/platform/ratelimit"
)

// RateLimitConfig reads the configuration of the rate limiter from v: ratelimit.max_tracked_keys
// and ratelimit.sweep_interval through config.Bind, and per_minute and burst of every class of
// ratelimit.Classes(), whose key names the class catalogue derives (perMinuteKey, burstKey). The
// schema bounds each value; the error is that of Bind.
func RateLimitConfig(v *config.Values) (ratelimit.Config, error) {
	var k struct {
		MaxTrackedKeys int           `config:"ratelimit.max_tracked_keys"`
		SweepInterval  time.Duration `config:"ratelimit.sweep_interval"`
	}
	if err := config.Bind(v, &k); err != nil {
		return ratelimit.Config{}, fmt.Errorf("wire: rate-limit configuration: %w", err)
	}
	cfg := ratelimit.Config{
		Classes:        make(map[ratelimit.Class]ratelimit.Limits, len(ratelimit.Classes())),
		MaxTrackedKeys: k.MaxTrackedKeys,
		SweepInterval:  k.SweepInterval,
	}
	for _, c := range ratelimit.Classes() {
		cfg.Classes[c] = ratelimit.Limits{PerMinute: int(v.Int(perMinuteKey(c))), Burst: int(v.Int(burstKey(c)))}
	}
	return cfg, nil
}

// checkRateLimitRoutes is the start check of M1-19: every class of the catalogue has limits in
// cfg, and every enabled REST operation has a class with limits that a REST request can key:
// rl.typing and rl.gateway_connect belong to the gateway, and rl.webhook_in needs the path
// parameter webhook_id. The error names every operation that fails.
func checkRateLimitRoutes(ops []routes.Operation, cfg ratelimit.Config) error {
	var problems []error
	for _, c := range ratelimit.Classes() {
		if _, ok := cfg.Classes[c]; !ok {
			problems = append(problems, fmt.Errorf("rate-limit class %s of the catalogue has no limits", c))
		}
	}
	for _, op := range ops {
		class := ratelimit.Class(op.RateLimitClass)
		_, configured := cfg.Classes[class]
		kind, known := ratelimit.KindOf(class)
		switch {
		case !known || !configured:
			problems = append(problems, fmt.Errorf("operation %s has the rate-limit class %q, which has no limits", op.ID, class))
		case ratelimit.GatewayClass(class):
			problems = append(problems, fmt.Errorf("operation %s has the rate-limit class %s, which only the gateway counts", op.ID, class))
		case kind == ratelimit.KeyIncomingWebhook && !strings.Contains(op.Path, "{"+ratelimit.PathWebhookID+"}"):
			problems = append(problems, fmt.Errorf("operation %s has the rate-limit class %s but no path parameter %s", op.ID, class, ratelimit.PathWebhookID))
		}
	}
	if len(problems) > 0 {
		return fmt.Errorf("rate-limit check failed: %w", errors.Join(problems...))
	}
	return nil
}

// InstallRateLimits is the rate-limit part of start step 7 (roles api and all): it reads the
// configuration from v, runs the start check over the enabled operations ops, builds the limiter
// on clk (nil means clock.System()) with bothy.ratelimit.rejected on the global meter provider of
// platform/otel (call it after otel.Setup) and installs it in chain (ratelimit.Install). The
// caller starts the sweeper (Limiter.Run) and stops it on shutdown. Call it before the routes are
// mounted. The error is the failed check or an
// invalid value; the start ends with exit code 1.
func InstallRateLimits(chain *httpserver.Chain, v *config.Values, ops []routes.Operation, clk clock.Clock) (*ratelimit.Limiter, error) {
	cfg, err := RateLimitConfig(v)
	if err != nil {
		return nil, err
	}
	if err := checkRateLimitRoutes(ops, cfg); err != nil {
		return nil, err
	}
	l, err := ratelimit.New(cfg, clk, nil)
	if err != nil {
		return nil, err
	}
	ratelimit.Install(chain, l)
	return l, nil
}

// startSweeper runs l.Run as a background loop of r (Runner.Background: a panic or an unexpected
// end fails the runner) and registers the stop step ratelimit_sweeper that ends it and waits for
// it. The step runs in PhaseHTTP, after the public listener closed, because only requests use the
// buckets; running it twice is harmless.
func startSweeper(r *lifecycle.Runner, l *ratelimit.Limiter) {
	r.Background("ratelimit_sweeper", lifecycle.PhaseHTTP, l.Run)
}
