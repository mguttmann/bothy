// SPDX-License-Identifier: Apache-2.0

package importtool

import (
	"encoding/json"
	"reflect"
	"strings"
	"testing"

	"gopkg.in/yaml.v3"

	"github.com/OWNER/bothy/services/server/internal/importer/domain"
)

// parityLimits are name limits above every name of the parity examples: the tool leaves the name
// limits to the server, so they are not part of the comparison.
var parityLimits = domain.Limits{SpaceName: 100, ChannelName: 100}

// parityMapping is a mapping both parsers accept: validMapping with every Discord ID quoted, so
// the same document is valid JSON for the server once decoded.
var parityMapping = strings.Replace(validMapping, "discord_category: 202", `discord_category: "202"`, 1)

// serverParse sends the YAML text through the server's parser (domain.ParseMapping on the JSON
// of the same document) and returns the mapping and whether it found no problem.
func serverParse(t *testing.T, text string) (domain.Mapping, bool) {
	t.Helper()
	var doc any
	if err := yaml.Unmarshal([]byte(text), &doc); err != nil {
		return domain.Mapping{}, false
	}
	raw, err := json.Marshal(doc)
	if err != nil {
		t.Fatal(err)
	}
	var p domain.Problems
	m, _ := domain.ParseMapping(raw, parityLimits, &p)
	return m, p.Empty()
}

// TestMappingParityWithServer (srv-import-14): the tool's YAML parser and the server's JSON parser
// (internal/importer/domain) read the same examples alike: the normal form the tool computes is
// the JSON the server stores, ResolveUser gives the same target for every author kind, and
// each error example is refused by both.
func TestMappingParityWithServer(t *testing.T) {
	t.Parallel()
	examples := map[string]string{
		"every form": parityMapping,
		"minimal": `version: 1
guild_id: "100"
defaults: {unmapped_human: skip, unmapped_bot: placeholder, uncategorized_space: skip}
`,
		"skip humans, keep bots": strings.Replace(strings.Replace(parityMapping, "unmapped_human: placeholder", "unmapped_human: skip", 1),
			"unmapped_bot: skip", "unmapped_bot: placeholder", 1),
	}
	for name, text := range examples {
		tool, err := ParseMapping([]byte(text), testGuild)
		if err != nil {
			t.Fatalf("%s: the tool refuses: %v", name, err)
		}
		server, ok := serverParse(t, text)
		if !ok {
			t.Fatalf("%s: the server refuses", name)
		}
		stored, err := server.JSON()
		if err != nil {
			t.Fatal(err)
		}
		if want := decodeJSON(t, string(stored)); !reflect.DeepEqual(tool.Normalized(), want) {
			t.Errorf("%s: normal form\n tool   %#v\n server %#v", name, tool.Normalized(), want)
		}
		ids := []string{"999"}
		for _, u := range tool.Users {
			ids = append(ids, u.User)
		}
		for _, id := range ids {
			for _, kind := range []string{domain.DiscordUser, domain.DiscordBot, domain.DiscordWebhook} {
				got := tool.ResolveUser(id, kind)
				s := server.ResolveUser(id, domain.UserData{DiscordKind: kind})
				if want := (UserTarget{Skip: s.Skip, Kind: string(s.Kind), Handle: s.Handle}); got != want {
					t.Errorf("%s: ResolveUser(%s, %s) tool %+v, server %+v", name, id, kind, got, want)
				}
			}
		}
	}
	refused := map[string]string{
		"version 2":                     replaceParity(1, "version: 2"),
		"unknown top-level member":      replaceParity(1, "version: 1\ntoken: x"),
		"guild_id not digits":           strings.Replace(parityMapping, `guild_id: "100"`, `guild_id: "10a"`, 1),
		"defaults missing":              "version: 1\nguild_id: \"100\"\n",
		"unmapped_human value":          replaceParity(4, "  unmapped_human: drop"),
		"uncategorized names nothing":   replaceParity(6, `  uncategorized_space: "299"`),
		"category not digits":           replaceParity(10, `  - discord_category: "2x"`),
		"category duplicate":            replaceParity(10, `  - discord_category: "200"`),
		"target both forms":             replaceParity(9, `    target: {create: {name: a}, existing: "`+existingSpaceID+`"}`),
		"target unknown string":         replaceParity(9, "    target: keep"),
		"existing not a UUID":           replaceParity(11, `    target: {existing: "nope"}`),
		"name with a bidi control":      replaceParity(9, `    target: {create: {name: "Sup\u200Fport"}}`),
		"name with a control":           replaceParity(9, `    target: {create: {name: "a\u0007b"}}`),
		"create with an unknown":        replaceParity(16, "    target: {create: {name: tickets, topic: x}}"),
		"channel duplicate":             replaceParity(18, `  - discord_channel: "300"`),
		"planned_operator a user":       replaceParity(17, `    planned_operator: "user:alex"`),
		"lead neither discord nor ours": replaceParity(21, "    lead: both"),
		"channel target missing":        replaceParity(16, "    # none"),
		"user target group":             replaceParity(24, `    target: "group:x"`),
		"user duplicate":                replaceParity(25, `  - discord_user: "400"`),
		"user unknown member":           replaceParity(24, "    target: \"user:alex\"\n    note: x"),
	}
	for name, text := range refused {
		if _, err := ParseMapping([]byte(text), testGuild); err == nil {
			t.Errorf("%s: the tool accepts what the server refuses", name)
		}
		if _, ok := serverParse(t, text); ok {
			t.Errorf("%s: the server accepts what the tool refuses", name)
		}
	}
}

// replaceParity replaces line n (1 based) of parityMapping with text.
func replaceParity(n int, text string) string {
	lines := strings.Split(parityMapping, "\n")
	lines[n-1] = text
	return strings.Join(lines, "\n")
}
