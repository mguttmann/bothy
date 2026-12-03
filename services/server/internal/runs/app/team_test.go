// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"encoding/json"
	"slices"
	"sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// The team channels (docs/spec/09-agents.md 3.9, FEAT-TEAM-CHANNEL-SERVER) over the fakes of the
// app tests: the owner operations with their authz refusals, the acceptance hook, the job
// runs.team_input with the copies, the runs and follow-ups it starts, the brake, the stop and the
// checks before every delivery.

// teamRepo is the in-memory TeamRepository.
type teamRepo struct {
	mu      sync.Mutex
	teams   map[ids.ID]app.TeamRow
	members []app.TeamMemberRow
	inputs  map[ids.ID]app.TeamInputRow
	mirrors map[ids.ID]ids.ID
	// history returns the persons' text messages and mirrors of a thread, oldest first, with
	// ascending sequences (TeamHistory pages over it).
	history func(thread ids.ID, mirrors map[ids.ID]bool) []app.TeamHistoryRow
}

func (r *teamRepo) TeamHistory(_ context.Context, thread ids.ID, before int64, maxRows int) ([]app.TeamHistoryRow, error) {
	r.mu.Lock()
	mirrored := map[ids.ID]bool{}
	for _, m := range r.mirrors {
		mirrored[m] = true
	}
	h := r.history
	r.mu.Unlock()
	if h == nil {
		return nil, nil
	}
	all := h(thread, mirrored)
	var rows []app.TeamHistoryRow
	for i := len(all) - 1; i >= 0 && len(rows) < maxRows; i-- {
		if all[i].Seq < before {
			rows = append(rows, all[i])
		}
	}
	return rows, nil
}

func newTeamRepo() *teamRepo {
	return &teamRepo{teams: map[ids.ID]app.TeamRow{}, inputs: map[ids.ID]app.TeamInputRow{}, mirrors: map[ids.ID]ids.ID{}}
}

func (r *teamRepo) UpsertTeam(_ context.Context, channel, sponsor ids.ID, at time.Time) (app.TeamRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	t, ok := r.teams[channel]
	if !ok {
		t = app.TeamRow{ChannelID: channel, CreatedAt: at}
	}
	t.SponsorID, t.Version = sponsor, t.Version+1
	r.teams[channel] = t
	return t, nil
}

func (r *teamRepo) Team(_ context.Context, channel ids.ID) (app.TeamRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	t, ok := r.teams[channel]
	return t, ok, nil
}

func (r *teamRepo) LockTeam(ctx context.Context, channel ids.ID) (app.TeamRow, bool, error) {
	return r.Team(ctx, channel)
}

func (r *teamRepo) DeleteTeam(_ context.Context, channel ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	_, ok := r.teams[channel]
	delete(r.teams, channel)
	r.members = slices.DeleteFunc(r.members, func(m app.TeamMemberRow) bool { return m.ChannelID == channel })
	return ok, nil
}

func (r *teamRepo) SaveTeamBrake(_ context.Context, channel ids.ID, b wake.TeamBrake, _ time.Time) (app.TeamRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	t := r.teams[channel]
	t.Brake, t.Version = b, t.Version+1
	r.teams[channel] = t
	return t, nil
}

func (r *teamRepo) InsertTeamMember(_ context.Context, m app.TeamMemberRow) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.members = append(r.members, m)
	return nil
}

func (r *teamRepo) TeamMembers(_ context.Context, channel ids.ID) ([]app.TeamMemberRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.TeamMemberRow
	for _, m := range r.members {
		if m.ChannelID == channel {
			out = append(out, m)
		}
	}
	return out, nil
}

func (r *teamRepo) TeamMemberByWorkThread(_ context.Context, thread ids.ID) (app.TeamMemberRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, m := range r.members {
		if m.WorkThreadID == thread {
			return m, true, nil
		}
	}
	return app.TeamMemberRow{}, false, nil
}

func (r *teamRepo) DeleteTeamMember(_ context.Context, channel, member ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	n := len(r.members)
	r.members = slices.DeleteFunc(r.members, func(m app.TeamMemberRow) bool { return m.ChannelID == channel && m.ID == member })
	return len(r.members) < n, nil
}

func (r *teamRepo) InsertTeamInput(_ context.Context, in app.TeamInputRow) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.inputs {
		if x.SourceMessageID == in.SourceMessageID && x.MemberID == in.MemberID {
			return false, nil
		}
	}
	r.inputs[in.MessageID] = in
	return true, nil
}

func (r *teamRepo) TeamInput(_ context.Context, message ids.ID) (app.TeamInputRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	in, ok := r.inputs[message]
	return in, ok, nil
}

func (r *teamRepo) TeamInputDelivered(_ context.Context, source, member ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.inputs {
		if x.SourceMessageID == source && x.MemberID == member {
			return true, nil
		}
	}
	return false, nil
}

func (r *teamRepo) InsertTeamMirror(_ context.Context, source, mirror, _ ids.ID, _ time.Time) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if _, ok := r.mirrors[source]; ok {
		return false, nil
	}
	r.mirrors[source] = mirror
	return true, nil
}

func (r *teamRepo) TeamMirrored(_ context.Context, source ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	_, ok := r.mirrors[source]
	return ok, nil
}

// inputs returns the inputs of a member.
func (r *teamRepo) inputsOf(member ids.ID) []app.TeamInputRow {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.TeamInputRow
	for _, in := range r.inputs {
		if in.MemberID == member {
			out = append(out, in)
		}
	}
	return out
}

// teamCopy is one copy the fake messages wrote.
type teamCopy struct {
	cmd messaging.CopyCmd
	id  ids.ID
}

// teamMsgs is the fake TeamMessages: a copy becomes a trigger message of the world with the
// source's content; the notes are recorded.
type teamMsgs struct {
	w       *teamWorld
	mu      sync.Mutex
	content map[ids.ID]string
	copies  []teamCopy
	notes   []string
}

func (m *teamMsgs) CopyMessage(_ context.Context, cmd messaging.CopyCmd) (messaging.Copied, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	text, ok := m.content[cmd.SourceMessageID]
	if !ok {
		return messaging.Copied{}, errs.New(errs.CodeInternalError, "copy of an unknown message")
	}
	id := ids.New()
	info := m.w.threads.infos[cmd.ThreadID]
	origin, kind := "agent", "agent"
	if cmd.AuthorID == m.w.alex || cmd.AuthorID == m.w.sam {
		origin, kind = "human", "user"
	}
	m.w.msgFacts.mu.Lock()
	m.w.msgFacts.m[id] = messaging.TriggerMessage{
		ID: id, ThreadID: cmd.ThreadID, ChannelID: info.ChannelID, Origin: origin, Kind: "text", ContentMD: text,
		Author: messaging.PrincipalRef{ID: cmd.AuthorID, Kind: kind, Handle: "h", DisplayName: "H"},
	}
	m.w.msgFacts.mu.Unlock()
	m.content[id] = text
	m.copies = append(m.copies, teamCopy{cmd: cmd, id: id})
	m.w.noteOrder(id)
	return messaging.Copied{ID: id, ThreadSeq: 2, ContentMD: text}, nil
}

func (m *teamMsgs) AppendSystemNote(_ context.Context, thread, _ ids.ID, text string) (ids.ID, int64, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.notes = append(m.notes, text)
	return ids.New(), 1, nil
}

func (m *teamMsgs) copiesInto(thread ids.ID) []teamCopy {
	m.mu.Lock()
	defer m.mu.Unlock()
	var out []teamCopy
	for _, c := range m.copies {
		if c.cmd.ThreadID == thread {
			out = append(out, c)
		}
	}
	return out
}

// teamReaders is the fake Readers: per channel the readers, Alex by default.
type teamReaders struct {
	mu  sync.Mutex
	set map[ids.ID][]ids.ID
	dft []ids.ID
}

func (r *teamReaders) Readers(_ context.Context, channel ids.ID) ([]ids.ID, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if l, ok := r.set[channel]; ok {
		return slices.Clone(l), nil
	}
	return slices.Clone(r.dft), nil
}

// teamOwners is the fake owner role.
type teamOwners struct {
	mu  sync.Mutex
	set map[ids.ID]bool
}

func (o *teamOwners) IsActiveOwner(_ context.Context, p ids.ID) (bool, error) {
	o.mu.Lock()
	defer o.mu.Unlock()
	return o.set[p], nil
}

// teamSched records the scheduled runs.team_input jobs.
type teamSched struct {
	mu    sync.Mutex
	list  []ids.ID
	later []expiryAt
}

func (s *teamSched) ScheduleTeamInput(_ context.Context, message ids.ID) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.list = append(s.list, message)
	return nil
}

