# Computer use on several monitors (FIX-CU-MONITOR)

Draft of 2026-11-28 for the fix of the monitor choice of computer use. Owner: the project owner. It changes
[27-computer-use.md](../spec/27-computer-use.md) (6.4, 6.5, 7, 9.4) and takes a first part of the
later item "several screens" (CU-08) into this stage. Rulings: [decisions.d/FIX-CU-MONITOR.md](../decisions.d/FIX-CU-MONITOR.md).

## Goal

An agent on a desktop with several monitors knows, before its first click, which monitors exist
and which app lies on which of them; it chooses the monitor it works on; screenshot and input
always refer to that same monitor; every image says which monitor it shows and where the
frontmost window is. Done when this holds on Windows and macOS with fakes of four monitors with
negative coordinates and mixed scales, and on the owner's Windows desktop with four monitors by screenshots only.

## What happened (a Windows desktop with four monitors, 2026-11-28 11:40)

Layout read on that desktop: four monitors of 2560 x 1440 at 100 %, main at (0, 0), one at (-2560, 0),
one at (2560, 0), one at (3, -1440); taskbar buttons "where the window is open"
(`MMTaskbarMode` 2).

1. The helper picks the monitor at every capture: `MonitorFromWindow(GetForegroundWindow())`
   (Windows) or the display under the centre of the frontmost app's first window (macOS). Nobody
   tells the agent which monitor that is, how many there are, or whether the frontmost window is
   visible there.
2. Step 1: Discord became the foreground window, its taskbar button sat on the main monitor (so
   the shell placed its window there), and the capture showed the main monitor, but Discord was
   not visible on it. "frontmost app: Discord" was true and misleading: the foreground window was
   minimized or covered. Which of the two cannot be read after the fact.
3. Step 2: `win+shift+left` moved Discord to the next monitor, where Chrome showed a YouTube video
   in full screen (the "wallpaper" of that image is the video). The capture followed Discord there;
   Discord lay behind the full-screen video (owner's eyewitness). Its taskbar button moved with it,
   which is why it was gone from the main monitor afterwards.
4. Step 3: the click mapped through the geometry of `scale_id` 2 onto that monitor's taskbar,
   onto Discord's button. A click on the button of the active window minimizes it; Windows made
   Bothy the foreground window, and the next capture followed it to the main monitor. The same
   point on the main monitor was empty taskbar by then; a click there would have made the taskbar
   the foreground window, not Bothy. The input went to the monitor of the image.

So the coordinate mapping is right; the faults are a monitor choice that silently follows a window
the agent cannot see, no overview, no way to choose, and an agent that moved a window between
monitors.

## Decisions

1. **Overview first.** New action and tool `screens`: the monitors (number, rectangle in screen
   space, scale, main mark) and, per monitor, the top-level app windows from front to back with the
   app identity and the marks frontmost, minimized, covered. No window titles (they are screen
   content outside an image and would reach the audit-free text path). `open_session` returns this
   overview with its first screenshot.
2. **Numbering.** Monitors are numbered from 1, left to right by their left edge, then top to
   bottom. The number is valid while the arrangement stays; the helper pins the rectangle, not the
   number.
3. **Choice.** `screenshot` (also as a `batch` item) takes an optional `monitor`: a number of the
   overview pins that monitor for the rest of the session; `0` returns to following the frontmost
   window. A pinned monitor stays until the agent changes it, the session ends, or the monitor is
   gone (then following applies again, and the image's line says "follows the frontmost window").
4. **Following, the default.** Without a pin the helper shows the monitor of the frontmost window
   when that window is visible: the monitor that holds the largest part of it (also on macOS,
   which took the window's centre so far). A covered window still decides its monitor (the image
   shows what lies on top, and the text says it is covered). A minimized or hidden frontmost
   window, none, or the desktop itself keeps the monitor shown last in this session; at the start
   of a session the main monitor.
5. **Same monitor for image and input.** Coordinates keep mapping through the `scale_id` of the
   image they came from (6.5); a `scale_id` whose monitor is no longer the one shown is
   `stale_screenshot`, as before. The choice lives in the helper's session state, so every answer
   (`capture`, `do`, `position`) reports the same monitor and the stale check compares like with
   like.
6. **Every image says where it is.** The text of every result with an image carries one line:
   `screen: monitor <n> of <count> (main), <w> x <h> at <x>, <y>, chosen | follows the frontmost window`
   and `frontmost window: visible on monitor <m>` (or covered, minimized, not shown, none), with a
   hint when that monitor is not the one shown; the app itself is the line `frontmost app`. A
   session that opened while the screen was locked gets the overview with its first action after.
7. **Never move windows.** The tool descriptions say: look at `screens` first, choose the monitor,
   then act; never move a window between monitors (no `win+shift+arrow`, no dragging a window to
   another monitor) unless the owner asked for exactly that.
8. **One rule, two helpers.** The choice (decisions 2 to 4) is a pure function of the helper core,
   in C++ (`core/screens.cpp`) and in Swift (`HelperCore/Screens.swift`), fed by the platform with
   the monitor list and the window list front to back. Both cores run the same conformance vectors
   (`services/host/testdata/computer/screen-vectors.json`): four monitors with negative coordinates,
   scales 1, 1.25, 1.5 and 2, minimized, hidden, covered and spanning windows.
9. **Compatibility.** Host and helper do not always ship together (the release `.pkg` replaces the host alone), and channel and frames decode
   strictly, so the new members travel only where both sides know them:
    - helper channel: new op `screens`; `capture` gets an optional `monitor`; `capture`, `do` and
      `position` get an optional `view: true`, and only then does `done` carry `view` (the line of
      decision 6), so an older host never gets it; `screens` answers with `screens`. The host sends
      `screens` and `monitor` only to a helper that answered with a `view` (one `position` asks
      first); an older helper ignores `view: true`.
    - session frames: the host names the feature `screens` in message 2. Only a C1 that saw it sends
      the action `screens` or the argument `monitor`; the host adds the optional members `screen`
      and `screens` to `cu_result` only after that C1 sent its first `screens`, so an older C1 never
      receives a member it would refuse.
10. **Out of scope.** One monitor at a time, no stitched image of all monitors (the overview is
    text); no window titles; no moving or arranging windows; the indicator border stays where the
    indicator places it.

## Tests

- Core (C++ and Swift): the vectors of decision 8 for numbering, following, pin, a pin whose
  monitor is gone, covered and spanning windows.
- Injector (C++): absolute coordinates over a virtual desktop with negative origin for a point on
  every monitor of that layout.
- Host (Go): `screens` round trip, `monitor` pin, the feature gate (no new member before the first
  `screens`), the `view` line; the stale check after a monitor change is the existing geometry test.
- C1 (Go): tool list and schemas, the overview text in `open_session`, the screen line.
- That desktop: screenshots only while the owner watches a video (no pointer moves); after the rollout
  `screens` and `screenshot` with `monitor`.
