// SPDX-License-Identifier: Apache-2.0

import Foundation

/// The helper's logic: enablement and generation, `show` and `hide`, the stop paths, lock gating,
/// capture and input (docs/spec/27-computer-use.md sections 4, 6.4, 6.5, 8.2 to 8.4, 9.4;
/// docs/decisions.d/CU-02.md D-CU-02-4 to D-CU-02-8).
///
/// The controller is not thread-safe: every method, and every callback it hands to the
/// platform, runs in one serial context (the app uses one serial dispatch queue; tests call it
/// directly). It never refuses a key, app or setting (R-CU-02); the only answers other than
/// `ok` are the ones of 27 9.4.
///
/// Example:
/// ```swift
/// let controller = HelperController(capturer: ..., injector: ..., ..., frameMaxBytes: limit)
/// controller.start()
/// controller.channelOpened(channel)  // sends hello
/// _ = controller.handle(frame)        // false: protocol fault, close the channel
/// ```
public final class HelperController {
    private let capturer: Capturer
    private let injector: Injector
    private let appInspector: AppInspector
    private let lockMonitor: LockMonitor
    private let waker: Waker
    private let escTap: EscTap
    private let indicator: Indicator
    private let store: EnablementStore
    private let info: HelperInfo
    private let codec: FrameCodec
    private let log: (String) -> Void
    /// The flag a running action checks between its steps; the platform layer sets it from the
    /// Esc tap, the stop button, the lock monitor and the channel reader.
    public let interrupt: ActionInterrupt

    private var enablement = EnablementState.off
    /// What the state file says now: read at start, kept with every save. It never switches on by
    /// itself (decisions.d/FIX-CU-ENABLE-PROOF.md); `hello` reports it as `stored_on`.
    private var stored = EnablementState.off
    private var locked = false
    private var session: (id: String, agent: String)?
    private var channel: HostChannel?
    /// The hello members last sent, for the change set of `state`.
    private var reported: [String: JSONValue] = [:]
    /// The geometry of the last screen read, for the `screen` member of answers that read none.
    private var lastScreen = ScreenGeometry.unknown
    /// The monitor of the shown session (Screens.swift); reset with every new session.
    private var chooser = ScreenChooser()
    /// The request being answered asked for the member `view` of `done`; an older host refuses
    /// unknown members (decisions.d/FIX-CU-MONITOR.md D-FIX-CU-MONITOR-8). `screens` always gets it.
    private var wantView = false

    /// Creates the controller.
    ///
    /// - Parameters:
    ///   - capturer: screen capture.
    ///   - injector: synthetic input.
    ///   - appInspector: frontmost app.
    ///   - lockMonitor: lock state.
    ///   - waker: display assertion.
    ///   - escTap: the Esc tap.
    ///   - indicator: border, stop button, pointer mark, session menu bar item and settings window.
    ///   - store: the persisted enablement.
    ///   - info: version, signature state and account.
    ///   - frameMaxBytes: `host_service.computer_frame_max_bytes` (D-CU-02-8).
    ///   - interrupt: the flag shared with the platform layer; a fresh one by default.
    ///   - log: receives short lines without image bytes or message contents.
    public init(
        capturer: Capturer, injector: Injector, appInspector: AppInspector,
        lockMonitor: LockMonitor, waker: Waker, escTap: EscTap, indicator: Indicator,
        store: EnablementStore, info: HelperInfo, frameMaxBytes: Int,
        interrupt: ActionInterrupt = ActionInterrupt(),
        log: @escaping (String) -> Void = { _ in }
    ) {
        self.interrupt = interrupt
        self.capturer = capturer
        self.injector = injector
        self.appInspector = appInspector
        self.lockMonitor = lockMonitor
        self.waker = waker
        self.escTap = escTap
        self.indicator = indicator
        self.store = store
        self.info = info
        self.codec = FrameCodec(maxFrameBytes: frameMaxBytes)
        self.log = log
    }

    /// The decision of the Esc tap for one Esc key down: a real Esc is swallowed (it ends the
    /// session), an Esc the helper injected passes to the app (27 8.4 item 4, R-CU-09).
    ///
    /// Pure, so a platform tap can answer at once on its own thread and leave the end of the
    /// session to `escapePressed(injected:)` in the controller's context.
    public static func escDecision(injected: Bool) -> EscDecision {
        injected ? .pass : .swallow
    }