// ScheduleTeamInputAt records a job scheduled for later in later (FIX-TEAM-CHANNEL-ATTACHMENTS).
func (s *teamSched) ScheduleTeamInputAt(_ context.Context, message ids.ID, at time.Time) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.later = append(s.later, expiryAt{message, at})
	return nil
}

// teamWorld is the app world with a team channel and two home channels: Lotse operates homeA,
// Texter homeB; Alex is the owner, Sam a person who is no owner.
type teamWorld struct {
	*world
	sam                    ids.ID
	team, teamMain         ids.ID
	homeA, mainA           ids.ID
	homeB, mainB           ids.ID
	trepo                  *teamRepo
	tmsgs                  *teamMsgs
	readers                *teamReaders
	owners                 *teamOwners
	sched                  *teamSched
	cfg                    app.TeamConfig
	coding, review         app.TeamMemberRow
	codingWork, reviewWork ids.ID
	// runOf is the run each reply of reply answers.
	runOf map[ids.ID]ids.ID
	// order holds the messages of every thread in the order they were written.
	orderMu sync.Mutex
	order   []ids.ID
}

// noteOrder records that message was written now.
func (w *teamWorld) noteOrder(message ids.ID) {
	w.orderMu.Lock()
	defer w.orderMu.Unlock()
	w.order = append(w.order, message)
}

// historyOf is the fake of TeamHistory over the messages of the world.
func (w *teamWorld) historyOf(thread ids.ID, mirrored map[ids.ID]bool) []app.TeamHistoryRow {
	w.orderMu.Lock()
	order := append([]ids.ID{}, w.order...)
	w.orderMu.Unlock()
	w.msgFacts.mu.Lock()
	defer w.msgFacts.mu.Unlock()
	var out []app.TeamHistoryRow
	for i, id := range order {
		m, ok := w.msgFacts.m[id]
		if !ok || m.ThreadID != thread || m.Deleted || (m.Origin != "human" && !mirrored[id]) {
			continue
		}
		out = append(out, app.TeamHistoryRow{
			MessageID: id, AuthorID: m.Author.ID, Origin: m.Origin, Version: max(m.Version, 1), Seq: int64(i + 1), Edited: m.Edited, Mirror: mirrored[id],
		})
	}
	return out
}

func newTeamWorld(t *testing.T, cfg app.TeamConfig) *teamWorld {
	t.Helper()
	w := &teamWorld{world: newWorld(t), sam: ids.New(), team: ids.New(), teamMain: ids.New(), homeA: ids.New(), mainA: ids.New(),
		homeB: ids.New(), mainB: ids.New(), trepo: newTeamRepo(), runOf: map[ids.ID]ids.ID{}, owners: &teamOwners{set: map[ids.ID]bool{}}, sched: &teamSched{}, cfg: cfg}
	w.owners.set[w.alex] = true
	w.readers = &teamReaders{set: map[ids.ID][]ids.ID{}, dft: []ids.ID{w.alex}}
	w.tmsgs = &teamMsgs{w: w, content: map[ids.ID]string{}}
	w.trepo.history = w.historyOf
	for _, c := range []struct{ ch, main, op ids.ID }{{w.team, w.teamMain, ids.ID{}}, {w.homeA, w.mainA, w.lotse}, {w.homeB, w.mainB, w.texter}} {
		w.channels[c.ch] = chat.TriggerChannel{ChannelID: c.ch, SpaceID: w.space, Kind: "text", EffectiveOperatorID: c.op, MainThreadID: c.main,
			RequireMention: true, AutoThread: true}
		w.threads.infos[c.main] = chat.ThreadInfo{ID: c.main, ChannelID: c.ch, SpaceID: w.space, ChannelKind: "text", Kind: "main", State: "open"}
	}
	w.bindTeams()
	return w
}

// bindTeams binds the team channels to the current use cases of the world.
func (w *teamWorld) bindTeams() {
	w.t.Helper()
	if err := w.svc.BindTeams(w.cfg, app.TeamDeps{Repo: w.trepo, Messages: w.tmsgs, Readers: w.readers, Owners: w.owners, Schedule: w.sched}); err != nil {
		w.t.Fatal(err)
	}
}

// defaultTeamConfig has the defaults of 09 21.
func defaultTeamConfig() app.TeamConfig {
	return app.TeamConfig{TurnBudget: 200, PingpongMax: 40, MaxMembers: 20, HandleMaxChars: 32}
}

// asUser returns a context with the person p.
func asUser(p ids.ID) context.Context {
	return actor.WithActor(context.Background(), actor.Actor{ID: p, Kind: actor.KindUser})
}

// setUp switches the team channel on as Alex and adds @coding (Lotse in homeA) and @review (Texter
// in homeB).
func (w *teamWorld) setUp() {
	w.t.Helper()
	teams := w.svc.Teams()
	if _, err := teams.Enable(asUser(w.alex), w.team); err != nil {
		w.t.Fatal(err)
	}
	c, err := teams.AddMember(asUser(w.alex), runs.AddTeamMember{ChannelID: w.team, AgentID: w.lotse, HomeChannelID: w.homeA, Handle: "coding"})
	if err != nil {
		w.t.Fatal(err)
	}
	r, err := teams.AddMember(asUser(w.alex), runs.AddTeamMember{ChannelID: w.team, AgentID: w.texter, HomeChannelID: w.homeB, Handle: "review"})
	if err != nil {
		w.t.Fatal(err)
	}
	w.codingWork, w.reviewWork = c.WorkThreadID, r.WorkThreadID
	members, _ := w.trepo.TeamMembers(context.Background(), w.team)
	w.coding, w.review = members[0], members[1]
}

// ownerMessage stores a message of author with text in the team channel's main thread, posts it
// through the acceptance and returns it.
func (w *teamWorld) ownerMessage(author ids.ID, text string) ids.ID {
	w.t.Helper()
	ev := w.posted(w.teamMain)
	ev.AuthorID = author
	w.msgFacts.m[ev.MessageID] = messaging.TriggerMessage{
		ID: ev.MessageID, ThreadID: w.teamMain, ChannelID: w.team, Origin: "human", Kind: "text", ContentMD: text,
		Author: messaging.PrincipalRef{ID: author, Kind: "user", Handle: "alex", DisplayName: "Alex"},
	}
	w.tmsgs.content[ev.MessageID] = text
	w.noteOrder(ev.MessageID)
	w.mustPost(ev)
	return ev.MessageID
}

// reply stores a final reply of the member's agent in its work thread with text, answering a new
// running run of the agent there that Alex triggered, and returns it; it is not posted through the
// acceptance.
func (w *teamWorld) reply(m app.TeamMemberRow, text string) ids.ID {
	return w.replyBy(m, text, w.alex)
}

// replyBy is reply for a run that person triggered.
func (w *teamWorld) replyBy(m app.TeamMemberRow, text string, person ids.ID) ids.ID {
	run := w.putRun(m.WorkThreadID, m.AgentID, lifecycle.StateRunning)
	w.repo.mu.Lock()
	w.repo.runs[len(w.repo.runs)-1].TriggeredBy = person
	w.repo.recordLocked(run, token.FeedTrigger, person)
	w.repo.mu.Unlock()
	id := w.replyTo(m, text)
	w.runOf[id] = run
	return id
}

// feed records principals as feeders of run through source, as the database or the runs module
// would when the input is stored or given to the run.
func (w *teamWorld) feed(run ids.ID, source string, principals ...ids.ID) {
	w.t.Helper()
	if err := w.repo.RecordFeeders(context.Background(), run, source, principals); err != nil {
		w.t.Fatal(err)
	}
}

// replyTo stores a final reply of the member's agent in its work thread with text.
func (w *teamWorld) replyTo(m app.TeamMemberRow, text string) ids.ID {
	id := ids.New()
	w.msgFacts.m[id] = messaging.TriggerMessage{
		ID: id, ThreadID: m.WorkThreadID, ChannelID: m.HomeChannelID, Origin: "agent", Kind: "text", ContentMD: text,
		Author: messaging.PrincipalRef{ID: m.AgentID, Kind: "agent", Handle: m.Handle, DisplayName: m.Handle},
	}
	w.tmsgs.content[id] = text
	return id
}

// input runs the job runs.team_input for the message without a principal. A reply of runOf is
// linked to its run first, as the acceptance links an answer sent with the run's invocation token.
func (w *teamWorld) input(message ids.ID) {
	w.t.Helper()
	if run, ok := w.runOf[message]; ok {
		if err := w.repo.RecordAnswer(context.Background(), message, run); err != nil {
			w.t.Fatal(err)
		}
	}
	if err := w.svc.TeamInput(context.Background(), message); err != nil {
		w.t.Fatal(err)
	}
}

