// SPDX-License-Identifier: Apache-2.0

package components_test

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"errors"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/components"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/field"
)

// cardNow is the request time of every card test.
var cardNow = time.Date(2026, 10, 21, 9, 30, 0, 0, time.UTC)

// cardLimits stand for the configuration keys; the tests only need small values.
var cardLimits = components.CardLimits{MaxPerMessage: 3, CustomIDMaxChars: 12, FormMaxFields: 2, DefaultTTL: 24 * time.Hour}

const (
	okButton = `{"label":"Allow once","value":"once"}`
	okSelect = `{"options":[{"label":"Small","value":"s"},{"label":"Large","value":"l"}]}`
	okForm   = `{"title":"Contact","fields":[{"name":"note","label":"Note","type":"text"}]}`
)

// comp builds a component input with the given custom_id, type and definition.
func comp(customID, typ, def string) components.ComponentInput {
	return components.ComponentInput{CustomID: customID, Type: typ, Definition: json.RawMessage(def)}
}

func boolRef(b bool) *bool { return &b }

func timeRef(t time.Time) *time.Time { return &t }

// fieldsOf returns the field errors of a validation_failed error and fails on any other error.
func fieldsOf(t *testing.T, err error) []errs.FieldError {
	t.Helper()
	e, ok := errs.As(err)
	if !ok || e.Code != errs.CodeValidationFailed {
		t.Fatalf("error = %v, want validation_failed", err)
	}
	for _, f := range e.Fields {
		if f.Detail == "" {
			t.Errorf("field error %s has no detail", f.Pointer)
		}
	}
	return e.Fields
}

// wantFinding checks that err carries exactly the one finding pointer/code.
func wantFinding(t *testing.T, err error, pointer, code string) {
	t.Helper()
	fs := fieldsOf(t, err)
	if len(fs) != 1 || fs[0].Pointer != pointer || fs[0].Code != code {
		t.Fatalf("findings = %+v, want one %s at %s", fs, code, pointer)
	}
}

