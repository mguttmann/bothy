// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/billing/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// ValidateReports implements billing.Costs with the pure rules of domain.ValidateReports (M2-22
// design note 3), so runs checks a finishRun body before its unit of work without importing a
// foreign domain (02 section 5).
func (s *Service) ValidateReports(reports []billing.CostReport) error {
	return domain.ValidateReports(toReports(reports))
}

// BookRun implements billing.Costs inside the caller's unit of work (M2-22 design note 5 e): for a
// run with a session it first takes the shared advisory lock of the session (M2-28); for each
// report in order it loads the price set of provider, model and cmd.OccurredAt with FOR
// SHARE, prices the report (domain.Book) and inserts one entry with a new UUIDv7, is_estimate
// true and no reconciliation columns. It never authorizes: run.finish authorized the unit.
//
// Errors: internal outside a unit of work; validation_failed (too_large, /<i>/amount_micros)
// for an amount at the bound of 06; the errors of the repository.
func (s *Service) BookRun(ctx context.Context, cmd billing.BookRun) (billing.Booking, error) {
	if err := needUnit(ctx, "BookRun"); err != nil {
		return billing.Booking{}, err
	}
	if len(cmd.Reports) == 0 {
		return billing.Booking{}, nil
	}
	if !cmd.AgentSessionID.IsZero() {
		// The shared session lock orders the booking against the job billing.reconcile, which
		// writes the absolute session total under the exclusive form (M2-28).
		if err := s.d.Repo.LockSessionShared(ctx, cmd.AgentSessionID); err != nil {
			return billing.Booking{}, err
		}
	}
	reports := toReports(cmd.Reports)
	sets := make([][]domain.PriceRow, len(reports))
	for i, r := range reports {
		set, err := s.d.Repo.LockPriceSet(ctx, r.Provider, r.Model, cmd.OccurredAt)
		if err != nil {
			return billing.Booking{}, err
		}
		sets[i] = set
	}
	priced, sums, err := domain.Book(reports, sets)
	if err != nil {
		return billing.Booking{}, err
	}
	entries := make([]NewEntry, len(reports))
	out := billing.Booking{Entries: make([]billing.Entry, len(reports))}
	for i, r := range reports {
		id := ids.New()
		entries[i] = NewEntry{
			ID: id, RunID: cmd.RunID, AgentID: cmd.AgentID, ThreadID: cmd.ThreadID, ChannelID: cmd.ChannelID,
			SpaceID: cmd.SpaceID, AgentSessionID: cmd.AgentSessionID, BillingMode: cmd.BillingMode,
			Provider: r.Provider, Model: r.Model, Tokens: r.Tokens, AmountMicros: priced[i].AmountMicros,
			Currency: priced[i].Currency, Source: priced[i].Source, OccurredAt: cmd.OccurredAt,
		}
		out.Entries[i] = billing.Entry{ID: id, Provider: r.Provider, Model: r.Model, Source: priced[i].Source,
			AmountMicros: priced[i].AmountMicros, Currency: priced[i].Currency, IsEstimate: true}
	}
	if err := s.d.Repo.InsertEntries(ctx, entries); err != nil {
		return billing.Booking{}, err
	}
	for _, c := range sums {
		out.Sums = append(out.Sums, billing.CurrencySum{Currency: c.Currency, AmountMicros: c.AmountMicros})
	}
	return out, nil
}

// threadCostsList is the list name of the cursors of getThreadCosts.
const threadCostsList = "thread_costs"

// ThreadCosts implements billing.Costs (getThreadCosts, cost.read.thread; M2-22 design note 8):
// authorize first, so an invisible and an unknown thread give the same not_found (AZ-P4); then
// the valid sums of the whole thread per billing mode and currency (computed in SQL) and one page
// of its runs by run id ascending, each summed in SQL over its valid entries, whatever channel
// they were booked in, with the display rule of 10 section 12.2 (AUD-PKG-Q11-server-contract-api).
// The cursor is bound to the principal and the thread. A thread without entries gives empty lists.
//
// Errors: not_found, forbidden, cursor_invalid, and those of the repository.
func (s *Service) ThreadCosts(ctx context.Context, q billing.ThreadCostsQuery) (billing.ThreadCosts, error) {
	if err := s.check(ctx, authorize.ActionCostReadThread, authorize.Resource{Kind: authorize.ResourceThread, ID: q.ThreadID}); err != nil {
		return billing.ThreadCosts{}, err
	}
	binding := []byte(caller(ctx).ID.String() + "\x00" + q.ThreadID.String())
	after, err := s.runsAfter(binding, q.Cursor)
	if err != nil {
		return billing.ThreadCosts{}, err
	}
	totals, err := s.d.Repo.Totals(ctx, TotalsFilter{Level: billing.LevelThread, ID: q.ThreadID, AllChannels: true})
	if err != nil {
		return billing.ThreadCosts{}, err
	}
	limit := s.pageSize(q.Limit)
	sums, err := s.d.Repo.ThreadRunSums(ctx, q.ThreadID, after, limit+1)
	if err != nil {
		return billing.ThreadCosts{}, err
	}
	runs := domain.RunCosts(sums, s.cfg.ShowPersonalEstimates)
	out := billing.ThreadCosts{ThreadID: q.ThreadID, Totals: s.displayTotals(totals), Runs: []billing.RunCost{}}
	if len(runs) > limit {
		runs = runs[:limit]
		if out.NextCursor, err = s.encodeAfter(threadCostsList, binding, runs[limit-1].RunID); err != nil {
			return billing.ThreadCosts{}, err
		}
	}
	for _, r := range runs {
		rc := billing.RunCost{RunID: r.RunID, AgentSessionID: r.AgentSessionID, BillingMode: r.BillingMode,
			Tokens: toTokenCounts(r.Tokens), Unpriced: r.Unpriced}
		for _, m := range r.Costs {
			rc.Costs = append(rc.Costs, billing.Money{AmountMicros: m.AmountMicros, Currency: m.Currency, IsEstimate: m.IsEstimate})
		}
		out.Runs = append(out.Runs, rc)
	}
	return out, nil
}