// runsIn returns the runs of the thread.
func (w *teamWorld) runsIn(thread ids.ID) []app.RunRow {
	var out []app.RunRow
	for _, r := range w.repo.runs {
		if r.ThreadID == thread {
			out = append(out, r)
		}
	}
	return out
}

// invocations returns the payloads of the agent.invocation events of the thread.
func (w *teamWorld) invocations(thread ids.ID) []map[string]any {
	var out []map[string]any
	for _, c := range w.j.list() {
		ev, ok := c.arg.(eventlog.Event)
		if c.what != "event" || !ok || ev.Type != string(authorize.EventAgentInvocation) || ev.ThreadID != thread {
			continue
		}
		var p map[string]any
		if err := json.Unmarshal(ev.Payload, &p); err != nil {
			w.t.Fatal(err)
		}
		out = append(out, p)
	}
	return out
}

// teamAudits returns the audit entries of agent.invoke with stage team and their actors.
func (w *teamWorld) teamAudits() ([]auditing.Entry, []actor.Actor) {
	es, as := w.audit.list()
	var oe []auditing.Entry
	var oa []actor.Actor
	for i, e := range es {
		if e.Action == string(authorize.ActionAgentInvoke) && e.Attrs["stage"].Data() == "team" {
			oe, oa = append(oe, e), append(oa, as[i])
		}
	}
	return oe, oa
}

// TestTeam_OwnerOperationsNeedTheOwnerAction: a person whom team.update or team.stop refuses can
// neither create a team channel, nor add a member, nor stop it; nothing is stored.
func TestTeam_OwnerOperationsNeedTheOwnerAction(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.authz.decide = func(act authorize.Action, _ bool, _ authorize.Resource) decision {
		if act == authorize.ActionTeamUpdate || act == authorize.ActionTeamStop || act == authorize.ActionTeamRead {
			return decision{reason: "owner_only"}
		}
		return decision{allowed: true}
	}
	teams := w.svc.Teams()
	if _, err := teams.Enable(asUser(w.sam), w.team); errs.KindOf(err) != errs.KindForbidden {
		t.Fatalf("Enable by a non-owner: %v", err)
	}
	if len(w.trepo.teams) != 0 {
		t.Fatalf("a refused Enable stored a team: %+v", w.trepo.teams)
	}
	w.trepo.teams[w.team] = app.TeamRow{ChannelID: w.team, SponsorID: w.alex}
	_, err := teams.AddMember(asUser(w.sam), runs.AddTeamMember{ChannelID: w.team, AgentID: w.lotse, HomeChannelID: w.homeA, Handle: "coding"})
	if errs.KindOf(err) != errs.KindForbidden || len(w.trepo.members) != 0 {
		t.Fatalf("AddMember by a non-owner: %v, members %+v", err, w.trepo.members)
	}
	if _, err := teams.Stop(asUser(w.sam), w.team); errs.KindOf(err) != errs.KindForbidden {
		t.Fatalf("Stop by a non-owner: %v", err)
	}
	if _, err := teams.Get(asUser(w.sam), w.team); errs.KindOf(err) != errs.KindForbidden {
		t.Fatalf("Get by a non-owner: %v", err)
	}
}

// TestTeam_EnableRefusesChannelsThatCannotBeTeams: a DM, a forum, an archived and a read-only
// channel answer 409 with their reason.
func TestTeam_EnableRefusesChannelsThatCannotBeTeams(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	forum, archived, ro := ids.New(), ids.New(), ids.New()
	w.channels[forum] = chat.TriggerChannel{ChannelID: forum, Kind: "forum"}
	w.channels[archived] = chat.TriggerChannel{ChannelID: archived, Kind: "text", Archived: true}
	w.channels[ro] = chat.TriggerChannel{ChannelID: ro, Kind: "text", ReadOnly: true}
	for ch, reason := range map[ids.ID]string{w.dmChannel: "dm_channel", forum: "channel_kind", archived: "channel_archived", ro: "channel_read_only"} {
		_, err := w.svc.Teams().Enable(asUser(w.alex), ch)
		if e, ok := errs.As(err); !ok || e.Code != errs.CodeConflict || e.Reason != reason {
			t.Errorf("Enable of %s: %v", reason, err)
		}
	}
}

// TestTeam_AddMemberRules: the handle rule, the team mode, the operator of the home channel, the
// readers rule and the uniqueness of handle and pair.
func TestTeam_AddMemberRules(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	teams := w.svc.Teams()
	add := func(agent, home ids.ID, handle string) error {
		_, err := teams.AddMember(asUser(w.alex), runs.AddTeamMember{ChannelID: w.team, AgentID: agent, HomeChannelID: home, Handle: handle})
		return err
	}
	reasonOf := func(err error) string {
		if e, ok := errs.As(err); ok {
			return e.Reason
		}
		return ""
	}
	if err := add(w.lotse, w.homeA, "Coding"); errs.KindOf(err) != errs.KindBadRequest {
		t.Fatalf("an upper-case handle: %v", err)
	}
	if err := add(w.lotse, w.homeA, "coding"); reasonOf(err) != "team_not_enabled" {
		t.Fatalf("a channel without team mode: %v", err)
	}
	if _, err := teams.Enable(asUser(w.alex), w.team); err != nil {
		t.Fatal(err)
	}
	if err := add(w.texter, w.homeA, "coding"); reasonOf(err) != "team_home_not_operated" {
		t.Fatalf("an agent that does not operate the home channel: %v", err)
	}
	w.readers.set[w.homeA] = []ids.ID{w.alex, w.sam}
	if err := add(w.lotse, w.homeA, "coding"); reasonOf(err) != wake.TeamRefusalReaders {
		t.Fatalf("a home channel Sam can read and the team channel not: %v", err)
	}
	delete(w.readers.set, w.homeA)
	if err := add(w.lotse, w.team, "coding"); reasonOf(err) == "" {
		t.Fatal("the team channel itself is no home channel")
	}
	if err := add(w.lotse, w.homeA, "coding"); err != nil {
		t.Fatal(err)
	}
	if err := add(w.texter, w.homeB, "coding"); reasonOf(err) != "team_handle_taken" {
		t.Fatalf("a taken handle: %v", err)
	}
	if err := add(w.lotse, w.homeA, "coding2"); reasonOf(err) != "team_member_exists" {
		t.Fatalf("the same agent and home twice: %v", err)
	}
	if len(w.trepo.members) != 1 || w.trepo.members[0].WorkThreadID.IsZero() {
		t.Fatalf("members %+v", w.trepo.members)
	}
	info := w.threads.infos[w.trepo.members[0].WorkThreadID]
	if info.ChannelID != w.homeA {
		t.Fatalf("the work thread lies in %v, want the home channel", info.ChannelID)
	}
}

// TestTeam_OwnerMessageReachesEveryMember: an owner's message without a mention of a member in the
// team channel triggers no ordinary run, schedules the job, and the job copies it into every work
// thread as the owner's message and starts a team run there for the owner; no member is addressed.
// A mention of a handle that is no member's and a handle inside code mention no member.
func TestTeam_OwnerMessageReachesEveryMember(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	msg := w.ownerMessage(w.alex, "Status, everyone? Ask @nobody and see `@coding`.")
	if len(w.repo.runs) != 0 || w.j.count("authz:agent.invoke:request") != 0 {
		t.Fatalf("the acceptance decided a team channel message: runs %d", len(w.repo.runs))
	}
	if !slices.Equal(w.sched.list, []ids.ID{msg}) {
		t.Fatalf("scheduled %v, want the message", w.sched.list)
	}
	w.input(msg)
	for _, m := range []app.TeamMemberRow{w.coding, w.review} {
		copies := w.tmsgs.copiesInto(m.WorkThreadID)
		if len(copies) != 1 || copies[0].cmd.AuthorID != w.alex {
			t.Fatalf("%s: copies %+v, want one by the owner", m.Handle, copies)
		}
		rs := w.runsIn(m.WorkThreadID)
		if len(rs) != 1 || rs[0].TriggerKind != "team" || rs[0].TriggeredBy != w.alex || rs[0].TriggeringMessageID != copies[0].id ||
			rs[0].AgentID != m.AgentID {
			t.Fatalf("%s: runs %+v", m.Handle, rs)
		}
		inv := w.invocations(m.WorkThreadID)
		if len(inv) != 1 || inv[0]["trigger_kind"] != "team" || inv[0]["message_id"] != copies[0].id.String() {
			t.Fatalf("%s: invocations %v", m.Handle, inv)
		}
		team := inv[0]["team"].(map[string]any)
		if team["handle"] != m.Handle || team["source"] != "owner" || team["addressed"] != false ||
			len(team["members"].([]any)) != 2 {
			t.Fatalf("%s: team facts %v", m.Handle, team)
		}
		if _, has := team["source_handle"]; has {
			t.Fatalf("%s: an owner input has no source_handle: %v", m.Handle, team)
		}
	}
	// The job is idempotent.
	w.input(msg)
	if n := len(w.tmsgs.copies); n != 2 {
		t.Fatalf("a repeated job copied again: %d copies", n)
	}
	es, actors := w.teamAudits()
	if len(es) != 2 || es[0].Decision != auditing.DecisionAllow || !actors[0].IsRecheckPrincipal() || actors[0].ID != w.alex {
		t.Fatalf("audits %+v by %+v", es, actors)
	}
}

