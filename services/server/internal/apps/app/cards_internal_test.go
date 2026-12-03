// SPDX-License-Identifier: Apache-2.0

package app

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"maps"
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/apps/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
)

// countingUnit is a unit of work that counts its units and runs fn directly.
type countingUnit struct{ units int }

func (u *countingUnit) Do(ctx context.Context, fn func(ctx context.Context) error, _ ...txn.Option) error {
	u.units++
	return fn(ctx)
}

// pagedCards is the runs port over the active cards of apps: a page holds at most batch cards of
// any author after the position and below the cutoff, like DisableAuthoredPage; it records the
// unit of each disable and can make the installation active again after a number of pages.
type pagedCards struct {
	batch    int
	active   map[ids.ID]ids.ID // card -> author
	unit     *countingUnit
	units    map[int]bool
	resumeAt int // after this many pages the installation becomes active again; 0 never
	pages    int
	repo     *installations
}

func (p *pagedCards) DisableAuthoredPage(_ context.Context, author, after, before ids.ID) (ids.ID, int, bool, error) {
	var cards []ids.ID
	for c := range p.active {
		if bytes.Compare(c[:], after[:]) > 0 && bytes.Compare(c[:], before[:]) < 0 {
			cards = append(cards, c)
		}
	}
	slices.SortFunc(cards, func(a, b ids.ID) int { return bytes.Compare(a[:], b[:]) })
	if len(cards) > p.batch {
		cards = cards[:p.batch]
	}
	p.pages++
	if p.resumeAt > 0 && p.pages == p.resumeAt && p.repo != nil {
		p.repo.state = domain.StateActive
	}
	if len(cards) == 0 {
		return after, 0, true, nil
	}
	n := 0
	for _, c := range cards {
		if p.active[c] == author {
			delete(p.active, c)
			p.units[p.unit.units] = true
			n++
		}
	}
	return cards[len(cards)-1], n, len(cards) < p.batch, nil
}

// installations is the part of the repository a resume changes and the cards cutoff of the app
// (apps.cards_cutoff_id); DisableCards must not read the state.
type installations struct {
	Repository
	state  domain.State
	cutoff ids.ID
}

func (r *installations) RaiseCardsCutoff(_ context.Context, _, cutoff ids.ID) error {
	if r.cutoff.IsZero() || bytes.Compare(r.cutoff[:], cutoff[:]) < 0 {
		r.cutoff = cutoff
	}
	return nil
}

func (r *installations) ClearCardsCutoff(_ context.Context, _, cutoff ids.ID) error {
	if r.cutoff == cutoff {
		r.cutoff = ids.ID{}
	}
	return nil
}

// discard is the logger of the tests.
var discard = slog.New(slog.DiscardHandler)

// recordingScheduler records the apps and cutoffs it scheduled apps.cards_disable for.
type recordingScheduler struct{ apps, cutoffs []ids.ID }

func (s *recordingScheduler) ScheduleCardsDisable(_ context.Context, appID, cutoffID ids.ID) error {
	s.apps = append(s.apps, appID)
	s.cutoffs = append(s.cutoffs, cutoffID)
	return nil
}

// TestDisableCards_SeveralUnitsNoneLeft (V3-80): an app with more cards than one page is disabled
// in several units of work up to the cutoff, the cards of another app stay, a card of the app
// newer than the cutoff stays, and no older card of the app stays active.
func TestDisableCards_SeveralUnitsNoneLeft(t *testing.T) {
	t.Parallel()
	app, other := ids.New(), ids.New()
	unit := &countingUnit{}
	cards := &pagedCards{batch: 3, active: map[ids.ID]ids.ID{}, unit: unit, units: map[int]bool{}}
	for i := range 10 {
		author := app
		if i%3 == 0 {
			author = other
		}
		cards.active[ids.New()] = author
	}
	cutoff := ids.New()
	newer := ids.New() // a card the app posted after the cutoff (after a resume)
	cards.active[newer] = app
	repo := &installations{cutoff: cutoff}
	s := &Service{d: Deps{UoW: unit, Repo: repo, Components: cards, Logger: discard}}
	if err := s.DisableCards(context.Background(), app, cutoff); err != nil {
		t.Fatal(err)
	}
	if !repo.cutoff.IsZero() {
		t.Fatal("the finished job kept its cutoff on the app")
	}
	for c, a := range cards.active {
		if a == app && c != newer {
			t.Fatalf("card %v of the app below the cutoff stayed active", c)
		}
	}
	if _, ok := cards.active[newer]; !ok {
		t.Fatal("the card newer than the cutoff was disabled")
	}
	if len(cards.active) != 5 {
		t.Fatalf("%d cards left, want the 4 of the other app and the newer one", len(cards.active))
	}
	if len(cards.units) < 2 {
		t.Fatalf("the cards were disabled in %d units, want several", len(cards.units))
	}
}

