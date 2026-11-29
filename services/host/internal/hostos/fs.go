// SPDX-License-Identifier: Apache-2.0

package hostos

import (
	"io/fs"
	"os"
)

// OSLinkFS is the LinkFS of the operating system, seen with the rights of the calling process.
type OSLinkFS struct{}

// IsLink implements LinkFS: a symbolic link, or on Windows also a junction (a reparse point that
// os.Readlink can read).
func (OSLinkFS) IsLink(path string) (bool, error) {
	fi, err := os.Lstat(path)
	if err != nil {
		return false, err
	}
	return linkMode(fi.Mode(), func() error { _, err := os.Readlink(path); return err }), nil
}

// linkMode reports whether an entry of mode is a link: a symbolic link, or an irregular entry
// whose target readlink reads. Since Go 1.23 os.Lstat reports a Windows junction (a mount point)
// as ModeIrregular without ModeDir, so the mode alone never names it a folder.
func linkMode(mode fs.FileMode, readlink func() error) bool {
	if mode&fs.ModeSymlink != 0 {
		return true
	}
	return mode&fs.ModeIrregular != 0 && readlink() == nil
}

// Readlink implements LinkFS.
func (OSLinkFS) Readlink(path string) (string, error) { return os.Readlink(path) }

// OSResolver is the Resolver of the operating system with the rights of the calling process: the
// helper resolves the places of its session user, the service user the places for all.
type OSResolver struct{}

// Resolve implements Resolver.
func (OSResolver) Resolve(path string) (Resolved, error) { return Resolve(OSLinkFS{}, path) }

// Identity implements Resolver.
func (OSResolver) Identity(path string) (string, error) { return identity(path) }