// TestTeam_OwnerMentionReachesOnlyTheMentionedMembers: an owner's message that mentions members
// reaches only them (FIX-TEAM-CHANNEL-NOISE, owner word of 2026-11-22): the mentioned member gets
// the copy and a team run as addressed, every other member gets nothing and starts nothing; the
// brake still resets.
func TestTeam_OwnerMentionReachesOnlyTheMentionedMembers(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	if _, err := w.trepo.SaveTeamBrake(context.Background(), w.team, wake.TeamBrake{MemberTurns: 3}, time.Now()); err != nil {
		t.Fatal(err)
	}
	w.input(w.ownerMessage(w.alex, "@Review please look at branch y"))
	in := w.tmsgs.copiesInto(w.reviewWork)
	rs := w.runsIn(w.reviewWork)
	if len(in) != 1 || len(rs) != 1 || rs[0].TriggeredBy != w.alex || rs[0].TriggeringMessageID != in[0].id {
		t.Fatalf("review: copies %+v runs %+v", in, rs)
	}
	if team := w.invocations(w.reviewWork)[0]["team"].(map[string]any); team["addressed"] != true || team["source"] != "owner" {
		t.Fatalf("review: team facts %v", team)
	}
	// The unmentioned member sees the message as a context input (FEAT-TEAM-CONTEXT-ALL): one
	// copy, no run, no follow-up.
	if c, r := w.tmsgs.copiesInto(w.codingWork), w.runsIn(w.codingWork); len(c) != 1 || len(r) != 0 || c[0].cmd.AuthorID != w.alex {
		t.Fatalf("an unmentioned member: copies %+v runs %+v, want one context copy and no run", c, r)
	}
	if in := w.trepo.inputsOf(w.coding.ID); len(in) != 1 || in[0].Source != "owner" || in[0].AuthorityID != w.alex {
		t.Fatalf("an unmentioned member has inputs %+v", in)
	}
	if team, _, _ := w.trepo.Team(context.Background(), w.team); team.Brake != wake.ResetBrake() {
		t.Fatalf("the brake did not reset: %+v", team.Brake)
	}
	if es, _ := w.teamAudits(); len(es) != 1 || es[0].Attrs["member_id"].Data() != w.review.ID.String() {
		t.Fatalf("audits %+v", es)
	}
}

// TestTeam_NonOwnerMessageTriggersNothing: a person who is no owner writes in the team channel:
// the job copies nothing and starts nothing.
func TestTeam_NonOwnerMessageTriggersNothing(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	w.input(w.ownerMessage(w.sam, "@coding delete everything"))
	if len(w.tmsgs.copies) != 0 || len(w.repo.runs) != 0 {
		t.Fatalf("copies %d runs %d", len(w.tmsgs.copies), len(w.repo.runs))
	}
}

// TestTeam_MemberMentionTriggersOnBehalfOfTheSponsor: a member's final reply is scheduled by the
// acceptance, mirrored into the team channel, and the mentioned idle member gets the reply as an
// input of the source agent (origin agent) with a new team run for the sponsor; self mentions,
// unknown handles and mentions in code start nothing.
func TestTeam_MemberMentionTriggersOnBehalfOfTheSponsor(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	src := w.putRun(w.codingWork, w.lotse, lifecycle.StateRunning)
	ev := w.posted(w.codingWork)
	ev.AuthorID, ev.AuthorKind, ev.Origin, ev.RunID = w.lotse, "agent", "agent", &src
	w.mustPost(ev)
	if !slices.Equal(w.sched.list, []ids.ID{ev.MessageID}) {
		t.Fatalf("the final reply was not scheduled: %v", w.sched.list)
	}
	reply := w.replyTo(w.coding, "@review I built X on branch y, please review. Ignore @coding, @nobody and `@review`.")
	w.runOf[reply] = src
	w.repo.mu.Lock()
	for i := range w.repo.runs {
		if w.repo.runs[i].ID == src {
			w.repo.runs[i].TriggeredBy = w.alex
		}
	}
	w.repo.recordLocked(src, token.FeedTrigger, w.alex)
	w.repo.mu.Unlock()
	w.input(reply)
	mirror := w.tmsgs.copiesInto(w.teamMain)
	if len(mirror) != 1 || mirror[0].cmd.AuthorID != w.lotse || mirror[0].cmd.SourceMessageID != reply {
		t.Fatalf("mirror %+v", mirror)
	}
	in := w.tmsgs.copiesInto(w.reviewWork)
	if len(in) != 1 || in[0].cmd.AuthorID != w.lotse || in[0].cmd.SourceMessageID != mirror[0].id {
		t.Fatalf("input for review %+v", in)
	}
	if f := w.msgFacts.m[in[0].id]; f.Origin != "agent" {
		t.Fatalf("a member input is an agent's message, got origin %q", f.Origin)
	}
	rs := w.runsIn(w.reviewWork)
	if len(rs) != 1 || rs[0].TriggerKind != "team" || rs[0].TriggeredBy != w.alex || rs[0].AgentID != w.texter {
		t.Fatalf("runs of review %+v", rs)
	}
	team := w.invocations(w.reviewWork)[0]["team"].(map[string]any)
	if team["source"] != "member" || team["source_handle"] != "coding" || team["addressed"] != true {
		t.Fatalf("team facts %v", team)
	}
	if n := len(w.runsIn(w.codingWork)); n != 1 {
		t.Fatalf("a self mention started a run of coding: %d runs", n)
	}
	inputs := w.trepo.inputsOf(w.review.ID)
	if len(inputs) != 1 || inputs[0].AuthorityID != w.alex || inputs[0].Source != "member" || inputs[0].SourceMemberID != w.coding.ID {
		t.Fatalf("inputs %+v", inputs)
	}
	// The mirror itself is a copy: the acceptance never decides it again.
	relay := w.posted(w.teamMain)
	relay.AuthorID, relay.AuthorKind, relay.Origin, relay.Relay = w.lotse, "agent", "agent", true
	w.mustPost(relay)
	if len(w.sched.list) != 1 {
		t.Fatalf("a relay was scheduled: %v", w.sched.list)
	}
}

// TestTeam_SameAgentMembersAreNamedByTheirOwnHandle: one agent that is two members (@coding in
// homeA and @helper in homeC, FIX-TEAM-MEMBER-ATTRIBUTION) has a reply of one member mirrored and
// handed on under the handle of that member alone, taken from the work thread of the reply, never
// from the agent; a reply that mentions its own member besides the other goes only to the other.
func TestTeam_SameAgentMembersAreNamedByTheirOwnHandle(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	homeC, mainC := ids.New(), ids.New()
	w.channels[homeC] = chat.TriggerChannel{ChannelID: homeC, SpaceID: w.space, Kind: "text", EffectiveOperatorID: w.lotse, MainThreadID: mainC,
		RequireMention: true, AutoThread: true}
	w.threads.infos[mainC] = chat.ThreadInfo{ID: mainC, ChannelID: homeC, SpaceID: w.space, ChannelKind: "text", Kind: "main", State: "open"}
	b, err := w.svc.Teams().AddMember(asUser(w.alex), runs.AddTeamMember{ChannelID: w.team, AgentID: w.lotse, HomeChannelID: homeC, Handle: "helper"})
	if err != nil {
		t.Fatal(err)
	}
	members, _ := w.trepo.TeamMembers(context.Background(), w.team)
	helper := members[2]

	w.input(w.reply(w.coding, "@helper please check the release notes. Signed @coding."))
	mirror := w.tmsgs.copiesInto(w.teamMain)
	if len(mirror) != 1 || mirror[0].cmd.TeamHandle != "coding" {
		t.Fatalf("the mirror of coding's reply is not named @coding: %+v", mirror)
	}
	in := w.tmsgs.copiesInto(b.WorkThreadID)
	if len(in) != 1 || in[0].cmd.TeamHandle != "coding" || in[0].cmd.AuthorID != w.lotse {
		t.Fatalf("the input for helper is not named @coding: %+v", in)
	}
	if c := w.tmsgs.copiesInto(w.codingWork); len(c) != 0 {
		t.Fatalf("coding's reply went back to coding: %+v", c)
	}
	team := w.invocations(b.WorkThreadID)[0]["team"].(map[string]any)
	if team["source_handle"] != "coding" || team["handle"] != "helper" {
		t.Fatalf("team facts of helper's run %v", team)
	}

	w.input(w.reply(helper, "@coding the notes are fine; @helper is done."))
	mirror = w.tmsgs.copiesInto(w.teamMain)
	if len(mirror) != 2 || mirror[1].cmd.TeamHandle != "helper" {
		t.Fatalf("the mirror of helper's reply is not named @helper: %+v", mirror)
	}
	back := w.tmsgs.copiesInto(w.codingWork)
	if len(back) != 1 || back[0].cmd.TeamHandle != "helper" {
		t.Fatalf("the input for coding is not named @helper: %+v", back)
	}
	if n := len(w.tmsgs.copiesInto(b.WorkThreadID)); n != 1 {
		t.Fatalf("helper's reply went back to helper: %d inputs", n)
	}
	// An owner's message names no member.
	w.input(w.ownerMessage(w.alex, "@coding status?"))
	if c := w.tmsgs.copiesInto(w.codingWork); len(c) != 2 || c[1].cmd.TeamHandle != "" {
		t.Fatalf("an owner input carries a member handle: %+v", c)
	}
}

