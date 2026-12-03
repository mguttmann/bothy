// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// Components implements app.ComponentRepository: the rows of message_components and interactions
// (M2-15). It is safe for concurrent use.
type Components struct{ store }

// NewComponents returns the components store over pool, a pool of bothy_app.
func NewComponents(pool *pg.Pool) *Components { return &Components{store{pool: pool}} }

// Compile-time check: Components is the outgoing port of components and interactions.
var _ app.ComponentRepository = (*Components)(nil)

// clientInteractionConstraint is the unique key (principal_id, client_interaction_id) of 00062.
const clientInteractionConstraint = "interactions_principal_id_client_interaction_id_key"

// InsertComponents implements app.ComponentRepository: one INSERT per component inside the unit
// of work of the card (at most component.max_per_message rows).
func (r *Components) InsertComponents(ctx context.Context, rows []app.ComponentRow) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	for _, c := range rows {
		if c.Position < 1 || c.Position > maxInt16 {
			return errs.New(errs.CodeInternalError, "runs: a component position outside smallint")
		}
		if err := q.InsertComponent(ctx, sqlcgen.InsertComponentParams{
			ID: pg.UUID(c.ID), MessageID: pg.UUID(c.MessageID), CustomID: c.CustomID, Type: c.Type, Definition: c.Definition,
			Position: int16(c.Position), SingleUse: c.SingleUse, RequiredCapability: optionalText(c.RequiredCapability),
			RestrictedTo: c.RestrictedTo, RunID: pg.NullableUUID(c.RunID), ExpiresAt: optionalTS(c.ExpiresAt),
		}); err != nil {
			return mapError(err, "inserting a component")
		}
	}
	return nil
}

// maxInt16 bounds message_components.position.
const maxInt16 = 1<<15 - 1

// ComponentsOfMessages implements app.ComponentRepository; an empty list reads nothing.
func (r *Components) ComponentsOfMessages(ctx context.Context, messageIDs []ids.ID) ([]app.ComponentRow, error) {
	if len(messageIDs) == 0 {
		return nil, nil
	}
	keys := pg.UUIDs(messageIDs)
	rows, err := r.read(ctx).ComponentsOfMessages(ctx, keys)
	return components(rows, err, "reading the components of messages")
}

// Component implements app.ComponentRepository.
func (r *Components) Component(ctx context.Context, id ids.ID) (app.ComponentRow, bool, error) {
	row, err := r.read(ctx).GetComponent(ctx, pg.UUID(id))
	return oneComponent(row, err, "reading a component")
}

// LockComponent implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockComponent(ctx context.Context, id ids.ID) (app.ComponentRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.ComponentRow{}, false, err
	}
	row, err := q.LockComponent(ctx, pg.UUID(id))
	return oneComponent(row, err, "locking a component")
}

// LockSingleUseGroup implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockSingleUseGroup(ctx context.Context, messageID ids.ID) ([]app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockSingleUseGroup(ctx, pg.UUID(messageID))
	return components(rows, err, "locking the single-use group")
}

// LockSingleUseSet implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockSingleUseSet(ctx context.Context, messageID ids.ID) ([]app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockSingleUseSet(ctx, pg.UUID(messageID))
	return components(rows, err, "locking the single-use set")
}

// LockDueComponents implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockDueComponents(ctx context.Context, messageID ids.ID, now time.Time) ([]app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockDueComponents(ctx, sqlcgen.LockDueComponentsParams{MessageID: pg.UUID(messageID), Now: ts(now)})
	return components(rows, err, "locking the due components")
}

// NextComponentExpiry implements app.ComponentRepository.
func (r *Components) NextComponentExpiry(ctx context.Context, messageID ids.ID) (time.Time, bool, error) {
	at, err := r.read(ctx).NextComponentExpiry(ctx, pg.UUID(messageID))
	if err != nil {
		return time.Time{}, false, mapError(err, "reading the next component expiry")
	}
	return pg.TimeOf(at), at.Valid, nil
}

// SetComponent implements app.ComponentRepository. Errors: not_found for a component that is gone,
// internal outside a unit of work.
func (r *Components) SetComponent(ctx context.Context, w app.ComponentWrite) (app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.ComponentRow{}, err
	}
	row, err := q.SetComponent(ctx, sqlcgen.SetComponentParams{
		State: w.State, Definition: w.Definition, UsedBy: pg.NullableUUID(w.UsedBy), UsedAt: optionalTS(w.UsedAt), ID: pg.UUID(w.ID),
	})
	out, found, err := oneComponent(row, err, "changing a component")
	if err == nil && !found {
		return app.ComponentRow{}, errs.New(errs.CodeNotFound, "runs: the component is gone")
	}
	return out, err
}

