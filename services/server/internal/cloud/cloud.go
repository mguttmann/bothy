// SPDX-License-Identifier: Apache-2.0

package cloud

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The places of a session and the choice of a switch (28 section 16.1).
const (
	PlaceCloud   = "cloud"
	PlaceLocal   = "local"
	PlaceInherit = "inherit"
)

// What decided a place (28 sections 16.2 and 16.3).
const (
	SourceSession = "session"
	SourceRun     = "run"
	SourceThread  = "thread"
	SourceChannel = "channel"
	SourceDefault = "default"
)

// Whether the local machines can use the login of an account, and whether it is their login now
// (28 section 17.1).
const (
	LoginNone      = "none"
	LoginAvailable = "available"
	LoginActive    = "active"
)

// ReasonMessageNotUnclear is the reason of a conflict: the session waits for no answer about this
// message.
const ReasonMessageNotUnclear = "message_not_unclear"

// The reasons of a conflict when the owner dismisses a session.
const (
	ReasonSessionOpen  = "session_open"
	ReasonStateChanged = "state_changed"
)

// The kinds of an account task (28 section 17.8).
const (
	TaskActivate = "activate"
	TaskRemove   = "remove"
	TaskSignIn   = "sign_in"
	TaskAdd      = "add"
)

// The states of an account task; done and refused end it.
const (
	TaskWaiting  = "waiting"
	TaskLink     = "link"
	TaskChecking = "checking"
	TaskDone     = "done"
	TaskRefused  = "refused"
)

// The codes of a refusal that the server gives itself.
const (
	CodeReplaced       = "replaced"
	CodeExpired        = "expired"
	CodeTooManyAnswers = "too_many_answers"
)

// The reasons of a conflict about the answer of an account task.
const (
	ReasonNoLink      = "no_link"
	ReasonAnswerGiven = "answer_given"
	ReasonNoAnswer    = "no_answer"
)

// The levels that have a switch.
const (
	LevelChannel = "channel"
	LevelThread  = "thread"
)

// Places are the switches cloud or local for the principal of ctx (28 section 16).
type Places interface {
	// Place returns the switch of a channel or thread and the place that applies. Errors:
	// forbidden, not_found (unknown, deleted, or in a DM channel, which has no switch).
	Place(ctx context.Context, t Target) (Place, error)
	// SetPlace sets the switch; PlaceInherit removes it. It changes no existing session. Audited.
	// Errors: those of Place, validation_failed.
	SetPlace(ctx context.Context, t Target, place, reason string) (Place, error)
	// ListPlaces returns one page of the switches that are not inherit, with the default.
	// Errors: forbidden, cursor_invalid.
	ListPlaces(ctx context.Context, p Page) (PlacePage, error)
	// RunPlace returns where the session of a run works, for the agent of the run (28 section
	// 16.3); with an input the answer is for passing that input into the run (16.4). Errors:
	// forbidden, not_found (also for an input of another run), validation_failed.
	RunPlace(ctx context.Context, runID ids.ID, in RunInput) (RunPlace, error)
}

