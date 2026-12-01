// SPDX-License-Identifier: Apache-2.0

// Package kit holds the helpers the use case packages of the agents module share (V3-74): the
// resource descriptor of an agent, the caller of a request, the actor of an event, the time and ID
// forms of the API, the wrapping of internal errors and the log keys. It holds no use case and no
// port.
package kit

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// AgentResource describes the agent id: kind agent, owned by itself, so agent-self holds for it.
func AgentResource(id ids.ID) authorize.Resource {
	return authorize.Resource{Kind: authorize.ResourceAgent, ID: id, OwnerID: id}
}

// timestampLayout is the form of every API time (06 section 2): UTC, milliseconds, suffix Z.
const timestampLayout = "2006-01-02T15:04:05.000Z"

// Stamp formats t; the zero time is absent.
func Stamp(t time.Time) string {
	if t.IsZero() {
		return ""
	}
	return t.UTC().Truncate(time.Millisecond).Format(timestampLayout)
}

// OptionalID formats id; the zero ID is absent.
func OptionalID(id ids.ID) string {
	if id.IsZero() {
		return ""
	}
	return id.String()
}

// EventActor returns the actor of the request in ctx; none outside a request.
func EventActor(ctx context.Context) (eventlog.ActorKind, ids.ID) {
	a, ok := actor.FromContext(ctx)
	if !ok || a.ID.IsZero() {
		return "", ids.ID{}
	}
	switch a.Kind {
	case actor.KindUser:
		return eventlog.ActorUser, a.ID
	case actor.KindAgent:
		return eventlog.ActorAgent, a.ID
	case actor.KindApp:
		return eventlog.ActorApp, a.ID
	case actor.KindHost, actor.KindAnonymous:
	}
	return "", ids.ID{}
}

// WithCaller puts caller into ctx as the principal of the request, which the recorder and the
// events read; a different principal already in ctx is a programming error.
func WithCaller(ctx context.Context, caller actor.Actor) (context.Context, error) {
	if have, ok := actor.FromContext(ctx); ok && (have.ID != caller.ID || have.Kind != caller.Kind) {
		return nil, errs.New(errs.CodeInternalError, "agents: the caller is not the principal of the request")
	}
	return actor.WithActor(ctx, caller), nil
}

// Invisible is the not_found of a missing agent, the same body as an invisible one.
func Invisible() error { return errs.New(errs.CodeNotFound, "") }

// Internal wraps a failure as internal_error; a kernel/errs error of kind
// internal passes.
func Internal(err error, what string) error {
	if err == nil {
		return errs.New(errs.CodeInternalError, what)
	}
	return errs.Wrap(errs.CodeInternalError, err, what)
}

// LogKeyAgentID is the log key of the agent of a failed publish (signals.md 7: IDs only in logs
// and spans).
const LogKeyAgentID = "bothy.agent.id"

// LogKeyErrorType is the log key of the class of an error, never its text (errs.Type).
const LogKeyErrorType = "error.type"

// ResourceAgent is the resource kind of an agent in audit entries and events (05 section 4.10).
const ResourceAgent = "agent"

// ResourceInstance is the resource kind of the instance in audit entries (agent.create, the
// interview).
const ResourceInstance = "instance"

// InstanceResource is the resource of the instance-wide actions (agent.create,
// agent.billing_mode.set_all, agent.templates.read).
var InstanceResource = authorize.Resource{Kind: authorize.ResourceInstance}

// Codes converts field names into audit codes.
func Codes(names []string) auditing.Value {
	vs := make([]auditing.Value, 0, len(names))
	for _, n := range names {
		vs = append(vs, auditing.Code(n))
	}
	return auditing.List(vs...)
}
