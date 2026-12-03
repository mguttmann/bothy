// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/components"
)

// disableAuthoredBatch is the most card messages one DisableAuthoredPage examines (V3-80).
const disableAuthoredBatch = 200

// DisableAuthoredPage implements runs.Interactions (M2-25, V3-80): in the ambient unit of work it
// reads one page of at most disableAuthoredBatch cards with active components that belong to no
// run (an app card never has one) after afterID and below beforeID (the cutoff of the job
// apps.cards_disable, so cards posted after it stay), keeps those of authorID through one batched read
// of the authors (messaging), and then per card in ascending id locks the message, locks its active
// components in ascending id, disables each with version + 1 and appends one message.updated (the
// lock order of M2-15). It returns the last examined card, the number of disabled components and
// whether the page was the last, and authorizes nothing: the job of the owner action runs it.
//
// Errors: internal outside a unit of work; the errors of the database and of messaging.
func (s *cards) DisableAuthoredPage(ctx context.Context, authorID, afterID, beforeID ids.ID) (ids.ID, int, bool, error) {
	if err := needUnit(ctx, "DisableAuthoredPage"); err != nil {
		return ids.ID{}, 0, false, err
	}
	if err := s.componentsReady(); err != nil {
		return ids.ID{}, 0, false, err
	}
	cards, err := s.d.Components.ActiveUnboundComponentMessages(ctx, afterID, beforeID, disableAuthoredBatch)
	if err != nil || len(cards) == 0 {
		return afterID, 0, true, err
	}
	authors, err := s.d.Cards.Authors(ctx, cards)
	if err != nil {
		return ids.ID{}, 0, false, err
	}
	n := 0
	for _, card := range cards {
		if authors[card] != authorID {
			continue
		}
		k, err := s.disableCard(ctx, card)
		if err != nil {
			return ids.ID{}, 0, false, err
		}
		n += k
	}
	return cards[len(cards)-1], n, len(cards) < disableAuthoredBatch, nil
}

// disableCard locks the card (skipped when it is gone or deleted) and its active components in
// ascending id, disables them and appends one message.updated; it returns how many it disabled.
func (s *cards) disableCard(ctx context.Context, card ids.ID) (int, error) {
	live, err := s.lockLiveCard(ctx, card)
	if err != nil || !live {
		return 0, err
	}
	list, err := s.d.Components.LockActiveComponentsOfMessage(ctx, card)
	if err != nil {
		return 0, err
	}
	return len(list), s.changeStates(ctx, card, list, components.ComponentDisabled)
}
