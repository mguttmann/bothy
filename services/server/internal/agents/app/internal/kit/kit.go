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
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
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
