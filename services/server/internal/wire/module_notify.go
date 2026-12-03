// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"
	"slices"

	notifypg "github.com/OWNER/bothy/services/server/internal/notify/adapters/postgres"

	gatewayapp "github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	notifyapp "github.com/OWNER/bothy/services/server/internal/notify/app"
	"github.com/OWNER/bothy/services/server/internal/platform/egress"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	syncpg "github.com/OWNER/bothy/services/server/internal/sync/adapters/postgres"
)

// notifyState is the part of the server state the notify module fills.
type notifyState struct {
	// notify is the notify module (M3-18), built in the chat step over chat, sync and identity.
	notify *Notify
	// push is the push path of notify (M3-19), built in the jobs step.
	push *Push
	// apnsProviders are the push providers of the APNs adapter (M3-20), built in the chat step
	// in worker and all when APNs is enabled.
	apnsProviders []notifyapp.PushProvider
	// fcm holds the FCM adapter (M3-21) when FCM is enabled, built in the chat step of worker
	// and all; nil otherwise.
	fcm []notifyapp.PushProvider
	// pushRegs is the registration part of notify (M3-22), built in the step sessions once the
	// session use cases of identity exist.
	pushRegs *PushRegistrations
}

// moduleNotify is the name of the module in architecture/modules.yaml and of its start step, where it has one.
const moduleNotify = "notify"

// notifyWiring wires the notify module into the start step chat, after catch-up and snapshot,
// with the APNs adapter (M3-20) right after it, its registration part (M3-22) into the step
// sessions after the session use cases, and its push path (M3-19) into the jobs step: the five
// jobs of notify on the queues delivery and push and the consumer push (startEventConsumers reads s.push).
func notifyWiring() moduleWiring {
	return moduleWiring{
		module: moduleNotify,
		parts: []part{
			{order: 1360, restore: restoreRuns, step: moduleChat, start: (*server).startNotify},
			{order: 1365, restore: restoreRuns, step: moduleChat, start: (*server).startAPNs},
			{order: 1366, restore: restoreRuns, step: moduleChat, when: (*server).worker, start: (*server).startFCM},
			{order: 1910, restore: restoreRuns, step: stepSessions, start: (*server).startPushRegistrations},
		},
		handlers: func(s *server, h *Handlers) {
			s.notify.fillHandlers(h)
			if s.pushRegs != nil {
				fill(&h.Push, s.pushRegs.Handlers)
			}
		},
		jobs: func(s *server, m *JobModules) error {
			push, err := s.buildPush()
			if err != nil {
				return err
			}
			m.Push = push.Push
			s.mu.Lock()
			s.push = push
			s.mu.Unlock()
			return m.registerRetention(notifypg.NewRegistrations(s.currentPool()), m.RetentionConfig.SecurityAfterEnd)
		},
		bindJobs: func(s *server, ins jobs.Inserter) {
			s.mu.Lock()
			push := s.push
			s.mu.Unlock()
			if push != nil {
				push.BindJobs(ins)
			}
		},
	}
}

// buildPush builds the push path of notify (M3-19) in the jobs step over the modules of the
// earlier steps; the providers are Deps.PushProviders, the APNs adapter of startAPNs and the FCM
// adapter of startFCM.
func (s *server) buildPush() (*Push, error) {
	s.mu.Lock()
	pool, a, sy := s.pool, s.audit, s.sync
	n, c, m, p, id, az, rec := s.notify, s.chat, s.messaging, s.personal, s.identity, s.authorizer, s.instance
	providers := slices.Concat(s.deps.PushProviders, s.apnsProviders, s.fcm)
	regs := s.pushRegs
	s.mu.Unlock()
	if a == nil || sy == nil || n == nil || c == nil || m == nil || p == nil || id == nil || regs == nil {
		return nil, errors.New("wire: the push path needs the chat step, the identity step and the registrations of notify")
	}
	if az == nil {
		return nil, errors.New("wire: the push path needs the Authorizer of authz (authz.Recipients)")
	}
	recipients := az
	cfg, err := PushConfig(s.values)
	if err != nil {
		return nil, err
	}
	d := PushDeps{
		Notify: n, Authorizer: az, Recipients: recipients, Directory: id.Directory, Devices: id.Devices, Settings: p.Service.Settings(),
		Chat: c.Service, Messaging: m.Service, History: sy.History(), Positions: syncpg.NewPersonalRepository(pool),
		InstanceID: rec.InstanceID, Providers: providers, Preview: regs.Builder, Measure: s.measureRecorder(),
	}
	if err := s.wirePresence(&d); err != nil {
		return nil, err
	}
	return NewPush(cfg, pool, a.UoW(), d, s.deps.Clock, s.logger())
}

