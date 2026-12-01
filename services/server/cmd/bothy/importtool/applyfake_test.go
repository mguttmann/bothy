// SPDX-License-Identifier: Apache-2.0

package importtool

import (
	"encoding/json"
	"errors"
	"net/http"
	"reflect"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/cmd/bothy/importtool/discord/discordtest"
)

// TestApplyAgainstFake drives an --apply run against the fake server: structure first, every
// thread in Discord order, the cursor at the last message, the lease released, and a second run
// adds no message.
func TestApplyAgainstFake(t *testing.T) {
	e := newTestEnv(t, discordtest.BasicFixture(t))
	src := e.startSource(fixtureMapping)
	mapFile := e.writeMap(fixtureMapping)
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply"); code != ExitOK {
		t.Fatalf("exit %d: %s", code, e.stderr.String())
	}
	keys := map[string]int{}
	for _, it := range e.bothy.Items(src) {
		keys[it.OriginKey]++
	}
	for _, k := range []string{"space:" + fxProjects, "space:" + fxCommunity, "channel:" + fxGeneral, "channel:" + fxSupport,
		"thread:" + fxThread, "user:13000011"} {
		if keys[k] != 1 {
			t.Errorf("item %s = %d, want 1", k, keys[k])
		}
	}
	main := e.bothy.ThreadMessages(src, "channel:"+fxGeneral)
	if len(main) == 0 || !slices.IsSortedFunc(main, func(a, b string) int {
		return compareIDs(strings.TrimPrefix(a, keyMessage), strings.TrimPrefix(b, keyMessage))
	}) {
		t.Errorf("main thread messages %v are not in Discord order", main)
	}
	cur := e.bothy.SourceCursor(src)
	if _, held := cur["run"]; held {
		t.Errorf("the lease is still held after the run: %v", cur)
	}
	if ch, _ := cur["channels"].(map[string]any); ch[fxGeneral] != "13001012" {
		t.Errorf("cursor of general = %v, want the last message", ch[fxGeneral])
	}
	if tool, _ := e.bothy.SourceStats(src)["tool"].(map[string]any); tool["messages_taken"] == nil {
		t.Errorf("stats.tool = %v, want the counters", tool)
	}
	n := len(e.bothy.Items(src))
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply"); code != ExitOK {
		t.Fatalf("second run exit %d: %s", code, e.stderr.String())
	}
	if m := len(e.bothy.Items(src)); m != n {
		t.Errorf("the second run added %d items", m-n)
	}
	if got := e.bothy.ThreadMessages(src, "channel:"+fxGeneral); !slices.Equal(got, main) {
		t.Errorf("second run changed the main thread: %v", got)
	}
}

// TestApplyNeedsRunningSource (brief design note 3): without a source, with a paused source and
// with a mapping that differs from the stored one, --apply ends with exit 2 before any write.
func TestApplyNeedsRunningSource(t *testing.T) {
	for _, tc := range []struct {
		name, state, stored, want string
	}{
		{"no source", "", "", "create and start it in the web console"},
		{"paused", "paused", fixtureMapping, "start the source in the web console"},
		{"differs", "running", strings.Replace(fixtureMapping, `name: "news"`, `name: "updates"`, 1), "/channels/1/target/create/name"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			e := newTestEnv(t, discordtest.BasicFixture(t))
			if tc.state != "" {
				id := e.startSource(tc.stored)
				e.bothy.SetState(id, tc.state)
			}
			base := e.bothy.Writes()
			if code := e.run("--guild", fxGuild, "--map", e.writeMap(fixtureMapping), "--apply"); code != ExitUsage {
				t.Fatalf("exit %d, want 2: %s", code, e.stderr.String())
			}
			if !strings.Contains(e.stderr.String(), tc.want) {
				t.Errorf("stderr %q does not name %q", e.stderr.String(), tc.want)
			}
			if w := e.bothy.Writes() - base; w != 0 {
				t.Errorf("writes = %d, want 0", w)
			}
		})
	}
}