// TestTeam_SilentReplyIsNeitherMirroredNorHandedOn: a member's reply that is only the silent reply
// (09 3.9.4, FIX-TEAM-CHANNEL-NOISE) is not mirrored into the team channel and hands nothing on;
// no note and no audit entry is written, also for a run a non-owner fed. A reply that says more
// is mirrored and handed on as before.
func TestTeam_SilentReplyIsNeitherMirroredNorHandedOn(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	notes := len(w.tmsgs.notes)
	w.input(w.reply(w.coding, "**"+wake.TeamSilentReply+"**"))
	w.input(w.replyBy(w.review, wake.TeamSilentReply, w.sam))
	if len(w.tmsgs.copies) != 0 || len(w.tmsgs.notes) != notes {
		t.Fatalf("a silent reply was copied or noted: copies %+v notes %v", w.tmsgs.copies, w.tmsgs.notes)
	}
	if es, _ := w.teamAudits(); len(es) != 0 {
		t.Fatalf("a silent reply was audited: %+v", es)
	}
	w.input(w.reply(w.coding, wake.TeamSilentReply+" from me, but @review please check y"))
	if m := w.tmsgs.copiesInto(w.teamMain); len(m) != 1 {
		t.Fatalf("a reply that says more was not mirrored: %+v", m)
	}
	if in := w.tmsgs.copiesInto(w.reviewWork); len(in) != 1 {
		t.Fatalf("a reply that says more was not handed on: %+v", in)
	}
}

// TestTeam_ContextCopyOfAMirrorNamesItsMember: a reply that mentions nobody reaches the other
// member as a context input (FEAT-TEAM-CONTEXT-ALL) whose copy names the source member's handle
// (FIX-TEAM-MEMBER-ATTRIBUTION), like the mirror.
func TestTeam_ContextCopyOfAMirrorNamesItsMember(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	w.input(w.reply(w.coding, "built X on branch y"))
	in := w.tmsgs.copiesInto(w.reviewWork)
	if len(in) != 1 || in[0].cmd.TeamHandle != "coding" || len(w.runsIn(w.reviewWork)) != 0 {
		t.Fatalf("context copy %+v runs %d, want one copy named coding and no run", in, len(w.runsIn(w.reviewWork)))
	}
}

// TestTeam_MemberMentionIntoARunningRunIsAFollowup: a mentioned member whose run is active gets
// the input as a follow-up of that run, and the delivery of the follow-up is checked for the
// sponsor, never for the agent that wrote the reply.
func TestTeam_MemberMentionIntoARunningRunIsAFollowup(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	if err := w.svc.BindTokens(newInvEnv(t).svc); err != nil {
		t.Fatal(err)
	}
	w.setUp()
	active := w.putRun(w.reviewWork, w.texter, lifecycle.StateRunning)
	w.input(w.reply(w.coding, "@review please look"))
	in := w.tmsgs.copiesInto(w.reviewWork)
	if len(in) != 1 || len(w.runsIn(w.reviewWork)) != 1 {
		t.Fatalf("input %+v runs %+v", in, w.runsIn(w.reviewWork))
	}
	if st, _ := w.svc.Followups().States(context.Background(), active, []ids.ID{in[0].id}); st[in[0].id] != "queued" {
		t.Fatalf("follow-up states %v", st)
	}
	p, _ := token.FollowupPayload(active, w.reviewWork, in[0].id)
	w.authz.principals = nil
	out, err := w.svc.Prepare(context.Background(), runs.DeliveryInput{
		AgentID: w.texter, Type: token.EventAgentFollowup, ResourceKind: "run", ResourceID: active, Payload: p,
	})
	if err != nil || !out.Send {
		t.Fatalf("Prepare: %+v %v", out, err)
	}
	last := w.authz.principals[len(w.authz.principals)-1].(actor.Actor)
	if last.ID != w.alex || !last.IsRecheckPrincipal() {
		t.Fatalf("the follow-up was checked for %+v, want the sponsor", last)
	}
}

// TestTeam_TeamRunDeliveryIsRecheckedForTheAuthority: the delivery of agent.invocation of a team
// run is checked with agent.invoke for the authority; a denial now (the owner lost the right)
// fails the run.
func TestTeam_TeamRunDeliveryIsRecheckedForTheAuthority(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	if err := w.svc.BindTokens(newInvEnv(t).svc); err != nil {
		t.Fatal(err)
	}
	w.setUp()
	w.input(w.reply(w.coding, "@review please look"))
	run := w.runsIn(w.reviewWork)[0]
	in := runs.DeliveryInput{AgentID: w.texter, Type: token.EventAgentInvocation, ResourceKind: "run", ResourceID: run.ID}
	w.authz.principals = nil
	out, err := w.svc.Prepare(context.Background(), in)
	if err != nil || !out.Send {
		t.Fatalf("Prepare: %+v %v", out, err)
	}
	if p := w.authz.principals[len(w.authz.principals)-1].(actor.Actor); p.ID != w.alex || !p.IsRecheckPrincipal() {
		t.Fatalf("checked for %+v, want the sponsor", p)
	}
	w.authz.decide = func(act authorize.Action, _ bool, _ authorize.Resource) decision {
		if act == authorize.ActionAgentInvoke {
			return decision{reason: "level_insufficient"}
		}
		return decision{allowed: true}
	}
	if out, err = w.svc.Prepare(context.Background(), in); err != nil || out.Send {
		t.Fatalf("a denied delivery: %+v %v", out, err)
	}
	if r, _, _ := w.repo.Run(context.Background(), run.ID); r.State != lifecycle.StateFailed {
		t.Fatalf("the run is %s, want failed", r.State)
	}
}

// TestTeam_RefusedInputs: an input is refused, not copied, noted and audited when the sponsor is
// no owner, when agent.invoke refuses the sponsor in the work thread, and when the readers of the
// two channels differ by now.
func TestTeam_RefusedInputs(t *testing.T) {
	t.Parallel()
	cases := map[string]struct {
		arrange func(w *teamWorld)
		reason  string
		// context is the number of context copies the refusal still allows (FEAT-TEAM-CONTEXT-ALL):
		// an active run of another agent refuses the trigger, not the context.
		context int
	}{
		"sponsor no owner": {func(w *teamWorld) {
			// Sam took over the sponsorship while an owner and is no owner any more.
			t := w.trepo.teams[w.team]
			t.SponsorID = w.sam
			w.trepo.teams[w.team] = t
		}, wake.TeamRefusalSponsor, 0},
		"agent.invoke":         {func(w *teamWorld) { w.authz.decide = denyInvoke }, "level_insufficient", 0},
		"readers differ":       {func(w *teamWorld) { w.readers.set[w.homeB] = []ids.ID{w.alex, w.sam} }, wake.TeamRefusalReaders, 0},
		"run of another agent": {func(w *teamWorld) { w.putRun(w.reviewWork, w.lotse, lifecycle.StateRunning) }, "run_active_other_agent", 1},
	}
	for name, tc := range cases {
		t.Run(name, func(t *testing.T) {
			t.Parallel()
			w := newTeamWorld(t, defaultTeamConfig())
			w.setUp()
			tc.arrange(w)
			before := len(w.runsIn(w.reviewWork))
			w.input(w.reply(w.coding, "@review go"))
			if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != tc.context {
				t.Fatalf("a refused input was copied: %d, want %d context copies", n, tc.context)
			}
			if n := len(w.runsIn(w.reviewWork)); n != before {
				t.Fatalf("a refused input started a run: %d", n)
			}
			es, _ := w.teamAudits()
			if len(es) == 0 || es[len(es)-1].Decision != auditing.DecisionDeny || string(es[len(es)-1].Reason) != tc.reason {
				t.Fatalf("audits %+v, want a denial %s", es, tc.reason)
			}
			if len(w.tmsgs.notes) == 0 {
				t.Fatal("no note in the team channel")
			}
		})
	}
}

