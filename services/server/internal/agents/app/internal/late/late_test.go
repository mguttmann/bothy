// SPDX-License-Identifier: Apache-2.0

package late_test

import (
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/late"
)

type speaker interface{ Say() string }

type hello struct{}

func (hello) Say() string { return "hello" }

// TestPortBindAndCheck: an unbound port answers not ok and Check names it; a bound one answers its
// value; binding a nil interface unbinds.
func TestPortBindAndCheck(t *testing.T) {
	t.Parallel()
	a, b := late.New[speaker]("port a"), late.New[speaker]("port b")
	if _, ok := a.Get(); ok || a.Bound() {
		t.Fatal("a new port is bound")
	}
	err := late.Check(a, b)
	if err == nil || !strings.Contains(err.Error(), "port a, port b") {
		t.Fatalf("Check = %v, want both names", err)
	}
	a.Bind(hello{})
	b.Bind(hello{})
	if v, ok := a.Get(); !ok || v.Say() != "hello" {
		t.Fatalf("Get = %v %v", v, ok)
	}
	if err := late.Check(a, b); err != nil {
		t.Fatalf("Check of bound ports = %v", err)
	}
	b.Bind(nil)
	if err := late.Check(a, b); err == nil || strings.Contains(err.Error(), "port a") || !strings.Contains(err.Error(), "port b") {
		t.Fatalf("Check after unbinding b = %v", err)
	}
}
