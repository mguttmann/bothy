// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"bytes"
	"context"
	"image"
	"image/color"
	"image/jpeg"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/host/internal/frame"
)

// testScreen renders a 1280x832 screen: a light page, a dark block whose left edge is at blockX
// (a page or a dialog that changes), and a caret of 2x16 pixels when caret is set.
func testScreen(t *testing.T, blockX int, caret bool) []byte {
	t.Helper()
	m := image.NewRGBA(image.Rect(0, 0, 1280, 832))
	for y := 0; y < 832; y++ {
		for x := 0; x < 1280; x++ {
			c := color.RGBA{R: 240, G: 240, B: 240, A: 255}
			if x >= blockX && x < blockX+400 && y >= 200 && y < 600 {
				c = color.RGBA{R: 30, G: 60, B: 120, A: 255}
			}
			if caret && x >= 100 && x < 102 && y >= 100 && y < 116 {
				c = color.RGBA{A: 255}
			}
			m.Set(x, y, c)
		}
	}
	var b bytes.Buffer
	if err := jpeg.Encode(&b, m, &jpeg.Options{Quality: 80}); err != nil {
		t.Fatal(err)
	}
	return b.Bytes()
}

// testScreenBlock renders a light 1280x832 screen with a square of edge pixels at 600,300, dark
// when dark is set.
func testScreenBlock(t *testing.T, edge int, dark bool) []byte {
	t.Helper()
	m := image.NewRGBA(image.Rect(0, 0, 1280, 832))
	for y := 0; y < 832; y++ {
		for x := 0; x < 1280; x++ {
			c := color.RGBA{R: 240, G: 240, B: 240, A: 255}
			if dark && x >= 600 && x < 600+edge && y >= 300 && y < 300+edge {
				c = color.RGBA{R: 20, G: 20, B: 20, A: 255}
			}
			m.Set(x, y, c)
		}
	}
	var b bytes.Buffer
	if err := jpeg.Encode(&b, m, &jpeg.Options{Quality: 80}); err != nil {
		t.Fatal(err)
	}
	return b.Bytes()
}

func gridOf(t *testing.T, img []byte) lumaGrid {
	t.Helper()
	g, ok := lumaOf(img)
	if !ok {
		t.Fatal("no grid")
	}
	return g
}

func TestLumaDiffers(t *testing.T) {
	page := testScreen(t, 100, false)
	if gridOf(t, page).differs(gridOf(t, testScreen(t, 100, false))) {
		t.Error("the same screen differs")
	}
	if gridOf(t, page).differs(gridOf(t, testScreen(t, 100, true))) {
		t.Error("a blinking caret counts as a change")
	}
	if !gridOf(t, page).differs(gridOf(t, testScreen(t, 700, false))) {
		t.Error("a moved block does not count as a change")
	}
	small := gridOf(t, page)
	small.pw--
	if !gridOf(t, page).differs(small) {
		t.Error("another size does not count as a change")
	}
	if _, ok := lumaOf([]byte{0xab, 0xcd}); ok {
		t.Error("no JPEG decoded")
	}
}

// vclock is a virtual clock: sleep advances it, a look costs lookCost and sees the screen of
// screenAt at the time the look starts.
type vclock struct {
	t        *testing.T
	start    time.Time
	now      time.Time
	lookCost time.Duration
	screenAt func(time.Duration) []byte
	looks    int
	fail     bool
	ended    bool
}

func newVclock(t *testing.T, cost time.Duration, screenAt func(time.Duration) []byte) *vclock {
	s := time.Date(2026, 11, 28, 12, 0, 0, 0, time.UTC)
	return &vclock{t: t, start: s, now: s, lookCost: cost, screenAt: screenAt}
}

func (v *vclock) waiter() quietWaiter {
	return quietWaiter{
		now: func() time.Time { return v.now },
		sleep: func(d time.Duration) bool {
			if d > 0 {
				v.now = v.now.Add(d)
			}
			return !v.ended
		},
		look: func() (outcome, bool) {
			v.looks++
			img := bytes.Clone(v.screenAt(v.now.Sub(v.start))) // the waiter clears every look it drops
			v.now = v.now.Add(v.lookCost)
			if v.fail {
				return outcome{code: CodeScreenLocked}, false
			}
			return outcome{code: CodeOK, img: img}, true
		},
		cost: func() time.Duration { return v.lookCost },
	}
}

func (v *vclock) elapsed() time.Duration { return v.now.Sub(v.start) }