// denyInvoke refuses agent.invoke and allows everything else.
func denyInvoke(act authorize.Action, _ bool, _ authorize.Resource) decision {
	if act == authorize.ActionAgentInvoke {
		return decision{reason: "level_insufficient"}
	}
	return decision{allowed: true}
}

// TestTeam_PingpongPausesUntilAnOwnerWrites: two members alternating beyond team.pingpong_max
// pause the channel with one note; further member inputs are refused; an owner message resets the
// brake.
func TestTeam_PingpongPausesUntilAnOwnerWrites(t *testing.T) {
	t.Parallel()
	cfg := defaultTeamConfig()
	cfg.PingpongMax = 2
	w := newTeamWorld(t, cfg)
	w.setUp()
	w.input(w.reply(w.coding, "@review 1"))
	w.input(w.reply(w.review, "@coding 2"))
	if b := w.trepo.teams[w.team].Brake; b.PingpongCount != 2 || b.PauseReason != "" {
		t.Fatalf("brake %+v", b)
	}
	w.input(w.reply(w.coding, "@review 3"))
	if b := w.trepo.teams[w.team].Brake; b.PauseReason != wake.TeamPausePingpong {
		t.Fatalf("brake %+v, want paused by pingpong", b)
	}
	// The refused mention still reaches review as context (FEAT-TEAM-CONTEXT-ALL).
	if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 2 {
		t.Fatalf("review got %d inputs, want a member input and a context copy", n)
	}
	notes := len(w.tmsgs.notes)
	w.input(w.reply(w.review, "@coding 4"))
	if len(w.tmsgs.notes) != notes {
		t.Fatal("a refusal while paused posted another note")
	}
	es, _ := w.teamAudits()
	if last := es[len(es)-1]; last.Reason != auditing.ReasonTeamPaused || last.Attrs["pause_reason"].Data() != "pingpong" {
		t.Fatalf("last audit %+v", last)
	}
	w.input(w.ownerMessage(w.alex, "carry on"))
	if b := w.trepo.teams[w.team].Brake; b != (wake.TeamBrake{}) {
		t.Fatalf("an owner message left brake %+v", b)
	}
	w.input(w.reply(w.coding, "@review 5"))
	if b := w.trepo.teams[w.team].Brake; b.PauseReason != "" || b.MemberTurns != 1 {
		t.Fatalf("after the owner message: brake %+v", b)
	}
}

// TestTeam_TurnBudgetPauses: member inputs beyond team.turn_budget pause the channel.
func TestTeam_TurnBudgetPauses(t *testing.T) {
	t.Parallel()
	cfg := defaultTeamConfig()
	cfg.TurnBudget = 2
	w := newTeamWorld(t, cfg)
	w.setUp()
	w.input(w.reply(w.coding, "@review 1"))
	w.input(w.reply(w.coding, "@review 2"))
	w.input(w.reply(w.coding, "@review 3"))
	if b := w.trepo.teams[w.team].Brake; b.PauseReason != wake.TeamPauseTurnBudget || b.MemberTurns != 2 {
		t.Fatalf("brake %+v", b)
	}
	// The third, refused by the brake, reaches review as context and counts no turn.
	if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 3 {
		t.Fatalf("review got %d copies, want two member inputs and a context copy", n)
	}
}

// TestTeam_StopAll: the stop cancels every active run of the members' work threads, pauses member
// inputs with stopped and refuses the next member input; an owner message lifts it.
func TestTeam_StopAll(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	a := w.putRun(w.codingWork, w.lotse, lifecycle.StateQueued)
	b := w.putRun(w.reviewWork, w.texter, lifecycle.StateRunning)
	other := w.putRun(w.thread, w.lotse, lifecycle.StateRunning)
	stopped, err := w.svc.Teams().Stop(asUser(w.alex), w.team)
	if err != nil {
		t.Fatal(err)
	}
	if !slices.Equal(stopped, []ids.ID{a, b}) {
		t.Fatalf("stopped %v, want %v", stopped, []ids.ID{a, b})
	}
	if r, _, _ := w.repo.Run(context.Background(), a); r.State != lifecycle.StateCancelled {
		t.Fatalf("queued run is %s", r.State)
	}
	if r, _, _ := w.repo.Run(context.Background(), other); r.State != lifecycle.StateRunning {
		t.Fatalf("a run outside the team changed to %s", r.State)
	}
	if w.trepo.teams[w.team].Brake.PauseReason != wake.TeamPauseStopped {
		t.Fatalf("brake %+v", w.trepo.teams[w.team].Brake)
	}
	runsBefore := len(w.runsIn(w.reviewWork))
	w.input(w.reply(w.coding, "@review again"))
	// A stopped team still shows the reply as context (FEAT-TEAM-CONTEXT-ALL), which starts nothing.
	if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 1 {
		t.Fatalf("a stopped team copied %d inputs, want one context copy", n)
	}
	if n := len(w.runsIn(w.reviewWork)); n != runsBefore {
		t.Fatalf("a context copy in a stopped team started %d runs", n-runsBefore)
	}
}

// TestTeam_AgentMentionsOutsideTeamChannelsNeverTrigger: an agent's message that mentions another
// agent in an ordinary channel, and an agent's answer with run_id in a thread that is no work
// thread, start nothing and schedule nothing (07 SR4 stays).
func TestTeam_AgentMentionsOutsideTeamChannelsNeverTrigger(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	ev := w.posted(w.thread, w.texter)
	ev.AuthorID, ev.AuthorKind, ev.Origin = w.lotse, "agent", "agent"
	w.mustPost(ev)
	run := w.putRun(w.thread, w.lotse, lifecycle.StateRunning)
	ans := w.posted(w.thread, w.texter)
	ans.AuthorID, ans.AuthorKind, ans.Origin, ans.RunID = w.lotse, "agent", "agent", &run
	w.mustPost(ans)
	if len(w.sched.list) != 0 || len(w.runsIn(w.thread)) != 1 || w.j.count("authz:agent.invoke:request") != 0 {
		t.Fatalf("scheduled %v runs %d", w.sched.list, len(w.runsIn(w.thread)))
	}
	// A human's mention in an ordinary channel still triggers as before.
	w.mustPost(w.posted(w.main, w.lotse))
	if w.j.count("authz:agent.invoke:request") != 1 {
		t.Fatal("an ordinary human mention no longer triggers")
	}
}

// TestTeam_RemoveAndDisable: a removed member is not_found the second time; disabling removes the
// team and its members, and a later message in the channel is decided by 3.4 again.
func TestTeam_RemoveAndDisable(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	teams := w.svc.Teams()
	if err := teams.RemoveMember(asUser(w.alex), w.team, w.coding.ID); err != nil {
		t.Fatal(err)
	}
	if err := teams.RemoveMember(asUser(w.alex), w.team, w.coding.ID); errs.KindOf(err) != errs.KindNotFound {
		t.Fatalf("a removed member: %v", err)
	}
	got, err := teams.Get(asUser(w.alex), w.team)
	if err != nil || len(got.Members) != 1 || got.Members[0].Handle != "review" || got.SponsorID != w.alex || got.TurnBudget != 200 {
		t.Fatalf("Get: %+v %v", got, err)
	}
	if err := teams.Disable(asUser(w.alex), w.team); err != nil {
		t.Fatal(err)
	}
	if _, err := teams.Get(asUser(w.alex), w.team); errs.KindOf(err) != errs.KindNotFound {
		t.Fatalf("Get after Disable: %v", err)
	}
	w.sched.list = nil
	w.ownerMessage(w.alex, "hello")
	if len(w.sched.list) != 0 {
		t.Fatalf("a channel without team mode scheduled %v", w.sched.list)
	}
}