// Overview is what the owner sees and wishes (28 section 17), for the principal of ctx.
type Overview interface {
	// Settings returns the wishes. Errors: forbidden.
	Settings(ctx context.Context) (Settings, error)
	// PutSettings replaces the wishes when version is the stored one; ok false is an If-Match
	// that names no version. Audited. Errors: forbidden, version_conflict.
	PutSettings(ctx context.Context, w Wishes, version int64, ok bool) (Settings, error)
	// Accounts returns the accounts by label. Errors: forbidden.
	Accounts(ctx context.Context) ([]Account, error)
	// PauseAccount sets the wish paused of an account. Audited. Errors: forbidden, not_found.
	PauseAccount(ctx context.Context, id ids.ID, paused bool) (Account, error)
	// Usage returns the hours with a reading in [from, to), at most UsageRangeMax. Errors:
	// forbidden, not_found, validation_failed.
	Usage(ctx context.Context, id ids.ID, from, to time.Time) ([]UsageHour, error)
	// Sessions returns one page, newest first. Errors: forbidden, cursor_invalid.
	Sessions(ctx context.Context, f SessionFilter, p Page) (SessionPage, error)
	// Session returns one session. Errors: forbidden, not_found.
	Session(ctx context.Context, id ids.ID) (Session, error)
	// StopSession wishes that a session ends; the wish stays until the service reports the end. A
	// second wish and one for an ended session change nothing. Audited. Errors: forbidden,
	// not_found.
	StopSession(ctx context.Context, id ids.ID) (Session, error)
	// DismissSession marks an ended session as settled, so nobody has to act about it, until the
	// service reports a later change. A repetition changes nothing. Audited. Errors: forbidden,
	// not_found, conflict with ReasonSessionOpen or ReasonStateChanged.
	DismissSession(ctx context.Context, s SeenSession) (Session, error)
	// DismissSessions does the same with several and returns those that are dismissed now; an
	// unknown one, an open one and one that changed are left out. Errors: forbidden.
	DismissSessions(ctx context.Context, s []SeenSession) ([]Session, error)
	// AnswerMessage says whether the message in doubt is sent again; the last answer counts.
	// Audited. Errors: forbidden, not_found, conflict with ReasonMessageNotUnclear when the
	// session does not wait for an answer about this message.
	AnswerMessage(ctx context.Context, a MessageAnswer) (Session, error)
	// Log returns one page of the log, newest first; a subject that is not zero narrows it to one
	// session or account. Errors: forbidden, cursor_invalid.
	Log(ctx context.Context, subject ids.ID, p Page) (LogPage, error)
	// StartAccountTask asks the services to switch to an account, remove it, sign it in again or,
	// for TaskAdd with a label instead of an account, add one. It ends the open task it takes the
	// place of. Audited. Errors: forbidden, step_up_required, not_found, validation_failed.
	StartAccountTask(ctx context.Context, kind string, account ids.ID, label string) (AccountTask, error)
	// AccountTasks returns the newest tasks. Errors: forbidden.
	AccountTasks(ctx context.Context) ([]AccountTask, error)
	// AnswerAccountTask keeps the code the owner got behind the link of a sign-in, in memory only,
	// until the service that sent the link takes it. Audited without the code. Errors: forbidden,
	// step_up_required, not_found, validation_failed, conflict with ReasonNoLink or
	// ReasonAnswerGiven.
	AnswerAccountTask(ctx context.Context, id ids.ID, answer string) (AccountTask, error)
	// Services returns the reporting services with their alerts. Errors: forbidden.
	Services(ctx context.Context) ([]ServiceState, error)
}

// Reports takes the reports of the local services (28 section 17.5).
type Reports interface {
	// Report stores a report in one unit of work and returns the wishes and the parts it skipped
	// because they are invalid; an empty report only reads them. Errors: forbidden, scope_missing.
	Report(ctx context.Context, r Report) (Answer, error)
	// CheckRun tells the cloud service about the run an order names: whether it is active and
	// where it works. Errors: forbidden, scope_missing, not_found, which is one answer for an
	// unknown run, a run no active owner triggered and a run in a deleted thread or channel.
	CheckRun(ctx context.Context, id ids.ID) (RunCheck, error)
	// TakeAnswer hands out the answer of the owner once, to the service that sent the link.
	// Audited. Errors: forbidden, scope_missing, not_found (also for a task of another service),
	// conflict with ReasonNoAnswer.
	TakeAnswer(ctx context.Context, id ids.ID) (string, error)
}

// UsageRangeMax is the longest range of Overview.Usage.
const UsageRangeMax = 31 * 24 * time.Hour

// Target is a channel or a thread with a switch.
type Target struct {
	// Level is LevelChannel or LevelThread.
	Level string
	ID    ids.ID
}