func TestQuietWait(t *testing.T) {
	still := testScreen(t, 100, false)
	moved := testScreen(t, 700, false)
	caret := testScreen(t, 100, true)
	// frames alternates two screens every 40 ms: a video or a game.
	frames := func(d time.Duration) []byte {
		if d/(40*time.Millisecond)%2 == 0 {
			return still
		}
		return moved
	}
	// banner is a still page with a block of 120x120 pixels that changes every 80 ms.
	bannerA, bannerB := testScreenBlock(t, 120, false), testScreenBlock(t, 120, true)
	banner := func(d time.Duration) []byte {
		if d/(80*time.Millisecond)%2 == 0 {
			return bannerA
		}
		return bannerB
	}
	cases := []struct {
		name        string
		limit, idle time.Duration
		cost        time.Duration
		screenAt    func(time.Duration) []byte
		fail        bool
		end         quietEnd
		from, to    time.Duration
	}{
		{name: "still screen ends after the idle time", limit: 5 * time.Second, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, end: quietStable, from: quietIdleWait, to: quietIdleWait + 200*time.Millisecond},
		{name: "a page that arrives ends quietFor after it", limit: 5 * time.Second, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(d time.Duration) []byte {
				if d < 800*time.Millisecond {
					return still
				}
				return moved
			}, end: quietStable, from: 800*time.Millisecond + quietFor, to: 800*time.Millisecond + quietFor + 250*time.Millisecond},
		{name: "a blinking caret does not keep the wait open", limit: 5 * time.Second, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(d time.Duration) []byte {
				if d/(500*time.Millisecond)%2 == 0 {
					return still
				}
				return caret
			}, end: quietStable, from: quietIdleWait, to: quietIdleWait + 200*time.Millisecond},
		{name: "a video runs to the limit and no longer", limit: 3 * time.Second, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: frames, end: quietCapped, from: 3 * time.Second, to: 3 * time.Second},
		{name: "an animated banner runs to the limit and no longer", limit: 1500 * time.Millisecond, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: banner, end: quietCapped, from: 1500 * time.Millisecond, to: 1500 * time.Millisecond},
		{name: "a failed look waits the limit as before", limit: 2 * time.Second, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, fail: true, end: quietCapped, from: 2 * time.Second, to: 2 * time.Second},
		{name: "settle of a still screen", limit: 500 * time.Millisecond, idle: quietIdleSettle, cost: 30 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, end: quietStable, from: quietIdleSettle, to: quietIdleSettle + 100*time.Millisecond},
		{name: "settle with a look too slow for its limit sleeps the limit", limit: 500 * time.Millisecond, idle: quietIdleSettle, cost: 600 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, end: quietCapped, from: 500 * time.Millisecond, to: 500 * time.Millisecond},
		{name: "a wait shorter than the floor", limit: 50 * time.Millisecond, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, end: quietCapped, from: 50 * time.Millisecond, to: 50 * time.Millisecond},
		{name: "wait 0", limit: 0, idle: quietIdleWait, cost: 30 * time.Millisecond,
			screenAt: func(time.Duration) []byte { return still }, end: quietCapped, from: 0, to: 0},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			v := newVclock(t, c.cost, c.screenAt)
			v.fail = c.fail
			o, end := v.waiter().run(c.limit, c.idle)
			if end != c.end {
				t.Fatalf("end %d, want %d", end, c.end)
			}
			if got := v.elapsed(); got < c.from || got > c.to {
				t.Errorf("took %v, want %v to %v", got, c.from, c.to)
			}
			if got := v.elapsed(); got > c.limit {
				t.Errorf("took %v, longer than the limit %v", got, c.limit)
			}
			if c.end == quietStable && (o.code != CodeOK || len(o.img) == 0) {
				t.Errorf("a quiet end without the last look: %+v", o.code)
			}
			if c.end != quietStable && o.img != nil {
				t.Error("an image without a quiet end")
			}
		})
	}
}

// TestQuietWaitLateLook: a look whose duration was not known ends after the limit; it is the
// result, not followed by one more capture.
func TestQuietWaitLateLook(t *testing.T) {
	still := testScreen(t, 100, false)
	v := newVclock(t, 600*time.Millisecond, func(time.Duration) []byte { return still })
	w := v.waiter()
	w.cost = func() time.Duration { return 0 }
	o, end := w.run(500*time.Millisecond, quietIdleSettle)
	if end != quietStable || len(o.img) == 0 || v.looks != 1 {
		t.Errorf("end %d with %d image bytes after %d looks", end, len(o.img), v.looks)
	}
	if got := v.elapsed(); got != quietFloor+600*time.Millisecond {
		t.Errorf("took %v", got)
	}
}

