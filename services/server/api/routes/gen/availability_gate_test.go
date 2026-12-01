// SPDX-License-Identifier: Apache-2.0

package main

import (
	"fmt"
	"strings"
	"testing"

	"go.yaml.in/yaml/v3"
)

// The gate check of the availability mark (AUD-PKG-Q11-server-contract-api, issue 1096): an
// operation under paths of docs/api/openapi.yaml that the server does not serve yet carries
// `x-availability: later` and a description that names its milestone, so the reference, the
// SDK comments and the generated clients show it. The set of marked operations equals the
// section later of operations.yaml exactly: a ticket that enables an operation removes the mark
// in the same change, and a new later entry gets it.

// availabilityKey is the extension that marks an operation the server does not serve yet.
const availabilityKey = "x-availability"

// availabilityLater is the only value of availabilityKey.
const availabilityLater = "later"

// notServedPrefix is the start of the description of a marked operation for entry e: the
// milestone and, when the entry names one, the ticket.
func notServedPrefix(e laterEntry) string {
	planned := e.Milestone
	if e.Ticket != "" {
		planned += " (" + e.Ticket + ")"
	}
	return "Not served yet: planned for " + planned + ";"
}

// availabilityProblems compares the marks under paths of the spec root with the later entries
// of list: a marked operation not under later, a later entry without the mark, a mark with
// another value and a description that does not start with notServedPrefix.
func availabilityProblems(root *yaml.Node, list *enableList) []string {
	later := map[string]laterEntry{}
	for _, e := range list.Later {
		later[e.OperationID] = e
	}
	var out []string
	seen := map[string]bool{}
	paths := value(root, "paths")
	for _, p := range keys(paths) {
		item := value(paths, p)
		for _, m := range methods {
			op := value(item, strings.ToLower(m))
			if op == nil {
				continue
			}
			id := scalar(value(op, "operationId"))
			seen[id] = true
			mark := value(op, availabilityKey)
			entry, isLater := later[id]
			switch {
			case mark == nil && isLater:
				out = append(out, fmt.Sprintf("%s: stands under later in operations.yaml but has no %s: %s", id, availabilityKey, availabilityLater))
			case mark == nil:
			case scalar(mark) != availabilityLater:
				out = append(out, fmt.Sprintf("%s: %s is %q, the only value is %s", id, availabilityKey, scalar(mark), availabilityLater))
			case !isLater:
				out = append(out, fmt.Sprintf("%s: has %s: %s but is not under later in operations.yaml; remove the mark", id, availabilityKey, availabilityLater))
			case !strings.HasPrefix(scalar(value(op, "description")), notServedPrefix(entry)):
				out = append(out, fmt.Sprintf("%s: the description must start with %q", id, notServedPrefix(entry)))
			}
		}
	}
	for _, e := range list.Later {
		if !seen[e.OperationID] {
			out = append(out, fmt.Sprintf("%s: stands under later in operations.yaml but no operation under paths has this id", e.OperationID))
		}
	}
	return out
}

// TestAvailabilityMarksEqualLater holds the marks of the real spec equal to the real list.
func TestAvailabilityMarksEqualLater(t *testing.T) {
	doc, _, err := readYAML(realSpec)
	if err != nil {
		t.Fatal(err)
	}
	p := &problemsError{}
	list := readList("../../operations.yaml", p)
	if err := p.err(); err != nil || list == nil {
		t.Fatalf("operations.yaml: %v", err)
	}
	for _, problem := range availabilityProblems(doc.Content[0], list) {
		t.Error(problem)
	}
}

// TestAvailabilityProblems proves that the gate check refuses each defect it names.
func TestAvailabilityProblems(t *testing.T) {
	spec := func(ops string) *yaml.Node {
		var doc yaml.Node
		if err := yaml.Unmarshal([]byte("paths:\n"+ops), &doc); err != nil {
			t.Fatal(err)
		}
		return doc.Content[0]
	}
	list := &enableList{Later: []laterEntry{{OperationID: "createDm", Milestone: "V3", Ticket: "V3-01"}}}
	good := "  /dms:\n    post:\n      operationId: createDm\n      x-availability: later\n" +
		"      description: 'Not served yet: planned for V3 (V3-01); the server answers 404.'\n" +
		"  /x:\n    get:\n      operationId: getX\n"
	if got := availabilityProblems(spec(good), list); len(got) != 0 {
		t.Fatalf("a valid spec: %v", got)
	}
	cases := map[string]struct{ ops, want string }{
		"later without mark": {"  /dms:\n    post:\n      operationId: createDm\n", "createDm: stands under later"},
		"mark on enabled": {good + "  /y:\n    get:\n      operationId: getY\n      x-availability: later\n",
			"getY: has x-availability"},
		"other value": {"  /dms:\n    post:\n      operationId: createDm\n      x-availability: soon\n", `"soon"`},
		"description": {"  /dms:\n    post:\n      operationId: createDm\n      x-availability: later\n      description: Later.\n",
			"planned for V3 (V3-01);"},
		"missing operation": {"  /x:\n    get:\n      operationId: getX\n", "no operation under paths has this id"},
	}
	for name, c := range cases {
		t.Run(name, func(t *testing.T) {
			got := strings.Join(availabilityProblems(spec(c.ops), list), "\n")
			if !strings.Contains(got, c.want) {
				t.Errorf("problems %q do not name %q", got, c.want)
			}
		})
	}
	noTicket := &enableList{Later: []laterEntry{{OperationID: "createDm", Milestone: "V2"}}}
	ops := "  /dms:\n    post:\n      operationId: createDm\n      x-availability: later\n      description: 'Not served yet: planned for V2; soon.'\n"
	if got := availabilityProblems(spec(ops), noTicket); len(got) != 0 {
		t.Errorf("an entry without ticket: %v", got)
	}
}
