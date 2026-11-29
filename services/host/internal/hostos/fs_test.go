// SPDX-License-Identifier: Apache-2.0

package hostos

import (
	"errors"
	"io/fs"
	"testing"
)

// TestLinkMode: a symbolic link is a link; on Windows a junction (a mount point, which os.Lstat
// reports as ModeIrregular without ModeDir since Go 1.23) is a link when os.Readlink reads its
// target. The check once also asked for ModeDir, so a junction in a home that leads outside
// passed as a folder inside it (TM-T29 (k), run 46279677733).
func TestLinkMode(t *testing.T) {
	ok := func() error { return nil }
	no := func() error { return errors.New("not a link") }
	for _, c := range []struct {
		name     string
		mode     fs.FileMode
		readlink func() error
		want     bool
	}{
		{"symbolic link", fs.ModeSymlink, no, true},
		{"junction", fs.ModeIrregular, ok, true},
		{"junction with the mode before Go 1.23", fs.ModeIrregular | fs.ModeDir, ok, true},
		{"other reparse point", fs.ModeIrregular, no, false},
		{"folder", fs.ModeDir, ok, false},
		{"file", 0, ok, false},
	} {
		if got := linkMode(c.mode, c.readlink); got != c.want {
			t.Errorf("%s: %v, want %v", c.name, got, c.want)
		}
	}
}