func TestQuietWaitSessionEnds(t *testing.T) {
	still := testScreen(t, 100, false)
	v := newVclock(t, 30*time.Millisecond, func(time.Duration) []byte { return still })
	v.ended = true
	if _, end := v.waiter().run(5*time.Second, quietIdleWait); end != quietGone {
		t.Errorf("end %d, want gone", end)
	}
	if v.looks != 0 {
		t.Errorf("%d looks after the end", v.looks)
	}
}

// TestQuietInSession is the adaptive wait through a session and the helper channel: a still
// screen ends a wait of 5 s and the settle of a click early with the image of the last look, a
// quick wait keeps its full time, and a screen that keeps changing runs to the limit.
func TestQuietInSession(t *testing.T) {
	r := newRig(t)
	fh := r.connect(hello())
	still, moved := testScreen(t, 100, false), testScreen(t, 700, false)
	fh.set(func(f *fakeHelper) { f.img, f.imgW, f.imgH = still, 1280, 832 })
	r.waitState(func(s HelperState) bool { return s.Connected })
	const settle = 3 * time.Second
	op := openOp(sidA)
	op.Settings.SettleMs = settle.Milliseconds()
	r.m.Open(context.Background(), op, r.n)
	d, ok := r.handshake(sidA, nil)
	if !ok {
		t.Fatalf("handshake refused: %v", r.n.endedOf(sidA))
	}
	if st := d.state(); st.State != frame.StateActive {
		t.Fatalf("first cu_state %+v", st)
	}
	timed := func(name, args string, quick bool) (frame.Result, []byte, time.Duration) {
		start := time.Now()
		res, img, _ := d.send(name, args, quick)
		return res, img, time.Since(start)
	}
	first, img, took := timed(actWait, `{"duration_ms":5000}`, false)
	if first.Code != CodeOK || !bytes.Equal(img, still) || took < quietIdleWait || took > 4*time.Second {
		t.Errorf("wait on a still screen: %+v with %d image bytes after %v", first, len(img), took)
	}
	captures := len(fh.opsOf(OpCapture))
	if res, img, took := timed(actLeftClick, `{"coordinate":[10,10],"scale_id":`+itoa(first.ScaleID)+`}`, false); res.Code != CodeOK || !bytes.Equal(img, still) ||
		took < quietIdleSettle || took > settle-time.Second {
		t.Errorf("settle on a still screen: %+v with %d image bytes after %v", res, len(img), took)
	}
	// The image of the click is its last look, not one more capture.
	looks := len(fh.opsOf(OpCapture)) - captures
	// A quick wait (before the last batch item) waits its full time, even on a still screen.
	if res, img, took := timed(actWait, `{"duration_ms":2000}`, true); res.Code != CodeOK || res.Image || img != nil ||
		took < 2*time.Second {
		t.Errorf("quick wait on a still screen: %+v after %v", res, took)
	}
	if looks < 2 {
		t.Errorf("the settle looked %d times", looks)
	}

	// Every capture shows another screen than the one before, so no two looks in a row are equal
	// whatever their timing (a screen flipped by the clock could alias with the looks, #622).
	fh.set(func(f *fakeHelper) { f.imgs = [][]byte{moved, still} })
	res, img, took := timed(actWait, `{"duration_ms":1200}`, false)
	if res.Code != CodeOK || len(img) == 0 || took < 1200*time.Millisecond {
		t.Errorf("wait on a changing screen: %+v with %d image bytes after %v", res, len(img), took)
	}
	d.sendFrame(frame.Close())
	r.n.waitEnded(t, sidA)
}

// TestQuietValuesOfTheSpec pins the values that docs/spec/27-computer-use.md 6.4 and
// D-CU-speed-2-2 and 2-3 name; a change here changes the spec in the same change.
func TestQuietValuesOfTheSpec(t *testing.T) {
	got := []time.Duration{quietFloor, quietEvery, quietFor, quietIdleWait, quietIdleSettle}
	want := []time.Duration{100 * time.Millisecond, 100 * time.Millisecond, 300 * time.Millisecond, 1500 * time.Millisecond, 400 * time.Millisecond}
	for i := range want {
		if got[i] != want[i] {
			t.Errorf("value %d is %v, the spec says %v", i, got[i], want[i])
		}
	}
	if quietCell != 8 || quietCellDelta != 16 || quietShare != 2 {
		t.Errorf("cell %d, delta %d, share %d per mille; the spec says 8, 16, 2", quietCell, quietCellDelta, quietShare)
	}
}

