// SPDX-License-Identifier: Apache-2.0

package field

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"slices"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Errors gathers the field errors of one check in the order they are found, so a request
// learns every finding at once. A detail names the rule and never the offending value
// (SEC-LOG-4): the value may come from anyone. The patch rules, the component rules and the
// wake-up rules share it; the codes are the constants of this package (06 section 5).
type Errors struct {
	List []errs.FieldError
}

// Add records one field error.
func (c *Errors) Add(pointer, code, detail string) {
	c.List = append(c.List, errs.FieldError{Pointer: pointer, Code: code, Detail: detail})
}

// Failed returns nil without a finding, else one validation_failed with every finding; its message
// is message, or the detail of the first finding when message is empty.
func (c *Errors) Failed(message string) error {
	if len(c.List) == 0 {
		return nil
	}
	if message == "" {
		message = c.List[0].Detail
	}
	return errs.New(errs.CodeValidationFailed, message).WithFields(slices.Clone(c.List)...)
}

// The codes of errors[] that the checks of this file and of CheckValues give (Design notes 4
// and 9; invalid is the generic code next to the codes of 06 5 point 3).
const (
	// Required: a required member is missing or empty.
	Required = "required"
	// TooLong: custom_id has more code points than component.custom_id_max_chars, or a
	// request whose payload does not fit sync.event_payload_max_bytes (M2-17).
	TooLong = "too_long"
	// LimitReached: more components than component.max_per_message or more fields than
	// component.form_max_fields.
	LimitReached = "limit_reached"
	// Invalid: every other rule (unknown member, wrong JSON type, value outside a list,
	// duplicate, bad bounds, rejected characters).
	Invalid = "invalid"
	// ValuesInvalid: the values of an interaction do not fit the definition.
	ValuesInvalid = "interaction_values_invalid"
)

// The field error codes of the option values (06 section 5).
const (
	UnknownMember = "unknown_member"
	InvalidFormat = "invalid_format"
	InvalidEnum   = "invalid_enum"
	NotEnabled    = "not_enabled"
	// TooLarge is the code of option values whose event payload would not fit
	// sync.event_payload_max_bytes (pointer /options).
	TooLarge = "too_large"
)

// DecodeJSON decodes exactly one JSON value with json.Number for numbers, so integers keep every
// digit and the canonical form keeps the literal.
func DecodeJSON(raw []byte) (any, error) {
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	var v any
	if err := dec.Decode(&v); err != nil {
		return nil, err
	}
	if _, err := dec.Token(); err != io.EOF {
		return nil, errors.New("runs: data after the JSON value")
	}
	return v, nil
}

// IDText is the canonical text of id, "" for the zero ID.
func IDText(id ids.ID) string {
	if id.IsZero() {
		return ""
	}
	return id.String()
}

// OneOf reports whether s is one of values.
func OneOf(s string, values []string) bool {
	for _, v := range values {
		if s == v {
			return true
		}
	}
	return false
}

// ErrPayload reports a payload input with a zero ID or an empty required member.
var ErrPayload = errors.New("runs: incomplete event payload")