// Place is the switch of a target and what applies.
type Place struct {
	Target Target
	// Choice is the own switch, PlaceInherit without one.
	Choice, Reason string
	// Effective is the place after inheritance; Source the level that decided.
	Effective, Source string
	// UpdatedAt is zero for PlaceInherit.
	UpdatedAt time.Time
}

// PlaceSetting is one stored switch.
type PlaceSetting struct {
	ID            ids.ID
	Target        Target
	Place, Reason string
	UpdatedAt     time.Time
}

// Page is a requested page: the opaque cursor ("" for the first) and the size (0 for the default).
type Page struct {
	Cursor string
	Limit  int
}

// PlacePage is one page of the switches.
type PlacePage struct {
	Default    string
	Items      []PlaceSetting
	NextCursor string
}

// RunInput names an input of a person into an active run: a follow-up by its message, or an
// interaction. At most one is set; the zero value asks for the run itself.
type RunInput struct{ MessageID, InteractionID ids.ID }

// RunPlace is where the session of a run works.
type RunPlace struct{ Place, Source string }

// RunCheck is a run that an active owner of the instance triggered.
type RunCheck struct {
	RunID, ThreadID, ChannelID ids.ID
	// Active reports that the run has not ended.
	Active bool
}

// DefaultSessionsPerAccount applies while the owner sets no limit per account (28 section 17.4).
const DefaultSessionsPerAccount = 15

// Wishes are the values the owner sets. MaxSessions 0 means no total limit, MaxSessionsPerAccount 0
// the default, and a limit of orders of 0 the own value of the cloud service.
type Wishes struct {
	StartsPaused                                                         bool
	DefaultPlace                                                         string
	MaxSessions, MaxSessionsPerAccount, MaxOrdersPerRun, MaxOrdersPerDay int
}

// Settings are the stored wishes.
type Settings struct {
	Wishes
	Version   int64
	UpdatedAt time.Time
}

// Window is one usage window; nil Percent means no reading.
type Window struct {
	Percent  *int
	ResetsAt time.Time
}

// Usage is a reading of both windows; a zero ReadAt means none.
type Usage struct {
	ReadAt             time.Time
	FiveHour, SevenDay Window
}

// Account is an account as the services report it, plus the owner's wish Paused.
type Account struct {
	ID ids.ID
	// Label is the name the owner chose, never an email address.
	Label string
	// CloudEnabled reports that the account may take cloud sessions.
	CloudEnabled bool
	// LocalLogin is LoginNone, LoginAvailable or LoginActive; at most one account is active.
	LocalLogin string
	// LocalLoginSince is the time of LocalLogin at the service; an older report changes nothing.
	LocalLoginSince time.Time
	// Paused is the owner's wish: no new cloud session on this account.
	Paused bool
	// Next marks the account the services would take next, at most one; nil in a report keeps it.
	Next  *bool
	Usage Usage
	// LoginExpiresAt is zero when unknown.
	LoginExpiresAt, ReportedAt time.Time
}

// UsageHour is the highest used share of both windows in one hour.
type UsageHour struct {
	Hour               time.Time
	FiveHour, SevenDay *int
}

// Session is a cloud session.
type Session struct {
	ID ids.ID
	// State is a state of 28 section 10; RunState and Actor follow from it.
	State, RunState, Actor string
	StateSince             time.Time
	// ThreadID and AccountID are zero, Branch and SessionRef "" when unknown.
	ThreadID, AccountID ids.ID
	Branch, SessionRef  string
	// PullRequestURL is "" when unknown.
	PullRequestURL string
	// StopRequestedAt is zero without the wish of the owner to stop.
	StopRequestedAt time.Time
	// DismissedAt is zero unless the owner dismissed the present end; Actor is nobody then.
	DismissedAt time.Time
	// UnclearMessageID is the message the owner decides about, "" for none; SendAgain is the
	// answer, nil before it.
	UnclearMessageID      string
	SendAgain             *bool
	CreatedAt, ReportedAt time.Time
}

