// SPDX-License-Identifier: Apache-2.0

// Package field holds what the rules of the runs domain share: Errors gathers the field errors of
// one check in the order they are found, so a request learns every finding at once; the codes of
// errors[] (06 section 5) are its constants; DecodeJSON, OneOf, IDText and ErrPayload are the small
// decoding and payload helpers the patch, component, wake-up and payload rules use alike.
//
// It is the lowest package of the domain: it imports only the standard library and kernel-core
// and no other part of runs.
package field