    /// What the settings window shows now.
    public var status: HelperStatus {
        HelperStatus(
            enabled: enablement.enabled, generation: enablement.generation,
            capture: capturer.permissionGranted() ? .granted : .denied,
            input: injector.permissionGranted() ? .granted : .denied,
            locked: locked, connected: channel != nil, agentName: session?.agent, info: info)
    }

    // MARK: Life cycle

    /// Runs once at process start: releases every key and button a crashed earlier run may have
    /// left pressed, undoes indicator, tap and display assertion (27 8.4 item 2), reads the
    /// enablement and starts the lock monitor.
    ///
    /// The switch starts off whatever the state file says: any process of the account can write
    /// the file, so only the host service's `enable` from its own record, which the helper checks
    /// against the file or the administrator's grants file, switches on again after a start
    /// (decisions.d/FIX-CU-ENABLE-PROOF.md). The generation is taken from the file.
    public func start() {
        endLocally()
        stored = store.load()
        enablement = EnablementState(enabled: false, generation: stored.generation)
        lockMonitor.start { [weak self] in self?.lockStateChanged() }
        locked = lockMonitor.isLocked()
        interrupt.setLocked(locked)
        indicator.update(status: status)
    }

    /// Takes a newly connected channel and sends `hello`, which must be its first frame.
    /// - Parameter channel: the connected channel.
    public func channelOpened(_ channel: HostChannel) {
        self.channel = channel
        locked = lockMonitor.isLocked()
        let hello = helloMembers()
        reported = hello
        var message = hello
        message["op"] = "hello"
        message["stored_on"] = .bool(stored.enabled)
        send(.object(message))
        indicator.update(status: status)
    }

    /// The channel broke or was closed: the session ends in the helper (27 8.4 item 2).
    public func channelBroken() {
        channel = nil
        endLocally()
        indicator.update(status: status)
    }

    // MARK: Local events

    /// An Esc key down seen by the tap.
    /// - Parameter injected: whether the helper itself sent it.
    /// - Returns: `.swallow` for a real Esc, which also ends the session with `local_escape`;
    ///   `.pass` for an injected one, which stops nothing.
    @discardableResult
    public func escapePressed(injected: Bool) -> EscDecision {
        let decision = Self.escDecision(injected: injected)
        if decision == .swallow { stopByPerson(.localEscape) }
        return decision
    }

    /// The stop button of the indicator or the stop item of the menu was clicked.
    public func indicatorStopClicked() {
        stopByPerson(.indicatorStop)
    }

    /// The person clicked "Allow computer control" (brief item 15). Besides the host service's
    /// `enable` under the checks of `enableByHost`, this is the only way to switch on: no
    /// argument or file does it.
    ///
    /// Switching on raises the generation by one and takes effect only once persisted;
    /// switching off takes effect at once and ends a shown session.
    /// - Parameter injected: the click came from input the helper sent for the agent (its
    ///   marker): it may switch off, never on (R-CU-03, decisions.d/FIX-CU-HELPER-NO-ICON.md).
    public func toggleEnablementByClick(injected: Bool = false) {
        if enablement.enabled {
            switchOff()
        } else if injected {
            // The window shows the switch off again with the update below.
            log("switch-on by injected input refused")
        } else if enablement.generation == Int.max {
            // No higher generation is left (a state file can name any): the switch stays off.
            log("no higher generation left, the switch stays off")
        } else {
            let next = EnablementState(enabled: true, generation: enablement.generation + 1)
            do {
                try store.save(next)
                stored = next
                enablement = next
            } catch {
                log("enablement not saved, the switch stays off")
            }
            reportChanges()
        }
        indicator.update(status: status)
    }

    /// The lock monitor saw a change. Locking releases every key and button, keeps the
    /// indicator and the display assertion (27 8.2) and is reported as `state`.
    public func lockStateChanged() {
        let now = lockMonitor.isLocked()
        interrupt.setLocked(now)
        if now && !locked { injector.releaseAll() }
        locked = now
        reportChanges()
        indicator.update(status: status)
    }

    /// Reads permissions and lock state again and reports what changed. The app calls it when
    /// the settings window opens and when the system reports an accessibility change; there is
    /// no timer.
    public func refreshStatus() {
        locked = lockMonitor.isLocked()
        interrupt.setLocked(locked)
        reportChanges()
        indicator.update(status: status)
    }

