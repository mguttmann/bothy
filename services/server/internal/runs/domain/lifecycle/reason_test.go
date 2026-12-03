// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"unicode/utf8"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// specTable returns the cells of every body row of the first table under the heading of the
// agents chapter (docs/spec/09-*.md) whose text starts with prefix ("### 5.2 ", "## 6. "): the
// heading is matched by its number, so the test reads the chapter in either language. Header and
// separator rows (first cell not a code in backticks) are skipped; backticks are trimmed.
func specTable(t *testing.T, prefix string) [][]string {
	t.Helper()
	files, err := filepath.Glob(filepath.Join(repoRoot(t), "docs", "spec", "09-*.md"))
	if err != nil || len(files) != 1 {
		t.Fatalf("want exactly one agents chapter docs/spec/09-*.md, got %v (%v)", files, err)
	}
	f, err := os.Open(files[0])
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = f.Close() }()
	var rows [][]string
	in := false
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := sc.Text()
		if strings.HasPrefix(line, "## ") || strings.HasPrefix(line, "### ") {
			in = strings.HasPrefix(line, prefix)
			continue
		}
		if !in || !strings.HasPrefix(line, "|") {
			continue
		}
		parts := strings.Split(strings.Trim(line, "|"), "|")
		first := strings.TrimSpace(parts[0])
		if !strings.HasPrefix(first, "`") {
			continue
		}
		cells := make([]string, len(parts))
		for i, p := range parts {
			cells[i] = strings.Trim(strings.TrimSpace(p), "`")
		}
		rows = append(rows, cells)
	}
	if err := sc.Err(); err != nil {
		t.Fatal(err)
	}
	if len(rows) == 0 {
		t.Fatalf("no rows found under heading %q of the agents chapter", prefix)
	}
	return rows
}

// specStates reads the state cell of 09 5.2: the first state, and whether the cell names failed
// after cancelled ("`cancelled`; `failed` on denial before delivery", M2-08).
func specStates(cell string) (lifecycle.State, bool) {
	first, rest, _ := strings.Cut(cell, "`")
	first = strings.TrimSpace(strings.TrimSuffix(first, ";"))
	return lifecycle.State(first), strings.Contains(rest, "failed")
}

// specSetter reads the "set by" cell of 09 5.2 in either language: a cell naming both the adapter
// and the server ("Adapter or Server", "Adapter oder Server") is SetterBoth.
func specSetter(t *testing.T, cell string) lifecycle.Setter {
	t.Helper()
	a, s := strings.Contains(cell, "Adapter"), strings.Contains(cell, "Server")
	switch {
	case a && s:
		return lifecycle.SetterBoth
	case a:
		return lifecycle.SetterAdapter
	case s:
		return lifecycle.SetterServer
	}
	t.Fatalf("unknown setter cell %q in 09 5.2", cell)
	return 0
}

// TestReasonTable checks the reason table against itself and against 09 5.2 of this repository:
// every row has a state of failed or cancelled and a valid setter, codes are unique, ReasonOf
// finds every row, and the table equals the spec table row by row (code, state, setter).
func TestReasonTable(t *testing.T) {
	table := lifecycle.ReasonTable()
	seen := map[string]bool{}
	for _, r := range table {
		if r.State != lifecycle.StateFailed && r.State != lifecycle.StateCancelled {
			t.Errorf("%s: state %s, reasons exist only for failed and cancelled", r.Code, r.State)
		}
		if r.Setter.String() != "server" && r.Setter.String() != "adapter" && r.Setter.String() != "both" {
			t.Errorf("%s: invalid setter %d", r.Code, r.Setter)
		}
		if seen[r.Code] {
			t.Errorf("%s: duplicate row", r.Code)
		}
		seen[r.Code] = true
		if got, ok := lifecycle.ReasonOf(r.Code); !ok || got != r {
			t.Errorf("ReasonOf(%s) = %v, %v; want %v", r.Code, got, ok, r)
		}
	}
	if _, ok := lifecycle.ReasonOf("no_such_reason"); ok {
		t.Error("ReasonOf accepts an unknown code")
	}
	if row := table[len(table)-2]; row != (lifecycle.ReasonRow{Code: lifecycle.RunReasonUserDisabled, State: lifecycle.StateCancelled, Setter: lifecycle.SetterServer, AlsoFailed: true}) {
		t.Errorf("row before the last = %v, want user_disabled, cancelled, server (D-M2-05-7)", row)
	}
	// Stage AR (09 5.2, 18.19.10): usage_limited is a failed reason of the adapter, last.
	if last := table[len(table)-1]; last != (lifecycle.ReasonRow{Code: lifecycle.RunReasonUsageLimited, State: lifecycle.StateFailed, Setter: lifecycle.SetterAdapter}) {
		t.Errorf("last row = %v, want usage_limited, failed, adapter (AR-04)", last)
	}
	if r, orig, err := lifecycle.NormalizeAdapterReason(lifecycle.RunReasonUsageLimited); err != nil || r != lifecycle.RunReasonUsageLimited || orig != "" {
		t.Errorf("usage_limited from the adapter: %q %q %v", r, orig, err)
	}
	table[0].Code = "mutated"
	if lifecycle.ReasonTable()[0].Code == "mutated" {
		t.Error("ReasonTable returns shared storage")
	}

	spec := specTable(t, "### 5.2 ")
	table = lifecycle.ReasonTable()
	if len(spec) != len(table) {
		t.Fatalf("09 5.2 has %d rows, the reason table %d", len(spec), len(table))
	}
	for i, cells := range spec {
		state, alsoFailed := specStates(cells[1])
		want := lifecycle.ReasonRow{Code: cells[0], State: state, Setter: specSetter(t, cells[2]), AlsoFailed: alsoFailed}
		if table[i] != want {
			t.Errorf("row %d: table %v, 09 5.2 %v", i, table[i], want)
		}
	}
}