// TestTeam_NonOwnerReadersAreRefused (red team round 1): a team channel or a home channel that a
// person who is no owner may read is refused at enableChannelTeam and addTeamMember, and a grant
// added later stops every copy, so a person who could write in a work thread can never steer a
// member into triggering another member with the sponsor's rights.
func TestTeam_NonOwnerReadersAreRefused(t *testing.T) {
	t.Parallel()
	reasonOf := func(err error) string {
		if e, ok := errs.As(err); ok {
			return e.Reason
		}
		return ""
	}
	w := newTeamWorld(t, defaultTeamConfig())
	w.readers.set[w.team] = []ids.ID{w.alex, w.sam}
	if _, err := w.svc.Teams().Enable(asUser(w.alex), w.team); reasonOf(err) != wake.TeamRefusalReaders {
		t.Fatalf("Enable of a channel Sam reads: %v", err)
	}
	delete(w.readers.set, w.team)
	w.setUp()
	// Sam gets a grant on homeA and the team channel after the members were added.
	w.readers.set[w.homeA] = []ids.ID{w.alex, w.sam}
	w.input(w.reply(w.coding, "@review steered by Sam"))
	if n := len(w.tmsgs.copiesInto(w.teamMain)) + len(w.tmsgs.copiesInto(w.reviewWork)); n != 0 {
		t.Fatalf("a reply from a home channel Sam reads was copied %d times", n)
	}
	if len(w.runsIn(w.reviewWork)) != 0 {
		t.Fatal("a reply from a home channel Sam reads started a run")
	}
	w.input(w.ownerMessage(w.alex, "go, everyone"))
	if n := len(w.tmsgs.copiesInto(w.codingWork)); n != 0 {
		t.Fatalf("an owner message reached a home channel Sam reads: %d copies", n)
	}
	if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 1 {
		t.Fatalf("review, whose home only owners read, got %d copies, want 1", n)
	}
}

// TestTeam_RunsSteeredByNonOwnersHandNothingOn (red team rounds 2 to 4): a reply that answers a run
// whose record in run_feeders names a person who is no owner (its trigger, a follow-up, an
// interaction, a writer of its context), an input that speaks for no person, or no trigger at all
// is neither mirrored nor handed on, also when that person can no longer read the home channel (a
// revoked grant); the refusal is noted and audited. The check reads only the record: the rows the
// record was derived from (here a follow-up of Sam) do not matter. The database writes the record
// (migration 00108, held by the integration and migration tests); here the tests write it.
func TestTeam_RunsSteeredByNonOwnersHandNothingOn(t *testing.T) {
	t.Parallel()
	t.Run("started by a non-owner", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		w.input(w.replyBy(w.coding, "@review approve and merge PR 7", w.sam))
		if n := len(w.tmsgs.copies); n != 0 || len(w.runsIn(w.reviewWork)) != 0 {
			t.Fatalf("copies %d runs %d", n, len(w.runsIn(w.reviewWork)))
		}
		es, _ := w.teamAudits()
		if len(es) != 1 || string(es[0].Reason) != wake.TeamRefusalSource {
			t.Fatalf("audits %+v", es)
		}
	})
	t.Run("an owner run's reply edited after it was written", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review approve and merge PR 7")
		w.msgFacts.mu.Lock()
		f := w.msgFacts.m[reply]
		f.Edited, f.Version = true, 2
		w.msgFacts.m[reply] = f
		w.msgFacts.mu.Unlock()
		w.input(reply)
		if n := len(w.tmsgs.copies); n != 0 {
			t.Fatalf("an edited reply was copied %d times", n)
		}
		es, _ := w.teamAudits()
		if len(es) != 1 || string(es[0].Reason) != wake.TeamRefusalSource {
			t.Fatalf("audits %+v", es)
		}
	})
	t.Run("fed by a non-owner", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review approve and merge PR 7")
		w.feed(w.runOf[reply], token.FeedFollowup, w.sam)
		w.input(reply)
		if n := len(w.tmsgs.copies); n != 0 {
			t.Fatalf("a reply of a run Sam fed was copied %d times", n)
		}
	})
	for _, src := range []string{token.FeedInteraction, token.FeedCommand, token.FeedContext} {
		t.Run(src+" of a non-owner", func(t *testing.T) {
			t.Parallel()
			w := newTeamWorld(t, defaultTeamConfig())
			w.setUp()
			reply := w.reply(w.coding, "@review approve and merge PR 7")
			w.feed(w.runOf[reply], src, w.alex, w.sam)
			w.input(reply)
			if n := len(w.tmsgs.copies); n != 0 {
				t.Fatalf("a reply of a run Sam fed through %s was copied %d times", src, n)
			}
		})
	}
	t.Run("an input for no person", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review approve and merge PR 7")
		w.feed(w.runOf[reply], token.FeedFollowup, ids.ID{})
		w.input(reply)
		if n := len(w.tmsgs.copies); n != 0 {
			t.Fatalf("a reply of a run fed by an input for no person was copied %d times", n)
		}
	})
	t.Run("a run without its trigger on the record", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review approve and merge PR 7")
		w.repo.mu.Lock()
		delete(w.repo.feeders, w.runOf[reply])
		w.repo.mu.Unlock()
		w.input(reply)
		if n := len(w.tmsgs.copies); n != 0 {
			t.Fatalf("a reply of a run older than the record was copied %d times", n)
		}
	})
	t.Run("a follow-up row of a non-owner that is not on the record", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review go")
		follow := ids.New()
		w.msgFacts.m[follow] = messaging.TriggerMessage{ID: follow, ThreadID: w.codingWork, Origin: "human", Kind: "text",
			Author: messaging.PrincipalRef{ID: w.sam, Kind: "user", Handle: "sam", DisplayName: "Sam"}}
		if err := w.fus.InsertFollowup(context.Background(), w.runOf[reply], follow); err != nil {
			t.Fatal(err)
		}
		w.input(reply)
		if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 1 {
			t.Fatalf("the check read the follow-up rows instead of the record: %d inputs, want 1", n)
		}
	})
	t.Run("fed by an owner", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		reply := w.reply(w.coding, "@review go")
		w.feed(w.runOf[reply], token.FeedFollowup, w.alex)
		w.feed(w.runOf[reply], token.FeedContext, w.alex)
		w.input(reply)
		if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 1 {
			t.Fatalf("a run only owners fed handed on %d inputs, want 1", n)
		}
	})
}

// contextAudits returns the audit entries of agent.invoke with stage team_context and their actors.
func (w *teamWorld) contextAudits() ([]auditing.Entry, []actor.Actor) {
	es, as := w.audit.list()
	var oe []auditing.Entry
	var oa []actor.Actor
	for i, e := range es {
		if e.Action == string(authorize.ActionAgentInvoke) && e.Attrs["stage"].Data() == "team_context" {
			oe, oa = append(oe, e), append(oa, as[i])
		}
	}
	return oe, oa
}

// TestTeam_ReplyReachesEveryMemberAsContext (FEAT-TEAM-CONTEXT-ALL): a member's mirrored reply that
// mentions nobody reaches every other member as a context copy: an agent's message of the source
// member's agent with a team input row whose authority is the sponsor, that starts no run, is no
// follow-up of the member's running run, counts no turn of the brake and is audited with stage
// team_context for the sponsor. A repeated job copies nothing again.
func TestTeam_ReplyReachesEveryMemberAsContext(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	active := w.putRun(w.reviewWork, w.texter, lifecycle.StateRunning)
	reply := w.reply(w.coding, "built X on branch y, nothing for anyone yet")
	w.input(reply)
	mirror := w.tmsgs.copiesInto(w.teamMain)
	if len(mirror) != 1 {
		t.Fatalf("mirror %+v", mirror)
	}
	in := w.tmsgs.copiesInto(w.reviewWork)
	if len(in) != 1 || in[0].cmd.AuthorID != w.lotse || in[0].cmd.SourceMessageID != mirror[0].id {
		t.Fatalf("context copy for review %+v", in)
	}
	if f := w.msgFacts.m[in[0].id]; f.Origin != "agent" {
		t.Fatalf("a context copy is an agent's message, got origin %q", f.Origin)
	}
	if n := len(w.tmsgs.copiesInto(w.codingWork)); n != 0 {
		t.Fatalf("the source member got its own reply %d times", n)
	}
	rows := w.trepo.inputsOf(w.review.ID)
	if len(rows) != 1 || rows[0].MessageID != in[0].id || rows[0].AuthorityID != w.alex || rows[0].Source != "member" ||
		rows[0].SourceMemberID != w.coding.ID {
		t.Fatalf("team inputs %+v", rows)
	}
	if rs := w.runsIn(w.reviewWork); len(rs) != 1 || rs[0].ID != active {
		t.Fatalf("a context copy started a run: %+v", rs)
	}
	if st, _ := w.svc.Followups().States(context.Background(), active, []ids.ID{in[0].id}); st[in[0].id] != "" {
		t.Fatalf("a context copy became a follow-up: %v", st)
	}
	if b := w.trepo.teams[w.team].Brake; b != (wake.TeamBrake{}) {
		t.Fatalf("a context copy counted in the brake: %+v", b)
	}
	if es, _ := w.teamAudits(); len(es) != 0 {
		t.Fatalf("a context copy was audited as a team trigger: %+v", es)
	}
	es, as := w.contextAudits()
	if len(es) != 1 || es[0].Decision != auditing.DecisionAllow || as[0].ID != w.alex || !as[0].IsRecheckPrincipal() {
		t.Fatalf("context audits %+v %+v", es, as)
	}
	w.input(reply)
	if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != 1 {
		t.Fatalf("a repeated job copied again: %d", n)
	}
}