// TestApplyLeaseHeld (22 7.4): a fresh lease of another run ends --apply with exit 3 before any
// batch; --takeover runs.
func TestApplyLeaseHeld(t *testing.T) {
	e := newTestEnv(t, discordtest.BasicFixture(t))
	src := e.startSource(fixtureMapping)
	mapFile := e.writeMap(fixtureMapping)
	second := -1
	e.hook = func(n int) error {
		if n == 1 {
			e.hook = nil
			second = Main(t.Context(), []string{"--guild", fxGuild, "--map", mapFile, "--apply"}, e.env())
			return errors.New("stop after the first batch")
		}
		return nil
	}
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply"); code != ExitAborted {
		t.Fatalf("first run exit %d, want 1: %s", code, e.stderr.String())
	}
	if second != ExitLease {
		t.Errorf("second run during the lease exit %d, want 3", second)
	}
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply", "--takeover"); code != ExitOK {
		t.Fatalf("takeover exit %d: %s", code, e.stderr.String())
	}
	if _, held := e.bothy.SourceCursor(src)["run"]; held {
		t.Error("the lease is still held after the takeover run")
	}
}

// TestApplyForeignCursorVersionExit2 (srv-import-16, 22 7.3): a stored cursor of another version
// ends --apply with exit 2 before any write; the stored cursor with its positions stays, where
// the tool once took it for empty and replaced it at the first write.
func TestApplyForeignCursorVersionExit2(t *testing.T) {
	e := newTestEnv(t, discordtest.BasicFixture(t))
	src := e.startSource(fixtureMapping)
	mapFile := e.writeMap(fixtureMapping)
	foreign := map[string]any{"version": float64(2), "positions": map[string]any{fxGeneral: "13001005"}}
	e.bothy.SetCursor(src, foreign)
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply"); code != ExitUsage {
		t.Fatalf("exit %d, want 2: %s", code, e.stderr.String())
	}
	if !strings.Contains(e.stderr.String(), "has version 2") {
		t.Errorf("stderr does not name the version:\n%s", e.stderr.String())
	}
	if got := e.bothy.SourceCursor(src); !reflect.DeepEqual(got, foreign) {
		t.Errorf("cursor = %v, want the foreign cursor unchanged", got)
	}
	if n := len(e.bothy.Items(src)); n != 0 {
		t.Errorf("%d items written, want none", n)
	}
}

// TestReplyAcrossChannelsReadAgain (srv-import-12): the walker keeps what replies need per
// channel, so a reply in random to a message of general, walked before, reads that message once
// again around its ID and still gets the quote line with its author and text.
func TestReplyAcrossChannelsReadAgain(t *testing.T) {
	e := newTestEnv(t, discordtest.BasicFixture(t))
	const replyID, targetID = "13009201", "13001012"
	raw, err := json.Marshal(map[string]any{"id": replyID, "channel_id": fxRandom, "type": 19, "content": "Agreed.",
		"timestamp": e.clk.Now().UTC().Format(time.RFC3339Nano), "pinned": false, "mentions": []any{},
		"author":            map[string]any{"id": "13000011", "username": "alex", "global_name": "Alex", "bot": false},
		"message_reference": map[string]any{"type": 0, "message_id": targetID, "channel_id": fxGeneral, "guild_id": fxGuild}})
	if err != nil {
		t.Fatal(err)
	}
	e.discord.AddMessage(fxRandom, raw)
	src := e.startSource(fixtureMapping)
	mapFile := e.writeMap(fixtureMapping)
	if code := e.run("--guild", fxGuild, "--map", mapFile, "--apply"); code != ExitOK {
		t.Fatalf("exit %d: %s", code, e.stderr.String())
	}
	content, _ := e.bothy.MessageData(src, keyMessage+replyID)["content_md"].(string)
	if !strings.HasPrefix(content, "> @Robin: See you on Monday.") {
		t.Errorf("content = %q, want the quote line of the message in general", content)
	}
	reads := 0
	for _, r := range e.discord.Requests() {
		if r.Method == http.MethodGet && strings.HasSuffix(r.Path, "/channels/"+fxGeneral+"/messages") && strings.Contains(r.Query, "around="+targetID) {
			reads++
		}
	}
	if reads != 1 {
		t.Errorf("%d reads around the message in general, want 1 (the walker no longer knows it)", reads)
	}
}
