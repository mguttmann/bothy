// SPDX-License-Identifier: Apache-2.0

package domain

import "strings"

// The values of the port cloud that the resolution returns; a domain package imports no port
// (docs/spec/02-architecture.md 3), so TestResolve holds them as text.
const (
	placeCloud    = "cloud"
	placeLocal    = "local"
	sourceThread  = "thread"
	sourceChannel = "channel"
	sourceDefault = "default"
)

// cloudRefPrefix starts the session ID of a cloud session (28 section 2); a session on the host
// has a reference of another form.
const cloudRefPrefix = "session_"

// Resolve applies the inheritance of 28 section 16.2: the switch of the thread, else the one of
// its channel, else the default. "" means: no switch on that level.
func Resolve(thread, channel, def string) (place, source string) {
	switch {
	case thread != "":
		return thread, sourceThread
	case channel != "":
		return channel, sourceChannel
	default:
		return def, sourceDefault
	}
}

// PlaceOfSession returns the place of an existing session from its reference.
func PlaceOfSession(ref string) string {
	if strings.HasPrefix(ref, cloudRefPrefix) {
		return placeCloud
	}
	return placeLocal
}
