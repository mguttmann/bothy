// SPDX-License-Identifier: Apache-2.0

import Foundation

// The monitors of the desktop and the choice of the one a session shows
// (docs/design/cu-monitors.md, decisions.d/FIX-CU-MONITOR.md, 27 6.5 item 1). The same rule as
// the Windows helper's core (screens.cpp); both run services/host/testdata/computer/screen-vectors.json.

/// The most windows the overview lists; the rest is cut off at the back.
public let maxOverviewWindows = 40

/// The state of the frontmost window as the agent learns it.
public enum FrontState: String, Sendable {
    /// On its monitor and not covered.
    case visible
    /// On its monitor, but a window in front of it covers it entirely.
    case covered
    /// Minimized; its monitor is the one it returns to.
    case minimized
    /// There is a frontmost window or app, but it is not shown.
    case hidden
    /// No frontmost window, or the desktop itself.
    case none
}

/// One top-level app window as the platform reports it.
public struct WindowInfo: Equatable, Sendable {
    /// Its frame in the global display space; for a minimized window the restored frame.
    public var rect: Rect
    /// The app that owns it.
    public var app: AppIdentity
    /// Minimized.
    public var minimized: Bool
    /// The frontmost window.
    public var frontmost: Bool

    /// Creates a window.
    public init(rect: Rect, app: AppIdentity, minimized: Bool = false, frontmost: Bool = false) {
        self.rect = rect
        self.app = app
        self.minimized = minimized
        self.frontmost = frontmost
    }
}

/// What the platform reports at one moment.
public struct DesktopInfo: Equatable, Sendable {
    /// Every monitor, in any order.
    public var monitors: [ScreenGeometry]
    /// Index of the main monitor in `monitors`.
    public var main: Int
    /// Visible top-level app windows, front to back.
    public var windows: [WindowInfo]
    /// True when the frontmost window or app exists but is not in `windows` because it is not shown.
    public var frontHidden: Bool

    /// Creates a desktop.
    public init(monitors: [ScreenGeometry], main: Int = 0, windows: [WindowInfo] = [], frontHidden: Bool = false) {
        self.monitors = monitors
        self.main = main
        self.windows = windows
        self.frontHidden = frontHidden
    }
}

/// A monitor in the order of the overview: numbered from 1, left to right by the left edge, then
/// top to bottom.
public struct NumberedMonitor: Equatable, Sendable {
    /// Its geometry.
    public var screen: ScreenGeometry
    /// The main monitor.
    public var main: Bool
}

/// A window of the overview.
public struct OverviewWindow: Equatable, Sendable {
    /// The app.
    public var app: AppIdentity
    /// Number of its monitor (1-based).
    public var monitor: Int
    /// Visible, covered or minimized.
    public var state: FrontState
    /// The frontmost window.
    public var frontmost: Bool
}

/// The `screens` member of the answer to `screens`.
public struct Overview: Equatable, Sendable {
    /// The monitors, numbered from 1 by position.
    public var monitors: [NumberedMonitor]
    /// The windows front to back, at most `maxOverviewWindows`.
    public var windows: [OverviewWindow]

    /// The member as JSON.
    public var json: JSONValue {
        JSONValue.object([
            "monitors": .array(monitors.map { m in
                .object([
                    "x": .coordinate(m.screen.x), "y": .coordinate(m.screen.y),
                    "width": .coordinate(m.screen.width), "height": .coordinate(m.screen.height),
                    "scale": .coordinate(m.screen.scale), "main": .bool(m.main),
                ])
            }),
            "windows": .array(windows.map { w in
                .object([
                    "app": w.app.json, "monitor": .int(Int64(w.monitor)),
                    "state": .string(w.state.rawValue), "frontmost": .bool(w.frontmost),
                ])
            }),
        ])
    }
}

