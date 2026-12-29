// SPDX-License-Identifier: Apache-2.0

package app

import (
	"strings"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/textcheck"
)

// subjectService is the log subject without an ID.
const subjectService = "service"

// noID refuses the zero UUID, which names nothing.
const noID = "not the zero UUID"

func checkAccount(at string, a cloud.Account, now time.Time) error {
	if a.ID.IsZero() {
		return invalid(at+"/id", noID)
	}
	if strings.Contains(a.Label, "@") {
		return invalid(at+"/label", "a name and no address")
	}
	if err := checkText(at+"/label", a.Label); err != nil {
		return err
	}
	if !a.Usage.ReadAt.IsZero() {
		if err := checkPast(at+"/usage/read_at", a.Usage.ReadAt); err != nil {
			return err
		}
	}
	if err := checkPast(at+"/local_login_since", a.LocalLoginSince); err != nil {
		return err
	}
	for _, f := range []struct {
		pointer string
		t       time.Time
	}{
		{"/usage/five_hour/resets_at", a.Usage.FiveHour.ResetsAt}, {"/usage/seven_day/resets_at", a.Usage.SevenDay.ResetsAt},
		{"/login_expires_at", a.LoginExpiresAt},
	} {
		if !f.t.IsZero() && !domain.PlausibleTime(f.t, now) {
			return invalid(at+f.pointer, "the time is out of range")
		}
	}
	return nil
}

func checkSession(at string, c cloud.SessionReport) error {
	if c.ID.IsZero() {
		return invalid(at+"/id", noID)
	}
	if c.Branch != "" {
		if !domain.ValidBranch(c.Branch) {
			return invalid(at+"/branch", "no name of a branch")
		}
		if err := checkText(at+"/branch", c.Branch); err != nil {
			return err
		}
	}
	if c.SessionRef != "" && !domain.ValidSessionRef(c.SessionRef) {
		return invalid(at+"/session_ref", "no session ID")
	}
	if c.UnclearMessageID != "" && (c.State != domain.StateMessageUnclear || !domain.ValidMessageID(c.UnclearMessageID)) {
		return invalid(at+"/unclear_message_id", "32 hex digits, and only with the state message_unclear")
	}
	return checkPast(at+"/changed_at", c.ChangedAt)
}

func checkLog(at string, e cloud.LogEntry) error {
	if e.ID.IsZero() {
		return invalid(at+"/id", noID)
	}
	if (e.Subject == subjectService) != e.SubjectID.IsZero() {
		return invalid(at+"/subject_id", "present exactly when the subject is no service")
	}
	return checkPast(at+"/occurred_at", e.OccurredAt)
}

// checkPast refuses a time before the first possible report. One ahead of the clock is no error:
// it counts as now.
func checkPast(pointer string, t time.Time) error {
	if !domain.PlausibleTime(t, t) {
		return invalid(pointer, "the time is out of range")
	}
	return nil
}

// checkText refuses control and bidi characters and the known forms of a secret, which must never
// be stored here (28 section 9). The answer never repeats the text.
func checkText(pointer, s string) error {
	if textcheck.DisplayText(s) != nil {
		return invalid(pointer, "control characters are not allowed")
	}
	if domain.LooksLikeSecret(s) {
		return invalid(pointer, "the text has the form of a token")
	}
	return nil
}
