// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"log/slog"
	"reflect"
	"strings"
	"testing"

	agentsrecords "github.com/OWNER/bothy/services/server/internal/agents/app/records"
	auditapp "github.com/OWNER/bothy/services/server/internal/audit/app"
	authzapp "github.com/OWNER/bothy/services/server/internal/authz/app"
	chatapp "github.com/OWNER/bothy/services/server/internal/chat/app"
	instancepg "github.com/OWNER/bothy/services/server/internal/instance/adapters/postgres"
	instanceapp "github.com/OWNER/bothy/services/server/internal/instance/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	messagingapp "github.com/OWNER/bothy/services/server/internal/messaging/app"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/runstest"
	syncapp "github.com/OWNER/bothy/services/server/internal/sync/app"
)

// fullRunsDeps are the collaborators of the runs module as the start passes them, as typed nil
// values of the real modules (NewRuns only builds, it calls none) and the fakes of runstest for the
// parts a world may leave out.
func fullRunsDeps() RunsDeps {
	return RunsDeps{
		Events: (*syncapp.Appender)(nil), Messages: (*messagingapp.Service)(nil), Threads: (*chatapp.Service)(nil),
		Channels: (*chatapp.Service)(nil), Agents: (*agentsrecords.Facts)(nil), Versions: instanceapp.NewVersions(instancepg.NewRepository(nil)),
		Audit: (*auditapp.Recorder)(nil), Files: runstest.NoFiles{}, Transcripts: runstest.VoiceOff{}, Sessions: runstest.NoSessions{},
		Costs: runstest.NoCosts{},
	}
}

// TestNewRuns_RefusesEveryMissingCollaborator: the start builds the runs module only with every
// collaborator it does not create itself; each one left nil fails the build (V3-RUNS-STRUCTURE), so a
// miswiring is a start error and never an internal_error at the first request.
func TestNewRuns_RefusesEveryMissingCollaborator(t *testing.T) {
	t.Parallel()
	cfg, err := RunsConfig(loadValues(t))
	if err != nil {
		t.Fatal(err)
	}
	az := (*authzapp.Authorizer)(nil)
	log := slog.New(slog.DiscardHandler)
	if _, err := NewRuns(cfg, nil, nil, az, fullRunsDeps(), clock.System(), log); err == nil {
		// The unit of work is a core collaborator of runs as well.
		t.Fatal("NewRuns without a unit of work: no error")
	}
	uow := (*pg.UnitOfWork)(nil)
	if _, err := NewRuns(cfg, nil, uow, az, fullRunsDeps(), clock.System(), log); err != nil {
		t.Fatalf("NewRuns with every collaborator: %v", err)
	}
	for _, name := range []string{"Events", "Messages", "Threads", "Channels", "Agents", "Versions", "Audit", "Files", "Transcripts",
		"Sessions", "Costs"} {
		d := fullRunsDeps()
		f := reflect.ValueOf(&d).Elem().FieldByName(name)
		f.Set(reflect.Zero(f.Type()))
		if _, err := NewRuns(cfg, nil, uow, az, d, clock.System(), log); err == nil {
			t.Errorf("NewRuns without %s: no error", name)
		}
	}
}

// TestCheckRunsBound_NamesEveryMissingBinding: the start refuses to finish while a part of runs
// that a later step binds is missing and names each; the autocompletion counts only where the
// process serves the gateway. TestServeRolesStartReadyAndStop holds the real start of every role,
// where every part is bound.
func TestCheckRunsBound_NamesEveryMissingBinding(t *testing.T) {
	t.Parallel()
	cfg, err := RunsConfig(loadValues(t))
	if err != nil {
		t.Fatal(err)
	}
	rn, err := NewRuns(cfg, nil, (*pg.UnitOfWork)(nil), (*authzapp.Authorizer)(nil), fullRunsDeps(), clock.System(), slog.New(slog.DiscardHandler))
	if err != nil {
		t.Fatal(err)
	}
	err = (&server{runsState: runsState{runs: rn}}).checkRunsBound(t.Context())
	want := "tokens, commands, apps, publisher, wakes, teams, computer"
	if err == nil || !strings.HasSuffix(err.Error(), want) {
		t.Fatalf("checkRunsBound = %v, want the missing %s", err, want)
	}
	if err := (&server{}).checkRunsBound(t.Context()); err == nil {
		t.Fatal("checkRunsBound without the runs module: no error")
	}
}
