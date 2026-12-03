// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"errors"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/messaging"
)

// pageComponents answers the page read of DisableAuthoredPage with cards and records the cards
// whose components were locked; every other method of the port is unused here and would panic.
type pageComponents struct {
	ComponentRepository
	cards  []ids.ID
	reads  int
	locked []ids.ID
}

func (p *pageComponents) ActiveUnboundComponentMessages(context.Context, ids.ID, ids.ID, int) ([]ids.ID, error) {
	p.reads++
	return p.cards, nil
}

func (p *pageComponents) LockActiveComponentsOfMessage(_ context.Context, card ids.ID) ([]ComponentRow, error) {
	p.locked = append(p.locked, card)
	return nil, nil
}

// authoredCards answers Authors and LockCard; a set error fails the call.
type authoredCards struct {
	CardMessages
	authors             map[ids.ID]ids.ID
	authorsErr, lockErr error
}

func (c authoredCards) Authors(context.Context, []ids.ID) (map[ids.ID]ids.ID, error) {
	return c.authors, c.authorsErr
}

func (c authoredCards) LockCard(context.Context, ids.ID) (messaging.CardFacts, error) {
	return messaging.CardFacts{}, c.lockErr
}

// TestDisableAuthoredPage_Errors (V3-80): outside a unit of work the page reads nothing and is
// internal_error; a failed author read and a failed card lock end the page with that error, no
// cursor, no count and not as the last page, so the job retries it.
func TestDisableAuthoredPage_Errors(t *testing.T) {
	t.Parallel()
	app, card := ids.New(), ids.New()
	errDB := errors.New("database down")
	u, _ := txn.NewControlledUnit(txn.NewRegistry(), txn.Options{})
	inUnit := txn.WithUnit(context.Background(), u)
	for _, c := range []struct {
		name  string
		ctx   context.Context
		cards authoredCards
		reads int
		want  error
	}{
		{"outside a unit", context.Background(), authoredCards{}, 0, nil},
		{"authors fail", inUnit, authoredCards{authorsErr: errDB}, 1, errDB},
		{"lock fails", inUnit, authoredCards{authors: map[ids.ID]ids.ID{card: app}, lockErr: errDB}, 1, errDB},
	} {
		comps := &pageComponents{cards: []ids.ID{card}}
		s := &cards{core: &core{}, d: cardsDeps{Components: comps, Cards: c.cards}}
		next, n, last, err := s.DisableAuthoredPage(c.ctx, app, ids.ID{}, ids.New())
		switch {
		case c.want == nil && errs.KindOf(err) != errs.KindInternal:
			t.Errorf("%s: %v, want internal_error", c.name, err)
		case c.want != nil && !errors.Is(err, c.want):
			t.Errorf("%s: %v, want %v", c.name, err, c.want)
		}
		if !next.IsZero() || n != 0 || last || comps.reads != c.reads || len(comps.locked) != 0 {
			t.Errorf("%s: next %v n %d last %v reads %d locked %v", c.name, next, n, last, comps.reads, comps.locked)
		}
	}
}
