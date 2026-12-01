// SPDX-License-Identifier: Apache-2.0

package patch_test

// Tests of the static patch checks (ParseOps, ParsePointer) and helpers shared by the patch
// tests: fixed UUIDv7 ids and field error comparison.

import (
	"encoding/json"
	"fmt"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// tid returns a fixed UUIDv7 for test number n, so tests name steps and messages without a
// generator; the ids sort by n.
func tid(n int) ids.ID {
	return ids.MustParse(fmt.Sprintf("01900000-0000-7000-8000-%012x", n))
}

// sid is tid as the canonical string.
func sid(n int) string { return tid(n).String() }

// rawOp builds a RawOp; value "" means the member value is absent.
func rawOp(op, path, value string) patch.RawOp {
	r := patch.RawOp{Op: op, Path: path}
	if value != "" {
		r.Value = json.RawMessage(value)
	}
	return r
}

// fe is a field error reduced to what the rules fix: pointer and code.
type fe struct{ ptr, code string }

// reduce maps field errors to fe and checks that each has a fixed, non-empty detail.
func reduce(t *testing.T, got []errs.FieldError) []fe {
	t.Helper()
	out := make([]fe, 0, len(got))
	for _, e := range got {
		if e.Detail == "" {
			t.Errorf("field error %s %s has no detail", e.Pointer, e.Code)
		}
		out = append(out, fe{e.Pointer, e.Code})
	}
	return out
}

// patchErrFields returns the field errors of an Apply error and checks its public code.
func patchErrFields(t *testing.T, err error) []fe {
	t.Helper()
	e, ok := errs.As(err)
	if !ok {
		t.Fatalf("error %v is not an *errs.Error", err)
	}
	if e.Code != errs.CodeValidationFailed {
		t.Fatalf("code = %s, want validation_failed", e.Code)
	}
	return reduce(t, e.Fields)
}

// TestPathTable covers every row and every operation of the path table of 09 5.3 and the paths the
// adapter must never patch.
func TestPathTable(t *testing.T) {
	t.Parallel()
	add, rep, rem := patch.OpAdd, patch.OpReplace, patch.OpRemove
	s, m := sid(1), sid(2)
	type row struct {
		path    string
		value   string
		target  patch.Target
		field   string
		id      ids.ID
		allowed []patch.OpKind
	}
	rows := []row{
		{"/status_line", `"Reading"`, patch.TargetStatusLine, "", ids.ID{}, []patch.OpKind{add, rep, rem}},
		{"/last_text_excerpt", `"Hello Alex"`, patch.TargetLastTextExcerpt, "", ids.ID{}, []patch.OpKind{add, rep}},
		{"/model", `"model-a"`, patch.TargetModel, "", ids.ID{}, []patch.OpKind{rep}},
		{"/metrics/last_api_retry", `{"attempt":2}`, patch.TargetLastAPIRetry, "", ids.ID{}, []patch.OpKind{add, rep, rem}},
		{"/cost", `{"amount_micros":1250000,"currency":"USD","is_estimate":true}`, patch.TargetCost, "", ids.ID{}, []patch.OpKind{rep}},
		{"/plan", `{"items":[{"id":"step-1","text":"Reproduce","status":"pending"}]}`, patch.TargetPlan, "", ids.ID{}, []patch.OpKind{add, rep, rem}},
		{"/steps/" + s, `{"kind":"tool_call","name":"read_file"}`, patch.TargetStep, "", tid(1), []patch.OpKind{add}},
		{"/steps/" + s + "/status", `"completed"`, patch.TargetStepMember, "status", tid(1), []patch.OpKind{rep}},
		{"/steps/" + s + "/title", `"Reading export.log"`, patch.TargetStepMember, "title", tid(1), []patch.OpKind{rep}},
		{"/steps/" + s + "/detail", `{"file":"export.log"}`, patch.TargetStepMember, "detail", tid(1), []patch.OpKind{rep}},
		{"/steps/" + s + "/finished_at", `"2026-10-21T10:00:00Z"`, patch.TargetStepMember, "finished_at", tid(1), []patch.OpKind{rep}},
		{"/followups/" + m + "/state", `"delivered"`, patch.TargetFollowupState, "", tid(2), []patch.OpKind{rep}},
		// Stage AR (09 5.8.6, AR-04): the idle flag of the last autonomous input.
		{"/metrics/autonomy_last", `{"input":"w1","idle":true}`, patch.TargetAutonomyLast, "", ids.ID{}, []patch.OpKind{add, rep}},
	}
	for _, f := range []string{"context_pct", "tokens_in", "tokens_out", "tokens_cache_read", "tokens_cache_write",
		"tokens_cache_write_1h", "subagents", "background_jobs", "api_retries"} {
		v := "5"
		if f == "context_pct" {
			v = "37.5"
		}
		rows = append(rows, row{"/metrics/" + f, v, patch.TargetMetric, f, ids.ID{}, []patch.OpKind{add, rep}})
	}
	lead := rawOp("replace", "/status_line", `"Starting"`)
	for _, r := range rows {
		for _, op := range []patch.OpKind{add, rep, rem} {
			name := string(op) + " " + r.path
			allowed := false
			for _, a := range r.allowed {
				allowed = allowed || a == op
			}
			ops, fieldErrs := patch.ParseOps([]patch.RawOp{lead, rawOp(string(op), r.path, r.value)})
			got := reduce(t, fieldErrs)
			if !allowed {
				want := []fe{{"/ops/1", "patch_path_forbidden"}}
				if !reflect.DeepEqual(got, want) {
					t.Errorf("%s: errors = %v, want %v", name, got, want)
				}
				continue
			}
			if len(got) != 0 {
				t.Errorf("%s: unexpected errors %v", name, got)
				continue
			}
			if len(ops) != 2 {
				t.Fatalf("%s: %d ops, want 2", name, len(ops))
			}
			o := ops[1]
			if o.Index != 1 || o.Kind != op || o.Path != r.path || o.Target != r.target || o.Field != r.field || o.ID != r.id {
				t.Errorf("%s: op = %+v", name, o)
			}
			if (op == rem) != (o.Value == nil) {
				t.Errorf("%s: value = %#v", name, o.Value)
			}
		}
	}

	forbidden := []string{
		"/state", "/version", "/billing_mode_expected", "/billing_mode_used", "/queued_at", "/started_at",
		"/finished_at", "/duration_ms", "/summary", "/id", "", "/", "/cost/currency", "/cost/amount_micros",
		"/plan/items", "/plan/items/0", "/metrics/unknown_field", "/metrics/last_api_retry/attempt",
		"/steps/" + s + "/ordinal", "/steps/" + s + "/kind", "/steps/" + s + "/name",
		"/steps/" + s + "/started_at", "/steps/" + s + "/parent_step_id", "/steps/" + s + "/id",
		"/steps", "/metrics", "/followups", "/followups/" + m, "/followups/" + m + "/message_id",
		"/steps/" + s + "/detail/x", "/followups/" + m + "/state/x", "/status_line/x", "/status_line/",
		"/plan/", "/STATUS_LINE",
	}
	for _, p := range forbidden {
		for _, op := range []patch.OpKind{add, rep, rem} {
			_, fieldErrs := patch.ParseOps([]patch.RawOp{lead, rawOp(string(op), p, `"x"`)})
			got := reduce(t, fieldErrs)
			want := []fe{{"/ops/1", "patch_path_forbidden"}}
			if !reflect.DeepEqual(got, want) {
				t.Errorf("%s %q: errors = %v, want %v", op, p, got, want)
			}
		}
	}
}

// TestParsePointer covers RFC 6901 parsing and the path errors of ParseOps.
func TestParsePointer(t *testing.T) {
	t.Parallel()
	good := []struct {
		in   string
		want []string
	}{
		{"", []string{}},
		{"/", []string{""}},
		{"//", []string{"", ""}},
		{"/a/", []string{"a", ""}},
		{"/a~1b", []string{"a/b"}},
		{"/a~0b", []string{"a~b"}},
		{"/~01", []string{"~1"}},
		{"/~10", []string{"/0"}},
		{"/m~0n/0", []string{"m~n", "0"}},
	}
	for _, g := range good {
		got, err := patch.ParsePointer(g.in)
		if err != nil || !reflect.DeepEqual(got, g.want) {
			t.Errorf("ParsePointer(%q) = %q, %v; want %q", g.in, got, err, g.want)
		}
	}
	for _, bad := range []string{"a", "a/b", "/~", "/a~", "/a~2", "/~a", "/a/~/b"} {
		if _, err := patch.ParsePointer(bad); err == nil {
			t.Errorf("ParsePointer(%q) has no error", bad)
		}
	}

	s := sid(1)
	cases := []struct {
		name string
		op   patch.RawOp
		want []fe
	}{
		{"escaped slash is one field", rawOp("replace", "/metrics/a~1b", "5"), []fe{{"/ops/0", "patch_path_forbidden"}}},
		{"escaped tilde in id segment", rawOp("add", "/steps/~0", `{"kind":"status","name":"x"}`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"tilde at the end", rawOp("replace", "/status_line~", `"x"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"tilde with a bad escape", rawOp("replace", "/status_line~2", `"x"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"no leading slash", rawOp("replace", "status_line", `"x"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"escaped tilde in a member", rawOp("replace", "/status~0line", `"x"`), []fe{{"/ops/0", "patch_path_forbidden"}}},
		{"trailing empty segment", rawOp("replace", "/status_line/", `"x"`), []fe{{"/ops/0", "patch_path_forbidden"}}},
		{"step id not a uuid", rawOp("replace", "/steps/not-a-uuid/status", `"completed"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"step id not a uuid, forbidden member", rawOp("replace", "/steps/not-a-uuid/ordinal", `1`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"step id empty", rawOp("add", "/steps/", `{"kind":"status","name":"x"}`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"step id is a UUIDv4", rawOp("replace", "/steps/6ba7b810-9dad-41d1-80b4-00c04fd430c8/status", `"completed"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"follow-up id not a uuid", rawOp("replace", "/followups/not-a-uuid/state", `"delivered"`), []fe{{"/ops/0/path", "invalid_format"}}},
		{"upper case step id", rawOp("replace", "/steps/"+strings.ToUpper(s)+"/status", `"completed"`), nil},
	}
	for _, c := range cases {
		ops, fieldErrs := patch.ParseOps([]patch.RawOp{c.op})
		got := reduce(t, fieldErrs)
		if len(c.want) == 0 {
			if len(got) != 0 {
				t.Errorf("%s: errors %v", c.name, got)
			} else if ops[0].ID != tid(1) {
				t.Errorf("%s: id = %s", c.name, ops[0].ID)
			}
			continue
		}
		if !reflect.DeepEqual(got, c.want) {
			t.Errorf("%s: errors = %v, want %v", c.name, got, c.want)
		}
	}
}

// TestValues covers the value rules of every path: types, enums, bounds, closed objects, nulls,
// display texts and the step value rules. The secret marker never appears in a detail.
func TestValues(t *testing.T) {
	t.Parallel()
	s := sid(1)
	st := "/steps/" + s
	step := func(extra string) string { return `{"kind":"tool_call","name":"read_file"` + extra + `}` }
	cost := func(amount, currency, est string) string {
		return `{"amount_micros":` + amount + `,"currency":` + currency + `,"is_estimate":` + est + `}`
	}
	item := func(id, text, status string) string {
		return `{"id":"` + id + `","text":"` + text + `","status":"` + status + `"}`
	}
	const v0 = "/ops/0/value"
	cases := []struct {
		name string
		ops  []patch.RawOp
		want []fe
	}{
		// Texts.
		{"status_line number", []patch.RawOp{rawOp("replace", "/status_line", "5")}, []fe{{v0, "invalid_type"}}},
		{"status_line null", []patch.RawOp{rawOp("replace", "/status_line", "null")}, []fe{{v0, "invalid_type"}}},
		{"status_line without value", []patch.RawOp{rawOp("add", "/status_line", "")}, []fe{{v0, "required"}}},
		{"status_line bidi", []patch.RawOp{rawOp("replace", "/status_line", "\"Robin-secret\u202etxt\"")}, []fe{{v0, "bidi_control"}}},
		{"status_line newline", []patch.RawOp{rawOp("replace", "/status_line", `"Robin-secret\nx"`)}, []fe{{v0, "control_character"}}},
		{"remove ignores a value", []patch.RawOp{rawOp("remove", "/status_line", "5")}, nil},
		{"remove ignores null", []patch.RawOp{rawOp("remove", "/status_line", "null")}, nil},
		{"value not JSON", []patch.RawOp{rawOp("replace", "/status_line", `{`)}, []fe{{v0, "invalid_format"}}},
		{"value with trailing data", []patch.RawOp{rawOp("replace", "/status_line", `"a" "b"`)}, []fe{{v0, "invalid_format"}}},
		{"unknown operation", []patch.RawOp{rawOp("move", "/status_line", `"a"`)}, []fe{{"/ops/0/op", "invalid_enum"}}},
		{"excerpt allows controls", []patch.RawOp{rawOp("replace", "/last_text_excerpt", "\"a\u202eb\\nc\"")}, nil},
		{"excerpt number", []patch.RawOp{rawOp("add", "/last_text_excerpt", "5")}, []fe{{v0, "invalid_type"}}},
		{"model bell", []patch.RawOp{rawOp("replace", "/model", `"m\u0007"`)}, []fe{{v0, "control_character"}}},
		// Metrics.
		{"tokens string", []patch.RawOp{rawOp("add", "/metrics/tokens_in", `"5"`)}, []fe{{v0, "invalid_type"}}},
		{"tokens fraction", []patch.RawOp{rawOp("add", "/metrics/tokens_in", `1.5`)}, []fe{{v0, "invalid_type"}}},
		{"tokens small exponent", []patch.RawOp{rawOp("add", "/metrics/tokens_in", `1e-1`)}, []fe{{v0, "invalid_type"}}},
		{"tokens integral fraction", []patch.RawOp{rawOp("add", "/metrics/tokens_in", `1.0`)}, nil},
		{"tokens integral exponent", []patch.RawOp{rawOp("add", "/metrics/tokens_in", `1e2`)}, nil},
		{"tokens negative", []patch.RawOp{rawOp("add", "/metrics/tokens_out", `-1`)}, []fe{{v0, "too_small"}}},
		{"tokens above 2^53-1", []patch.RawOp{rawOp("add", "/metrics/subagents", `9007199254740992`)}, []fe{{v0, "too_large"}}},
		{"tokens at 2^53-1", []patch.RawOp{rawOp("add", "/metrics/subagents", `9007199254740991`)}, nil},
		{"tokens huge", []patch.RawOp{rawOp("add", "/metrics/api_retries", `1e400`)}, []fe{{v0, "too_large"}}},
		{"tokens huge negative", []patch.RawOp{rawOp("add", "/metrics/api_retries", `-1e400`)}, []fe{{v0, "too_small"}}},
		{"tokens boolean", []patch.RawOp{rawOp("add", "/metrics/background_jobs", `true`)}, []fe{{v0, "invalid_type"}}},
		{"context_pct below 0", []patch.RawOp{rawOp("add", "/metrics/context_pct", `-0.5`)}, []fe{{v0, "too_small"}}},
		{"context_pct above 100", []patch.RawOp{rawOp("add", "/metrics/context_pct", `100.5`)}, []fe{{v0, "too_large"}}},
		{"context_pct huge", []patch.RawOp{rawOp("add", "/metrics/context_pct", `1e400`)}, []fe{{v0, "too_large"}}},
		{"context_pct 100", []patch.RawOp{rawOp("add", "/metrics/context_pct", `100`)}, nil},
		{"context_pct string", []patch.RawOp{rawOp("add", "/metrics/context_pct", `"5"`)}, []fe{{v0, "invalid_type"}}},
		{"retry without attempt", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `{}`)}, []fe{{v0 + "/attempt", "required"}}},
		{"retry unknown member", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `{"attempt":1,"x":1}`)}, []fe{{v0 + "/x", "unknown_member"}}},
		{"retry attempt string", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `{"attempt":"1"}`)}, []fe{{v0 + "/attempt", "invalid_type"}}},
		{"retry error bidi", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", "{\"attempt\":1,\"error\":\"a\u202e\"}")}, []fe{{v0 + "/error", "bidi_control"}}},
		{"retry nested null", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `{"attempt":1,"max_retries":null}`)}, []fe{{v0 + "/max_retries", "invalid_type"}}},
		{"retry array", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `[]`)}, []fe{{v0, "invalid_type"}}},
		{"retry negative delay", []patch.RawOp{rawOp("add", "/metrics/last_api_retry", `{"attempt":1,"retry_delay_ms":-1}`)}, []fe{{v0 + "/retry_delay_ms", "too_small"}}},
		{"retry full", []patch.RawOp{rawOp("replace", "/metrics/last_api_retry", `{"attempt":2,"max_retries":5,"retry_delay_ms":4000,"error":"overloaded"}`)}, nil},
		// Cost.
		{"cost not an estimate", []patch.RawOp{rawOp("replace", "/cost", cost("1", `"USD"`, "false"))}, []fe{{v0 + "/is_estimate", "invalid"}}},
		{"cost lower case currency", []patch.RawOp{rawOp("replace", "/cost", cost("1", `"usd"`, "true"))}, []fe{{v0 + "/currency", "pattern_mismatch"}}},
		{"cost short currency", []patch.RawOp{rawOp("replace", "/cost", cost("1", `"US"`, "true"))}, []fe{{v0 + "/currency", "pattern_mismatch"}}},
		{"cost accented currency", []patch.RawOp{rawOp("replace", "/cost", cost("1", `"ÉSD"`, "true"))}, []fe{{v0 + "/currency", "pattern_mismatch"}}},
		{"cost currency number", []patch.RawOp{rawOp("replace", "/cost", cost("1", `5`, "true"))}, []fe{{v0 + "/currency", "invalid_type"}}},
		{"cost estimate string", []patch.RawOp{rawOp("replace", "/cost", cost("1", `"USD"`, `"true"`))}, []fe{{v0 + "/is_estimate", "invalid_type"}}},
		{"cost negative", []patch.RawOp{rawOp("replace", "/cost", cost("-1", `"USD"`, "true"))}, []fe{{v0 + "/amount_micros", "too_small"}}},
		{"cost empty", []patch.RawOp{rawOp("replace", "/cost", `{}`)}, []fe{{v0 + "/amount_micros", "required"}, {v0 + "/currency", "required"}, {v0 + "/is_estimate", "required"}}},
		{"cost unknown escaped member", []patch.RawOp{rawOp("replace", "/cost", `{"amount_micros":1,"currency":"EUR","is_estimate":true,"a/b~c":1}`)}, []fe{{v0 + "/a~1b~0c", "unknown_member"}}},
		// Plan.
		{"plan without items", []patch.RawOp{rawOp("add", "/plan", `{}`)}, []fe{{v0 + "/items", "required"}}},
		{"plan items object", []patch.RawOp{rawOp("add", "/plan", `{"items":{}}`)}, []fe{{v0 + "/items", "invalid_type"}}},
		{"plan bad status", []patch.RawOp{rawOp("add", "/plan", `{"items":[`+item("a", "t", "done")+`]}`)}, []fe{{v0 + "/items/0/status", "invalid_enum"}}},
		{"plan duplicate id", []patch.RawOp{rawOp("add", "/plan", `{"items":[`+item("a", "t", "pending")+`,`+item("b", "t", "pending")+`,`+item("a", "u", "completed")+`]}`)}, []fe{{v0 + "/items/2/id", "invalid"}}},
		{"plan item without text", []patch.RawOp{rawOp("add", "/plan", `{"items":[{"id":"a","status":"pending"}]}`)}, []fe{{v0 + "/items/0/text", "required"}}},
		{"plan item unknown member", []patch.RawOp{rawOp("add", "/plan", `{"items":[{"id":"a","text":"t","status":"pending","x":1}]}`)}, []fe{{v0 + "/items/0/x", "unknown_member"}}},
		{"plan item text newline", []patch.RawOp{rawOp("add", "/plan", `{"items":[`+item("a", `t\n`, "pending")+`]}`)}, []fe{{v0 + "/items/0/text", "control_character"}}},
		{"plan item null", []patch.RawOp{rawOp("add", "/plan", `{"items":[null]}`)}, []fe{{v0 + "/items/0", "invalid_type"}}},
		{"plan unknown member", []patch.RawOp{rawOp("add", "/plan", `{"items":[],"x":1}`)}, []fe{{v0 + "/x", "unknown_member"}}},
		{"plan empty items", []patch.RawOp{rawOp("replace", "/plan", `{"items":[]}`)}, nil},
		// Step add.
		{"step ordinal", []patch.RawOp{rawOp("add", st, step(`,"ordinal":3`))}, []fe{{v0 + "/ordinal", "patch_path_forbidden"}}},
		{"step other id", []patch.RawOp{rawOp("add", st, step(`,"id":"`+sid(9)+`"`))}, []fe{{v0 + "/id", "invalid"}}},
		{"step same id", []patch.RawOp{rawOp("add", st, step(`,"id":"`+s+`"`))}, nil},
		{"step without kind", []patch.RawOp{rawOp("add", st, `{"name":"read_file"}`)}, []fe{{v0 + "/kind", "required"}}},
		{"step without name", []patch.RawOp{rawOp("add", st, `{"kind":"status"}`)}, []fe{{v0 + "/name", "required"}}},
		{"step bad kind", []patch.RawOp{rawOp("add", st, `{"kind":"shell","name":"x"}`)}, []fe{{v0 + "/kind", "invalid_enum"}}},
		{"step name newline", []patch.RawOp{rawOp("add", st, `{"kind":"status","name":"a\nb"}`)}, []fe{{v0 + "/name", "control_character"}}},
		{"step title newline", []patch.RawOp{rawOp("add", st, step(`,"title":"a\nb"`))}, []fe{{v0 + "/title", "control_character"}}},
		{"step bad status", []patch.RawOp{rawOp("add", st, step(`,"status":"done"`))}, []fe{{v0 + "/status", "invalid_enum"}}},
		{"step detail array", []patch.RawOp{rawOp("add", st, step(`,"detail":[]`))}, []fe{{v0 + "/detail", "invalid_type"}}},
		{"step detail null member", []patch.RawOp{rawOp("add", st, step(`,"detail":{"a":null}`))}, []fe{{v0 + "/detail/a", "invalid_type"}}},
		{"step detail allows controls", []patch.RawOp{rawOp("add", st, step(",\"detail\":{\"a\":\"\u202e\\n\"}"))}, nil},
		{"step bad parent", []patch.RawOp{rawOp("add", st, step(`,"parent_step_id":"nope"`))}, []fe{{v0 + "/parent_step_id", "invalid_format"}}},
		{"step bad started_at", []patch.RawOp{rawOp("add", st, step(`,"started_at":"yesterday"`))}, []fe{{v0 + "/started_at", "invalid_format"}}},
		{"step unknown member", []patch.RawOp{rawOp("add", st, step(`,"foo":1`))}, []fe{{v0 + "/foo", "unknown_member"}}},
		{"step not an object", []patch.RawOp{rawOp("add", st, `"x"`)}, []fe{{v0, "invalid_type"}}},
		{"step full", []patch.RawOp{rawOp("add", st, step(`,"title":"t","status":"completed","detail":{"a":[1,"b"]},"parent_step_id":"`+sid(5)+`","started_at":"2026-10-21T10:00:00.123456789Z","finished_at":"2026-10-21T10:00:01+02:00"`))}, nil},
		// Step members.
		{"step status", []patch.RawOp{rawOp("replace", st+"/status", `"done"`)}, []fe{{v0, "invalid_enum"}}},
		{"step title number", []patch.RawOp{rawOp("replace", st+"/title", `5`)}, []fe{{v0, "invalid_type"}}},
		{"step title newline member", []patch.RawOp{rawOp("replace", st+"/title", `"\n"`)}, []fe{{v0, "control_character"}}},
		{"step detail string", []patch.RawOp{rawOp("replace", st+"/detail", `"x"`)}, []fe{{v0, "invalid_type"}}},
		{"step detail deep null", []patch.RawOp{rawOp("replace", st+"/detail", `{"x":{"y":[1,null]}}`)}, []fe{{v0 + "/x/y/1", "invalid_type"}}},
		{"step finished_at date", []patch.RawOp{rawOp("replace", st+"/finished_at", `"2026-10-21"`)}, []fe{{v0, "invalid_format"}}},
		{"step finished_at number", []patch.RawOp{rawOp("replace", st+"/finished_at", `5`)}, []fe{{v0, "invalid_type"}}},
		// Follow-ups.
		{"followup queued", []patch.RawOp{rawOp("replace", "/followups/"+sid(2)+"/state", `"queued"`)}, []fe{{v0, "invalid_enum"}}},
		{"followup absorbed", []patch.RawOp{rawOp("replace", "/followups/"+sid(2)+"/state", `"absorbed"`)}, nil},
		// Several ops: errors in op order.
		{"op order", []patch.RawOp{
			rawOp("replace", "/status_line", "5"),
			rawOp("replace", "/model", `"ok"`),
			rawOp("replace", "/state", `"running"`),
			rawOp("add", "/metrics/tokens_in", `-3`),
			rawOp("replace", "/steps/x/status", `"running"`),
		}, []fe{{v0, "invalid_type"}, {"/ops/2", "patch_path_forbidden"}, {"/ops/3/value", "too_small"}, {"/ops/4/path", "invalid_format"}}},
	}
	for _, c := range cases {
		ops, fieldErrs := patch.ParseOps(c.ops)
		for _, e := range fieldErrs {
			if strings.Contains(e.Detail, "Robin-secret") || strings.Contains(e.Detail, "read_file") {
				t.Errorf("%s: detail %q repeats the value", c.name, e.Detail)
			}
		}
		got := reduce(t, fieldErrs)
		if len(c.want) == 0 {
			if len(got) != 0 {
				t.Errorf("%s: errors %v", c.name, got)
			}
			if len(ops) != len(c.ops) {
				t.Errorf("%s: %d ops, want %d", c.name, len(ops), len(c.ops))
			}
			continue
		}
		if ops != nil {
			t.Errorf("%s: ops returned with errors", c.name)
		}
		if !reflect.DeepEqual(got, c.want) {
			t.Errorf("%s: errors = %v, want %v", c.name, got, c.want)
		}
	}
}

// TestValueTypes checks the decoded value of each target.
func TestValueTypes(t *testing.T) {
	t.Parallel()
	s := sid(1)
	ops, fieldErrs := patch.ParseOps([]patch.RawOp{
		rawOp("replace", "/metrics/context_pct", `37.5`),
		rawOp("replace", "/metrics/tokens_in", `1e2`),
		rawOp("replace", "/metrics/last_api_retry", `{"attempt":2,"error":"overloaded"}`),
		rawOp("replace", "/cost", `{"amount_micros":1250000,"currency":"EUR","is_estimate":true}`),
		rawOp("replace", "/plan", `{"items":[{"id":"a","text":"Reproduce","status":"in_progress"}]}`),
		rawOp("add", "/steps/"+s, `{"kind":"subagent","name":"review","parent_step_id":"`+sid(5)+`","detail":{"b":1,"a":"x"},"finished_at":"2026-10-21T12:00:01+02:00"}`),
		rawOp("replace", "/steps/"+s+"/finished_at", `"2026-10-21T10:00:00.5Z"`),
		rawOp("replace", "/steps/"+s+"/detail", `{"k":true}`),
		rawOp("replace", "/followups/"+sid(2)+"/state", `"delivered"`),
		rawOp("replace", "/last_text_excerpt", `"Hello Sam"`),
	})
	if len(fieldErrs) != 0 {
		t.Fatalf("errors %v", fieldErrs)
	}
	if v, ok := ops[0].Value.(float64); !ok || v != 37.5 {
		t.Errorf("context_pct = %#v", ops[0].Value)
	}
	if v, ok := ops[1].Value.(int64); !ok || v != 100 {
		t.Errorf("tokens_in = %#v", ops[1].Value)
	}
	if v, ok := ops[2].Value.(patch.APIRetry); !ok || v.Attempt != 2 || v.MaxRetries != nil || v.Error == nil || *v.Error != "overloaded" {
		t.Errorf("last_api_retry = %#v", ops[2].Value)
	}
	if v, ok := ops[3].Value.(patch.Money); !ok || v != (patch.Money{AmountMicros: 1250000, Currency: "EUR", IsEstimate: true}) {
		t.Errorf("cost = %#v", ops[3].Value)
	}
	if v, ok := ops[4].Value.(patch.Plan); !ok || !reflect.DeepEqual(v.Items, []patch.PlanItem{{ID: "a", Text: "Reproduce", Status: "in_progress"}}) {
		t.Errorf("plan = %#v", ops[4].Value)
	}
	in, ok := ops[5].Value.(patch.StepInput)
	if !ok || in.Kind != "subagent" || in.Name != "review" || in.Title != "" || in.Status != "" || in.ParentStepID != tid(5) ||
		!in.StartedAt.IsZero() || !in.FinishedAt.Equal(time.Date(2026, 10, 21, 10, 0, 1, 0, time.UTC)) {
		t.Errorf("step = %#v", ops[5].Value)
	}
	if !jsonEqual(in.Detail, json.RawMessage(`{"a":"x","b":1}`)) {
		t.Errorf("step detail = %s", in.Detail)
	}
	if v, ok := ops[6].Value.(time.Time); !ok || !v.Equal(time.Date(2026, 10, 21, 10, 0, 0, 5e8, time.UTC)) {
		t.Errorf("finished_at = %#v", ops[6].Value)
	}
	if v, ok := ops[7].Value.(json.RawMessage); !ok || !jsonEqual(v, json.RawMessage(`{"k":true}`)) {
		t.Errorf("detail = %#v", ops[7].Value)
	}
	if v, ok := ops[8].Value.(string); !ok || v != "delivered" {
		t.Errorf("followup = %#v", ops[8].Value)
	}
	if v, ok := ops[9].Value.(string); !ok || v != "Hello Sam" {
		t.Errorf("excerpt = %#v", ops[9].Value)
	}
}

// jsonEqual reports whether a and b are the same JSON value (numbers compared as float64).
func jsonEqual(a, b []byte) bool {
	var x, y any
	if json.Unmarshal(a, &x) != nil || json.Unmarshal(b, &y) != nil {
		return false
	}
	return reflect.DeepEqual(x, y)
}

// TestValuesUnstorable holds the rule of findUnstorable (code review of M2-10): U+0000 in any
// string or member name, also in last_text_excerpt, a step detail and a plan item id, gives
// invalid, and a number beyond 2^53-1 anywhere, also inside a detail, gives too_large or
// too_small, because PostgreSQL refuses U+0000 and getRun could not answer such a number.
func TestValuesUnstorable(t *testing.T) {
	t.Parallel()
	step := "/steps/" + ids.New().String()
	for _, c := range []struct {
		name, op, path, value, pointer, code string
	}{
		{"nul in excerpt", "replace", "/last_text_excerpt", `"bin\u0000ary"`, "/ops/0/value", "invalid"},
		{"nul in detail value", "replace", step + "/detail", `{"out":"a\u0000b"}`, "/ops/0/value/out", "invalid"},
		{"nul in detail key", "replace", step + "/detail", `{"a\u0000":1}`, "/ops/0/value/a\u0000", "invalid"},
		{"nul in plan id", "replace", "/plan", `{"items":[{"id":"x\u0000","text":"t","status":"pending"}]}`, "/ops/0/value/items/0/id", "invalid"},
		{"huge integer in detail", "replace", step + "/detail", `{"n":9007199254740993}`, "/ops/0/value/n", "too_large"},
		{"huge float in detail", "replace", step + "/detail", `{"n":1.76e18}`, "/ops/0/value/n", "too_large"},
		{"huge negative in detail", "replace", step + "/detail", `{"n":[-9007199254740993.5]}`, "/ops/0/value/n/0", "too_small"},
	} {
		_, fields := patch.ParseOps([]patch.RawOp{{Op: c.op, Path: c.path, Value: json.RawMessage(c.value)}})
		if len(fields) != 1 || fields[0].Pointer != c.pointer || fields[0].Code != c.code {
			t.Errorf("%s: %+v, want %s at %s", c.name, fields, c.code, c.pointer)
		}
	}
	// Numbers within 2^53-1 inside a detail stay as sent.
	if _, fields := patch.ParseOps([]patch.RawOp{{Op: "replace", Path: step + "/detail", Value: json.RawMessage(`{"n":9007199254740991,"f":-1.5}`)}}); len(fields) != 0 {
		t.Errorf("safe numbers: %+v", fields)
	}
}

// TestParseOps_AutonomyLast: /metrics/autonomy_last is a closed object with a non-empty input and a
// boolean idle (09 5.8.6, AR-04); every other shape is a field error; Apply stores it in the
// metrics.
func TestParseOps_AutonomyLast(t *testing.T) {
	t.Parallel()
	for name, v := range map[string]string{
		"no input": `{"idle":true}`, "empty input": `{"input":"","idle":true}`, "idle not bool": `{"input":"w","idle":"yes"}`,
		"unknown member": `{"input":"w","idle":false,"tool":"x"}`, "not an object": `true`,
		"long input": `{"input":"` + strings.Repeat("x", 101) + `","idle":false}`,
	} {
		if _, fields := patch.ParseOps([]patch.RawOp{rawOp("add", "/metrics/autonomy_last", v)}); len(fields) == 0 {
			t.Errorf("%s: accepted %s", name, v)
		}
	}
	ops, fields := patch.ParseOps([]patch.RawOp{rawOp("add", "/metrics/autonomy_last", `{"input":"w1","idle":true}`)})
	if len(fields) != 0 {
		t.Fatal(fields)
	}
	ch, _, err := patch.Apply(patch.DocumentState{Metrics: json.RawMessage(`{}`), Followups: map[ids.ID]string{}}, ops,
		patch.Limits{ExcerptMaxChars: 10, StatusLineMaxChars: 10, MaxStepsPersisted: 10, StepDetailMaxBytes: 1000}, patch.Env{Now: time.Now(), NewID: ids.New})
	if err != nil {
		t.Fatal(err)
	}
	if last, ok := wake.AutonomyLastOf(ch.Metrics); !ok || last.Input != "w1" || !last.Idle {
		t.Fatalf("stored metrics %s", ch.Metrics)
	}
}
