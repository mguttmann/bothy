// SPDX-License-Identifier: Apache-2.0

package token

// OptionValue is one submitted option value (schema CommandOptionValue).
type OptionValue struct {
	Name, Value string
}

// OptionValuePayload is the schema CommandOptionValue.
type OptionValuePayload struct {
	Name  string `json:"name"`
	Value string `json:"value"`
}

// OptionPayloads converts values; never nil, so the member options is an array.
func OptionPayloads(values []OptionValue) []OptionValuePayload {
	out := make([]OptionValuePayload, 0, len(values))
	for _, v := range values {
		out = append(out, OptionValuePayload(v))
	}
	return out
}
