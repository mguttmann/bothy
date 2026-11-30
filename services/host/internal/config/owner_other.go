// SPDX-License-Identifier: Apache-2.0

//go:build !windows

package config

// keepOwner is needed on Windows only: on Linux and macOS the configuration is written as root.
func keepOwner(string, string) error { return nil }