func TestCheckCard(t *testing.T) {
	past := cardNow.Add(-time.Minute)
	cases := []struct {
		name    string
		in      []components.ComponentInput
		pointer string
		code    string
	}{
		{"unknown definition key", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"go","author":"Sam"}`)}, "/components/0/definition", field.Invalid},
		{"unknown key in an option", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a","color":"red"}]}`)}, "/components/0/definition/options/0", field.Invalid},
		{"missing label", []components.ComponentInput{comp("a", "button", `{"value":"go"}`)}, "/components/0/definition/label", field.Required},
		{"empty label", []components.ComponentInput{comp("a", "button", `{"label":"","value":"go"}`)}, "/components/0/definition/label", field.Required},
		{"missing value", []components.ComponentInput{comp("a", "button", `{"label":"Go"}`)}, "/components/0/definition/value", field.Required},
		{"label of the wrong type", []components.ComponentInput{comp("a", "button", `{"label":7,"value":"go"}`)}, "/components/0/definition/label", field.Invalid},
		{"label null", []components.ComponentInput{comp("a", "button", `{"label":null,"value":"go"}`)}, "/components/0/definition/label", field.Invalid},
		{"style outside the roles", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"go","style":"#ff0000"}`)}, "/components/0/definition/style", field.Invalid},
		{"icon not a glyph name", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"go","icon":"warning"}`)}, "/components/0/definition/icon", field.Invalid},
		{"emoji icon", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"go","icon":"🚀"}`)}, "/components/0/definition/icon", field.Invalid},
		{"free icon name", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"go","icon":"rocket"}`)}, "/components/0/definition/icon", field.Invalid},
		{"definition not an object", []components.ComponentInput{comp("a", "button", `["Go"]`)}, "/components/0/definition", field.Invalid},
		{"definition with a duplicate key", []components.ComponentInput{comp("a", "button", `{"label":"Go","label":"Stop","value":"go"}`)}, "/components/0/definition", field.Invalid},
		{"definition missing", []components.ComponentInput{comp("a", "button", ``)}, "/components/0/definition", field.Required},
		{"definition null", []components.ComponentInput{comp("a", "button", `null`)}, "/components/0/definition", field.Required},
		{"duplicate option value", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"x"},{"label":"B","value":"x"}]}`)}, "/components/0/definition/options/1/value", field.Invalid},
		{"options missing", []components.ComponentInput{comp("a", "select", `{"placeholder":"Pick one"}`)}, "/components/0/definition/options", field.Required},
		{"options empty", []components.ComponentInput{comp("a", "select", `{"options":[]}`)}, "/components/0/definition/options", field.Required},
		{"option label missing", []components.ComponentInput{comp("a", "select", `{"options":[{"value":"x"}]}`)}, "/components/0/definition/options/0/label", field.Required},
		{"min_values above max_values", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"},{"label":"B","value":"b"},{"label":"C","value":"c"}],"min_values":3,"max_values":2}`)}, "/components/0/definition/min_values", field.Invalid},
		{"min_values negative", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"}],"min_values":-1}`)}, "/components/0/definition/min_values", field.Invalid},
		{"max_values zero", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"}],"min_values":0,"max_values":0}`)}, "/components/0/definition/max_values", field.Invalid},
		{"max_values above the options", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"}],"max_values":2}`)}, "/components/0/definition/max_values", field.Invalid},
		{"max_values not an integer", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"}],"max_values":1.5}`)}, "/components/0/definition/max_values", field.Invalid},
		{"max_values as a string", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a"}],"max_values":"1"}`)}, "/components/0/definition/max_values", field.Invalid},
		{"more fields than component.form_max_fields", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"text"},{"name":"b","label":"B","type":"text"},{"name":"c","label":"C","type":"text"}]}`)}, "/components/0/definition/fields", field.LimitReached},
		{"fields missing", []components.ComponentInput{comp("a", "form", `{"title":"T"}`)}, "/components/0/definition/fields", field.Required},
		{"title missing", []components.ComponentInput{comp("a", "form", `{"fields":[{"name":"a","label":"A","type":"text"}]}`)}, "/components/0/definition/title", field.Required},
		{"field name with an upper case letter", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"Note","label":"A","type":"text"}]}`)}, "/components/0/definition/fields/0/name", field.Invalid},
		{"field name starting with a digit", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"1st","label":"A","type":"text"}]}`)}, "/components/0/definition/fields/0/name", field.Invalid},
		{"duplicate field name", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"text"},{"name":"a","label":"B","type":"number"}]}`)}, "/components/0/definition/fields/1/name", field.Invalid},
		{"field type unknown", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"date"}]}`)}, "/components/0/definition/fields/0/type", field.Invalid},
		{"field type missing", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A"}]}`)}, "/components/0/definition/fields/0/type", field.Required},
		{"field required not a boolean", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"text","required":"yes"}]}`)}, "/components/0/definition/fields/0/required", field.Invalid},
		{"max_length on a boolean", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"boolean","max_length":4}]}`)}, "/components/0/definition/fields/0/max_length", field.Invalid},
		{"max_length zero", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"text","max_length":0}]}`)}, "/components/0/definition/fields/0/max_length", field.Invalid},
		{"choices missing on a choice", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"choice"}]}`)}, "/components/0/definition/fields/0/choices", field.Required},
		{"choices empty on a choice", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"choice","choices":[]}]}`)}, "/components/0/definition/fields/0/choices", field.Required},
		{"choices on a text", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"text","choices":["x"]}]}`)}, "/components/0/definition/fields/0/choices", field.Invalid},
		{"duplicate choice", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"choice","choices":["x","x"]}]}`)}, "/components/0/definition/fields/0/choices/1", field.Invalid},
		{"choice not a string", []components.ComponentInput{comp("a", "form", `{"title":"T","fields":[{"name":"a","label":"A","type":"choice","choices":["x",2]}]}`)}, "/components/0/definition/fields/0/choices/1", field.Invalid},
		{"more components than component.max_per_message", []components.ComponentInput{comp("a", "button", okButton), comp("b", "button", okButton), comp("c", "button", okButton), comp("d", "button", okButton)}, "/components", field.LimitReached},
		{"empty card", nil, "/components", field.Required},
		{"custom_id longer than component.custom_id_max_chars", []components.ComponentInput{comp("abcdefghijklm", "button", okButton)}, "/components/0/custom_id", field.TooLong},
		{"custom_id empty", []components.ComponentInput{comp("", "button", okButton)}, "/components/0/custom_id", field.Required},
		{"custom_id with a control character", []components.ComponentInput{comp("a\tb", "button", okButton)}, "/components/0/custom_id", field.Invalid},
		{"duplicate custom_id", []components.ComponentInput{comp("a", "button", okButton), comp("a", "button", okButton)}, "/components/1/custom_id", field.Invalid},
		{"bidi character in a label", []components.ComponentInput{comp("a", "button", `{"label":"Allow \u202eonce","value":"once"}`)}, "/components/0/definition/label", field.Invalid},
		{"bidi character in an option description", []components.ComponentInput{comp("a", "select", `{"options":[{"label":"A","value":"a","description":"x\u2066y"}]}`)}, "/components/0/definition/options/0/description", field.Invalid},
		{"line break in a value", []components.ComponentInput{comp("a", "button", `{"label":"Go","value":"a\nb"}`)}, "/components/0/definition/value", field.Invalid},
		{"type outside the three", []components.ComponentInput{comp("a", "slider", `{"anything":true}`)}, "/components/0/type", field.Invalid},
		{"type missing", []components.ComponentInput{comp("a", "", okButton)}, "/components/0/type", field.Required},
		{"required_capability terminal", []components.ComponentInput{{CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), RequiredCapability: "terminal"}}, "/components/0/required_capability", field.Invalid},
		{"restricted_to unknown", []components.ComponentInput{{CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), RestrictedTo: "everyone"}}, "/components/0/restricted_to", field.Invalid},
		{"expires_at in the past", []components.ComponentInput{{CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), ExpiresAt: &past}}, "/components/0/expires_at", field.Invalid},
		{"expires_at equal to the request time", []components.ComponentInput{{CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), ExpiresAt: timeRef(cardNow)}}, "/components/0/expires_at", field.Invalid},
		{"finding in the second component", []components.ComponentInput{comp("a", "button", okButton), comp("b", "button", `{"label":"Go"}`)}, "/components/1/definition/value", field.Required},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, canonical, err := components.CheckCard(tc.in, cardNow, cardLimits)
			if got != nil || canonical != nil {
				t.Errorf("CheckCard returned components or bytes with an error")
			}
			wantFinding(t, err, tc.pointer, tc.code)
		})
	}
}

func TestCheckCard_AllFindings(t *testing.T) {
	in := []components.ComponentInput{
		comp("", "button", `{"label":"Go"}`),
		{CustomID: "b", Type: "select", Definition: json.RawMessage(`{"options":[]}`), RequiredCapability: "terminal"},
	}
	_, _, err := components.CheckCard(in, cardNow, cardLimits)
	got := fieldsOf(t, err)
	want := []errs.FieldError{
		{Pointer: "/components/0/custom_id", Code: field.Required},
		{Pointer: "/components/0/definition/value", Code: field.Required},
		{Pointer: "/components/1/definition/options", Code: field.Required},
		{Pointer: "/components/1/required_capability", Code: field.Invalid},
	}
	if len(got) != len(want) {
		t.Fatalf("findings = %+v, want %+v", got, want)
	}
	for i := range want {
		if got[i].Pointer != want[i].Pointer || got[i].Code != want[i].Code {
			t.Errorf("finding %d = %+v, want %+v", i, got[i], want[i])
		}
	}
}

func TestCheckCard_DetailNamesNoText(t *testing.T) {
	secret := "Robin\u202eexample.com"
	in := []components.ComponentInput{comp(secret, "button", `{"label":"`+secret+`","value":"`+secret+`","icon":"`+secret+`","style":"`+secret+`"}`)}
	_, _, err := components.CheckCard(in, cardNow, cardLimits)
	e, _ := errs.As(err)
	if e == nil || len(e.Fields) < 4 {
		t.Fatalf("error = %v, want several findings", err)
	}
	for _, f := range e.Fields {
		if strings.Contains(f.Detail, "Robin") || strings.Contains(f.Detail, "example.com") {
			t.Errorf("detail at %s repeats the text: %q", f.Pointer, f.Detail)
		}
	}
	if strings.Contains(e.Detail, "Robin") {
		t.Errorf("detail repeats the text: %q", e.Detail)
	}
}

func TestCheckCard_DefaultsAndPositions(t *testing.T) {
	later := cardNow.Add(2 * time.Hour)
	in := []components.ComponentInput{
		comp("approve", "button", ` { "value" : "once", "label" : "Allow once" } `),
		{CustomID: "always", Type: "button", Definition: json.RawMessage(`{"label":"Always allow","value":"always"}`), RequiredCapability: components.CapabilityApproveActions},
		{CustomID: "pick", Type: "select", Definition: json.RawMessage(`{"placeholder":"","options":[{"label":"A","value":"a","description":"First"}]}`), SingleUse: boolRef(false), RequiredCapability: "upload", RestrictedTo: components.RestrictOwner, ExpiresAt: &later},
	}
	got, canonical, err := components.CheckCard(in, cardNow, cardLimits)
	if err != nil {
		t.Fatalf("CheckCard: %v", err)
	}
	if len(canonical) == 0 || len(got) != 3 {
		t.Fatalf("got %d components and %d bytes", len(got), len(canonical))
	}
	ttl := cardNow.Add(cardLimits.DefaultTTL)
	want := []components.CheckedComponent{
		{CustomID: "approve", Type: "button", Definition: json.RawMessage(`{"label":"Allow once","style":"secondary","value":"once"}`), Position: 1, SingleUse: true, RestrictedTo: components.RestrictAny, ExpiresAt: ttl},
		{CustomID: "always", Type: "button", Definition: json.RawMessage(`{"label":"Always allow","style":"secondary","value":"always"}`), Position: 2, SingleUse: true, RequiredCapability: components.CapabilityApproveActions, RestrictedTo: components.RestrictRunStarter, ExpiresAt: ttl},
		{CustomID: "pick", Type: "select", Definition: json.RawMessage(`{"options":[{"label":"A","value":"a","description":"First"}],"min_values":1,"max_values":1}`), Position: 3, SingleUse: false, RequiredCapability: "upload", RestrictedTo: components.RestrictOwner, ExpiresAt: later},
	}
	for i := range want {
		g, w := got[i], want[i]
		if g.CustomID != w.CustomID || g.Type != w.Type || g.Position != w.Position || g.SingleUse != w.SingleUse ||
			g.RequiredCapability != w.RequiredCapability || g.RestrictedTo != w.RestrictedTo || !g.ExpiresAt.Equal(w.ExpiresAt) {
			t.Errorf("component %d = %+v, want %+v", i, g, w)
		}
		if string(g.Definition) != string(w.Definition) {
			t.Errorf("component %d definition = %s, want %s", i, g.Definition, w.Definition)
		}
	}
}

func TestCheckCard_FormDefaults(t *testing.T) {
	in := []components.ComponentInput{comp("f", "form", `{"fields":[{"type":"choice","choices":["Red","Blue"],"label":"Colour","name":"colour"},{"name":"note","label":"Note","type":"textarea","required":true,"max_length":200}],"title":"Order","submit_label":"Send"}`)}
	got, _, err := components.CheckCard(in, cardNow, cardLimits)
	if err != nil {
		t.Fatalf("CheckCard: %v", err)
	}
	want := `{"title":"Order","submit_label":"Send","fields":[{"name":"colour","label":"Colour","type":"choice","required":false,"choices":["Red","Blue"]},{"name":"note","label":"Note","type":"textarea","required":true,"max_length":200}]}`
	if string(got[0].Definition) != want {
		t.Fatalf("definition = %s, want %s", got[0].Definition, want)
	}
}

func TestCheckCard_ButtonWithIcon(t *testing.T) {
	in := []components.ComponentInput{comp("w", "button", `{"label":"Careful","value":"go","style":"danger","icon":"state.warning"}`)}
	got, _, err := components.CheckCard(in, cardNow, cardLimits)
	if err != nil {
		t.Fatalf("CheckCard: %v", err)
	}
	if want := `{"label":"Careful","style":"danger","icon":"state.warning","value":"go"}`; string(got[0].Definition) != want {
		t.Fatalf("definition = %s, want %s", got[0].Definition, want)
	}
}

func TestCheckCard_CustomIDCountsCodePoints(t *testing.T) {
	// Exactly component.custom_id_max_chars code points but more bytes: accepted.
	id := strings.Repeat("ü", cardLimits.CustomIDMaxChars)
	if _, _, err := components.CheckCard([]components.ComponentInput{comp(id, "button", okButton)}, cardNow, cardLimits); err != nil {
		t.Fatalf("CheckCard: %v", err)
	}
}

func TestCheckCard_InvalidLimits(t *testing.T) {
	for _, lim := range []components.CardLimits{
		{CustomIDMaxChars: 1, FormMaxFields: 1, DefaultTTL: time.Hour},
		{MaxPerMessage: 1, FormMaxFields: 1, DefaultTTL: time.Hour},
		{MaxPerMessage: 1, CustomIDMaxChars: 1, DefaultTTL: time.Hour},
		{MaxPerMessage: 1, CustomIDMaxChars: 1, FormMaxFields: 1},
	} {
		_, _, err := components.CheckCard([]components.ComponentInput{comp("a", "button", okButton)}, cardNow, lim)
		if errs.KindOf(err) != errs.KindInternal {
			t.Errorf("limits %+v: error = %v, want internal", lim, err)
		}
	}
}

func canonicalOf(t *testing.T, in ...components.ComponentInput) []byte {
	t.Helper()
	_, b, err := components.CheckCard(in, cardNow, cardLimits)
	if err != nil {
		t.Fatalf("CheckCard: %v", err)
	}
	return b
}

func TestCanonicalCard(t *testing.T) {
	later := time.Date(2026, 10, 22, 8, 0, 0, 123456789, time.FixedZone("CEST", 2*60*60))
	base := func() []components.ComponentInput {
		return []components.ComponentInput{
			comp("approve", "button", `{"label":"Allow once","value":"once"}`),
			{CustomID: "pick", Type: "select", Definition: json.RawMessage(okSelect), SingleUse: boolRef(true), RequiredCapability: "upload", RestrictedTo: components.RestrictAny, ExpiresAt: &later},
			comp("form", "form", okForm),
		}
	}
	ref := canonicalOf(t, base()...)

	t.Run("key order and white space give the same bytes", func(t *testing.T) {
		in := base()
		in[0].Definition = json.RawMessage("{\n  \"value\": \"once\",\n  \"label\": \"Allow once\"\n}")
		in[1].Definition = json.RawMessage(`{ "options" : [ { "value":"s", "label":"Small" }, {"value":"l","label":"Large"} ] }`)
		in[2].Definition = json.RawMessage(`{"fields":[{"type":"text","label":"Note","name":"note"}],"title":"Contact"}`)
		if got := canonicalOf(t, in...); !bytes.Equal(got, ref) {
			t.Fatalf("canonical bytes differ")
		}
	})

	t.Run("the same instant in another zone gives the same bytes", func(t *testing.T) {
		in := base()
		utc := later.UTC()
		in[1].ExpiresAt = &utc
		if got := canonicalOf(t, in...); !bytes.Equal(got, ref) {
			t.Fatalf("canonical bytes differ")
		}
	})

	other := later.Add(time.Second)
	changes := map[string]func(in []components.ComponentInput){
		"custom_id": func(in []components.ComponentInput) { in[0].CustomID = "approve2" },
		"type":      func(in []components.ComponentInput) { in[2] = comp("form", "select", okSelect) },
		"label": func(in []components.ComponentInput) {
			in[0].Definition = json.RawMessage(`{"label":"Allow twice","value":"once"}`)
		},
		"value": func(in []components.ComponentInput) {
			in[0].Definition = json.RawMessage(`{"label":"Allow once","value":"deny"}`)
		},
		"option order": func(in []components.ComponentInput) {
			in[1].Definition = json.RawMessage(`{"options":[{"label":"Large","value":"l"},{"label":"Small","value":"s"}]}`)
		},
		"field label": func(in []components.ComponentInput) {
			in[2].Definition = json.RawMessage(`{"title":"Contact","fields":[{"name":"note","label":"Remark","type":"text"}]}`)
		},
		"single_use given":    func(in []components.ComponentInput) { in[0].SingleUse = boolRef(true) },
		"single_use false":    func(in []components.ComponentInput) { in[1].SingleUse = boolRef(false) },
		"required_capability": func(in []components.ComponentInput) { in[1].RequiredCapability = "export" },
		"restricted_to":       func(in []components.ComponentInput) { in[1].RestrictedTo = components.RestrictOwner },
		"expires_at":          func(in []components.ComponentInput) { in[1].ExpiresAt = &other },
		"expires_at absent":   func(in []components.ComponentInput) { in[1].ExpiresAt = nil },
		"component order":     func(in []components.ComponentInput) { in[0], in[2] = in[2], in[0] },
		"component removed":   func(in []components.ComponentInput) { copy(in[1:], in[2:]); in[2] = comp("x", "button", okButton) },
	}
	for name, change := range changes {
		t.Run("change of "+name+" gives different bytes", func(t *testing.T) {
			in := base()
			change(in)
			if got := canonicalOf(t, in...); bytes.Equal(got, ref) {
				t.Fatalf("canonical bytes did not change")
			}
		})
	}

	t.Run("defaults are not applied", func(t *testing.T) {
		pairs := [][2]components.ComponentInput{
			{comp("a", "button", okButton), comp("a", "button", `{"label":"Allow once","value":"once","style":"secondary"}`)},
			{comp("a", "select", okSelect), comp("a", "select", `{"options":[{"label":"Small","value":"s"},{"label":"Large","value":"l"}],"min_values":1,"max_values":1}`)},
			{comp("a", "form", okForm), comp("a", "form", `{"title":"Contact","fields":[{"name":"note","label":"Note","type":"text","required":false}]}`)},
			{comp("a", "button", okButton), {CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), SingleUse: boolRef(true)}},
			{comp("a", "button", okButton), {CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), RestrictedTo: components.RestrictAny}},
		}
		for i, p := range pairs {
			if bytes.Equal(canonicalOf(t, p[0]), canonicalOf(t, p[1])) {
				t.Errorf("pair %d: an explicit default gives the same bytes as its absence", i)
			}
		}
	})

	t.Run("the layout is length prefixed", func(t *testing.T) {
		got := canonicalOf(t, comp("a", "button", okButton))
		var want []byte
		for _, f := range []string{"a", "button", `{"label":"Allow once","value":"once"}`, "", "", "", ""} {
			want = binary.AppendUvarint(want, uint64(len(f)))
			want = append(want, f...)
		}
		if !bytes.Equal(got, want) {
			t.Fatalf("canonical = %q, want %q", got, want)
		}
		withAll := canonicalOf(t, components.ComponentInput{CustomID: "a", Type: "button", Definition: json.RawMessage(okButton), SingleUse: boolRef(false), RequiredCapability: "manage", RestrictedTo: components.RestrictOwner, ExpiresAt: &later})
		for _, part := range []string{"\x05false", "\x06manage", "\x05owner", "\x182026-10-22T06:00:00.123Z"} {
			if !bytes.Contains(withAll, []byte(part)) {
				t.Errorf("canonical %q lacks %q", withAll, part)
			}
		}
	})
}

func TestCheckDefinition(t *testing.T) {
	t.Run("normalizes and is idempotent", func(t *testing.T) {
		for typ, def := range map[string]string{"button": okButton, "select": okSelect, "form": okForm} {
			norm, err := components.CheckDefinition(typ, json.RawMessage(def), cardLimits)
			if err != nil {
				t.Fatalf("%s: %v", typ, err)
			}
			again, err := components.CheckDefinition(typ, norm, cardLimits)
			if err != nil || !bytes.Equal(again, norm) {
				t.Fatalf("%s: second pass = %s, %v; want %s", typ, again, err, norm)
			}
		}
	})
	t.Run("pointers below /definition", func(t *testing.T) {
		_, err := components.CheckDefinition("button", json.RawMessage(`{"label":"Go","value":"go","style":"pink"}`), cardLimits)
		wantFinding(t, err, "/definition/style", field.Invalid)
		_, err = components.CheckDefinition("form", json.RawMessage(`{"title":"T","fields":[{"name":"a","label":"A","type":"text"},{"name":"b","label":"B","type":"text"},{"name":"c","label":"C","type":"text"}]}`), cardLimits)
		wantFinding(t, err, "/definition/fields", field.LimitReached)
		_, err = components.CheckDefinition("select", nil, cardLimits)
		wantFinding(t, err, "/definition", field.Required)
		_, err = components.CheckDefinition("button", json.RawMessage(`{"label":"Go","value":"go","required_capability":"manage"}`), cardLimits)
		wantFinding(t, err, "/definition", field.Invalid)
	})
	t.Run("a type outside the three is internal", func(t *testing.T) {
		_, err := components.CheckDefinition("slider", json.RawMessage(okButton), cardLimits)
		if errs.KindOf(err) != errs.KindInternal {
			t.Fatalf("error = %v, want internal", err)
		}
	})
}

func TestSameDefinition(t *testing.T) {
	a := json.RawMessage(`{"label":"Go","style":"secondary","value":"go"}`)
	cases := []struct {
		b    string
		same bool
	}{
		{`{"value":"go","label":"Go","style":"secondary"}`, true},
		{" {\"label\" : \"Go\",\n \"style\":\"secondary\", \"value\":\"go\"} ", true},
		{`{"label":"Go","style":"primary","value":"go"}`, false},
		{`{"label":"Go","value":"go"}`, false},
		{`[]`, false},
		{`not json`, false},
	}
	for i, tc := range cases {
		if got := components.SameDefinition(a, json.RawMessage(tc.b)); got != tc.same {
			t.Errorf("case %d: SameDefinition = %v, want %v", i, got, tc.same)
		}
	}
	if !components.SameDefinition(json.RawMessage(`{"min_values":1}`), json.RawMessage(`{"min_values":1.0}`)) {
		t.Errorf("equal numbers in another notation are not the same")
	}
}

func TestCheckCard_ErrorIsValidationFailed(t *testing.T) {
	_, _, err := components.CheckCard(nil, cardNow, cardLimits)
	var e *errs.Error
	if !errors.As(err, &e) || e.Kind() != errs.KindBadRequest {
		t.Fatalf("error = %v, want a bad request", err)
	}
}

// manyFields builds a form definition with n text fields.
func manyFields(n int) string {
	var b strings.Builder
	b.WriteString(`{"title":"T","fields":[`)
	for i := range n {
		if i > 0 {
			b.WriteByte(',')
		}
		b.WriteString(`{"name":"f` + strconv.Itoa(i) + `","label":"L","type":"text"}`)
	}
	b.WriteString(`]}`)
	return b.String()
}

func TestCheckCard_FormAtTheLimit(t *testing.T) {
	if _, _, err := components.CheckCard([]components.ComponentInput{comp("f", "form", manyFields(cardLimits.FormMaxFields))}, cardNow, cardLimits); err != nil {
		t.Fatalf("CheckCard at the limit: %v", err)
	}
}