    /// The person clicked a permission button of the settings window, which then opens its pane
    /// of the system settings. A missing permission is registered with the system first: a preflight
    /// alone never lists the helper in the Screen Recording pane, so the person could only add
    /// it by hand or switch on another app (live finding 26.11.). The person still decides.
    /// - Parameter kind: the permission of the clicked item.
    public func permissionLinkClicked(_ kind: PermissionKind) {
        switch kind {
        case .capture:
            if !capturer.permissionGranted() { capturer.registerForPermission() }
        case .input:
            if !injector.permissionGranted() { injector.registerForPermission() }
        }
        refreshStatus()
    }

    // MARK: Host messages

    /// Handles one frame from the host service.
    ///
    /// - Parameter frame: the frame.
    /// - Returns: false for a protocol fault (an image frame, a message without a known `op`,
    ///   a `show` or `hide` without its members); the caller then closes the channel, which
    ///   ends the session. A bad `capture`, `do` or `position` with a `seq` is no fault: it is
    ///   answered with `invalid_action`.
    @discardableResult
    public func handle(_ frame: Frame) -> Bool {
        guard case .message(let message) = frame, let op = message["op"]?.stringValue else {
            log("channel fault: no message")
            return false
        }
        switch op {
        case "show":
            guard let id = message["session_id"]?.stringValue,
                let agent = message["agent_name"]?.stringValue
            else { return false }
            show(sessionID: id, agent: agent)
        case "hide":
            guard let id = message["session_id"]?.stringValue else { return false }
            if session?.id == id { endLocally() }
        case "release":
            injector.releaseAll()
        case "disable":
            // Always switch off: the generation names what the server saw, and a stale
            // disable can only make the person click again, never enable anything.
            if enablement.enabled {
                switchOff()
            } else {
                endLocally()
                // A stored switch-on the host service has not confirmed yet loses its proof, so
                // an enable that crossed this disable cannot switch on (FIX-CU-ENABLE-PROOF).
                if stored.enabled { forgetStoredSwitchOn() }
            }
        case "enable":
            guard let generation = message["generation"]?.intValue, generation >= 0,
                generation <= Int64(Int.max)
            else { return false }
            enableByHost(generation: Int(generation))
        case "capture", "do", "position", "screens":
            guard let seq = message["seq"]?.intValue else { return false }
            wantView = op == "screens" || message["view"]?.boolValue == true
            request(op: op, seq: seq, message: message)
        default:
            log("channel fault: unknown op")
            return false
        }
        indicator.update(status: status)
        return true
    }

    // MARK: Sessions

    private func show(sessionID: String, agent: String) {
        guard enablement.enabled else {
            // D-CU-02-6: nothing is shown; the explicit state makes the host service end the
            // session with device_disabled.
            send(["op": "state", "enabled": false])
            return
        }
        if let current = session, current.id == sessionID { return }
        if session != nil { endLocally() }
        if let detail = interrupt.begin(sessionID: sessionID) {
            // The person stopped while this show was on its way: the new session never shows
            // and is answered with the person's stop (27 9.6 item 6).
            endLocally()
            send(["op": "stop", "session_id": .string(sessionID), "detail": .string(detail.rawValue)])
            return
        }
        injector.releaseAll()
        chooser.reset()  // a new session starts by following the frontmost window
        session = (sessionID, agent)
        indicator.show(agentName: agent) { [weak self] in self?.indicatorStopClicked() }
        do {
            try escTap.start { [weak self] injected in
                self?.escapePressed(injected: injected) ?? HelperController.escDecision(injected: injected)
            }
        } catch {
            // The stop button and every client still stop the session (27 16).
            log("Esc tap refused by the system")
        }
        do {
            try waker.keepAwake()
        } catch {
            log("display assertion refused by the system")
        }
    }

    /// Ends a session by the person at the machine: everything is undone before the `stop`
    /// frame goes out (D-CU-02-6), so the person never waits for the host service.
    private func stopByPerson(_ detail: StopDetail) {
        // The platform raised the flag before handing the stop here; acting on it consumes it,
        // whether a session is still shown or a refused show already answered it.
        interrupt.consumePersonStop()
        guard let current = session else { return }
        endLocally()
        send(["op": "stop", "session_id": .string(current.id), "detail": .string(detail.rawValue)])
        indicator.update(status: status)
    }

