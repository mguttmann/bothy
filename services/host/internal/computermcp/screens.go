// SPDX-License-Identifier: Apache-2.0

package computermcp

import (
	"fmt"
	"strings"

	"github.com/OWNER/bothy/services/host/internal/frame"
)

// The text of the monitors for the agent (decisions.d/FIX-CU-MONITOR.md): which monitor an image
// shows, where the frontmost window is, and the overview of screens.

// geometryText is the size and origin of a monitor in screen space.
func geometryText(w, h, x, y float64) string {
	return fmt.Sprintf("%s x %s at %s, %s", num(w), num(h), num(x), num(y))
}

// num writes a coordinate without a needless fraction.
func num(v float64) string {
	return strings.TrimSuffix(strings.TrimRight(fmt.Sprintf("%.2f", v), "0"), ".")
}

// frontText says where the frontmost window is, seen from the monitor shown.
func frontText(v *frame.ScreenView) string {
	elsewhere := ""
	if v.FrontMonitor != 0 && v.FrontMonitor != v.Monitor {
		elsewhere = fmt.Sprintf(" (not in this image; screenshot with monitor %d shows its monitor)", v.FrontMonitor)
	}
	switch v.Front {
	case frame.FrontVisible:
		return fmt.Sprintf("frontmost window: visible on monitor %d%s", v.FrontMonitor, elsewhere)
	case frame.FrontCovered:
		return fmt.Sprintf("frontmost window: on monitor %d, covered by another window%s", v.FrontMonitor, elsewhere)
	case frame.FrontMinimized:
		return fmt.Sprintf("frontmost window: minimized (its monitor is %d)", v.FrontMonitor)
	case frame.FrontHidden:
		return "frontmost window: not shown on any monitor"
	}
	return "frontmost window: none (the desktop)"
}

// screenText is the line of every image: the monitor shown and where the frontmost window is.
func screenText(v *frame.ScreenView) string {
	main := ""
	if v.Main {
		main = " (main)"
	}
	how := "follows the frontmost window"
	if v.Chosen {
		how = "chosen; screenshot with monitor 0 follows the frontmost window again"
	}
	return fmt.Sprintf("screen: monitor %d of %d%s, %s, %s\n%s", v.Monitor, v.Count, main, geometryText(v.Width, v.Height, v.X, v.Y), how,
		frontText(v))
}

// windowText names a window of the overview by its app, with the marks frontmost and its state.
func windowText(w frame.ScreenWindow) string {
	var marks []string
	if w.Frontmost {
		marks = append(marks, "frontmost")
	}
	if w.State != frame.FrontVisible {
		marks = append(marks, w.State)
	}
	t := w.App.Name
	switch {
	case t == "":
		t = w.App.ID
	case w.App.ID != "":
		t += " (" + w.App.ID + ")"
	}
	if len(marks) > 0 {
		t += " [" + strings.Join(marks, ", ") + "]"
	}
	return t
}

// overviewText lists the monitors with their windows front to back, then the monitor shown.
func overviewText(o *frame.Screens, v *frame.ScreenView) string {
	var b strings.Builder
	fmt.Fprintf(&b, "screens: %d monitor(s), numbered left to right, then top to bottom; windows front to back", len(o.Monitors))
	wins := make([][]string, len(o.Monitors))
	for _, w := range o.Windows {
		if w.Monitor >= 1 && w.Monitor <= int64(len(o.Monitors)) {
			wins[w.Monitor-1] = append(wins[w.Monitor-1], windowText(w))
		}
	}
	for i, m := range o.Monitors {
		main := ""
		if m.Main {
			main = " (main)"
		}
		list := "no app windows"
		if len(wins[i]) > 0 {
			list = strings.Join(wins[i], "; ")
		}
		fmt.Fprintf(&b, "\nmonitor %d%s: %s: %s", i+1, main, geometryText(m.Width, m.Height, m.X, m.Y), list)
	}
	if v != nil {
		b.WriteString("\n" + screenText(v))
	}
	return b.String()
}