// TestSetterString pins the names of the setters and the zero value.
func TestSetterString(t *testing.T) {
	for s, want := range map[lifecycle.Setter]string{
		lifecycle.SetterServer: "server", lifecycle.SetterAdapter: "adapter", lifecycle.SetterBoth: "both", 0: "invalid",
	} {
		if got := s.String(); got != want {
			t.Errorf("Setter(%d).String() = %q, want %q", s, got, want)
		}
	}
}

// TestNormalizeAdapterReason checks ruling D-M2-05-8: an adapter failed keeps only the codes 09
// 5.2 lists for the adapter; every other code becomes adapter_error with the original.
func TestNormalizeAdapterReason(t *testing.T) {
	for _, code := range []string{
		"billing_mode_mismatch", "tool_class_mismatch", "invalid_invocation_token",
		"runtime_error", "adapter_error", "runtime_not_authenticated",
	} {
		reason, original, err := lifecycle.NormalizeAdapterReason(code)
		if err != nil || reason != code || original != "" {
			t.Errorf("NormalizeAdapterReason(%s) = %q, %q, %v; want kept", code, reason, original, err)
		}
	}
	for _, code := range []string{
		"quota_exhausted", "stale", "interrupted", "agent_unavailable",
		"billing_mode_personal_not_holder", "user_cancelled", "user_disabled", "Runtime_Error", " runtime_error",
	} {
		reason, original, err := lifecycle.NormalizeAdapterReason(code)
		if err != nil || reason != lifecycle.RunReasonAdapterError || original != code {
			t.Errorf("NormalizeAdapterReason(%s) = %q, %q, %v; want adapter_error with original", code, reason, original, err)
		}
	}
	if _, _, err := lifecycle.NormalizeAdapterReason(""); !errors.Is(err, lifecycle.ErrReasonRequired) {
		t.Errorf("empty code: err = %v, want ErrReasonRequired", err)
	}
}

