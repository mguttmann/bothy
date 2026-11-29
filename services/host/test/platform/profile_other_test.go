// SPDX-License-Identifier: Apache-2.0

//go:build platform && !windows

package platform

import "testing"

// createWindowsProfile and deleteWindowsProfile exist only on Windows (profile_windows_test.go).
func createWindowsProfile(string) error { return nil }

func deleteWindowsProfile(string) error { return nil }

// adminOwned is a no-op on Linux and macOS: root owns what the suite creates.
func adminOwned(string) error { return nil }

// removeWindowsAccount and closeToOwner exist only on Windows (profile_windows_test.go).
func removeWindowsAccount(*testing.T, string) {}

func closeToOwner(*testing.T, string, string) {}

func forgetWindowsProfile(*testing.T, string) {}
