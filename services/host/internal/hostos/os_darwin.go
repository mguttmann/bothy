// SPDX-License-Identifier: Apache-2.0

package hostos

import (
	"context"
	"strings"
)

// PtraceScope implements Probe; macOS has no Yama.
func (p UnixProbe) PtraceScope() (int, error) { return -1, nil }

// IntegrityProtectionOff implements Probe: "csrutil status" names System Integrity Protection as
// disabled. Without it macOS lets a debugger of the same user attach to a process with the
// hardened runtime (docs/decisions.d/V1-13.md, V1-13/10).
func (p UnixProbe) IntegrityProtectionOff(ctx context.Context) (bool, error) {
	out, err := p.Runner.Run(ctx, Cmd{Path: "/usr/bin/csrutil", Args: []string{"status"}, Timeout: probeTimeout})
	if err != nil {
		return false, err
	}
	return strings.Contains(string(out.Stdout), "status: disabled"), nil
}

// Platform returns the Users, Security and Probe of macOS.
func Platform(r Runner) (Users, Security, Probe) {
	u := DarwinUsers{Runner: r}
	return u, DarwinSecurity{Runner: r, Users: u}, UnixProbe{Runner: r}
}
