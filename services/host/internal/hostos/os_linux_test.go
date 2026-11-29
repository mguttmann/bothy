// SPDX-License-Identifier: Apache-2.0

package hostos

import (
	"context"
	"testing"
)

// TestIntegrityProtectionOffOnLinux: System Integrity Protection is a macOS feature, so the probe
// of Linux never reports it off and runs no program (V1-13/13).
func TestIntegrityProtectionOffOnLinux(t *testing.T) {
	off, err := UnixProbe{}.IntegrityProtectionOff(context.Background())
	if off || err != nil {
		t.Errorf("IntegrityProtectionOff = %v, %v; want false, nil", off, err)
	}
}