// ActiveComponentMessagesOfRun implements app.ComponentRepository.
func (r *Components) ActiveComponentMessagesOfRun(ctx context.Context, runID ids.ID) ([]ids.ID, error) {
	rows, err := r.read(ctx).ActiveComponentMessagesOfRun(ctx, pg.UUID(runID))
	if err != nil {
		return nil, mapError(err, "reading the cards of a run")
	}
	out := make([]ids.ID, len(rows))
	for i, u := range rows {
		out[i] = pg.IDOf(u)
	}
	return out, nil
}

// LockActiveRunComponents implements app.ComponentRepository. Errors: internal outside a unit of
// work.
func (r *Components) LockActiveRunComponents(ctx context.Context, runID, messageID ids.ID) ([]app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockActiveRunComponents(ctx, sqlcgen.LockActiveRunComponentsParams{RunID: pg.UUID(runID), MessageID: pg.UUID(messageID)})
	return components(rows, err, "locking the active components of a run")
}

// ActiveUnboundComponentMessages implements app.ComponentRepository.
func (r *Components) ActiveUnboundComponentMessages(ctx context.Context, afterID, beforeID ids.ID, limit int) ([]ids.ID, error) {
	n, err := rowLimit(limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).ActiveUnboundComponentMessages(ctx, sqlcgen.ActiveUnboundComponentMessagesParams{AfterID: pg.UUID(afterID), BeforeID: pg.UUID(beforeID), RowLimit: n})
	if err != nil {
		return nil, mapError(err, "reading the cards with active components without a run")
	}
	out := make([]ids.ID, len(rows))
	for i, u := range rows {
		out[i] = pg.IDOf(u)
	}
	return out, nil
}

// LockActiveComponentsOfMessage implements app.ComponentRepository. Errors: internal outside a
// unit of work.
func (r *Components) LockActiveComponentsOfMessage(ctx context.Context, messageID ids.ID) ([]app.ComponentRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockActiveComponentsOfMessage(ctx, pg.UUID(messageID))
	return components(rows, err, "locking the active components of a card")
}

// DeleteComponentsOfMessage implements app.ComponentRepository. Errors: internal outside a unit
// of work.
func (r *Components) DeleteComponentsOfMessage(ctx context.Context, messageID ids.ID) (int64, error) {
	q, err := r.write(ctx)
	if err != nil {
		return 0, err
	}
	n, err := q.DeleteComponentsOfMessage(ctx, pg.UUID(messageID))
	if err != nil {
		return 0, mapError(err, "deleting the components of a message")
	}
	return n, nil
}

// InsertInteraction implements app.ComponentRepository. The unique key of (principal,
// client_interaction_id) gives app.ErrInteractionTaken. Errors: internal outside a unit of work.
func (r *Components) InsertInteraction(ctx context.Context, n app.NewInteraction) (app.InteractionRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.InteractionRow{}, err
	}
	values := n.Values
	if len(values) == 0 {
		values = []byte("{}")
	}
	row, err := q.InsertInteraction(ctx, sqlcgen.InsertInteractionParams{
		ID: pg.UUID(n.ID), ComponentID: pg.UUID(n.ComponentID), MessageID: pg.UUID(n.MessageID), PrincipalID: pg.UUID(n.PrincipalID),
		ClientInteractionID: pg.UUID(n.ClientInteractionID), Values: values, At: ts(n.At),
	})
	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) && pgErr.Code == "23505" && pgErr.ConstraintName == clientInteractionConstraint {
		return app.InteractionRow{}, fmt.Errorf("%w", app.ErrInteractionTaken)
	}
	if err != nil {
		return app.InteractionRow{}, mapError(err, "inserting an interaction")
	}
	return toInteraction(row), nil
}

// InteractionByClientID implements app.ComponentRepository.
func (r *Components) InteractionByClientID(ctx context.Context, principal, clientID ids.ID) (app.InteractionRow, bool, error) {
	row, err := r.read(ctx).InteractionByClientID(ctx, sqlcgen.InteractionByClientIDParams{
		PrincipalID: pg.UUID(principal), ClientInteractionID: pg.UUID(clientID),
	})
	return oneInteraction(row, err, "reading an interaction by its client id")
}

