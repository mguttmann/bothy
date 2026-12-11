// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"bytes"
	"encoding/json"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/host/internal/control"
	"github.com/OWNER/bothy/services/host/internal/frame"
)

// Actions of docs/spec/27-computer-use.md 6.4.
const (
	actScreenshot     = "screenshot"
	actZoom           = "zoom"
	actLeftClick      = "left_click"
	actRightClick     = "right_click"
	actMiddleClick    = "middle_click"
	actDoubleClick    = "double_click"
	actTripleClick    = "triple_click"
	actMouseMove      = "mouse_move"
	actCursorPosition = "cursor_position"
	actScroll         = "scroll"
	actType           = "type"
	actKey            = "key"
	actWait           = "wait"
	actScreens        = "screens"
)

// argMonitor is the agent's choice of a monitor for screenshot (decisions.d/FIX-CU-MONITOR.md).
const argMonitor = "monitor"

// Members of args that several actions share.
const (
	argCoordinate = "coordinate"
	argScaleID    = "scale_id"
	argModifiers  = "modifiers"
	argRegion     = "region"
)

// allowedArgs are the members of args per action; scale_id belongs to every action with a
// coordinate or a region (27 6.2: all coordinates are pixels of the screenshot named by scale_id).
var allowedArgs = map[string][]string{
	actScreenshot:     {argMonitor},
	actZoom:           {argRegion, argScaleID},
	actLeftClick:      {argCoordinate, argScaleID, argModifiers},
	actRightClick:     {argCoordinate, argScaleID, argModifiers},
	actMiddleClick:    {argCoordinate, argScaleID, argModifiers},
	actDoubleClick:    {argCoordinate, argScaleID, argModifiers},
	actTripleClick:    {argCoordinate, argScaleID, argModifiers},
	actMouseMove:      {argCoordinate, argScaleID},
	actCursorPosition: {},
	actScroll:         {argCoordinate, argScaleID, "direction", "amount"},
	actType:           {"text"},
	actKey:            {"keys", "repeat"},
	actWait:           {"duration_ms", "until_change"},
	actScreens:        {},
}

// requiredArgs are the members each action needs.
var requiredArgs = map[string][]string{
	actZoom:        {argRegion, argScaleID},
	actLeftClick:   {argCoordinate, argScaleID},
	actRightClick:  {argCoordinate, argScaleID},
	actMiddleClick: {argCoordinate, argScaleID},
	actDoubleClick: {argCoordinate, argScaleID},
	actTripleClick: {argCoordinate, argScaleID},
	actMouseMove:   {argCoordinate, argScaleID},
	actScroll:      {argCoordinate, argScaleID, "direction", "amount"},
	actType:        {"text"},
	actKey:         {"keys"},
	actWait:        {"duration_ms"},
}

var (
	modifierNames = []string{"shift", "ctrl", "alt", "cmd", "win"}
	directions    = []string{"up", "down", "left", "right"}
)

// args are the arguments of an action.
type args struct {
	Coordinate []int64  `json:"coordinate"`
	Region     []int64  `json:"region"`
	ScaleID    int64    `json:"scale_id"`
	Modifiers  []string `json:"modifiers"`
	Direction  string   `json:"direction"`
	Amount     int64    `json:"amount"`
	Text       string   `json:"text"`
	Keys       string   `json:"keys"`
	Repeat     *int64   `json:"repeat"`
	DurationMs int64    `json:"duration_ms"`
	// UntilChange makes a wait without quick wait for a change first (quiet.go, D-CU-speed-3-6).
	UntilChange bool   `json:"until_change"`
	Monitor     *int64 `json:"monitor"`
}

// parseArgs decodes and checks the arguments of action; false means invalid_action.
func (s *csession) parseArgs(action string, raw json.RawMessage) (args, bool) {
	m, ok := argMembers(action, raw)
	if !ok {
		return args{}, false
	}
	var a args
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.DisallowUnknownFields()
	if dec.Decode(&a) != nil {
		return args{}, false
	}
	_, hasCoord := m[argCoordinate]
	_, hasRegion := m[argRegion]
	if hasCoord && len(a.Coordinate) != 2 || hasRegion && len(a.Region) != 4 {
		return args{}, false
	}
	return a, validArgs(action, a, s.o.Settings)
}

// argMembers returns the members of raw when action is known, every member is allowed for it,
// none is null and every required one is present.
func argMembers(action string, raw json.RawMessage) (map[string]json.RawMessage, bool) {
	allowed, known := allowedArgs[action]
	var m map[string]json.RawMessage
	if !known || json.Unmarshal(raw, &m) != nil {
		return nil, false
	}
	for k, v := range m {
		if !slices.Contains(allowed, k) || bytes.Equal(bytes.TrimSpace(v), []byte("null")) {
			return nil, false
		}
	}
	for _, k := range requiredArgs[action] {
		if _, ok := m[k]; !ok {
			return nil, false
		}
	}
	return m, true
}