// wirePresence wires the presence of the push path by role and cluster.mode (13 12 point 4,
// RK-37; M3-23 design note 1, M7-17 Design note 3; docs/decisions.d/M3-23.md D-M3-23-1 and
// docs/decisions.d/M7-17.md D-M7-17-7):
//
//   - role all with single: the gateway's PresenceView over the hub, the live routes and the hub
//     as publisher of notification.created, because the hub and the consumer push share the
//     process and no other node exists;
//   - role all with multi: the table-backed view of gateway_presence (every node of the
//     installation), the live routes and the cluster publisher of the gateway, which delivers on
//     this node and sends the hint to the others;
//   - role worker: the table-backed view, the live routes and a publisher that sends the hint to
//     the api nodes over NOTIFY ephemeral (the worker holds no connection);
//   - role api runs no consumer and no job and wires nothing.
func (s *server) wirePresence(d *PushDeps) error {
	plan := s.gatewayPlan()
	switch s.role {
	case RoleAll:
		s.mu.Lock()
		gw := s.gateway
		s.mu.Unlock()
		if gw == nil || gw.Hub == nil {
			return nil
		}
		pub := gw.Publisher
		if pub == nil {
			pub = gw.Hub
		}
		d.Presence, d.LiveRoutes, d.Publisher = gatewayapp.NewPresenceView(gw.Hub), true, pub
		if plan.PresenceTable {
			view, _, err := s.workerPresence()
			if err != nil {
				return err
			}
			d.Presence = view
		}
	case RoleWorker:
		view, cluster, err := s.workerPresence()
		if err != nil {
			return err
		}
		d.Presence, d.LiveRoutes, d.Publisher = view, true, cluster.Publisher(nil)
	case RoleAPI, roleRestore:
	}
	return nil
}

// startAPNs builds the APNs adapter (M3-20) over the secret provider and the egress
// configuration of the process: in worker and all with APNs enabled, otherwise none
// (APNsProviders). An unusable APNs key ends the start here.
func (s *server) startAPNs(ctx context.Context) error {
	eg, err := EgressConfig(s.values)
	if err != nil {
		return err
	}
	providers, err := APNsProviders(ctx, s.values, s.role, s.apnsDeps(eg))
	if err != nil {
		return err
	}
	s.mu.Lock()
	s.apnsProviders = providers
	s.mu.Unlock()
	return nil
}

// apnsDeps returns the collaborators of the APNs adapter of the process for the egress
// configuration eg: the secret provider, the egress dependencies of the process and the test
// overrides Deps.APNsEndpoints and Deps.APNsRootCAs, which production leaves nil.
func (s *server) apnsDeps(eg egress.Config) APNsDeps {
	ed := s.egressDeps()
	ed.RootCAs = s.deps.APNsRootCAs
	return APNsDeps{Secrets: s.sp, Egress: eg, EgressDeps: ed, Endpoints: s.deps.APNsEndpoints, Clock: s.deps.Clock, Logger: s.logger()}
}

// startFCM builds the FCM adapter (M3-21) in the chat step of worker and all when
// push.fcm.project_id is set; a service account that cannot be used stops the start. The role
// api runs no notify.push_send and reads no service account.
func (s *server) startFCM(ctx context.Context) error {
	cfg, err := FCMConfig(s.values)
	if err != nil {
		return err
	}
	eg, err := EgressConfig(s.values)
	if err != nil {
		return err
	}
	providers, err := FCMProviders(ctx, s.role, cfg, s.fcmDeps(eg))
	if err != nil {
		return err
	}
	s.mu.Lock()
	s.fcm = providers
	s.mu.Unlock()
	return nil
}

// fcmDeps returns the collaborators of the FCM adapter of the process for the egress
// configuration eg: the secret provider, the egress dependencies of the process and the test
// override Deps.FCMEndpoints, which production leaves zero.
func (s *server) fcmDeps(eg egress.Config) FCMDeps {
	return FCMDeps{Egress: eg, EgressDeps: s.egressDeps(), Secrets: s.sp, Clock: s.deps.Clock, Logger: s.logger(),
		Endpoints: s.deps.FCMEndpoints}
}

