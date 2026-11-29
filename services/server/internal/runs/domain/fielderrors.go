// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"slices"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// fieldErrors gathers the field errors of one check in the order they are found, so a request
// learns every finding at once. A detail names the rule and never the offending value
// (SEC-LOG-4): the value may come from anyone. The patch rules, the component rules and the
// wake-up rules share it; the codes are the constants of this package (06 section 5).
type fieldErrors struct {
	list []errs.FieldError
}

// add records one field error.
func (c *fieldErrors) add(pointer, code, detail string) {
	c.list = append(c.list, errs.FieldError{Pointer: pointer, Code: code, Detail: detail})
}

// failed returns nil without a finding, else one validation_failed with every finding; its message
// is message, or the detail of the first finding when message is empty.
func (c *fieldErrors) failed(message string) error {
	if len(c.list) == 0 {
		return nil
	}
	if message == "" {
		message = c.list[0].Detail
	}
	return errs.New(errs.CodeValidationFailed, message).WithFields(slices.Clone(c.list)...)
}