// validArgs applies the value rules of 27 6.4: known modifiers, a direction and an amount from 1
// up to computer.scroll_amount_max for scroll, a text for type, keys and a repeat up to
// computer.key_repeat_max for key, and a duration up to computer.wait_max for wait.
func validArgs(action string, a args, s control.ComputerSettings) bool {
	if slices.ContainsFunc(a.Modifiers, func(x string) bool { return !slices.Contains(modifierNames, x) }) {
		return false
	}
	switch action {
	case actScroll:
		return slices.Contains(directions, a.Direction) && a.Amount >= 1 && a.Amount <= s.ScrollAmountMax
	case actType:
		return a.Text != ""
	case actKey:
		return a.Keys != "" && (a.Repeat == nil || (*a.Repeat >= 1 && *a.Repeat <= s.KeyRepeatMax))
	case actWait:
		return a.DurationMs >= 0 && a.DurationMs <= s.WaitMaxMs
	case actScreenshot:
		return a.Monitor == nil || *a.Monitor >= 0
	}
	return true
}

// quickPause is the pause after an input action with quick (a batch item before the last one,
// 27 6.4) instead of computer.settle; a shorter computer.settle wins. It gives the screen a moment
// for the next item (a field that takes focus, a menu that opens) without waiting for an image.
const quickPause = 50 * time.Millisecond

// outcome is the result of one action before it is sent.
type outcome struct {
	code    string
	img     []byte
	format  int
	width   int64
	height  int64
	scaleID int64
	cursor  *frame.Point
	view    *frame.ScreenView // the monitor of the image or overview, from a helper that reports it
	screens *frame.Screens    // the overview of screens
	grid    *lumaGrid         // the cell grid of a screenshot an adaptive wait already decoded
}

// act runs one action and sends its result (27 6.4); the helper is asked only after every check
// passed, so a refused action injects nothing.
func (s *csession) act(a frame.Action) {
	s.count(a.Action)
	defer s.reportState(false)
	if a.Action == actScreens {
		// Set before the lock check: a C1 that sent screens knows the members, locked or not.
		s.screensOn = true
	}
	if s.paused() {
		s.sendResult(frame.Result{Seq: a.Seq, Code: CodeScreenLocked, App: s.frontApp()}, nil, 0)
		return
	}
	o := s.run1(a)
	if s.ctx.Err() != nil {
		clear(o.img)
		return
	}
	s.keepGrid(o)
	r := frame.Result{Seq: a.Seq, Code: o.code, Width: o.width, Height: o.height, ScaleID: o.scaleID, App: s.frontApp(), Cursor: o.cursor}
	if s.screensOn && o.code == CodeOK {
		// Only a device that sent screens knows these members; an older one would refuse them.
		r.Screen, r.Screens = o.view, o.screens
	}
	s.sendResult(r, o.img, o.format)
}

// keepGrid remembers the cell grid of a screenshot the result carries, the image before the next
// adaptive wait (decisions.d/CU-speed-3.md); a zoom or a result without an image keeps the last.
func (s *csession) keepGrid(o outcome) {
	if o.code != CodeOK || o.format != formatJPEG || len(o.img) == 0 {
		return
	}
	if o.grid != nil {
		s.lastGrid, s.inputSince = o.grid, false
		return
	}
	if g, ok := lumaOf(o.img); ok {
		s.lastGrid, s.inputSince = &g, false
	}
}

// run1 executes a and returns its outcome; quick drops the image of an input action and of wait
// (27 6.4). wait without quick ends early on a quiet screen (quiet.go).
func (s *csession) run1(a frame.Action) outcome {
	ar, ok := s.parseArgs(a.Action, a.Args)
	if !ok {
		return outcome{code: CodeInvalidAction}
	}
	switch a.Action {
	case actScreenshot:
		return s.capture(nil, -1, ar.Monitor)
	case actScreens:
		return s.screens()
	case actZoom:
		r, code := s.scale.Region(ar.ScaleID, ar.Region[0], ar.Region[1], ar.Region[2], ar.Region[3])
		if code != "" {
			return outcome{code: code}
		}
		return s.capture(&r, ar.ScaleID, nil)
	case actCursorPosition:
		return s.position()
	case actWait:
		d := time.Duration(ar.DurationMs) * time.Millisecond
		if a.Quick {
			// A wait before the last batch item waits its full time: the items after it act
			// without an image, so a screen that is still blank must not end it (D-CU-speed-2-7).
			s.sleep(d)
			return outcome{code: CodeOK}
		}
		o, end := s.quiet(d, quietIdleWait, ar.UntilChange)
		switch end {
		case quietGone:
			return outcome{code: CodeOK}
		case quietStable:
			return o
		case quietCapped:
		}
		return s.capture(nil, -1, nil)
	}
	return s.input(a.Action, ar, a.Quick)
}

