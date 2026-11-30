// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"cmp"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// EntryRow is one stored cost entry as the sums read it.
type EntryRow struct {
	ID, RunID, AgentSessionID ids.ID
	BillingMode               string
	Provider, Model           string
	Tokens                    Tokens
	AmountMicros              int64
	Currency                  string
	IsEstimate                bool
	Source                    string
	OccurredAt                time.Time
	// SupersedesID is the entry this one corrects; zero for none.
	SupersedesID ids.ID
}

// Valid returns the entries no other entry of es supersedes, in their order (03 cost_entries:
// "Valid total = entries without a successor").
func Valid(es []EntryRow) []EntryRow {
	superseded := make(map[ids.ID]bool)
	for _, e := range es {
		if !e.SupersedesID.IsZero() {
			superseded[e.SupersedesID] = true
		}
	}
	out := make([]EntryRow, 0, len(es))
	for _, e := range es {
		if !superseded[e.ID] {
			out = append(out, e)
		}
	}
	return out
}

// Total is a valid sum of one billing mode and currency.
type Total struct {
	BillingMode, Currency string
	AmountMicros          int64
	// IsEstimate is true when any summed entry is an estimate.
	IsEstimate bool
	Tokens     Tokens
	Entries    int64
}

// Sum groups the valid entries of es by billing mode and currency, ordered by billing mode, then
// currency (M2-22 design note 7). Amounts are never converted; token counts are summed per field,
// and a correction entry repeats the counts of the entry it supersedes, so token sums do not drop
// after a reconciliation.
func Sum(es []EntryRow) []Total {
	idx := map[[2]string]int{}
	var out []Total
	for _, e := range Valid(es) {
		k := [2]string{e.BillingMode, e.Currency}
		i, ok := idx[k]
		if !ok {
			out = append(out, Total{BillingMode: e.BillingMode, Currency: e.Currency})
			i = len(out) - 1
			idx[k] = i
		}
		out[i].AmountMicros += e.AmountMicros
		out[i].IsEstimate = out[i].IsEstimate || e.IsEstimate
		out[i].Tokens = out[i].Tokens.Add(e.Tokens)
		out[i].Entries++
	}
	slices.SortFunc(out, func(a, b Total) int {
		return cmp.Or(cmp.Compare(a.BillingMode, b.BillingMode), cmp.Compare(a.Currency, b.Currency))
	})
	return out
}

// ShowAmounts is the display rule of 10 section 12.2 (BR-11, D-BR-01): amounts appear for mode
// organization, and for mode personal only when billing.show_personal_estimates is on.
func ShowAmounts(mode string, showPersonal bool) bool {
	return mode != "personal" || showPersonal
}

// Money is an amount of one currency with its estimate flag.
type Money struct {
	AmountMicros int64
	Currency     string
	IsEstimate   bool
}

// RunCost is the cost of one run in a thread breakdown.
type RunCost struct {
	RunID, AgentSessionID ids.ID
	BillingMode           string
	Tokens                Tokens
	// Costs are one Money per currency, ordered by currency; nil when the display rule hides
	// the amounts.
	Costs []Money
	// Unpriced reports a valid entry of source unpriced ("Price missing").
	Unpriced bool
}

// RunSum is the valid sum of one run in one currency, as the repository reads it for a page of
// the thread breakdown (getThreadCosts).
type RunSum struct {
	RunID ids.ID
	// FirstID is the smallest id of the summed entries; BillingMode is the mode of that entry and
	// AgentSessionID the session of the first summed entry that has one (zero for none).
	FirstID, AgentSessionID ids.ID
	BillingMode             string
	Currency                string
	AmountMicros            int64
	// IsEstimate is true when any summed entry is an estimate; Unpriced when any has source
	// unpriced.
	IsEstimate, Unpriced bool
	Tokens               Tokens
}

// addRunSum adds the currency group r to the run rc whose first entry so far is first, and
// returns the first entry after it: the group with the smaller first entry gives the billing mode
// and, when it has one, the session.
func addRunSum(rc *RunCost, first ids.ID, r RunSum) ids.ID {
	if first.IsZero() || r.FirstID.String() < first.String() {
		first, rc.BillingMode = r.FirstID, r.BillingMode
		if !r.AgentSessionID.IsZero() {
			rc.AgentSessionID = r.AgentSessionID
		}
	}
	if rc.AgentSessionID.IsZero() {
		rc.AgentSessionID = r.AgentSessionID
	}
	rc.Tokens = rc.Tokens.Add(r.Tokens)
	rc.Unpriced = rc.Unpriced || r.Unpriced
	rc.Costs = append(rc.Costs, Money{AmountMicros: r.AmountMicros, Currency: r.Currency, IsEstimate: r.IsEstimate})
	return first
}

// RunCosts builds the runs of a thread breakdown (M2-22 design note 8 b to e) from the valid sums
// per run and currency of sums, ordered by run, then currency: one RunCost per run in the order of
// sums, the billing mode of the run's first entry by id, the session of that entry's currency
// group (or of another group when it has none), tokens summed over its currencies, one
// Money per currency; the display rule hides the amounts of personal runs unless showPersonal.
func RunCosts(sums []RunSum, showPersonal bool) []RunCost {
	var out []RunCost
	var first ids.ID
	for _, r := range sums {
		if len(out) == 0 || out[len(out)-1].RunID != r.RunID {
			out = append(out, RunCost{RunID: r.RunID})
			first = ids.ID{}
		}
		first = addRunSum(&out[len(out)-1], first, r)
	}
	for i := range out {
		if !ShowAmounts(out[i].BillingMode, showPersonal) {
			out[i].Costs = nil
		}
	}
	return out
}