// startNotify builds the notify module (M3-18) in the chat step over the chat service, the
// settings of the personal data of sync and the directory of identity, and binds the
// in-transaction subscribers of notify of the unit of work to the appender and the chat paths.
func (s *server) startNotify(context.Context) error {
	cfg, err := NotifyConfig(s.values)
	if err != nil {
		return err
	}
	s.mu.Lock()
	pool, a, az, sy, c, p, id := s.pool, s.audit, s.authorizer, s.sync, s.chat, s.personal, s.identity
	s.mu.Unlock()
	if a == nil || sy == nil || c == nil || p == nil || id == nil {
		return errors.New("wire: notify needs audit, sync, chat, the personal data of sync and identity")
	}
	n, err := NewNotify(cfg, pool, a.UoW(), az, sy.Appender(), NotifyDeps{Chat: c.Service, Settings: p.Service.Settings(), Users: id.Directory},
		s.deps.Clock, s.logger())
	if err != nil {
		return err
	}
	if err := a.NotifySubscribers().WithClock(s.deps.Clock).Bind(sy.Appender(), c.Service); err != nil {
		return err
	}
	s.mu.Lock()
	s.notify = n
	s.mu.Unlock()
	return nil
}

// startPushRegistrations builds the registration part of notify (M3-22) in the step sessions,
// right after the session use cases of identity: registerPush, unregisterPush and getPushPreview
// over identity (devices, tokens, sessions, DPoP, directory), chat, messaging, the personal
// settings of sync and files (attachments and fetch tickets), with the badge of the push path,
// which the jobs step builds later (pushBadge); and it binds the source port identity.PushTargets
// of the device answers to notify. Every role builds it, so the job notify.gateway_send of role
// all fills the preview fields of notification.created from the same builder.
func (s *server) startPushRegistrations(context.Context) error {
	s.mu.Lock()
	pool, a, az, c, m, p, id, f := s.pool, s.audit, s.authorizer, s.chat, s.messaging, s.personal, s.identity, s.files
	s.mu.Unlock()
	if a == nil || c == nil || m == nil || p == nil || id == nil || id.Sessions == nil || f == nil {
		return errors.New("wire: the push registrations need audit, chat, messaging, the personal data of sync, the sessions of identity and files")
	}
	regs, err := NewPushRegistrations(s.values, pool, a.UoW(), PushRegistrationDeps{
		Authorizer: az, Devices: id.Devices, Tokens: id.Tokens, Sessions: id.Sessions, DPoP: id.DPoP, Principals: id.Directory,
		Settings: p.Service.Settings(), Chat: c.Service, Messaging: m.Service, Attachments: f.Service, Tickets: f.Service,
		Badge: pushBadge{s: s},
	}, s.deps.Clock, s.logger())
	if err != nil {
		return err
	}
	for _, h := range []interface{ BindPushTargets(identity.PushTargets) }{id.Handlers, id.ApprovalHandlers, id.LifecycleHandlers} {
		h.BindPushTargets(regs.Targets)
	}
	s.mu.Lock()
	s.pushRegs = regs
	s.mu.Unlock()
	return nil
}

// errNoPushPath reports a preview before the jobs step built the push path, whose badge counter
// the preview reads; the server answers requests only after every step ran.
var errNoPushPath = errs.New(errs.CodeUnavailable, "wire: the push path is not built yet")

// pushBadge gives the preview the badge counter of the push path (BadgeCounter.For), which the
// jobs step builds after the routes.
type pushBadge struct{ s *server }

// For implements notifyapp.BadgeSource.
func (b pushBadge) For(ctx context.Context, user ids.ID) (int64, error) {
	b.s.mu.Lock()
	push := b.s.push
	b.s.mu.Unlock()
	if push == nil {
		return 0, errNoPushPath
	}
	return push.Push.Badge().For(ctx, user)
}

// hintAcks gives the op notification.ack of the gateway the acknowledgement of the push path
// (Push.Acknowledge, 13 4.7), which the jobs step builds after the gateway is mounted.
type hintAcks struct{ s *server }

// Acknowledge implements gatewayapp.HintAcknowledger.
func (h hintAcks) Acknowledge(ctx context.Context, user, nid ids.ID) error {
	h.s.mu.Lock()
	push := h.s.push
	h.s.mu.Unlock()
	if push == nil {
		return errNoPushPath
	}
	return push.Push.Acknowledge(ctx, user, nid)
}