// Interaction implements app.ComponentRepository.
func (r *Components) Interaction(ctx context.Context, id ids.ID) (app.InteractionRow, bool, error) {
	row, err := r.read(ctx).GetInteraction(ctx, pg.UUID(id))
	return oneInteraction(row, err, "reading an interaction")
}

// LockInteraction implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockInteraction(ctx context.Context, id ids.ID) (app.InteractionRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.InteractionRow{}, false, err
	}
	row, err := q.LockInteraction(ctx, pg.UUID(id))
	return oneInteraction(row, err, "locking an interaction")
}

// SetInteractionState implements app.ComponentRepository. Errors: not_found for an interaction
// that is gone, internal outside a unit of work.
func (r *Components) SetInteractionState(ctx context.Context, id ids.ID, state string, response []byte, at time.Time) (app.InteractionRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.InteractionRow{}, err
	}
	row, err := q.SetInteractionState(ctx, sqlcgen.SetInteractionStateParams{State: state, Response: response, At: ts(at), ID: pg.UUID(id)})
	out, found, err := oneInteraction(row, err, "changing an interaction")
	if err == nil && !found {
		return app.InteractionRow{}, errs.New(errs.CodeNotFound, "runs: the interaction is gone")
	}
	return out, err
}

// RunOfInteraction implements app.ComponentRepository.
func (r *Components) RunOfInteraction(ctx context.Context, id ids.ID) (ids.ID, bool, error) {
	run, err := r.read(ctx).RunOfInteraction(ctx, pg.UUID(id))
	if errors.Is(err, pgx.ErrNoRows) {
		return ids.ID{}, false, nil
	}
	if err != nil {
		return ids.ID{}, false, mapError(err, "reading the run of an interaction")
	}
	return pg.IDOf(run), true, nil
}

// LockRunShared implements app.ComponentRepository. Errors: internal outside a unit of work.
func (r *Components) LockRunShared(ctx context.Context, id ids.ID) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.LockRunShared(ctx, pg.UUID(id))
	return one(row, err, "share-locking a run")
}

// oneComponent converts a single-row result: no row is found == false.
func oneComponent(row sqlcgen.MessageComponent, err error, what string) (app.ComponentRow, bool, error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return app.ComponentRow{}, false, nil
	}
	if err != nil {
		return app.ComponentRow{}, false, mapError(err, what)
	}
	return toComponent(row), true, nil
}

// components converts a list result.
func components(rows []sqlcgen.MessageComponent, err error, what string) ([]app.ComponentRow, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]app.ComponentRow, len(rows))
	for i, row := range rows {
		out[i] = toComponent(row)
	}
	return out, nil
}

// toComponent converts a row of message_components.
func toComponent(row sqlcgen.MessageComponent) app.ComponentRow {
	return app.ComponentRow{
		ID: pg.IDOf(row.ID), MessageID: pg.IDOf(row.MessageID), CustomID: row.CustomID, Type: row.Type, Definition: row.Definition,
		Position: int(row.Position), SingleUse: row.SingleUse, RequiredCapability: row.RequiredCapability.String,
		RestrictedTo: row.RestrictedTo, RunID: pg.IDOf(row.RunID), State: row.State, ExpiresAt: pg.TimeOf(row.ExpiresAt),
		UsedBy: pg.IDOf(row.UsedBy), UsedAt: pg.TimeOf(row.UsedAt), Version: row.Version,
	}
}

// oneInteraction converts a single-row result: no row is found == false.
func oneInteraction(row sqlcgen.Interaction, err error, what string) (app.InteractionRow, bool, error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return app.InteractionRow{}, false, nil
	}
	if err != nil {
		return app.InteractionRow{}, false, mapError(err, what)
	}
	return toInteraction(row), true, nil
}

// toInteraction converts a row of interactions.
func toInteraction(row sqlcgen.Interaction) app.InteractionRow {
	return app.InteractionRow{
		ID: pg.IDOf(row.ID), ComponentID: pg.IDOf(row.ComponentID), MessageID: pg.IDOf(row.MessageID), PrincipalID: pg.IDOf(row.PrincipalID),
		ClientInteractionID: pg.IDOf(row.ClientInteractionID), Values: row.Values, State: row.State, Response: row.Response,
		CreatedAt: pg.TimeOf(row.CreatedAt), UpdatedAt: pg.TimeOf(row.UpdatedAt),
	}
}