// input runs an action that injects input (do), then the automatic image when
// computer.auto_screenshot is on, after the screen became quiet but at most computer.settle
// (quiet.go); with quick only the pause of quickPause and no image.
func (s *csession) input(action string, ar args, quick bool) outcome {
	d := Do{Op: OpDo, Action: action, Modifiers: ar.Modifiers, Direction: ar.Direction, Amount: ar.Amount, Text: ar.Text, Keys: ar.Keys, View: true}
	if ar.Repeat != nil {
		d.Repeat = *ar.Repeat
	}
	if ar.Coordinate != nil {
		p, code := s.scale.ToScreen(ar.ScaleID, ar.Coordinate[0], ar.Coordinate[1])
		if code != "" {
			return outcome{code: code}
		}
		d.X, d.Y = &p.X, &p.Y
	}
	if s.paused() {
		// A lock that arrived after the action was taken from the queue: nothing is injected
		// (Design note 4; the helper checks the lock before every injection as well).
		return outcome{code: CodeScreenLocked}
	}
	d.Seq = s.m.c.Helper.NextSeq()
	// Input may change the screen from here on: the last image is no longer the one before the
	// next wait with until_change (quiet.go).
	s.inputSince = true
	r, err := s.m.c.Helper.Request(s.ctx, d.Seq, d)
	if err != nil {
		return outcome{code: CodeOSRefused}
	}
	s.observe(r.Done)
	if r.Done.Code != CodeOK || !s.o.Settings.AutoScreenshot {
		return outcome{code: r.Done.Code}
	}
	settle := time.Duration(s.o.Settings.SettleMs) * time.Millisecond
	if quick {
		s.sleep(min(settle, quickPause))
		return outcome{code: CodeOK}
	}
	o, end := s.quiet(settle, quietIdleSettle, false)
	switch end {
	case quietGone:
		return outcome{code: CodeOK}
	case quietStable:
		return o
	case quietCapped:
	}
	if o := s.capture(nil, -1, nil); o.code == CodeOK {
		return o
	}
	return outcome{code: CodeOK}
}

// observe records the screen and app of a done.
func (s *csession) observe(d Done) {
	if d.Screen.Width > 0 && d.Screen.Height > 0 {
		s.scale.Observe(d.Screen)
	}
	s.seeApp(d.App)
}

// capture asks the helper for a screenshot (JPEG) or, with region, a zoom (PNG); a screenshot gets
// the scale ID of its geometry, a zoom keeps zoomID, the screenshot space of its region (27 6.4).
// monitor, when set, is the agent's choice of a monitor (decisions.d/FIX-CU-MONITOR.md).
func (s *csession) capture(region *Rect, zoomID int64, monitor *int64) outcome {
	set := s.o.Settings
	if monitor != nil && !s.helperViews() {
		// An older helper would ignore the choice and show another monitor than asked.
		return outcome{code: CodeInvalidAction}
	}
	c := Capture{Op: OpCapture, MaxEdge: set.ImageMaxEdge, Format: frame.FormatJPEG, Quality: set.JPEGQuality, Region: region, Monitor: monitor,
		View: true}
	format := formatJPEG
	if region != nil {
		c.Format, c.Quality, format = frame.FormatPNG, 100, formatPNG
	}
	c.Seq = s.m.c.Helper.NextSeq()
	began := s.m.c.Clock.Now()
	r, err := s.m.c.Helper.Request(s.ctx, c.Seq, c)
	if region == nil {
		s.captureCost.Store(int64(s.m.c.Clock.Now().Sub(began)))
	}
	if err != nil {
		return outcome{code: CodeOSRefused}
	}
	s.observe(r.Done)
	if r.Done.Code != CodeOK || r.Done.Image == nil || len(r.Image) == 0 || r.Done.Image.Width <= 0 || r.Done.Image.Height <= 0 ||
		r.Done.Image.Format != c.Format {
		clear(r.Image)
		code := r.Done.Code
		if code == CodeOK {
			code = CodeOSRefused
		}
		return outcome{code: code}
	}
	id := zoomID
	if region == nil {
		id = s.scale.Assign(r.Done.Screen, r.Done.Image.Width, r.Done.Image.Height)
	}
	return outcome{code: CodeOK, img: r.Image, format: format, width: r.Done.Image.Width, height: r.Done.Image.Height, scaleID: id,
		view: viewOf(r.Done)}
}