    /// The host service's `enable` (decisions.d/FIX-CU-ENABLE-PROOF.md). The host service sends it
    /// only from its own record, which a process of the account cannot write; the helper obeys
    /// only when, in addition, its own state file says on (a switch-on of the person the record
    /// confirms) or the administrator's grants file names this account with this generation above
    /// the stored one (`bothy-host computer enable`). So neither a rewritten state file nor the
    /// host service alone switches on.
    private func enableByHost(generation: Int) {
        guard !enablement.enabled else { return }
        let byAdministrator =
            store.adminGrant(account: info.osAccount) == generation && generation > stored.generation
        // A confirmed stored switch-on never lowers the generation (27 section 4 item 4).
        guard byAdministrator || (stored.enabled && generation >= stored.generation) else {
            log("enable refused: neither a switch-on at this machine nor an administrator's request")
            return
        }
        let next = EnablementState(enabled: true, generation: generation)
        do {
            try store.save(next)
            stored = next
            enablement = next
        } catch {
            log("enablement not saved, the switch stays off")
        }
        reportChanges()
    }

    private func forgetStoredSwitchOn() {
        let off = EnablementState(enabled: false, generation: stored.generation)
        stored = off  // also when the file cannot be written
        do {
            try store.save(off)
        } catch {
            log("enablement not saved")
        }
    }

    private func switchOff() {
        endLocally()
        enablement.enabled = false
        // The stored switch-on loses its proof in memory even when the file cannot be written.
        stored = enablement
        do {
            try store.save(enablement)
        } catch {
            // Off in memory at once; the file may still say on until the next save.
            log("enablement not saved")
        }
        reportChanges()
    }

    /// Releases input, hides the indicator, stops the tap and the display assertion. Every
    /// step runs even without a session, because the start uses it to clean up after a crash.
    private func endLocally() {
        session = nil
        chooser.reset()
        interrupt.finish()
        injector.releaseAll()
        indicator.hide()
        escTap.stop()
        waker.allowSleep()
    }

    // MARK: Requests

    private func request(op: String, seq: Int64, message: JSONValue) {
        guard session != nil else {
            answer(seq: seq, code: .invalidAction)
            return
        }
        locked = lockMonitor.isLocked()
        interrupt.setLocked(locked)
        if locked {
            answer(seq: seq, code: .screenLocked)
            return
        }
        switch op {
        case "capture": capture(seq: seq, message: message)
        case "do": perform(seq: seq, message: message)
        case "screens": screens(seq: seq)
        default: position(seq: seq)
        }
    }

    private func capture(seq: Int64, message: JSONValue) {
        guard let maxEdge = message["max_edge"]?.intValue, maxEdge >= 1, maxEdge <= Int64(Int32.max),
            let formatName = message["format"]?.stringValue,
            let format = ImageFormat(rawValue: formatName)
        else {
            answer(seq: seq, code: .invalidAction)
            return
        }
        let quality = Int(message["quality"]?.intValue ?? 100)
        if format == .jpeg, !(1...100).contains(quality) {
            answer(seq: seq, code: .invalidAction)
            return
        }
        guard capturer.permissionGranted() else {
            answer(seq: seq, code: .osRefused)
            return
        }
        let desktop: DesktopInfo
        do {
            desktop = try capturer.desktop(withApps: false)
        } catch {
            chooser.lost()
            answer(seq: seq, code: .osRefused)
            return
        }
        if let value = message["monitor"] {
            // The agent's choice (decisions.d/FIX-CU-MONITOR.md): a number of the overview pins
            // that monitor for the session, 0 follows the frontmost window again.
            guard let number = value.intValue, number >= 0, number <= Int64(Int32.max),
                chooser.choose(desktop, number: Int(number))
            else {
                answer(seq: seq, code: .invalidAction)
                return
            }
        }
        guard let view = chooser.view(desktop) else {
            answer(seq: seq, code: .osRefused)
            return
        }
        // The app of the answer is the one of this observation, not of the moment after the
        // capture: app and monitor of one answer belong together.
        let app = appInspector.frontmostApp()
        let screen = view.screen
        lastScreen = screen
        var region: Rect?
        if let value = message["region"] {
            guard let x = value["x"]?.doubleValue, let y = value["y"]?.doubleValue,
                let width = value["width"]?.doubleValue, let height = value["height"]?.doubleValue,
                width > 0, height > 0
            else {
                answer(seq: seq, code: .invalidAction)
                return
            }
            let rect = Rect(x: x, y: y, width: width, height: height)
            guard screen.contains(rect) else {
                answer(seq: seq, code: .invalidAction)
                return
            }
            region = rect
        }
        let area = region ?? Rect(x: screen.x, y: screen.y, width: screen.width, height: screen.height)
        let size = Scaling.pixelSize(
            width: area.width, height: area.height, scale: screen.scale, maxEdge: Int(maxEdge))
        let bytes: Data
        do {
            bytes = try capturer.capture(
                screen: screen, region: region, pixelWidth: size.width, pixelHeight: size.height,
                format: format, quality: quality)
        } catch {
            answer(seq: seq, code: .osRefused)
            return
        }
        guard bytes.count + 1 <= codec.maxFrameBytes else {
            // The host service would close the channel on a longer frame (D-CU-02-8).
            answer(seq: seq, code: .osRefused)
            return
        }
        let announced = answer(
            seq: seq, code: .ok, view: view, app: app,
            extra: [
                "image": [
                    "format": .string(format.rawValue), "width": .int(Int64(size.width)),
                    "height": .int(Int64(size.height)), "bytes": .int(Int64(bytes.count)),
                ]
            ])
        // The image follows only a done that announced it (a refused one does not).
        if announced { send(frame: .image(bytes)) }
    }