/// The monitor a session shows and what the agent learns about it (the `view` member of `done`).
public struct ScreenView: Equatable, Sendable {
    /// The monitor's geometry.
    public var screen: ScreenGeometry
    /// Its number (1-based).
    public var monitor: Int
    /// How many monitors there are.
    public var count: Int
    /// It is the main monitor.
    public var main: Bool
    /// The agent chose it; false: it follows the frontmost window.
    public var chosen: Bool
    /// The frontmost window's state.
    public var front: FrontState
    /// Number of the frontmost window's monitor, 0 for none.
    public var frontMonitor: Int

    /// The member as JSON.
    public var json: JSONValue {
        [
            "monitor": .int(Int64(monitor)), "count": .int(Int64(count)), "main": .bool(main),
            "chosen": .bool(chosen), "front": .string(front.rawValue),
            "front_monitor": .int(Int64(frontMonitor)),
        ]
    }
}

/// The pure rules of the choice.
public enum Screens {
    /// The monitors numbered by position (decision 2 of the design).
    public static func number(_ desktop: DesktopInfo) -> [NumberedMonitor] {
        var out: [NumberedMonitor] = []
        for (i, s) in desktop.monitors.enumerated() where s.width > 0 && s.height > 0 {
            out.append(NumberedMonitor(screen: s, main: i == desktop.main))
        }
        // A stable sort: equal positions keep the platform's order.
        return out.enumerated().sorted { a, b in
            if a.element.screen.x != b.element.screen.x { return a.element.screen.x < b.element.screen.x }
            if a.element.screen.y != b.element.screen.y { return a.element.screen.y < b.element.screen.y }
            return a.offset < b.offset
        }.map(\.element)
    }

    /// The overview: numbered monitors and the windows with their monitor and state.
    public static func overview(_ desktop: DesktopInfo) -> Overview {
        let monitors = number(desktop)
        guard !monitors.isEmpty else { return Overview(monitors: [], windows: []) }
        var windows: [OverviewWindow] = []
        for (i, w) in desktop.windows.enumerated() where windows.count < maxOverviewWindows {
            let m = monitorOf(w.rect, monitors)
            windows.append(
                OverviewWindow(
                    app: w.app, monitor: m + 1, state: state(desktop.windows, i, rect(monitors[m].screen)),
                    frontmost: w.frontmost))
        }
        return Overview(monitors: monitors, windows: windows)
    }

    static func rect(_ s: ScreenGeometry) -> Rect { Rect(x: s.x, y: s.y, width: s.width, height: s.height) }

    static func intersect(_ a: Rect, _ b: Rect) -> Rect {
        let x0 = max(a.x, b.x), y0 = max(a.y, b.y)
        let x1 = min(a.x + a.width, b.x + b.width), y1 = min(a.y + a.height, b.y + b.height)
        if x1 <= x0 || y1 <= y0 { return Rect(x: x0, y: y0, width: 0, height: 0) }
        return Rect(x: x0, y: y0, width: x1 - x0, height: y1 - y0)
    }

    static func area(_ r: Rect) -> Double { r.width * r.height }

    static func contains(_ outer: Rect, _ inner: Rect) -> Bool {
        inner.x >= outer.x && inner.y >= outer.y && inner.x + inner.width <= outer.x + outer.width
            && inner.y + inner.height <= outer.y + outer.height
    }

    static func distance2(_ a: Rect, _ b: Rect) -> Double {
        let dx = max(0, b.x - (a.x + a.width), a.x - (b.x + b.width))
        let dy = max(0, b.y - (a.y + a.height), a.y - (b.y + b.height))
        return dx * dx + dy * dy
    }