// TestDisableCards_ResumeDoesNotStop (V3-80): an app.resume while the job runs does not stop it;
// it runs to the last page below the cutoff, so after the resume the cards it had not reached are
// disabled too (11 section 4.3: they stay disabled until the app reactivates them).
func TestDisableCards_ResumeDoesNotStop(t *testing.T) {
	t.Parallel()
	app := ids.New()
	unit := &countingUnit{}
	repo := &installations{state: domain.StateSuspended}
	cards := &pagedCards{batch: 2, active: map[ids.ID]ids.ID{}, unit: unit, units: map[int]bool{}, repo: repo, resumeAt: 1}
	for range 6 {
		cards.active[ids.New()] = app
	}
	s := &Service{d: Deps{UoW: unit, Repo: repo, Components: cards, Logger: discard}}
	if err := s.DisableCards(context.Background(), app, ids.New()); err != nil {
		t.Fatal(err)
	}
	if repo.state != domain.StateActive || len(cards.active) != 0 || cards.pages < 3 {
		t.Fatalf("state %s, pages %d, active %d; want every card disabled after the resume", repo.state, cards.pages, len(cards.active))
	}
}

// TestSuspendParts_SchedulesOnly (V3-80): the unit of app.suspend schedules the job with a cutoff
// generated in the unit (newer than every card before it, older than every card after it) and
// touches no card; the audit entry says so.
func TestSuspendParts_SchedulesOnly(t *testing.T) {
	t.Parallel()
	app := ids.New()
	before := ids.New()
	sched := &recordingScheduler{}
	cards := &pagedCards{batch: 2, active: map[ids.ID]ids.ID{before: app}, unit: &countingUnit{}, units: map[int]bool{}}
	repo := &installations{}
	s := &Service{d: Deps{CardsDisable: sched, Components: cards, Repo: repo}}
	attrs := auditing.Attrs{}
	if err := s.suspendParts(context.Background(), app, attrs); err != nil {
		t.Fatal(err)
	}
	after := ids.New()
	if !slices.Equal(sched.apps, []ids.ID{app}) || len(cards.active) != 1 || cards.pages != 0 {
		t.Fatalf("scheduled %v, cards %d, pages %d", sched.apps, len(cards.active), cards.pages)
	}
	if c := sched.cutoffs[0]; bytes.Compare(c[:], before[:]) <= 0 || bytes.Compare(c[:], after[:]) >= 0 {
		t.Fatalf("cutoff %v not between %v and %v", c, before, after)
	}
	if repo.cutoff != sched.cutoffs[0] {
		t.Fatalf("the app's cutoff %v is not the job's %v", repo.cutoff, sched.cutoffs[0])
	}
	if _, ok := attrs[attrComponentsDisableScheduled]; !ok {
		t.Fatalf("audit attrs %v lack %s", attrs, attrComponentsDisableScheduled)
	}
}

