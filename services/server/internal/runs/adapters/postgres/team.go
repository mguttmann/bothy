// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// Teams implements app.TeamRepository: the rows of the team channels, their members, inputs and
// mirrors (FEAT-TEAM-CHANNEL-SERVER). It is safe for concurrent use.
type Teams struct{ store }

// NewTeams returns the team store over pool, a pool of bothy_app.
func NewTeams(pool *pg.Pool) *Teams { return &Teams{store{pool: pool}} }

// Compile-time check: Teams is the outgoing port of the team channels.
var _ app.TeamRepository = (*Teams)(nil)

// UpsertTeam implements app.TeamRepository.
func (r *Teams) UpsertTeam(ctx context.Context, channelID, sponsorID ids.ID, at time.Time) (app.TeamRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.TeamRow{}, err
	}
	row, err := q.UpsertTeamChannel(ctx, sqlcgen.UpsertTeamChannelParams{ChannelID: pg.UUID(channelID), SponsorID: pg.UUID(sponsorID), At: ts(at)})
	if err != nil {
		return app.TeamRow{}, mapError(err, "switching a channel to team mode")
	}
	return toTeam(row), nil
}

// Team implements app.TeamRepository.
func (r *Teams) Team(ctx context.Context, channelID ids.ID) (app.TeamRow, bool, error) {
	row, err := r.read(ctx).GetTeamChannel(ctx, pg.UUID(channelID))
	return oneTeam(row, err, "reading a team")
}

// LockTeam implements app.TeamRepository.
func (r *Teams) LockTeam(ctx context.Context, channelID ids.ID) (app.TeamRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.TeamRow{}, false, err
	}
	row, err := q.LockTeamChannel(ctx, pg.UUID(channelID))
	return oneTeam(row, err, "locking a team")
}

// DeleteTeam implements app.TeamRepository.
func (r *Teams) DeleteTeam(ctx context.Context, channelID ids.ID) (bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return false, err
	}
	n, err := q.DeleteTeamChannel(ctx, pg.UUID(channelID))
	return n > 0, mapError(err, "removing a team")
}

// SaveTeamBrake implements app.TeamRepository.
func (r *Teams) SaveTeamBrake(ctx context.Context, channelID ids.ID, b wake.TeamBrake, at time.Time) (app.TeamRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.TeamRow{}, err
	}
	row, err := q.UpdateTeamBrake(ctx, sqlcgen.UpdateTeamBrakeParams{
		MemberTurns: count32(b.MemberTurns), PingpongFrom: pg.NullableUUID(b.From), PingpongTo: pg.NullableUUID(b.To),
		PingpongCount: count32(b.PingpongCount), PauseReason: optionalText(b.PauseReason), At: ts(at), ChannelID: pg.UUID(channelID),
	})
	if err != nil {
		return app.TeamRow{}, mapError(err, "storing the brake of a team")
	}
	return toTeam(row), nil
}

// InsertTeamMember implements app.TeamRepository.
func (r *Teams) InsertTeamMember(ctx context.Context, m app.TeamMemberRow) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	_, err = q.InsertTeamMember(ctx, sqlcgen.InsertTeamMemberParams{
		ID: pg.UUID(m.ID), ChannelID: pg.UUID(m.ChannelID), AgentID: pg.UUID(m.AgentID), HomeChannelID: pg.UUID(m.HomeChannelID),
		WorkThreadID: pg.UUID(m.WorkThreadID), Handle: m.Handle, CreatedBy: pg.UUID(m.CreatedBy), CreatedAt: ts(m.CreatedAt),
	})
	return mapError(err, "adding a team member")
}

// TeamMembers implements app.TeamRepository.
func (r *Teams) TeamMembers(ctx context.Context, channelID ids.ID) ([]app.TeamMemberRow, error) {
	rows, err := r.read(ctx).TeamMembers(ctx, pg.UUID(channelID))
	if err != nil {
		return nil, mapError(err, "reading the members of a team")
	}
	out := make([]app.TeamMemberRow, len(rows))
	for i, row := range rows {
		out[i] = toTeamMember(row)
	}
	return out, nil
}

// TeamMemberByWorkThread implements app.TeamRepository.
func (r *Teams) TeamMemberByWorkThread(ctx context.Context, threadID ids.ID) (app.TeamMemberRow, bool, error) {
	row, err := r.read(ctx).TeamMemberByWorkThread(ctx, pg.UUID(threadID))
	if errors.Is(err, pgx.ErrNoRows) {
		return app.TeamMemberRow{}, false, nil
	}
	if err != nil {
		return app.TeamMemberRow{}, false, mapError(err, "reading the member of a work thread")
	}
	return toTeamMember(row), true, nil
}

// DeleteTeamMember implements app.TeamRepository.
func (r *Teams) DeleteTeamMember(ctx context.Context, channelID, memberID ids.ID) (bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return false, err
	}
	n, err := q.DeleteTeamMember(ctx, sqlcgen.DeleteTeamMemberParams{ChannelID: pg.UUID(channelID), ID: pg.UUID(memberID)})
	return n > 0, mapError(err, "removing a team member")
}

// InsertTeamInput implements app.TeamRepository.
func (r *Teams) InsertTeamInput(ctx context.Context, in app.TeamInputRow) (bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return false, err
	}
	n, err := q.InsertTeamInput(ctx, sqlcgen.InsertTeamInputParams{
		MessageID: pg.UUID(in.MessageID), MemberID: pg.UUID(in.MemberID), SourceMessageID: pg.UUID(in.SourceMessageID), Source: in.Source,
		SourceMemberID: pg.NullableUUID(in.SourceMemberID), AuthorityID: pg.UUID(in.AuthorityID), CreatedAt: ts(in.CreatedAt),
	})
	return n > 0, mapError(err, "recording a team input")
}