    /// Index (in numbered order) of the monitor with the largest part of `r`, else the nearest;
    /// the lower number wins a tie.
    static func monitorOf(_ r: Rect, _ monitors: [NumberedMonitor]) -> Int {
        var best = 0
        var bestArea = 0.0
        for (i, m) in monitors.enumerated() {
            let a = area(intersect(r, rect(m.screen)))
            if a > bestArea {
                bestArea = a
                best = i
            }
        }
        if bestArea > 0 { return best }
        var bestDistance = Double.infinity
        for (i, m) in monitors.enumerated() {
            let d = distance2(r, rect(m.screen))
            if d < bestDistance {
                bestDistance = d
                best = i
            }
        }
        return best
    }

    /// The state of window `i`: minimized, covered by a window in front of it, or visible.
    static func state(_ windows: [WindowInfo], _ i: Int, _ monitor: Rect) -> FrontState {
        let w = windows[i]
        if w.minimized { return .minimized }
        // A window that reaches past its monitor counts only with its part on the monitor.
        var visible = intersect(w.rect, monitor)
        if area(visible) <= 0 { visible = w.rect }
        for j in 0..<i where !windows[j].minimized && contains(windows[j].rect, visible) {
            return .covered
        }
        return .visible
    }

    /// The frontmost window's state and monitor index (valid for every state but none, hidden).
    static func front(_ desktop: DesktopInfo, _ monitors: [NumberedMonitor]) -> (FrontState, Int) {
        for (i, w) in desktop.windows.enumerated() where w.frontmost {
            let m = monitorOf(w.rect, monitors)
            return (state(desktop.windows, i, rect(monitors[m].screen)), m)
        }
        return (desktop.frontHidden ? .hidden : .none, 0)
    }
}

/// The choice of one session: a pinned monitor or following the frontmost window, and the monitor
/// shown last. One value per session; `reset()` at every new session.
public struct ScreenChooser: Sendable {
    private var pinned: ScreenGeometry?
    private var last: ScreenGeometry?

    /// A chooser that follows the frontmost window.
    public init() {}

    /// Forgets the pin and the monitor shown last.
    public mutating func reset() {
        pinned = nil
        last = nil
    }

    /// Ends the pin when the platform reports no monitor: a pinned monitor that is gone ends the
    /// pin, also when the same geometry comes back later in the session.
    public mutating func lost() {
        pinned = nil
    }

    /// Pins the monitor `number` of the current numbering; 0 returns to following.
    /// - Returns: false when the number names no monitor (answered `invalid_action`).
    public mutating func choose(_ desktop: DesktopInfo, number: Int) -> Bool {
        if number == 0 {
            pinned = nil
            return true
        }
        let monitors = Screens.number(desktop)
        guard number >= 1, number <= monitors.count else { return false }
        pinned = monitors[number - 1].screen
        return true
    }

    /// The monitor to show now (decisions 3 and 4 of the design); remembers it as the one shown
    /// last. A pinned monitor that is gone ends the pin.
    /// - Returns: nil when the platform reports no monitor.
    public mutating func view(_ desktop: DesktopInfo) -> ScreenView? {
        let monitors = Screens.number(desktop)
        guard !monitors.isEmpty else {
            lost()
            return nil
        }
        func find(_ s: ScreenGeometry?) -> Int? {
            guard let s else { return nil }
            return monitors.firstIndex { $0.screen == s }
        }
        let (front, frontIndex) = Screens.front(desktop, monitors)
        var chosen = false
        var shown = find(pinned)
        if shown != nil {
            chosen = true
        } else {
            pinned = nil  // a pinned monitor that is gone ends the pin
            if front == .visible || front == .covered { shown = frontIndex }
            if shown == nil { shown = find(last) }
            if shown == nil { shown = monitors.firstIndex { $0.main } }
            if shown == nil { shown = 0 }
        }
        let index = shown ?? 0
        let screen = monitors[index].screen
        last = screen
        return ScreenView(
            screen: screen, monitor: index + 1, count: monitors.count, main: monitors[index].main,
            chosen: chosen, front: front,
            frontMonitor: front == .none || front == .hidden ? 0 : frontIndex + 1)
    }
}