    private func screens(seq: Int64) {
        guard let desktop = try? capturer.desktop(withApps: true) else {
            chooser.lost()
            answer(seq: seq, code: .osRefused)
            return
        }
        guard let view = chooser.view(desktop) else {
            answer(seq: seq, code: .osRefused)
            return
        }
        lastScreen = view.screen
        answer(seq: seq, code: .ok, view: view, extra: ["screens": Screens.overview(desktop).json])
    }

    private func position(seq: Int64) {
        do {
            let cursor = try injector.cursorPosition()
            answer(
                seq: seq, code: .ok,
                extra: ["cursor": ["x": .coordinate(cursor.x), "y": .coordinate(cursor.y)]])
        } catch {
            answer(seq: seq, code: .osRefused)
        }
    }

    /// The events of one `do`, checked completely before the first event, so an invalid request
    /// injects nothing.
    private enum Step {
        case move(Point)
        case down(Key)
        case up(Key)
        case mouseDown(MouseButton, Point, Int)
        case mouseUp(MouseButton, Point, Int)
        case scroll(Point, ScrollDirection, Int)
        case text(String)
    }

    /// The units of one `do` (27 9.6 item 1): a press and release of the combination per
    /// `repeat`, a character of `type` (a line break included), a line of `scroll`, a click of a
    /// click action, a move. Units are made one at a time, so a long action allocates nothing
    /// in advance.
    private struct Plan {
        let count: Int
        let unit: (Int) -> [Step]
    }

    private func perform(seq: Int64, message: JSONValue) {
        guard let plan = plan(message) else {
            answer(seq: seq, code: .invalidAction)
            return
        }
        guard injector.permissionGranted() else {
            answer(seq: seq, code: .osRefused)
            return
        }
        do {
            for index in 0..<plan.count {
                injector.willStartUnit(index)
                // Checked before every unit, so a stop, an end or a lock that arrives on another
                // thread takes effect within one unit, however long the action.
                if let reason = interrupt.reason {
                    injector.releaseAll()
                    abort(seq: seq, reason: reason)
                    return
                }
                for step in plan.unit(index) {
                    switch step {
                    case .move(let point): try injector.move(to: point)
                    case .down(let key): try injector.keyDown(key)
                    case .up(let key): try injector.keyUp(key)
                    case .mouseDown(let button, let point, let count):
                        try injector.mouseDown(button, at: point, clickCount: count)
                        indicator.markClick(at: point)
                    case .mouseUp(let button, let point, let count):
                        try injector.mouseUp(button, at: point, clickCount: count)
                    case .scroll(let point, let direction, let lines):
                        try injector.scroll(at: point, direction: direction, lines: lines)
                    case .text(let text): try injector.typeText(text)
                    }
                }
            }
        } catch {
            // Nothing may stay pressed after a half-done action.
            injector.releaseAll()
            answer(seq: seq, code: .osRefused)
            return
        }
        answer(seq: seq, code: .ok)
    }