// SeenSession is a session with the start of the state the owner saw.
type SeenSession struct {
	ID         ids.ID
	StateSince time.Time
}

// SessionFilter narrows Sessions; zero members do not.
type SessionFilter struct {
	Open     *bool
	Actor    string
	ThreadID ids.ID
}

// SessionPage is one page of sessions.
type SessionPage struct {
	Items      []Session
	NextCursor string
}

// LogEntry is one thing the cloud service started, changed or stopped.
type LogEntry struct {
	ID         ids.ID
	OccurredAt time.Time
	// Action is started, changed or stopped; Subject session, account or service.
	Action, Subject string
	// SubjectID is zero for the service.
	SubjectID ids.ID
	Code      string
}

// LogPage is one page of the log.
type LogPage struct {
	Items      []LogEntry
	NextCursor string
}

// SessionReport is the current state of one session in a report.
type SessionReport struct {
	ID        ids.ID
	State     string
	ChangedAt time.Time
	// ThreadID and AccountID are nil when absent; the zero ID is a value that is refused.
	ThreadID, AccountID *ids.ID
	Branch, SessionRef  string
	PullRequestURL      string
	// UnclearMessageID is the message in doubt in the state message_unclear.
	UnclearMessageID string
}

// StopRequest is the wish of the owner that a session ends, with the time of the last one.
type StopRequest struct {
	SessionID   ids.ID
	RequestedAt time.Time
}

// MessageAnswer is the answer of the owner whether a message in doubt is sent again.
type MessageAnswer struct {
	SessionID ids.ID
	MessageID string
	SendAgain bool
}

// Report is a report of a local service. Paused and ReportedAt of its accounts are ignored.
type Report struct {
	Accounts        []Account
	RemovedAccounts []ids.ID
	Sessions        []SessionReport
	Log             []LogEntry
	AccountTasks    []AccountTaskReport
	// Version and ReportInterval of the service are "" and 0 when it does not tell them.
	Version        string
	ReportInterval int
	// Alerts replaces all alerts of the service; nil keeps them.
	Alerts []Alert
}

// AccountTask is something the owner wants done with an account.
type AccountTask struct {
	ID   ids.ID
	Kind string
	// AccountID is zero and Label set for TaskAdd; the service may name the new account at the end.
	AccountID ids.ID
	Label     string
	// Code is set for TaskRefused.
	State, Code string
	// Link is where the owner signs in, "" in every other state than TaskLink.
	Link          string
	LinkExpiresAt time.Time
	// AnswerReady reports that an answer waits for the service in the memory of this server.
	AnswerReady bool
	// ServiceID is the service that does the task, zero before its first report.
	ServiceID ids.ID
	// Answers counts the answers of the owner.
	Answers int
	// UsedLinks are the SHA-256 of the links whose code the service took.
	UsedLinks                       [][]byte
	CreatedAt, ExpiresAt, UpdatedAt time.Time
}

// AccountTaskReport is what a service says about a task: a link, the end, or a refusal with a code.
type AccountTaskReport struct {
	ID            ids.ID
	State, Code   string
	Link          string
	LinkExpiresAt time.Time
	AccountID     ids.ID
}

// Alert is something a service warns about; its text belongs to the app.
type Alert struct {
	Code string
	// AccountID is zero for an alert about no account.
	AccountID ids.ID
	Since     time.Time
}

// ServiceState is a reporting service as the owner sees it.
type ServiceState struct {
	ID             ids.ID
	Version        string
	ReportInterval int
	Alerts         []Alert
	ReportedAt     time.Time
}

// Answer is what the services have to respect.
type Answer struct {
	Settings       Settings
	PausedAccounts []ids.ID
	// StopSessions are the open sessions the owner wants to end.
	StopSessions   []StopRequest
	MessageAnswers []MessageAnswer
	// AccountTasks are the open tasks nobody does yet and those of the caller, without their link.
	AccountTasks []AccountTask
	// Skipped names the parts of the report that were not stored.
	Skipped []errs.FieldError
}
