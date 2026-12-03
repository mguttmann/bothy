// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// TestNew_RefusesEveryMissingCollaborator: every field of Deps is required; New refuses each one
// left nil and names it, so a miswiring is a construction error and never a path at runtime.
func TestNew_RefusesEveryMissingCollaborator(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	full := w.deps()
	if _, err := app.New(w.config(), full); err != nil {
		t.Fatalf("New with every collaborator: %v", err)
	}
	v := reflect.ValueOf(full)
	for i := range v.NumField() {
		name := v.Type().Field(i).Name
		missing := full
		f := reflect.ValueOf(&missing).Elem().Field(i)
		f.Set(reflect.Zero(f.Type()))
		_, err := app.New(w.config(), missing)
		if err == nil || !strings.Contains(err.Error(), "Deps."+name) {
			t.Errorf("New without %s: %v", name, err)
		}
	}
}

// TestNew_RefusesBadLimits: New refuses the limits Config.check refuses.
func TestNew_RefusesBadLimits(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	full := w.deps()
	good := app.Config{PageSizeDefault: 3, PageSizeMax: 5, StepDetailMaxBytes: 256, QueuedMaxAge: time.Hour, EventPayloadMaxBytes: 65536,
		CancelGrace: time.Second, PresenceTimeout: time.Second, OrphanTimeout: time.Minute, StallAfter: time.Minute, ReasonMaxChars: 10,
		ComponentDefaultTTL: time.Hour, ComponentMaxPerMessage: 25, ComponentCustomIDMaxChars: 100, ComponentFormMaxFields: 10,
		MaxContentBytes: 4096, ExcerptMaxChars: 8, MaxStepsPersisted: 4, StatusLineMaxChars: 8, SummaryMaxChars: 8,
		InvocationHoldMax: time.Minute, TranscriptHoldMax: time.Minute}
	for name, cfg := range map[string]app.Config{
		"default below 1":     {PageSizeDefault: 0, PageSizeMax: 5, StepDetailMaxBytes: 256, QueuedMaxAge: time.Hour, EventPayloadMaxBytes: 65536},
		"default above max":   {PageSizeDefault: 6, PageSizeMax: 5, StepDetailMaxBytes: 256, QueuedMaxAge: time.Hour, EventPayloadMaxBytes: 65536},
		"step detail below 1": {PageSizeDefault: 3, PageSizeMax: 5, StepDetailMaxBytes: 0, QueuedMaxAge: time.Hour, EventPayloadMaxBytes: 65536},
		"queued age zero":     {PageSizeDefault: 3, PageSizeMax: 5, StepDetailMaxBytes: 256, EventPayloadMaxBytes: 65536},
		"payload below 1":     {PageSizeDefault: 3, PageSizeMax: 5, StepDetailMaxBytes: 256, QueuedMaxAge: time.Hour},
	} {
		cfg.CancelGrace, cfg.PresenceTimeout, cfg.OrphanTimeout, cfg.ReasonMaxChars = good.CancelGrace, good.PresenceTimeout, good.OrphanTimeout, good.ReasonMaxChars
		cfg.ExcerptMaxChars, cfg.MaxStepsPersisted, cfg.InvocationHoldMax = good.ExcerptMaxChars, good.MaxStepsPersisted, good.InvocationHoldMax
		cfg.TranscriptHoldMax = good.TranscriptHoldMax
		cfg.StatusLineMaxChars, cfg.SummaryMaxChars = good.StatusLineMaxChars, good.SummaryMaxChars
		if _, err := app.New(cfg, full); err == nil {
			t.Errorf("%s: no error", name)
		}
	}
	// M2-09: the limits of start, cancel and the stall check.
	for name, mut := range map[string]func(*app.Config){
		"negative leeway":    func(c *app.Config) { c.ClockLeeway = -time.Second },
		"cancel grace zero":  func(c *app.Config) { c.CancelGrace = 0 },
		"presence zero":      func(c *app.Config) { c.PresenceTimeout = 0 },
		"orphan zero":        func(c *app.Config) { c.OrphanTimeout = 0 },
		"reason length zero": func(c *app.Config) { c.ReasonMaxChars = 0 },
		// M2-10: the limits of patchRun.
		"excerpt length zero": func(c *app.Config) { c.ExcerptMaxChars = 0 },
		"max steps zero":      func(c *app.Config) { c.MaxStepsPersisted = 0 },
		// AUD-srv-runs-01: the lengths of the texts in run.state_changed.
		"status line length zero": func(c *app.Config) { c.StatusLineMaxChars = 0 },
		"summary length zero":     func(c *app.Config) { c.SummaryMaxChars = 0 },
		// M3-07: the release time of a held invocation.
		"hold max zero": func(c *app.Config) { c.InvocationHoldMax = 0 },
		// M3-09: the release time of an invocation held for its transcript.
		"transcript hold max zero": func(c *app.Config) { c.TranscriptHoldMax = 0 },
	} {
		cfg := good
		mut(&cfg)
		if _, err := app.New(cfg, full); err == nil {
			t.Errorf("%s: no error", name)
		}
	}
	svc, err := app.New(good, full)
	if err != nil || svc == nil {
		t.Fatalf("New with every collaborator: %v", err)
	}
}