// TestValidateServerReason checks the server path: failed and cancelled need a server or both
// row of the same state; the other states take no reason; every violation is internal_error.
func TestValidateServerReason(t *testing.T) {
	ok := []struct {
		to   lifecycle.State
		code string
	}{
		{lifecycle.StateCancelled, lifecycle.RunReasonUserCancelled},
		{lifecycle.StateCancelled, lifecycle.RunReasonUserDisabled},
		{lifecycle.StateCancelled, "access_revoked"},
		{lifecycle.StateFailed, lifecycle.RunReasonStale},
		{lifecycle.StateFailed, lifecycle.RunReasonInterrupted},
		{lifecycle.StateFailed, "billing_mode_mismatch"}, // both
		{lifecycle.StateFailed, "tool_class_mismatch"},   // both
		// A denial before the delivery fails a queued run with these cancelled codes (M2-08).
		{lifecycle.StateFailed, lifecycle.RunReasonAccessRevoked},
		{lifecycle.StateFailed, lifecycle.RunReasonAgentDisabled},
		{lifecycle.StateFailed, lifecycle.RunReasonChannelReadOnly},
		{lifecycle.StateFailed, lifecycle.RunReasonUserDisabled},
		{lifecycle.StateQueued, ""},
		{lifecycle.StateRunning, ""},
		{lifecycle.StateWaitingInput, ""},
		{lifecycle.StateCompleted, ""},
	}
	for _, c := range ok {
		if err := lifecycle.ValidateServerReason(c.to, c.code); err != nil {
			t.Errorf("ValidateServerReason(%s, %q) = %v, want nil", c.to, c.code, err)
		}
	}
	bad := []struct {
		to   lifecycle.State
		code string
	}{
		{lifecycle.StateFailed, ""},                               // the server always knows its reason
		{lifecycle.StateCancelled, ""},                            // same
		{lifecycle.StateFailed, lifecycle.RunReasonRuntimeError},  // adapter only
		{lifecycle.StateFailed, lifecycle.RunReasonAdapterError},  // adapter only
		{lifecycle.StateFailed, lifecycle.RunReasonUserCancelled}, // state mismatch
		{lifecycle.StateCancelled, lifecycle.RunReasonStale},      // state mismatch
		{lifecycle.StateFailed, lifecycle.RunReasonCancelTimeout}, // cancelled only
		{lifecycle.StateFailed, "quota_exhausted"},                // unknown
		{lifecycle.StateRunning, lifecycle.RunReasonStale},        // no reason outside failed, cancelled
		{lifecycle.StateCompleted, lifecycle.RunReasonUserCancelled},
		{lifecycle.StateQueued, lifecycle.RunReasonInterrupted},
		{lifecycle.StateWaitingInput, lifecycle.RunReasonInterrupted},
		{"bogus", ""},
	}
	for _, c := range bad {
		err := lifecycle.ValidateServerReason(c.to, c.code)
		e, ok := errs.As(err)
		if !ok || e.Code != errs.CodeInternalError || errors.Is(err, lifecycle.ErrReasonRequired) {
			t.Errorf("ValidateServerReason(%s, %q) = %v, want internal_error", c.to, c.code, err)
		}
	}
}

// encodedLen is the length of v encoded like OriginalReasonDetail measures it.
func encodedLen(t *testing.T, v map[string]any) int {
	t.Helper()
	var b bytes.Buffer
	enc := json.NewEncoder(&b)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(v); err != nil {
		t.Fatal(err)
	}
	return len(bytes.TrimSuffix(b.Bytes(), []byte("\n")))
}

// TestOriginalReasonDetail checks the cut on a UTF-8 boundary within run.step_detail_max_bytes,
// the rejection of control and bidi characters and a limit too small for any detail.
func TestOriginalReasonDetail(t *testing.T) {
	const empty = len(`{"original_reason":""}`)
	if got := lifecycle.OriginalReasonDetail("quota_exhausted", 1024); got["original_reason"] != "quota_exhausted" || len(got) != 1 {
		t.Errorf("short code: %v", got)
	}
	code := "quota_ü€😀_<&>_\"x\""
	full := encodedLen(t, map[string]any{"original_reason": code})
	for limit := empty; limit <= full+2; limit++ {
		got := lifecycle.OriginalReasonDetail(code, limit)
		s, ok := got["original_reason"].(string)
		if !ok || len(got) != 1 {
			t.Fatalf("limit %d: %v", limit, got)
		}
		if !strings.HasPrefix(code, s) || !utf8.ValidString(s) {
			t.Errorf("limit %d: %q is not a valid prefix of the code", limit, s)
		}
		if n := encodedLen(t, got); n > limit {
			t.Errorf("limit %d: encoded detail has %d bytes", limit, n)
		}
		if s != code {
			// The longest prefix: one more rune would not fit.
			_, size := utf8.DecodeRuneInString(code[len(s):])
			if n := encodedLen(t, map[string]any{"original_reason": code[:len(s)+size]}); n <= limit {
				t.Errorf("limit %d: %q is not the longest prefix", limit, s)
			}
		}
	}
	if got := lifecycle.OriginalReasonDetail("abc", empty); got["original_reason"] != "" {
		t.Errorf("limit of the empty detail: %v", got)
	}
	for _, c := range []struct {
		code  string
		limit int
	}{
		{"evil\u202Ecode", 1024},
		{"line\nbreak", 1024},
		{"bad\xffutf8", 1024},
		{"quota_exhausted", empty - 1},
		{"quota_exhausted", 0},
	} {
		if got := lifecycle.OriginalReasonDetail(c.code, c.limit); got == nil || len(got) != 0 {
			t.Errorf("OriginalReasonDetail(%q, %d) = %v, want {}", c.code, c.limit, got)
		}
	}
}
