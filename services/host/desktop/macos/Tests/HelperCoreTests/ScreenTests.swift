// SPDX-License-Identifier: Apache-2.0

import Foundation
import HelperCore
import XCTest

/// The monitor choice (decisions.d/FIX-CU-MONITOR.md): every case of the shared vectors
/// `services/host/testdata/computer/screen-vectors.json`, which the Windows helper runs too, and
/// the controller's answers with the `view` and to `screens`.
final class ScreenTests: XCTestCase {
    static func load() throws -> JSONValue {
        var url = URL(fileURLWithPath: #filePath)
        for _ in 0..<5 { url.deleteLastPathComponent() }  // up to services/host
        url.appendPathComponent("testdata/computer/screen-vectors.json")
        return try JSONValue.parse(Data(contentsOf: url))
    }

    private func desktop(_ d: JSONValue) throws -> DesktopInfo {
        let monitors = try XCTUnwrap(d["monitors"]?.arrayValue).map { m in
            ScreenGeometry(
                x: m["x"]?.doubleValue ?? .nan, y: m["y"]?.doubleValue ?? .nan,
                width: m["width"]?.doubleValue ?? .nan, height: m["height"]?.doubleValue ?? .nan,
                scale: m["scale"]?.doubleValue ?? .nan)
        }
        let windows = try XCTUnwrap(d["windows"]?.arrayValue).map { w in
            let r = w["rect"]?.arrayValue?.compactMap(\.doubleValue) ?? []
            return WindowInfo(
                rect: Rect(x: r[0], y: r[1], width: r[2], height: r[3]),
                app: AppIdentity(id: w["app"]?.stringValue ?? "", name: "", signer: ""),
                minimized: w["minimized"]?.boolValue ?? false, frontmost: w["frontmost"]?.boolValue ?? false)
        }
        return DesktopInfo(
            monitors: monitors, main: Int(d["main"]?.intValue ?? 0), windows: windows,
            frontHidden: d["front_hidden"]?.boolValue ?? false)
    }

    func testEveryVector() throws {
        let cases = try XCTUnwrap(Self.load()["cases"]?.arrayValue)
        XCTAssertGreaterThanOrEqual(cases.count, 10)
        for item in cases {
            let name = item["name"]?.stringValue ?? "?"
            var current = try desktop(XCTUnwrap(item["desktop"]))
            if let want = item["overview"] {
                let o = Screens.overview(current)
                let monitors = try XCTUnwrap(want["monitors"]?.arrayValue)
                XCTAssertEqual(o.monitors.count, monitors.count, name)
                for (got, w) in zip(o.monitors, monitors) {
                    XCTAssertEqual(got.screen.x, w["x"]?.doubleValue, name)
                    XCTAssertEqual(got.screen.y, w["y"]?.doubleValue, name)
                    XCTAssertEqual(got.main, w["main"]?.boolValue, name)
                }
                let windows = try XCTUnwrap(want["windows"]?.arrayValue)
                XCTAssertEqual(o.windows.count, windows.count, name)
                for (got, w) in zip(o.windows, windows) {
                    XCTAssertEqual(got.app.id, w["app"]?.stringValue, name)
                    XCTAssertEqual(Int64(got.monitor), w["monitor"]?.intValue, name)
                    XCTAssertEqual(got.state.rawValue, w["state"]?.stringValue, name)
                    XCTAssertEqual(got.frontmost, w["frontmost"]?.boolValue, name)
                }
            }
            var chooser = ScreenChooser()
            for (index, step) in try XCTUnwrap(item["steps"]?.arrayValue).enumerated() {
                let at = "\(name) step \(index + 1)"
                if let number = step["choose"]?.intValue {
                    XCTAssertEqual(chooser.choose(current, number: Int(number)), step["ok"]?.boolValue, at)
                } else if let d = step["desktop"] {
                    current = try desktop(d)
                } else if let want = step["view"] {
                    let got = try XCTUnwrap(chooser.view(current), at)
                    XCTAssertEqual(got.json, want, at)
                } else {
                    XCTFail("unknown step in \(at)")
                }
            }
        }
    }

    func testOverviewListsAtMostTheBound() {
        let windows = (0..<(maxOverviewWindows + 5)).map { i in
            WindowInfo(
                rect: Rect(x: Double(i), y: 0, width: 100, height: 100),
                app: AppIdentity(id: "com.example.app", name: "App", signer: ""), frontmost: i == 0)
        }
        let o = Screens.overview(
            DesktopInfo(monitors: [ScreenGeometry(x: 0, y: 0, width: 1920, height: 1080, scale: 1)], windows: windows))
        XCTAssertEqual(o.windows.count, maxOverviewWindows)
        XCTAssertTrue(o.windows[0].frontmost)
    }

    /// Two Mac monitors: the built-in Retina display as the main one and an external one to the
    /// left with a negative origin.
    private static let twoMonitors = DesktopInfo(
        monitors: [
            ScreenGeometry(x: 0, y: 0, width: 1512, height: 982, scale: 2),
            ScreenGeometry(x: -1920, y: -98, width: 1920, height: 1080, scale: 1),
        ], main: 0,
        windows: [
            WindowInfo(
                rect: Rect(x: 100, y: 50, width: 1200, height: 800),
                app: AppIdentity(id: "com.example.editor", name: "Editor", signer: ""), frontmost: true),
            WindowInfo(
                rect: Rect(x: -1800, y: 0, width: 1600, height: 900),
                app: AppIdentity(id: "com.example.browser", name: "Browser", signer: "")),
        ])

    func testCaptureFollowsTheFrontmostWindowAndSaysWhichMonitor() throws {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.show()
        rig.host(["op": "capture", "seq": 9, "max_edge": 1280, "format": "jpeg", "quality": 80])
        XCTAssertNil(rig.channel.messages.last { $0["op"] == "done" }?["view"])  // an older host does not ask
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80, "view": true])
        let done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["code"], "ok")
        XCTAssertEqual(done["screen"]?["x"], 0)
        XCTAssertEqual(
            done["view"],
            ["monitor": 2, "count": 2, "main": true, "chosen": false, "front": "visible", "front_monitor": 2])
        XCTAssertEqual(rig.capturer.desktopsWithApps, 0)
    }

    func testCaptureWithAMonitorPinsItForCaptureAndInput() throws {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.show()
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80, "monitor": 1, "view": true])
        var done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["screen"]?["x"], -1920)
        XCTAssertEqual(done["view"]?["chosen"], true)
        XCTAssertEqual(rig.capturer.requests.last?.width, 1280)
        XCTAssertEqual(rig.capturer.requests.last?.height, 720)
        rig.host(["op": "do", "seq": 2, "action": "mouse_move", "x": -1000, "y": 300, "view": true])
        done = try XCTUnwrap(rig.last)
        XCTAssertEqual(done["code"], "ok")
        XCTAssertEqual(done["screen"]?["x"], -1920)
        XCTAssertEqual(done["view"]?["monitor"], 1)
        rig.host(["op": "capture", "seq": 3, "max_edge": 1280, "format": "jpeg", "quality": 80, "monitor": 0, "view": true])
        done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["view"]?["monitor"], 2)
        XCTAssertEqual(done["view"]?["chosen"], false)
        // A new session follows again.
        rig.host(["op": "capture", "seq": 4, "max_edge": 1280, "format": "jpeg", "quality": 80, "monitor": 1, "view": true])
        rig.host(["op": "show", "session_id": "0192f3a4-5b6c-7d8e-9f01-000000000002", "agent_name": "Builder"])
        rig.host(["op": "capture", "seq": 5, "max_edge": 1280, "format": "jpeg", "quality": 80, "view": true])
        done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["view"]?["monitor"], 2)
    }

    func testAPinEndsWhenNoMonitorIsReported() throws {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.show()
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80, "monitor": 1, "view": true])
        XCTAssertEqual(rig.channel.messages.last { $0["op"] == "done" }?["view"]?["chosen"], true)
        rig.capturer.noDesktop = true
        rig.host(["op": "capture", "seq": 2, "max_edge": 1280, "format": "jpeg", "quality": 80, "view": true])
        XCTAssertEqual(rig.last?["code"], "os_refused")
        // The same monitors come back: the pin ended with them, the helper follows again.
        rig.capturer.noDesktop = false
        rig.host(["op": "capture", "seq": 3, "max_edge": 1280, "format": "jpeg", "quality": 80, "view": true])
        let done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["view"]?["chosen"], false)
        XCTAssertEqual(done["view"]?["monitor"], 2)
    }

    func testTheAppOfAnImageIsTheOneOfItsMonitorChoice() throws {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.show()
        rig.capturer.duringCapture = {
            rig.inspector.app = AppIdentity(id: "com.example.browser", name: "Browser", signer: "")
        }
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80, "view": true])
        let done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["app"]?["id"], "com.example.editor")
        XCTAssertEqual(done["view"]?["monitor"], 2)
    }

    func testAnAnswerBeyondTheFrameLimitIsRefusedNotDropped() throws {
        let rig = Rig(frameMaxBytes: 4096)
        var desktop = Self.twoMonitors
        let long = String(repeating: "n", count: 200)
        for _ in 0..<40 {
            desktop.windows.append(
                WindowInfo(rect: Rect(x: 0, y: 0, width: 100, height: 100), app: AppIdentity(id: long, name: long, signer: "")))
        }
        rig.capturer.desktopInfo = desktop
        rig.show()
        rig.host(["op": "screens", "seq": 9])
        let done = try XCTUnwrap(rig.last)
        XCTAssertEqual(done["code"], "os_refused")
        XCTAssertEqual(done["seq"], 9)
        XCTAssertNil(done["screens"])
        XCTAssertEqual(rig.channel.closed, 0)
        // An answer that fits goes out unchanged.
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.host(["op": "screens", "seq": 10])
        XCTAssertEqual(rig.last?["code"], "ok")
    }

    func testAnAnswerBeyondTheFrameLimitKeepsItsCodeAndImageWithoutTheApp() throws {
        let rig = Rig(frameMaxBytes: 600)
        rig.inspector.app = AppIdentity(id: String(repeating: "n", count: 1000), name: "Editor", signer: "")
        rig.show()
        // A capture: the done keeps its code and image member, the app goes, and the image follows.
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80])
        let done = try XCTUnwrap(rig.channel.messages.last { $0["op"] == "done" })
        XCTAssertEqual(done["code"], "ok")
        XCTAssertNotNil(done["image"])
        XCTAssertEqual(done["app"]?["id"], "")
        guard case .image = try XCTUnwrap(rig.channel.sent.last) else {
            return XCTFail("no image after the done")
        }
        XCTAssertEqual(rig.channel.closed, 0)
        // An input that ran says ok, not os_refused.
        rig.host(["op": "do", "seq": 2, "action": "mouse_move", "x": 10, "y": 20])
        XCTAssertEqual(rig.last?["code"], "ok")
        XCTAssertFalse(rig.injector.events.isEmpty)
    }

    func testARefusedCaptureSendsNoImage() throws {
        // A limit that holds the refusal but not the done with its image member: the image stays
        // back, so the host never reads an image no done announced.
        let probe = Rig()
        probe.show()
        probe.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80])
        let ok = try XCTUnwrap(probe.channel.messages.last { $0["op"] == "done" })
        let codec = FrameCodec(maxFrameBytes: HostConfig.defaultFrameMaxBytes)
        func size(_ value: JSONValue) throws -> Int { try codec.encode(.message(value)).count - 4 }
        var reduced = try XCTUnwrap(ok.objectValue)
        reduced["app"] = AppIdentity.unknown.json
        let minimal: JSONValue = [
            "op": "done", "code": "os_refused", "app": AppIdentity.unknown.json, "seq": 1,
            "screen": try XCTUnwrap(ok["screen"]),
        ]
        let limit = try size(minimal)
        XCTAssertGreaterThan(try size(.object(reduced)), limit)
        let rig = Rig(frameMaxBytes: limit)
        rig.inspector.app = AppIdentity(id: String(repeating: "n", count: 1000), name: "Editor", signer: "")
        rig.show()
        rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80])
        XCTAssertEqual(rig.last?["code"], "os_refused")
        XCTAssertNil(rig.last?["image"])
        XCTAssertFalse(rig.channel.sent.contains { if case .image = $0 { return true } else { return false } })
    }

    func testAnUnknownMonitorIsInvalidAndCapturesNothing() {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.show()
        for monitor: JSONValue in [3, -1, "1"] {
            rig.host(["op": "capture", "seq": 1, "max_edge": 1280, "format": "jpeg", "quality": 80, "monitor": monitor])
            XCTAssertEqual(rig.last?["code"], "invalid_action")
        }
        XCTAssertTrue(rig.capturer.requests.isEmpty)
    }

    func testScreensAnswersTheOverviewAndTheView() throws {
        let rig = Rig()
        rig.capturer.desktopInfo = Self.twoMonitors
        rig.host(["op": "screens", "seq": 1])
        XCTAssertEqual(rig.last?["code"], "invalid_action")  // no session
        rig.show()
        rig.host(["op": "screens", "seq": 2])
        let done = try XCTUnwrap(rig.last)
        XCTAssertEqual(done["code"], "ok")
        XCTAssertEqual(done["view"]?["monitor"], 2)
        let screens = try XCTUnwrap(done["screens"])
        XCTAssertEqual(
            screens["monitors"]?.arrayValue?.first,
            ["x": -1920, "y": -98, "width": 1920, "height": 1080, "scale": 1, "main": false])
        XCTAssertEqual(
            screens["windows"]?.arrayValue?.last,
            [
                "app": ["id": "com.example.browser", "name": "Browser", "signer": ""], "monitor": 1,
                "state": "visible", "frontmost": false,
            ])
        XCTAssertEqual(rig.capturer.desktopsWithApps, 1)
        XCTAssertTrue(rig.capturer.requests.isEmpty)
        rig.capturer.noDesktop = true
        rig.host(["op": "screens", "seq": 3])
        XCTAssertEqual(rig.last?["code"], "os_refused")
    }
}