// TeamInput implements app.TeamRepository.
func (r *Teams) TeamInput(ctx context.Context, messageID ids.ID) (app.TeamInputRow, bool, error) {
	row, err := r.read(ctx).GetTeamInput(ctx, pg.UUID(messageID))
	if errors.Is(err, pgx.ErrNoRows) {
		return app.TeamInputRow{}, false, nil
	}
	if err != nil {
		return app.TeamInputRow{}, false, mapError(err, "reading a team input")
	}
	return app.TeamInputRow{
		MessageID: pg.IDOf(row.MessageID), MemberID: pg.IDOf(row.MemberID), SourceMessageID: pg.IDOf(row.SourceMessageID),
		SourceMemberID: pg.IDOf(row.SourceMemberID), AuthorityID: pg.IDOf(row.AuthorityID), Source: row.Source, CreatedAt: pg.TimeOf(row.CreatedAt),
	}, true, nil
}

// TeamInputDelivered implements app.TeamRepository.
func (r *Teams) TeamInputDelivered(ctx context.Context, sourceMessageID, memberID ids.ID) (bool, error) {
	ok, err := r.read(ctx).TeamInputDelivered(ctx, sqlcgen.TeamInputDeliveredParams{SourceMessageID: pg.UUID(sourceMessageID), MemberID: pg.UUID(memberID)})
	return ok, mapError(err, "reading whether a source reached a member")
}

// InsertTeamMirror implements app.TeamRepository.
func (r *Teams) InsertTeamMirror(ctx context.Context, sourceMessageID, mirrorMessageID, memberID ids.ID, at time.Time) (bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return false, err
	}
	n, err := q.InsertTeamMirror(ctx, sqlcgen.InsertTeamMirrorParams{
		SourceMessageID: pg.UUID(sourceMessageID), MirrorMessageID: pg.UUID(mirrorMessageID), MemberID: pg.NullableUUID(memberID), CreatedAt: ts(at),
	})
	return n > 0, mapError(err, "recording a team mirror")
}

// TeamMirrored implements app.TeamRepository.
func (r *Teams) TeamMirrored(ctx context.Context, sourceMessageID ids.ID) (bool, error) {
	_, err := r.read(ctx).GetTeamMirror(ctx, pg.UUID(sourceMessageID))
	if errors.Is(err, pgx.ErrNoRows) {
		return false, nil
	}
	return err == nil, mapError(err, "reading a team mirror")
}

// TeamHistory implements app.TeamRepository.
func (r *Teams) TeamHistory(ctx context.Context, threadID ids.ID, beforeSeq int64, maxRows int) ([]app.TeamHistoryRow, error) {
	rows, err := r.read(ctx).TeamHistory(ctx, sqlcgen.TeamHistoryParams{ThreadID: pg.UUID(threadID), BeforeSeq: beforeSeq, MaxRows: count32(maxRows)})
	if err != nil {
		return nil, mapError(err, "reading the history of a team channel")
	}
	out := make([]app.TeamHistoryRow, len(rows))
	for i, row := range rows {
		out[i] = app.TeamHistoryRow{
			MessageID: pg.IDOf(row.ID), AuthorID: pg.IDOf(row.AuthorPrincipalID), MirrorMemberID: pg.IDOf(row.MirrorMemberID), Origin: row.Origin,
			Version: row.Version, Seq: row.ThreadSeq, Edited: row.Edited, Mirror: row.Mirror,
		}
	}
	return out, nil
}

// count32 converts a count of the brake to its integer column: the configured limits keep it far
// below the bound, which only guards the conversion.
func count32(n int) int32 {
	switch {
	case n < 0:
		return 0
	case n > maxInt32:
		return maxInt32
	}
	return int32(n) // #nosec G115 -- bounded to [0, maxInt32] above
}

// oneTeam converts a single team result; no row is not found.
func oneTeam(row sqlcgen.TeamChannel, err error, what string) (app.TeamRow, bool, error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return app.TeamRow{}, false, nil
	}
	if err != nil {
		return app.TeamRow{}, false, mapError(err, what)
	}
	return toTeam(row), true, nil
}

// toTeam converts a team_channels row.
func toTeam(row sqlcgen.TeamChannel) app.TeamRow {
	return app.TeamRow{
		ChannelID: pg.IDOf(row.ChannelID), SponsorID: pg.IDOf(row.SponsorID),
		Brake: wake.TeamBrake{
			MemberTurns: int(row.MemberTurns), From: pg.IDOf(row.PingpongFrom), To: pg.IDOf(row.PingpongTo), PingpongCount: int(row.PingpongCount),
			PauseReason: textOf(row.PauseReason),
		},
		CreatedAt: pg.TimeOf(row.CreatedAt), Version: row.Version,
	}
}

// textOf converts a nullable text column; NULL becomes "".
func textOf(t pgtype.Text) string {
	if !t.Valid {
		return ""
	}
	return t.String
}

// toTeamMember converts a team_members row.
func toTeamMember(row sqlcgen.TeamMember) app.TeamMemberRow {
	return app.TeamMemberRow{
		ID: pg.IDOf(row.ID), ChannelID: pg.IDOf(row.ChannelID), AgentID: pg.IDOf(row.AgentID), HomeChannelID: pg.IDOf(row.HomeChannelID),
		WorkThreadID: pg.IDOf(row.WorkThreadID), CreatedBy: pg.IDOf(row.CreatedBy), Handle: row.Handle, CreatedAt: pg.TimeOf(row.CreatedAt),
	}
}
