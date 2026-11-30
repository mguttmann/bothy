// SPDX-License-Identifier: Apache-2.0

package config

import (
	"errors"
	"fmt"

	"golang.org/x/sys/windows"
)

// keepOwner gives the new file tmp the owner of the file at path, which it is about to replace.
// Without UAC (the built-in administrator) a file belongs to the account that created it, which
// HD10 does not trust, so the host service refused its start after session-user add or remove
// (V1-13/24). A missing file at path leaves tmp as it is.
func keepOwner(path, tmp string) error {
	sd, err := windows.GetNamedSecurityInfo(path, windows.SE_FILE_OBJECT, windows.OWNER_SECURITY_INFORMATION)
	if err != nil {
		if errors.Is(err, windows.ERROR_FILE_NOT_FOUND) {
			return nil
		}
		return fmt.Errorf("write configuration: owner: %w", err)
	}
	owner, _, err := sd.Owner()
	if err != nil {
		return fmt.Errorf("write configuration: owner: %w", err)
	}
	if err := windows.SetNamedSecurityInfo(tmp, windows.SE_FILE_OBJECT, windows.OWNER_SECURITY_INFORMATION, owner, nil, nil, nil); err != nil {
		return fmt.Errorf("write configuration: owner: %w", err)
	}
	return nil
}