// TestCardsCutoff_OnlyGrows (V3-RUNS-BOUNDS/8): a second suspension raises the cutoff; the job of
// the first leaves the greater one when it finishes, and the job of the second clears it.
func TestCardsCutoff_OnlyGrows(t *testing.T) {
	t.Parallel()
	app := ids.New()
	sched := &recordingScheduler{}
	repo := &installations{}
	cards := &pagedCards{batch: 2, active: map[ids.ID]ids.ID{}, unit: &countingUnit{}, units: map[int]bool{}}
	s := &Service{d: Deps{CardsDisable: sched, Components: cards, Repo: repo, UoW: cards.unit, Logger: discard}}
	for range 2 {
		if err := s.suspendParts(context.Background(), app, auditing.Attrs{}); err != nil {
			t.Fatal(err)
		}
	}
	first, second := sched.cutoffs[0], sched.cutoffs[1]
	if repo.cutoff != second {
		t.Fatalf("cutoff %v, want the second %v", repo.cutoff, second)
	}
	if err := repo.RaiseCardsCutoff(context.Background(), app, first); err != nil || repo.cutoff != second {
		t.Fatalf("a smaller cutoff lowered it to %v", repo.cutoff)
	}
	if err := s.DisableCards(context.Background(), app, first); err != nil || repo.cutoff != second {
		t.Fatalf("the first job cleared the second cutoff: %v %v", repo.cutoff, err)
	}
	if err := s.DisableCards(context.Background(), app, second); err != nil || !repo.cutoff.IsZero() {
		t.Fatalf("the second job left the cutoff %v: %v", repo.cutoff, err)
	}
}

// retryingUnit is a unit of work whose first unit hits a failure after fn returned nil (a deadlock
// in a phase before the commit): it rolls the cards of that attempt back and runs fn again, like
// the retry of platform/pg.
type retryingUnit struct {
	countingUnit
	cards   *pagedCards
	retried bool
}

func (u *retryingUnit) Do(ctx context.Context, fn func(ctx context.Context) error, o ...txn.Option) error {
	if !u.retried {
		u.retried = true
		snapshot := maps.Clone(u.cards.active)
		if err := fn(ctx); err != nil {
			return err
		}
		u.cards.active = snapshot
	}
	return u.countingUnit.Do(ctx, fn, o...)
}

// checkedCutoff fails the test when the cutoff is cleared while a card of the app below it is
// still active.
type checkedCutoff struct {
	installations
	t     *testing.T
	app   ids.ID
	cards *pagedCards
}

func (r *checkedCutoff) ClearCardsCutoff(ctx context.Context, appID, cutoff ids.ID) error {
	for c, a := range r.cards.active {
		if a == r.app && bytes.Compare(c[:], cutoff[:]) < 0 {
			r.t.Errorf("the cutoff was cleared while card %v below it was active", c)
		}
	}
	return r.installations.ClearCardsCutoff(ctx, appID, cutoff)
}

// TestDisableCards_RetryKeepsPage (V3-RUNS-BOUNDS): a retry of the unit of a page after fn
// returned nil starts that page again from the cursor before it, so no page is skipped, the count
// is the one of the committed attempts, and the cutoff is cleared only after every card below it
// was disabled.
func TestDisableCards_RetryKeepsPage(t *testing.T) {
	t.Parallel()
	app := ids.New()
	cards := &pagedCards{batch: 2, active: map[ids.ID]ids.ID{}, units: map[int]bool{}}
	for range 5 {
		cards.active[ids.New()] = app
	}
	cutoff := ids.New()
	unit := &retryingUnit{cards: cards}
	cards.unit = &unit.countingUnit
	repo := &checkedCutoff{installations: installations{cutoff: cutoff}, t: t, app: app, cards: cards}
	s := &Service{d: Deps{UoW: unit, Repo: repo, Components: cards, Logger: discard}}
	disabled, err := s.disableCards(context.Background(), app, cutoff)
	if err != nil {
		t.Fatal(err)
	}
	if len(cards.active) != 0 {
		t.Fatalf("%d cards below the cutoff stayed active after a retry", len(cards.active))
	}
	if disabled != 5 {
		t.Fatalf("disabled %d, want 5 (the rolled back attempt does not count)", disabled)
	}
	if !repo.cutoff.IsZero() {
		t.Fatal("the finished job kept its cutoff")
	}
}