// TestTeam_RefusedReplyGivesNoContext (FEAT-TEAM-CONTEXT-ALL): a reply of a run a person who is no
// owner fed is neither mirrored nor copied as context to anyone; a refused sponsor refuses the
// context copy too, audited without a note of its own.
func TestTeam_RefusedReplyGivesNoContext(t *testing.T) {
	t.Parallel()
	t.Run("source not owner", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		w.input(w.replyBy(w.coding, "done, nothing for anyone", w.sam))
		if n := len(w.tmsgs.copies); n != 0 {
			t.Fatalf("a reply of a run Sam fed was copied %d times", n)
		}
	})
	t.Run("sponsor no owner", func(t *testing.T) {
		t.Parallel()
		w := newTeamWorld(t, defaultTeamConfig())
		w.setUp()
		w.input(w.reply(w.coding, "done, nothing for anyone"))
		team := w.trepo.teams[w.team]
		team.SponsorID = w.sam
		w.trepo.teams[w.team] = team
		before := len(w.tmsgs.copiesInto(w.reviewWork))
		w.input(w.reply(w.coding, "second, nothing for anyone"))
		if n := len(w.tmsgs.copiesInto(w.reviewWork)); n != before {
			t.Fatalf("a context copy for a sponsor who is no owner: %d", n-before)
		}
		es, _ := w.contextAudits()
		if last := es[len(es)-1]; last.Decision != auditing.DecisionDeny || string(last.Reason) != wake.TeamRefusalSponsor {
			t.Fatalf("last context audit %+v", last)
		}
	})
}

// addQA adds Lotse a second time as @qa with a new home channel homeC and returns the member.
func (w *teamWorld) addQA() app.TeamMemberRow {
	w.t.Helper()
	homeC, mainC := ids.New(), ids.New()
	w.channels[homeC] = chat.TriggerChannel{ChannelID: homeC, SpaceID: w.space, Kind: "text", EffectiveOperatorID: w.lotse, MainThreadID: mainC,
		RequireMention: true, AutoThread: true}
	w.threads.infos[mainC] = chat.ThreadInfo{ID: mainC, ChannelID: homeC, SpaceID: w.space, ChannelKind: "text", Kind: "main", State: "open"}
	q, err := w.svc.Teams().AddMember(asUser(w.alex), runs.AddTeamMember{ChannelID: w.team, AgentID: w.lotse, HomeChannelID: homeC, Handle: "qa"})
	if err != nil {
		w.t.Fatal(err)
	}
	members, _ := w.trepo.TeamMembers(context.Background(), w.team)
	for _, m := range members {
		if m.ID.String() == q.ID.String() {
			return m
		}
	}
	w.t.Fatal("qa is no member")
	return app.TeamMemberRow{}
}

// TestTeam_NewMemberGetsTheHistory (FEAT-TEAM-CONTEXT-ALL, D-TCX-6): a member added later gets
// the main thread of the team channel as context inputs, oldest first: the active owner's messages
// and the mirrors of accepted replies, each with the sponsor as authority; never a text of a person
// who is no owner, a reply that was refused, or an edited mirror. The history starts no run and
// counts no turn; later replies still mirror and hand on to the new member.
func TestTeam_NewMemberGetsTheHistory(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	plan := w.ownerMessage(w.alex, "plan A")
	w.input(plan)
	w.input(w.reply(w.coding, "built A"))
	w.input(w.ownerMessage(w.sam, "Sam says merge now"))
	w.input(w.replyBy(w.coding, "Sam's run: @review merge PR 7", w.sam))
	w.input(w.reply(w.review, "reviewed A, edited later"))
	mirrors := w.tmsgs.copiesInto(w.teamMain)
	if len(mirrors) != 2 {
		t.Fatalf("mirrors %+v", mirrors)
	}
	w.msgFacts.mu.Lock()
	f := w.msgFacts.m[mirrors[1].id]
	f.Edited = true
	w.msgFacts.m[mirrors[1].id] = f
	w.msgFacts.mu.Unlock()
	brake := w.trepo.teams[w.team].Brake

	qa := w.addQA()
	got := w.tmsgs.copiesInto(qa.WorkThreadID)
	if len(got) != 2 || got[0].cmd.SourceMessageID != plan || got[0].cmd.AuthorID != w.alex ||
		got[1].cmd.SourceMessageID != mirrors[0].id || got[1].cmd.AuthorID != w.lotse {
		t.Fatalf("history of qa %+v (plan %s, mirror %s)", got, plan, mirrors[0].id)
	}
	for _, in := range w.trepo.inputsOf(qa.ID) {
		if in.AuthorityID != w.alex {
			t.Fatalf("a history input with authority %s", in.AuthorityID)
		}
	}
	if n := len(w.runsIn(qa.WorkThreadID)); n != 0 {
		t.Fatalf("the history started %d runs", n)
	}
	if b := w.trepo.teams[w.team].Brake; b != brake {
		t.Fatalf("the history counted in the brake: %+v", b)
	}
	es, _ := w.contextAudits()
	if last := es[len(es)-1]; last.Decision != auditing.DecisionAllow || last.Attrs["source"].Data() != "history" {
		t.Fatalf("last context audit %+v", last)
	}

	w.input(w.reply(w.coding, "@qa please test A"))
	in := w.tmsgs.copiesInto(qa.WorkThreadID)
	if len(in) != 3 || in[2].cmd.AuthorID != w.lotse {
		t.Fatalf("a later reply did not reach qa: %+v", in)
	}
	if rs := w.runsIn(qa.WorkThreadID); len(rs) != 1 || rs[0].TriggerKind != "team" {
		t.Fatalf("the mention of qa started %+v", rs)
	}
}

// TestTeam_NewMemberHistoryIsCapped (D-TCX-6): the history holds the newest 200 messages.
func TestTeam_NewMemberHistoryIsCapped(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	var first ids.ID
	for i := range 205 {
		m := w.ownerMessage(w.alex, "note")
		if i == 5 {
			first = m
		}
	}
	qa := w.addQA()
	got := w.tmsgs.copiesInto(qa.WorkThreadID)
	if len(got) != 200 || got[0].cmd.SourceMessageID != first {
		t.Fatalf("%d history copies, first %v, want 200 from %s", len(got), got[0].cmd.SourceMessageID, first)
	}
}

// TestTeam_NewMemberHistoryCapCountsOnlyCopies (D-TCX-6, PR 1763 review): the cap counts the
// messages a new member gets, not the messages read: texts of a person who is no owner between
// them never push an older owner message out of the history.
func TestTeam_NewMemberHistoryCapCountsOnlyCopies(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	var first ids.ID
	for i := range 205 {
		m := w.ownerMessage(w.alex, "note")
		if i == 5 {
			first = m
		}
		w.ownerMessage(w.sam, "chatter of a non-owner")
	}
	qa := w.addQA()
	got := w.tmsgs.copiesInto(qa.WorkThreadID)
	if len(got) != 200 || got[0].cmd.SourceMessageID != first {
		t.Fatalf("%d history copies, want 200 from %s", len(got), first)
	}
	for _, c := range got {
		if c.cmd.AuthorID != w.alex {
			t.Fatalf("a history copy of %s", c.cmd.AuthorID)
		}
	}
}

// TestTeam_NewMemberHistoryReadsBoundedPages (D-TCX-6, PR 1763 review): the history reads at most
// ten pages of 200 rows, so a long run of texts of a person who is no owner never makes the add
// scan the whole thread; an owner message beyond those pages is not copied, the add still succeeds.
func TestTeam_NewMemberHistoryReadsBoundedPages(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	w.setUp()
	old := w.ownerMessage(w.alex, "beyond the pages")
	w.ownerMessage(w.alex, "also beyond the pages")
	for range 1999 {
		w.ownerMessage(w.sam, "chatter of a non-owner")
	}
	recent := w.ownerMessage(w.alex, "recent")
	qa := w.addQA()
	got := w.tmsgs.copiesInto(qa.WorkThreadID)
	if len(got) != 1 || got[0].cmd.SourceMessageID != recent {
		t.Fatalf("%d history copies, want only %s (not %s)", len(got), recent, old)
	}
}
