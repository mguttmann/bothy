// SPDX-License-Identifier: Apache-2.0

package domain_test

import (
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/notify/domain"
)

// TestKind_Fallback holds the kinds of 13 4.7 (V3-NOTIFY-FALLBACK/1): mention, dm, run_done,
// run_failed and input_needed get a fallback push; message, security, admin, wake_ended, the
// badge sync and an unknown kind do not.
func TestKind_Fallback(t *testing.T) {
	t.Parallel()
	want := []domain.Kind{domain.KindMention, domain.KindDM, domain.KindRunDone, domain.KindRunFailed, domain.KindInputNeeded}
	for _, k := range append(domain.Kinds(), domain.KindSync, domain.Kind("x")) {
		if got := k.Fallback(); got != slices.Contains(want, k) {
			t.Errorf("%s.Fallback() = %v", k, got)
		}
	}
}

// TestFallbackRegistrations: the registrations of the devices with a gateway route of a sent
// hint of a fallback kind, in device order; nothing for a pushed device, a device without
// registrations, a kind without fallback or a decision other than send.
func TestFallbackRegistrations(t *testing.T) {
	t.Parallel()
	reg2 := testID(0x34)
	twoRegs := domain.Device{ID: tabletID, Platform: domain.PlatformAndroid, Registrations: []ids.ID{tabletReg, reg2}}
	cases := []struct {
		name    string
		kind    domain.Kind
		devices []domain.Device
		want    []ids.ID
	}{
		{"connected phone", domain.KindMention, []domain.Device{connected(phone(), false, otherThreadID), desktop()}, []ids.ID{phoneReg}},
		{"pushed phone gets no fallback", domain.KindDM, []domain.Device{phone(), connected(desktop(), true)}, nil},
		{"connected devices in order", domain.KindRunDone,
			[]domain.Device{connected(twoRegs, true), phone(), connected(desktop(), true), connected(domain.Device{ID: laptopID, Platform: domain.PlatformWindows, Registrations: []ids.ID{laptopReg}}, true)},
			[]ids.ID{tabletReg, reg2, laptopReg}},
		{"connected device without registration", domain.KindInputNeeded, []domain.Device{connected(desktop(), false)}, nil},
		{"run_failed", domain.KindRunFailed, []domain.Device{connected(phone(), true)}, []ids.ID{phoneReg}},
		{"message stays at most once", domain.KindMessage, []domain.Device{connected(phone(), true)}, nil},
		{"wake_ended stays at most once", domain.KindWakeEnded, []domain.Device{connected(phone(), true)}, nil},
		{"security stays at most once", domain.KindSecurity, []domain.Device{connected(phone(), true)}, nil},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			t.Parallel()
			in := facts(c.kind)
			in.Devices = c.devices
			d := mustDecide(t, in)
			if d.Outcome != domain.OutcomeSend {
				t.Fatalf("outcome %s, want send", d.Outcome)
			}
			before := slices.Clone(in.Devices[0].Registrations)
			got := domain.FallbackRegistrations(in, d)
			if !slices.Equal(got, c.want) {
				t.Errorf("FallbackRegistrations = %v, want %v", got, c.want)
			}
			if len(got) > 0 {
				got[0] = ids.ID{}
				if !slices.Equal(in.Devices[0].Registrations, before) {
					t.Error("the result shares the registrations of the input")
				}
			}
		})
	}
	t.Run("no send, no fallback", func(t *testing.T) {
		t.Parallel()
		in := facts(domain.KindMention)
		in.Devices = []domain.Device{connected(phone(), false, threadID)}
		d := mustDecide(t, in)
		if d.Outcome != domain.OutcomeNone {
			t.Fatalf("outcome %s, want none (active in the thread)", d.Outcome)
		}
		if got := domain.FallbackRegistrations(in, d); got != nil {
			t.Errorf("FallbackRegistrations of a none = %v", got)
		}
	})
}
