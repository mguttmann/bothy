// SPDX-License-Identifier: Apache-2.0

package app

import (
	"fmt"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/textcheck"
)

// subjectService is the log subject without an ID.
const subjectService = "service"

// checkReport checks what the contract cannot say about a report, before anything is written.
func checkReport(r cloud.Report, now time.Time) error {
	if err := checkAccounts(r, now); err != nil {
		return err
	}
	for i, c := range r.Sessions {
		if err := checkSession(fmt.Sprintf("/sessions/%d", i), c); err != nil {
			return err
		}
	}
	for i, e := range r.Log {
		at := fmt.Sprintf("/log/%d", i)
		if (e.Subject == subjectService) != e.SubjectID.IsZero() {
			return invalid(at+"/subject_id", "present exactly when the subject is no service")
		}
		if err := checkPast(at+"/occurred_at", e.OccurredAt); err != nil {
			return err
		}
	}
	return nil
}

// checkAccounts checks the accounts of a report, each for itself and against the others.
func checkAccounts(r cloud.Report, now time.Time) error {
	removed := map[ids.ID]bool{}
	for _, id := range r.RemovedAccounts {
		removed[id] = true
	}
	active := false
	for i, a := range r.Accounts {
		at := fmt.Sprintf("/accounts/%d", i)
		if removed[a.ID] {
			return invalid(at+"/id", "the same report removes this account")
		}
		if a.LocalLogin == cloud.LoginActive {
			if active {
				return invalid(at+"/local_login", "only one account can be the active login")
			}
			active = true
		}
		if err := checkAccount(at, a, now); err != nil {
			return err
		}
	}
	return nil
}

func checkAccount(at string, a cloud.Account, now time.Time) error {
	if err := checkText(at+"/label", a.Label); err != nil {
		return err
	}
	if !a.Usage.ReadAt.IsZero() {
		if err := checkPast(at+"/usage/read_at", a.Usage.ReadAt); err != nil {
			return err
		}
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
	if _, ok := domain.StateOf(c.State); !ok {
		return invalid(at+"/state", "unknown state")
	}
	if err := checkText(at+"/branch", c.Branch); err != nil {
		return err
	}
	return checkPast(at+"/changed_at", c.ChangedAt)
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