// TestQuietWaitAgainstTheImageBefore: the first look is also compared with the session's last
// image before the action (decisions.d/CU-speed-3.md). A screen that already changed before the
// first look ends quietFor after it instead of after the idle time; a screen that still changes
// waits until it is quiet; an unchanged screen keeps the idle time.
func TestQuietWaitAgainstTheImageBefore(t *testing.T) {
	still, moved := testScreen(t, 100, false), testScreen(t, 700, false)
	third := testScreenBlock(t, 400, true)
	cases := []struct {
		name     string
		before   []byte
		screenAt func(time.Duration) []byte
		from, to time.Duration
	}{
		{name: "ready before the first look ends quietFor after it", before: still,
			screenAt: func(time.Duration) []byte { return moved },
			from:     quietFloor + quietFor, to: quietFloor + quietFor + 150*time.Millisecond},
		{name: "a screen that still changes waits until it is quiet", before: still,
			screenAt: func(d time.Duration) []byte {
				if d < 250*time.Millisecond {
					return moved
				}
				return third
			}, from: 250*time.Millisecond + quietFor, to: 250*time.Millisecond + quietFor + 200*time.Millisecond},
		{name: "an unchanged screen keeps the idle time", before: still,
			screenAt: func(time.Duration) []byte { return still },
			from:     quietIdleWait, to: quietIdleWait + 200*time.Millisecond},
		{name: "without an image before the idle time stays", before: nil,
			screenAt: func(time.Duration) []byte { return moved },
			from:     quietIdleWait, to: quietIdleWait + 200*time.Millisecond},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			v := newVclock(t, 30*time.Millisecond, c.screenAt)
			w := v.waiter()
			if c.before != nil {
				g := gridOf(t, c.before)
				w.before = &g
			}
			o, end := w.run(5*time.Second, quietIdleWait)
			if end != quietStable || len(o.img) == 0 || o.grid == nil {
				t.Fatalf("end %d with %d image bytes, grid %v", end, len(o.img), o.grid != nil)
			}
			if got := v.elapsed(); got < c.from || got > c.to {
				t.Errorf("took %v, want %v to %v", got, c.from, c.to)
			}
			if o.grid.differs(gridOf(t, o.img)) {
				t.Error("the grid of the outcome is not that of its image")
			}
		})
	}
}

// TestQuietInSessionAfterAChange: after a screenshot, a wait whose screen differs from that
// screenshot at the first look ends quietFor later, far before the idle time.
func TestQuietInSessionAfterAChange(t *testing.T) {
	r := newRig(t)
	fh := r.connect(hello())
	still, moved := testScreen(t, 100, false), testScreen(t, 700, false)
	fh.set(func(f *fakeHelper) { f.img, f.imgW, f.imgH = still, 1280, 832 })
	r.waitState(func(s HelperState) bool { return s.Connected })
	r.m.Open(context.Background(), openOp(sidA), r.n)
	d, ok := r.handshake(sidA, nil)
	if !ok {
		t.Fatalf("handshake refused: %v", r.n.endedOf(sidA))
	}
	if st := d.state(); st.State != frame.StateActive {
		t.Fatalf("first cu_state %+v", st)
	}
	if res, img, _ := d.send(actScreenshot, `{}`, false); res.Code != CodeOK || !bytes.Equal(img, still) {
		t.Fatalf("screenshot %+v", res)
	}
	fh.set(func(f *fakeHelper) { f.img = moved })
	start := time.Now()
	res, img, _ := d.send(actWait, `{"duration_ms":5000}`, false)
	took := time.Since(start)
	if res.Code != CodeOK || !bytes.Equal(img, moved) || took < quietFloor+quietFor || took >= quietIdleWait {
		t.Errorf("wait after a change: %+v with %d image bytes after %v", res, len(img), took)
	}
	// The image of that wait is the one before the next: an unchanged screen keeps the idle time.
	start = time.Now()
	if res, _, _ := d.send(actWait, `{"duration_ms":5000}`, false); res.Code != CodeOK || time.Since(start) < quietIdleWait {
		t.Errorf("wait on an unchanged screen: %+v after %v", res, time.Since(start))
	}
	d.sendFrame(frame.Close())
	r.n.waitEnded(t, sidA)
}

