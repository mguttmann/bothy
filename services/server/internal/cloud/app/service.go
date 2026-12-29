// SPDX-License-Identifier: Apache-2.0

// Package app holds the use cases of the cloud agents (docs/spec/28-cloud-agents.md sections 16
// and 17). Every use case authorizes the principal of ctx first; nothing is returned before.
package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
)

// Config are the page sizes of the lists and the limits of the account tasks, bound by
// internal/wire.
type Config struct {
	PageSizeDefault int `config:"api.page_size_default"`
	PageSizeMax     int `config:"api.page_size_max"`
	// TaskMaxAge is how long a task stays open, AnswerMaxAge how long the code of the owner stays in
	// memory, TaskAnswers how many codes one task takes (28 section 17.8).
	TaskMaxAge   time.Duration `config:"cloud.account_task_max_age"`
	AnswerMaxAge time.Duration `config:"cloud.account_task_answer_max_age"`
	TaskAnswers  int           `config:"cloud.account_task_answers"`
}

// Position is the keyset position of a page: the time and ID of the last item; a zero ID is the
// start of the list.
type Position struct {
	At time.Time
	ID ids.ID
}

// Repository reads and writes the cloud_* tables. Reads join the ambient transaction of ctx;
// writes need it.
type Repository interface {
	Place(ctx context.Context, t cloud.Target) (cloud.PlaceSetting, bool, error)
	Places(ctx context.Context, after ids.ID, limit int) ([]cloud.PlaceSetting, error)
	PutPlace(ctx context.Context, p cloud.PlaceSetting) error
	DeletePlace(ctx context.Context, t cloud.Target) error
	Settings(ctx context.Context) (cloud.Settings, error)
	// LockSettings locks the row of the wishes until the unit ends.
	LockSettings(ctx context.Context) error
	PutSettings(ctx context.Context, w cloud.Wishes, at time.Time) error
	Accounts(ctx context.Context) ([]cloud.Account, error)
	Account(ctx context.Context, id ids.ID) (cloud.Account, bool, error)
	PausedAccounts(ctx context.Context) ([]ids.ID, error)
	PauseAccount(ctx context.Context, id ids.ID, paused bool) (cloud.Account, bool, error)
	PutAccount(ctx context.Context, a cloud.Account) error
	// EndActiveLogin makes the active login of every account but except available since at.
	EndActiveLogin(ctx context.Context, except ids.ID, at time.Time) error
	// RemoveAccount removes an account with its history; a paused one keeps its ID and the pause.
	RemoveAccount(ctx context.Context, id ids.ID, at time.Time) error
	AddUsage(ctx context.Context, account ids.ID, h cloud.UsageHour) error
	Usage(ctx context.Context, account ids.ID, from, to time.Time) ([]cloud.UsageHour, error)
	Session(ctx context.Context, id ids.ID) (cloud.Session, bool, error)
	// Sessions returns the sessions in one of states, or in one of dismissed when the owner dismissed them.
	Sessions(ctx context.Context, states, dismissed []string, threadID ids.ID, before Position, limit int) ([]cloud.Session, error)
	// EndNextAccount makes every account but except no longer the next one.
	EndNextAccount(ctx context.Context, except ids.ID) error
	// PutSession stores a session; ended drops the wish to stop it. In a state that ended or in which
	// the owner acts, a later change is a new end or a new need, also under the same name.
	PutSession(ctx context.Context, s cloud.SessionReport, ended, ownerActs bool, now time.Time) error
	// StopSession stores the wish to stop a session in one of states; a second one changes nothing.
	StopSession(ctx context.Context, id ids.ID, states []string, at time.Time) error
	// DismissSession marks a session in one of states that is in its state since the time the owner
	// saw; done is false for any other one.
	DismissSession(ctx context.Context, s cloud.SeenSession, states []string, at time.Time) (done bool, err error)
	// AnswerMessage stores the answer for the message that is unclear now; found is false otherwise.
	AnswerMessage(ctx context.Context, a cloud.MessageAnswer) (found bool, err error)
	SessionsToStop(ctx context.Context) ([]cloud.StopRequest, error)
	MessageAnswers(ctx context.Context) ([]cloud.MessageAnswer, error)
	AddLog(ctx context.Context, e cloud.LogEntry) error
	Log(ctx context.Context, subject ids.ID, before Position, limit int) ([]cloud.LogEntry, error)
	// ReplaceAccountTask ends the open task that a new one of this kind takes the place of.
	ReplaceAccountTask(ctx context.Context, kind string, account ids.ID, at time.Time) error
	AddAccountTask(ctx context.Context, t cloud.AccountTask) error
	AccountTask(ctx context.Context, id ids.ID) (cloud.AccountTask, bool, error)
	// AccountTasks returns the newest tasks, OpenAccountTasks the open ones of service or nobody.
	AccountTasks(ctx context.Context, limit int) ([]cloud.AccountTask, error)
	OpenAccountTasks(ctx context.Context, service ids.ID, now time.Time) ([]cloud.AccountTask, error)
	// PutAccountTask stores what can change of a task.
	PutAccountTask(ctx context.Context, t cloud.AccountTask) error
	// PutService stores what the service says about itself and that it reported at.
	PutService(ctx context.Context, id ids.ID, r cloud.Report, at time.Time) error
	Services(ctx context.Context) ([]cloud.ServiceState, error)
}

// ThreadFacts are the facts of a thread for its place.
type ThreadFacts struct {
	ChannelID ids.ID
	// HasSwitch is false for a deleted thread and a thread in a deleted or DM channel.
	HasSwitch bool
	// Deleted reports that the thread or its channel is deleted.
	Deleted bool
}

