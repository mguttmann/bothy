// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/chat/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// TestRepositoryBatchReads (audit srv-chat-14): SpacesByID and ChannelsByID read the known rows
// among the ids in one statement as Space and Channel do; ChannelsOperatedBy and ChannelPlaces
// filter in SQL exactly as the rule of the domain does over every channel (AllChannels): the
// effective operator follows inheritance, archived channels count for the operator, and the
// places leave out archived channels and the channels of an archived space.
func TestRepositoryBatchReads(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	ctx := context.Background()
	alex, _ := e.person(t)
	lotse, assistent := e.agent(t, "lotse"), e.agent(t, "assistent")
	sp := domain.NewSpace(ids.New(), "Support", "", "", "a0", alex)
	old := domain.NewSpace(ids.New(), "Old", "", "", "a1", alex)
	inherit := domain.NewChannel(ids.New(), sp.ID, domain.ChannelText, "inherit", "", "a0", alex, 20)
	own := domain.NewChannel(ids.New(), sp.ID, domain.ChannelText, "own", "", "a1", alex, 20)
	none := domain.NewChannel(ids.New(), sp.ID, domain.ChannelForum, "none", "", "a2", alex, 20)
	gone := domain.NewChannel(ids.New(), sp.ID, domain.ChannelText, "gone", "", "a3", alex, 20)
	inOld := domain.NewChannel(ids.New(), old.ID, domain.ChannelText, "in-old", "", "a0", alex, 20)
	if err := e.write(t, func(ctx context.Context) error {
		for _, s := range []domain.Space{sp, old} {
			if err := e.repo.InsertSpace(ctx, s); err != nil {
				return err
			}
		}
		for _, c := range []domain.Channel{inherit, own, none, gone, inOld} {
			if err := e.repo.InsertChannel(ctx, c); err != nil {
				return err
			}
		}
		return nil
	}); err != nil {
		t.Fatal(err)
	}
	sp.SetOperator(domain.OperatorAssignment{Mode: domain.OperatorAgent, AgentID: lotse})
	old.SetOperator(domain.OperatorAssignment{Mode: domain.OperatorAgent, AgentID: lotse})
	own.SetOperator(domain.OperatorAssignment{Mode: domain.OperatorAgent, AgentID: assistent})
	none.SetOperator(domain.OperatorAssignment{Mode: domain.OperatorNone})
	gone.Archive(t0)
	old.Archive(t0)
	if err := e.write(t, func(ctx context.Context) error {
		for _, s := range []domain.Space{sp, old} {
			if err := e.repo.SaveSpaceOperator(ctx, s); err != nil {
				return err
			}
		}
		if err := e.repo.ArchiveSpace(ctx, old); err != nil {
			return err
		}
		for _, c := range []domain.Channel{own, none} {
			if err := e.repo.SaveChannelOperator(ctx, c); err != nil {
				return err
			}
		}
		return e.repo.SaveChannel(ctx, gone)
	}); err != nil {
		t.Fatal(err)
	}

	spaces, err := e.repo.SpacesByID(ctx, []ids.ID{old.ID, ids.New(), sp.ID})
	if err != nil || len(spaces) != 2 {
		t.Fatalf("spaces %+v, %v", spaces, err)
	}
	for _, got := range spaces {
		want, _, err := e.repo.Space(ctx, got.ID)
		if err != nil || got != want {
			t.Errorf("space %+v, want %+v (%v)", got, want, err)
		}
	}
	rows, err := e.repo.ChannelsByID(ctx, []ids.ID{gone.ID, ids.New(), inherit.ID, inOld.ID})
	if err != nil || len(rows) != 3 {
		t.Fatalf("channels %+v, %v", rows, err)
	}
	for _, got := range rows {
		want, _, err := e.repo.Channel(ctx, got.Channel.ID)
		if err != nil || got != want {
			t.Errorf("channel %+v, want %+v (%v)", got, want, err)
		}
	}

	all, err := e.repo.AllChannels(ctx)
	if err != nil {
		t.Fatal(err)
	}
	for _, agent := range []ids.ID{lotse, assistent, ids.New()} {
		var want []ids.ID
		for _, c := range all {
			if c.Channel.Operator(c.SpaceDefaultOperatorID).EffectiveAgentID == agent {
				want = append(want, c.Channel.ID)
			}
		}
		got, err := e.repo.ChannelsOperatedBy(ctx, agent)
		if err != nil || !slices.Equal(got, want) {
			t.Errorf("operated by %v: %v, want %v (%v)", agent, got, want, err)
		}
	}
	if got, _ := e.repo.ChannelsOperatedBy(ctx, lotse); len(got) != 3 {
		t.Errorf("lotse operates %v, want inherit, gone and in-old", got)
	}
	var places []chat.ChannelPlace
	for _, c := range all {
		if c.Channel.Archived() || c.SpaceArchived {
			continue
		}
		places = append(places, chat.ChannelPlace{ChannelID: c.Channel.ID, SpaceID: c.Channel.SpaceID, OperatorID: c.Channel.Operator(c.SpaceDefaultOperatorID).EffectiveAgentID})
	}
	got, err := e.repo.ChannelPlaces(ctx)
	if err != nil || !slices.Equal(got, places) || len(got) != 3 {
		t.Errorf("places %+v, want %+v (%v)", got, places, err)
	}
}