    /// Ends an action that an interrupt stopped (27 9.6 item 2): a lock answers `screen_locked`
    /// and keeps the session; the person's stop ends the session with its `stop` frame first
    /// and answers `invalid_action`; a `hide` or `disable` answers `invalid_action` and leaves
    /// the session to the queued message; a broken channel answers nothing.
    private func abort(seq: Int64, reason: ActionInterrupt.Reason) {
        switch reason {
        case .locked:
            answer(seq: seq, code: .screenLocked)
        case .person(let detail):
            stopByPerson(detail)
            answer(seq: seq, code: .invalidAction)
        case .ended:
            answer(seq: seq, code: .invalidAction)
        case .channelBroken:
            break
        }
    }

    private func plan(_ message: JSONValue) -> Plan? {
        guard let action = message["action"]?.stringValue else { return nil }
        switch action {
        case "left_click", "right_click", "middle_click", "double_click", "triple_click":
            guard let point = point(message), let modifiers = modifiers(message) else { return nil }
            let button: MouseButton =
                action == "right_click" ? .right : action == "middle_click" ? .middle : .left
            let count = action == "double_click" ? 2 : action == "triple_click" ? 3 : 1
            let keys = modifiers.map(Key.modifier)
            guard keys.allSatisfy(injector.supports) else { return nil }
            // Unit 0 is the move, then one unit per click; the modifiers go down with the first
            // click and up with the last (an interrupt in between releases them).
            return Plan(count: count + 1) { index in
                if index == 0 { return [.move(point)] }
                var steps: [Step] = index == 1 ? keys.map(Step.down) : []
                steps += [.mouseDown(button, point, index), .mouseUp(button, point, index)]
                if index == count { steps += keys.reversed().map(Step.up) }
                return steps
            }
        case "mouse_move":
            return point(message).map { point in Plan(count: 1) { _ in [.move(point)] } }
        case "scroll":
            guard let point = point(message),
                let direction = message["direction"]?.stringValue.flatMap(ScrollDirection.init),
                // The host service enforces computer.scroll_amount_max; the helper holds its
                // default as an outer bound (27 9.6 item 3).
                let amount = message["amount"]?.intValue, amount >= 1,
                amount <= Int64(Limits.scrollAmountMax)
            else { return nil }
            return Plan(count: Int(amount) + 1) { index in
                index == 0 ? [.move(point)] : [.scroll(point, direction, 1)]
            }
        case "type":
            // A text that does not fit one frame of host_service.computer_frame_max_bytes (with
            // its type byte) cannot have come from the host service; it is refused before
            // anything is typed.
            guard let text = message["text"]?.stringValue, text.utf8.count + 1 <= codec.maxFrameBytes
            else { return nil }
            let characters = Array(
                text.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n"))
            return Plan(count: characters.count) { index in
                // A line break is Return (D-CU-02-7); every other character is Unicode input.
                characters[index] == "\n"
                    ? [.down(.named(.return)), .up(.named(.return))] : [.text(String(characters[index]))]
            }
        case "key":
            guard let keys = message["keys"]?.stringValue,
                let combo = try? KeyCombo.parse(keys),
                combo.keys.allSatisfy(injector.supports)
            else { return nil }
            let repeatCount = message["repeat"]?.intValue ?? 1
            // The host service enforces computer.key_repeat_max; the helper holds its default
            // as an outer bound, so no request builds an unbounded action.
            guard repeatCount >= 1, repeatCount <= Int64(Limits.keyRepeatMax) else { return nil }
            let once = combo.keys.map(Step.down) + combo.keys.reversed().map(Step.up)
            return Plan(count: Int(repeatCount)) { _ in once }
        default:
            return nil
        }
    }

    private func point(_ message: JSONValue) -> Point? {
        guard let x = message["x"]?.doubleValue, let y = message["y"]?.doubleValue,
            x.isFinite, y.isFinite
        else { return nil }
        return Point(x: x, y: y)
    }

    private func modifiers(_ message: JSONValue) -> [Modifier]? {
        guard let value = message["modifiers"] else { return [] }
        guard let names = value.arrayValue else { return nil }
        var result: [Modifier] = []
        for name in names {
            guard let text = name.stringValue, let modifier = Modifier.named(text) else {
                return nil
            }
            result.append(modifier)
        }
        return result
    }

    // MARK: Answers and reports

    /// Sends a `done` with the frontmost app, the screen geometry and the `view` of the monitor
    /// shown (27 9.4, decisions.d/FIX-CU-MONITOR.md).
    /// - Returns: true when the `done` that went out announces an image.
    @discardableResult
    private func answer(
        seq: Int64, code: ResultCode, view: ScreenView? = nil, app observed: AppIdentity? = nil,
        extra: [String: JSONValue] = [:]
    ) -> Bool {
        let shown = view ?? currentView()
        let app = code == .screenLocked ? AppIdentity.unknown : observed ?? appInspector.frontmostApp()
        var members: [String: JSONValue] = [
            "op": "done", "seq": .int(seq), "code": .string(code.rawValue), "app": app.json,
            "screen": shown?.screen.json ?? lastScreen.json,
        ]
        if let shown, wantView { members["view"] = shown.json }
        members.merge(extra) { _, new in new }
        return send(.object(members))
    }

    /// The monitor shown now; nil when the platform reports none (the last geometry stands in).
    private func currentView() -> ScreenView? {
        guard let desktop = try? capturer.desktop(withApps: false) else {
            chooser.lost()
            return nil
        }
        guard let view = chooser.view(desktop) else {
            return nil
        }
        lastScreen = view.screen
        return view
    }

    private func helloMembers() -> [String: JSONValue] {
        let current = status
        return [
            "enabled": .bool(current.enabled), "generation": .int(Int64(current.generation)),
            "os_account": .string(info.osAccount),
            "permissions": [
                "capture": .string(current.capture.rawValue), "input": .string(current.input.rawValue),
            ],
            "helper_version": .string(info.version), "signature": .string(info.signature.rawValue),
            "locked": .bool(current.locked),
        ]
    }

    /// Sends `state` with the hello members that changed since the last report.
    private func reportChanges() {
        guard channel != nil else { return }
        let now = helloMembers()
        var changed: [String: JSONValue] = [:]
        for (key, value) in now where reported[key] != value { changed[key] = value }
        guard !changed.isEmpty else { return }
        reported = now
        changed["op"] = "state"
        send(.object(changed))
    }

    /// Sends message; a `done` beyond the frame limit goes out reduced or refused.
    /// - Returns: true when the message that went out announces an image (`image` member).
    @discardableResult
    private func send(_ message: JSONValue) -> Bool {
        if message["op"] == "done", case .frameTooLarge? = encodingError(message),
            let members = message.objectValue
        {
            // An answer beyond host_service.computer_frame_max_bytes would close the channel and
            // end the session. The variable parts go: the app (a very long identity) and the
            // overview, whose loss makes the answer os_refused; every other answer keeps its code,
            // so an input that ran still says ok, and a capture keeps its image member.
            var reduced = members
            reduced["app"] = AppIdentity.unknown.json
            if reduced.removeValue(forKey: "screens") != nil {
                reduced["code"] = .string(ResultCode.osRefused.rawValue)
            }
            if encodingError(.object(reduced)) == nil {
                send(frame: .message(.object(reduced)))
                return reduced["image"] != nil
            }
            var refused: [String: JSONValue] = [
                "op": "done", "code": .string(ResultCode.osRefused.rawValue), "app": AppIdentity.unknown.json,
            ]
            for name in ["seq", "screen", "view"] {
                if let value = message[name] { refused[name] = value }
            }
            // Below the size of any answer (a limit only tests set) nothing can go out.
            if encodingError(.object(refused)) == nil {
                send(frame: .message(.object(refused)))
                return false
            }
        }
        send(frame: .message(message))
        return message["image"] != nil
    }

    /// The error encoding message would raise; nil when it fits a frame.
    private func encodingError(_ message: JSONValue) -> ChannelError? {
        do {
            _ = try codec.encode(.message(message))
            return nil
        } catch let error as ChannelError {
            return error
        } catch {
            return .invalidJSON
        }
    }

    private func send(frame: Frame) {
        guard let channel else { return }
        do {
            try channel.send(try codec.encode(frame))
        } catch {
            // The reader of the channel sees the broken connection and ends the session.
            log("channel send failed")
            channel.close()
        }
    }
}