// screens asks the helper for the overview of the monitors and windows (decisions.d/FIX-CU-MONITOR.md).
func (s *csession) screens() outcome {
	if !s.helperViews() {
		// An older helper closes the channel at the unknown op screens; the host refuses instead.
		return outcome{code: CodeOSRefused}
	}
	seq := s.m.c.Helper.NextSeq()
	r, err := s.m.c.Helper.Request(s.ctx, seq, ScreensMsg{Op: OpScreens, Seq: seq})
	if err != nil {
		return outcome{code: CodeOSRefused}
	}
	s.observe(r.Done)
	if r.Done.Code != CodeOK {
		return outcome{code: r.Done.Code}
	}
	v, o := viewOf(r.Done), overviewOf(r.Done.Screens)
	if v == nil || o == nil {
		return outcome{code: CodeOSRefused}
	}
	return outcome{code: CodeOK, view: v, screens: o}
}

// helperViews reports whether the helper knows the monitors; before its first answer with a view
// it asks for the pointer position with view once to find out.
func (s *csession) helperViews() bool {
	h := s.m.c.Helper
	if h.Views() {
		return true
	}
	seq := h.NextSeq()
	r, err := h.Request(s.ctx, seq, Position{Op: OpPosition, Seq: seq, View: true})
	if err != nil {
		return false
	}
	s.observe(r.Done)
	return r.Done.View != nil
}

// viewOf returns the member screen of cu_result from a done, nil when the helper reported no view
// or one that does not fit (it is never passed on half checked).
func viewOf(d Done) *frame.ScreenView {
	v := d.View
	if v == nil {
		return nil
	}
	sv := &frame.ScreenView{Monitor: v.Monitor, Count: v.Count, Main: v.Main, Chosen: v.Chosen, X: d.Screen.X, Y: d.Screen.Y,
		Width: d.Screen.Width, Height: d.Screen.Height, Front: v.Front, FrontMonitor: v.FrontMonitor}
	if !frame.ValidScreenView(sv) {
		return nil
	}
	return sv
}

// overviewOf returns the member screens of cu_result from the overview of a done, nil when it is
// missing or does not fit.
func overviewOf(o *Overview) *frame.Screens {
	if o == nil {
		return nil
	}
	out := &frame.Screens{Monitors: make([]frame.ScreenMonitor, 0, len(o.Monitors)), Windows: make([]frame.ScreenWindow, 0, len(o.Windows))}
	for _, m := range o.Monitors {
		out.Monitors = append(out.Monitors, frame.ScreenMonitor{X: m.X, Y: m.Y, Width: m.Width, Height: m.Height, Scale: m.Scale, Main: m.Main})
	}
	for _, w := range o.Windows {
		out.Windows = append(out.Windows, frame.ScreenWindow{App: frame.App{ID: w.App.ID, Name: w.App.Name}, Monitor: w.Monitor, State: w.State,
			Frontmost: w.Frontmost})
	}
	if !frame.ValidScreens(out) {
		return nil
	}
	return out
}

// position answers cursor_position from the helper's pointer position in pixels of the current
// screenshot geometry; without one it takes a capture first to learn it and drops the image.
func (s *csession) position() outcome {
	seq := s.m.c.Helper.NextSeq()
	r, err := s.m.c.Helper.Request(s.ctx, seq, Position{Op: OpPosition, Seq: seq, View: true})
	if err != nil {
		return outcome{code: CodeOSRefused}
	}
	s.observe(r.Done)
	if r.Done.Code != CodeOK || r.Done.Cursor == nil {
		return outcome{code: r.Done.Code}
	}
	id := s.scale.Current()
	if id == 0 {
		o := s.capture(nil, -1, nil)
		clear(o.img)
		if o.code != CodeOK {
			return outcome{code: o.code}
		}
		id = o.scaleID
	}
	p, ok := s.scale.ToImage(id, *r.Done.Cursor)
	if !ok {
		return outcome{code: CodeStaleScreenshot}
	}
	return outcome{code: CodeOK, scaleID: id, cursor: &p}
}

// sleep waits d unless the session ends; false when it ended.
func (s *csession) sleep(d time.Duration) bool {
	if d <= 0 {
		return s.ctx.Err() == nil
	}
	t := s.m.c.Clock.NewTimer(d)
	defer t.Stop()
	select {
	case <-t.C():
		return true
	case <-s.ctx.Done():
		return false
	}
}