// TestQuietWaitUntilChange: a wait with until_change ends only after the screen changed and then
// stayed quiet for quietFor; with no change it runs to its limit instead of ending after the idle
// time (decisions.d/CU-speed-3.md D-CU-speed-3-6). A first look that differs from the image before
// counts as the change only when the waiter got that image (no input since it).
func TestQuietWaitUntilChange(t *testing.T) {
	still, moved := testScreen(t, 100, false), testScreen(t, 700, false)
	cases := []struct {
		name     string
		before   []byte
		screenAt func(time.Duration) []byte
		end      quietEnd
		from, to time.Duration
	}{
		{name: "an unchanged screen runs to the limit", screenAt: func(time.Duration) []byte { return still },
			end: quietCapped, from: 3 * time.Second, to: 3 * time.Second},
		{name: "a page that paints late ends quietFor after it", screenAt: func(d time.Duration) []byte {
			if d < 1800*time.Millisecond {
				return still
			}
			return moved
		}, end: quietStable, from: 1800*time.Millisecond + quietFor, to: 1800*time.Millisecond + quietFor + 250*time.Millisecond},
		{name: "a change against the image before ends quietFor after the first look", before: still,
			screenAt: func(time.Duration) []byte { return moved },
			end:      quietStable, from: quietFloor + quietFor, to: quietFloor + quietFor + 150*time.Millisecond},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			v := newVclock(t, 30*time.Millisecond, c.screenAt)
			w := v.waiter()
			w.untilChange = true
			if c.before != nil {
				g := gridOf(t, c.before)
				w.before = &g
			}
			o, end := w.run(3*time.Second, quietIdleWait)
			if end != c.end {
				t.Fatalf("end %d, want %d", end, c.end)
			}
			if got := v.elapsed(); got < c.from || got > c.to {
				t.Errorf("took %v, want %v to %v", got, c.from, c.to)
			}
			if c.end == quietStable && !bytes.Equal(o.img, moved) {
				t.Error("the outcome is not the changed screen")
			}
		})
	}
}

// TestQuietInSessionPageLoad is the case seen live on 2026-12-11: a batch types a search and
// presses Return, and the browser keeps the page with the typed words until the new page paints.
// The plain last wait compares its first look with the image before the batch, takes the typed
// words for the change and ends on the old page (D-CU-speed-3-5). With until_change the image
// before the batch does not count, since input came after it, and the wait ends on the new page.
func TestQuietInSessionPageLoad(t *testing.T) {
	r := newRig(t)
	fh := r.connect(hello())
	start, typed, results := testScreenBlock(t, 120, false), testScreenBlock(t, 120, true), testScreen(t, 700, false)
	fh.set(func(f *fakeHelper) { f.img, f.imgW, f.imgH = start, 1280, 832 })
	r.waitState(func(s HelperState) bool { return s.Connected })
	r.m.Open(context.Background(), openOp(sidA), r.n)
	d, ok := r.handshake(sidA, nil)
	if !ok {
		t.Fatalf("handshake refused: %v", r.n.endedOf(sidA))
	}
	if st := d.state(); st.State != frame.StateActive {
		t.Fatalf("first cu_state %+v", st)
	}
	const paint = 1200 * time.Millisecond
	search := func(wait string) ([]byte, time.Duration) {
		fh.set(func(f *fakeHelper) { f.img = start })
		if res, img, _ := d.send(actScreenshot, `{}`, false); res.Code != CodeOK || !bytes.Equal(img, start) {
			t.Fatalf("screenshot %+v", res)
		}
		if res, _, _ := d.send(actType, `{"text":"weather"}`, true); res.Code != CodeOK {
			t.Fatalf("type %+v", res)
		}
		fh.set(func(f *fakeHelper) { f.img = typed })
		if res, _, _ := d.send(actKey, `{"keys":"Return"}`, true); res.Code != CodeOK {
			t.Fatalf("key %+v", res)
		}
		began := time.Now()
		page := time.AfterFunc(paint, func() { fh.set(func(f *fakeHelper) { f.img = results }) })
		defer page.Stop()
		res, img, _ := d.send(actWait, wait, false)
		if res.Code != CodeOK {
			t.Fatalf("wait %+v", res)
		}
		return img, time.Since(began)
	}
	if img, took := search(`{"duration_ms":4000}`); !bytes.Equal(img, typed) || took >= paint {
		t.Errorf("plain wait: %d image bytes after %v, want the old page before %v", len(img), took, paint)
	}
	if img, took := search(`{"duration_ms":4000,"until_change":true}`); !bytes.Equal(img, results) || took < paint+quietFor {
		t.Errorf("wait with until_change: %d image bytes after %v, want the new page", len(img), took)
	}
	d.sendFrame(frame.Close())
	r.n.waitEnded(t, sidA)
}