// runsAfter decodes the keyset position of a getThreadCosts cursor: the last run of the previous
// page; "" is the first page (zero). Errors: cursor_invalid, internal without a cursor codec.
func (s *Service) runsAfter(binding []byte, cursor string) (ids.ID, error) {
	if cursor == "" {
		return ids.ID{}, nil
	}
	if s.d.Cursors == nil {
		return ids.ID{}, errs.New(errs.CodeInternalError, "billing: no cursor codec")
	}
	var k estimatesKey
	if err := s.d.Cursors.Decode(threadCostsList, binding, cursor, &k); err != nil {
		return ids.ID{}, err
	}
	id, err := ids.Parse(k.After)
	if err != nil {
		return ids.ID{}, errs.New(errs.CodeCursorInvalid, "")
	}
	return id, nil
}

// encodeAfter returns the cursor of list after the run last. Errors: internal without a cursor
// codec or when the codec fails.
func (s *Service) encodeAfter(list string, binding []byte, last ids.ID) (string, error) {
	if s.d.Cursors == nil {
		return "", errs.New(errs.CodeInternalError, "billing: no cursor codec")
	}
	next, err := s.d.Cursors.Encode(list, binding, estimatesKey{After: last.String()})
	if err != nil {
		return "", errs.Wrap(errs.CodeInternalError, err, "billing: encoding a cursor")
	}
	return next, nil
}

// displayTotals are the sums of ts whose amounts the display rule of 10 section 12.2 shows.
func (s *Service) displayTotals(ts []domain.Total) []billing.CostTotal {
	out := []billing.CostTotal{}
	for _, t := range ts {
		if domain.ShowAmounts(t.BillingMode, s.cfg.ShowPersonalEstimates) {
			out = append(out, billing.CostTotal{BillingMode: t.BillingMode,
				Money: billing.Money{AmountMicros: t.AmountMicros, Currency: t.Currency, IsEstimate: t.IsEstimate}})
		}
	}
	return out
}

// Totals implements billing.Costs (M2-22 design note 7): the valid sums of one level per billing
// mode and currency. A channel filter that is neither All nor has IDs returns nothing (fail
// closed, 03 principle 12); ForDisplay hides personal amounts unless
// billing.show_personal_estimates. It never authorizes: its callers do.
//
// Errors: internal for an unknown level; the errors of the repository.
func (s *Service) Totals(ctx context.Context, q billing.TotalsQuery) ([]billing.Total, error) {
	switch q.Level {
	case billing.LevelRun, billing.LevelThread, billing.LevelSession, billing.LevelAgent, billing.LevelSpace, billing.LevelInstance:
	default:
		return nil, errs.New(errs.CodeInternalError, "billing: unknown level of a total")
	}
	if !q.Channels.All && len(q.Channels.IDs) == 0 {
		return []billing.Total{}, nil
	}
	ts, err := s.d.Repo.Totals(ctx, TotalsFilter{Level: q.Level, ID: q.ID, From: q.From, To: q.To,
		AllChannels: q.Channels.All, ChannelIDs: q.Channels.IDs})
	if err != nil {
		return nil, err
	}
	out := make([]billing.Total, 0, len(ts))
	for _, t := range ts {
		bt := billing.Total{BillingMode: t.BillingMode, Currency: t.Currency, IsEstimate: t.IsEstimate,
			Tokens: toTokenCounts(t.Tokens), Entries: t.Entries}
		if !q.ForDisplay || domain.ShowAmounts(t.BillingMode, s.cfg.ShowPersonalEstimates) {
			amount := t.AmountMicros
			bt.AmountMicros = &amount
		}
		out = append(out, bt)
	}
	return out, nil
}

// toReports maps the port reports to the domain.
func toReports(rs []billing.CostReport) []domain.Report {
	out := make([]domain.Report, len(rs))
	for i, r := range rs {
		out[i] = domain.Report{Provider: r.Provider, Model: r.Model, AmountMicros: r.AmountMicros, Currency: r.Currency,
			Tokens: domain.Tokens{In: r.Tokens.In, Out: r.Tokens.Out, CacheRead: r.Tokens.CacheRead,
				CacheWrite: r.Tokens.CacheWrite, CacheWrite1h: r.Tokens.CacheWrite1h}}
	}
	return out
}

// toTokenCounts maps domain tokens to the port.
func toTokenCounts(t domain.Tokens) billing.TokenCounts {
	return billing.TokenCounts{In: t.In, Out: t.Out, CacheRead: t.CacheRead, CacheWrite: t.CacheWrite, CacheWrite1h: t.CacheWrite1h}
}