// Structure reads channels and threads (chat, bound by internal/wire).
type Structure interface {
	Thread(ctx context.Context, id ids.ID) (ThreadFacts, bool, error)
	// ChannelHasSwitch is false for an unknown, a deleted and a DM channel.
	ChannelHasSwitch(ctx context.Context, id ids.ID) (bool, error)
}

// RunFacts are the facts of a run for its place.
type RunFacts struct {
	ThreadID, AgentID ids.ID
	// OwnersOnly reports that an active owner of the instance triggered the run and, when an input
	// was named, that one gave it (I1).
	OwnersOnly bool
	// Active reports that the run has not ended.
	Active bool
	// SessionRef is the reference of the session the run continues; "" when it starts a new one.
	SessionRef string
}

// Runs reads the facts of a run (runs, agents and identity, bound by internal/wire).
type Runs interface {
	// CloudRun returns the facts of a run; found is false for an unknown run and for an input that
	// does not belong to it, in which case the facts of the run are still returned.
	CloudRun(ctx context.Context, id ids.ID, in cloud.RunInput) (RunFacts, bool, error)
}

// Cursors encodes the opaque cursors of the lists.
type Cursors interface {
	Encode(list string, binding []byte, key any) (string, error)
	Decode(list string, binding []byte, s string, key any) error
}

// Deps are the collaborators of Service; all but Clock are needed.
type Deps struct {
	Repo       Repository
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
	Audit      auditing.Recorder
	Structure  Structure
	Runs       Runs
	Cursors    Cursors
	// Clock is nil for clock.System().
	Clock clock.Clock
}

// Service implements the ports of the cloud module.
type Service struct {
	cfg     Config
	d       Deps
	answers answers
}

// Compile-time checks: Service is every port of cloud.
var (
	_ cloud.Places   = (*Service)(nil)
	_ cloud.Overview = (*Service)(nil)
	_ cloud.Reports  = (*Service)(nil)
)

// New returns the service. Errors: internal for a missing collaborator.
func New(cfg Config, d Deps) (*Service, error) {
	if d.Repo == nil || d.UoW == nil || d.Authorizer == nil || d.Audit == nil || d.Structure == nil || d.Runs == nil || d.Cursors == nil {
		return nil, errs.New(errs.CodeInternalError, "cloud: the service needs every collaborator")
	}
	if d.Clock == nil {
		d.Clock = clock.System()
	}
	return &Service{cfg: cfg, d: d}, nil
}

// instance is the resource of everything that belongs to no channel, thread or run.
var instance = authorize.Resource{Kind: authorize.ResourceInstance}

// caller returns the principal of ctx; anonymous when none is set, which authorize refuses.
func caller(ctx context.Context) actor.Actor {
	if a, ok := actor.FromContext(ctx); ok {
		return a
	}
	return actor.Anonymous()
}

// check authorizes act on r for the principal of ctx.
func (s *Service) check(ctx context.Context, act authorize.Action, r authorize.Resource) error {
	d, err := s.d.Authorizer.Authorize(ctx, caller(ctx), act, r)
	if err != nil {
		return err
	}
	return d.Err()
}

// record writes the allow entry of an owner's change.
func (s *Service) record(ctx context.Context, act authorize.Action, r authorize.Resource, attrs auditing.Attrs) error {
	return s.d.Audit.Record(ctx, auditing.Entry{Action: string(act), Decision: auditing.DecisionAllow,
		ResourceKind: string(r.Kind), ResourceID: r.ID, Attrs: attrs})
}

// notFound is the 404 of something the owner may see but that does not exist.
func notFound() error { return errs.New(errs.CodeNotFound, "") }

// invalid is a validation_failed for one member.
func invalid(pointer, detail string) error {
	return errs.New(errs.CodeValidationFailed, detail).WithFields(errs.FieldError{Pointer: pointer, Code: "invalid", Detail: detail})
}

// pageSize caps a requested page size; 0 is the default.
func (s *Service) pageSize(limit int) int {
	if limit <= 0 {
		limit = s.cfg.PageSizeDefault
	}
	if s.cfg.PageSizeMax > 0 {
		limit = min(limit, s.cfg.PageSizeMax)
	}
	return max(limit, 1)
}

// cursorKey is the content of a cursor. The ID stands in its binary form: the services choose the
// ones of sessions and log entries in any UUID version, and ids.Parse reads only version 7.
type cursorKey struct {
	At time.Time `json:"at"`
	ID []byte    `json:"id"`
}

// position decodes the cursor of a list, bound to the principal and the filter.
func (s *Service) position(ctx context.Context, list, filter, cursor string) (Position, error) {
	if cursor == "" {
		return Position{}, nil
	}
	var k cursorKey
	if err := s.d.Cursors.Decode(list, binding(ctx, filter), cursor, &k); err != nil {
		return Position{}, err
	}
	if len(k.ID) != len(ids.ID{}) {
		return Position{}, errs.New(errs.CodeCursorInvalid, "")
	}
	return Position{At: k.At, ID: ids.ID(k.ID)}, nil
}

// next encodes the cursor after p.
func (s *Service) next(ctx context.Context, list, filter string, p Position) (string, error) {
	c, err := s.d.Cursors.Encode(list, binding(ctx, filter), cursorKey{At: p.At, ID: p.ID[:]})
	if err != nil {
		return "", errs.Wrap(errs.CodeInternalError, err, "cloud: encoding a cursor")
	}
	return c, nil
}

func binding(ctx context.Context, filter string) []byte {
	return []byte(caller(ctx).ID.String() + "\x00" + filter)
}