// failingScheduler refuses to schedule apps.cards_disable with err.
type failingScheduler struct{ err error }

func (s failingScheduler) ScheduleCardsDisable(context.Context, ids.ID, ids.ID) error { return s.err }

// failingCutoff is a repository whose RaiseCardsCutoff fails with err.
type failingCutoff struct {
	installations
	err error
}

func (r *failingCutoff) RaiseCardsCutoff(context.Context, ids.ID, ids.ID) error { return r.err }

// TestSuspendParts_Errors (V3-80): a cutoff that cannot be stored schedules no job, and a job
// that cannot be scheduled fails the transition; neither writes the audit attribute.
func TestSuspendParts_Errors(t *testing.T) {
	t.Parallel()
	errDB := errors.New("database down")
	app := ids.New()

	sched := &recordingScheduler{}
	s := &Service{d: Deps{CardsDisable: sched, Repo: &failingCutoff{err: errDB}}}
	attrs := auditing.Attrs{}
	if err := s.suspendParts(context.Background(), app, attrs); !errors.Is(err, errDB) {
		t.Fatalf("cutoff failure: %v, want %v", err, errDB)
	}
	if len(sched.apps) != 0 || len(attrs) != 0 {
		t.Fatalf("a failed cutoff scheduled %v and wrote attrs %v", sched.apps, attrs)
	}

	errJobs := errors.New("job runtime down")
	repo := &installations{}
	s = &Service{d: Deps{CardsDisable: failingScheduler{err: errJobs}, Repo: repo}}
	if err := s.suspendParts(context.Background(), app, attrs); !errors.Is(err, errJobs) {
		t.Fatalf("schedule failure: %v, want %v", err, errJobs)
	}
	if len(attrs) != 0 {
		t.Fatalf("a failed schedule wrote attrs %v", attrs)
	}
}

// failingPage disables the cards of the first page and fails the second.
type failingPage struct {
	pagedCards
	err error
}

func (p *failingPage) DisableAuthoredPage(ctx context.Context, author, after, before ids.ID) (ids.ID, int, bool, error) {
	if p.pages == 1 {
		p.pages++
		return ids.ID{}, 0, false, p.err
	}
	return p.pagedCards.DisableAuthoredPage(ctx, author, after, before)
}

// TestDisableCards_PageFails (V3-80): a page whose unit of work fails ends the job with that error
// for River's retry, keeps the cutoff on the app, and logs one error line with the app and the
// number of components the committed pages disabled, and no end line.
func TestDisableCards_PageFails(t *testing.T) {
	t.Parallel()
	app := ids.New()
	unit := &countingUnit{}
	cards := &failingPage{pagedCards: pagedCards{batch: 2, active: map[ids.ID]ids.ID{}, unit: unit, units: map[int]bool{}}, err: errors.New("lock timeout")}
	for range 5 {
		cards.active[ids.New()] = app
	}
	cutoff := ids.New()
	repo := &installations{cutoff: cutoff}
	var buf bytes.Buffer
	s := &Service{d: Deps{UoW: unit, Repo: repo, Components: cards, Logger: slog.New(slog.NewJSONHandler(&buf, nil))}}
	if err := s.DisableCards(context.Background(), app, cutoff); !errors.Is(err, cards.err) {
		t.Fatalf("DisableCards: %v, want %v", err, cards.err)
	}
	if repo.cutoff != cutoff {
		t.Fatalf("the failed job changed the cutoff to %v", repo.cutoff)
	}
	if len(cards.active) != 3 {
		t.Fatalf("%d cards active, want the 3 after the first page", len(cards.active))
	}
	var line map[string]any
	if err := json.Unmarshal(buf.Bytes(), &line); err != nil {
		t.Fatalf("want exactly one JSON log line: %v: %s", err, buf.String())
	}
	if line["level"] != "ERROR" || line["msg"] != msgCardsDisableFailed || line[logKeyAppID] != app.String() ||
		line[logKeyDisabled] != float64(2) || line[logKeyError] != "lock timeout" {
		t.Fatalf("log line %v", line)
	}
}
