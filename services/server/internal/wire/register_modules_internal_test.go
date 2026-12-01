// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"os"
	"path/filepath"
	"slices"
	"testing"

	"go.yaml.in/yaml/v3"
)

// registerEvents returns the events and ephemeral_events of every module of
// architecture/modules.yaml, the module register (ADR 0050), as "module event" pairs.
func registerEvents(t *testing.T) []string {
	t.Helper()
	data, err := os.ReadFile(filepath.Join("..", "..", "architecture", "modules.yaml"))
	if err != nil {
		t.Fatal(err)
	}
	var reg struct {
		Modules map[string]struct {
			Events          []string `yaml:"events"`
			EphemeralEvents []string `yaml:"ephemeral_events"`
		} `yaml:"modules"`
	}
	if err := yaml.Unmarshal(data, &reg); err != nil {
		t.Fatal(err)
	}
	var out []string
	for name, m := range reg.Modules {
		for _, e := range slices.Concat(m.Events, m.EphemeralEvents) {
			out = append(out, name+" "+e)
		}
	}
	slices.Sort(out)
	if len(out) == 0 {
		t.Fatal("the module register declares no events")
	}
	return out
}

// TestRegistryMatchesModuleRegisterEvents: the event registrations of the production registry
// (BuildRegistry(nil), the registry the start check of AZ-P2 reads) are exactly the events and
// ephemeral_events of architecture/modules.yaml, module by module, in both directions, so the
// start check covers every event the module register declares (srv-wire-3).
func TestRegistryMatchesModuleRegisterEvents(t *testing.T) {
	t.Parallel()
	var registered []string
	for _, e := range BuildRegistry(nil).Events() {
		registered = append(registered, e.Module+" "+string(e.Type))
	}
	slices.Sort(registered)
	declared := registerEvents(t)
	for _, d := range declared {
		if _, found := slices.BinarySearch(registered, d); !found {
			t.Errorf("modules.yaml declares %q, but no Register function of moduleRegistrations registers it", d)
		}
	}
	for _, r := range registered {
		if _, found := slices.BinarySearch(declared, r); !found {
			t.Errorf("the registry has %q, which architecture/modules.yaml does not declare for that module", r)
		}
	}
}
