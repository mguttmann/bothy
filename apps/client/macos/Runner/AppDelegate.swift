// SPDX-License-Identifier: Apache-2.0

import Cocoa
import FlutterMacOS
import ServiceManagement

/// The application delegate of the desktop app on macOS.
///
/// Links of the URL scheme of the build branding (`BRANDING_URL_SCHEME`, docs/spec/
/// 15-client-architecture.md 11) arrive through `application(_:open:)` and go to Dart over the
/// channel of `DeepLinkChannel`. The APNs token callbacks go to `PushApple` (brief M5-04).
@main
class AppDelegate: FlutterAppDelegate {
  override func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
    // With the accounts in the menu bar the app stays without a window (D-CA-25-2).
    return !DesktopShell.shared.staysWithoutWindow
  }

  override func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool)
    -> Bool
  {
    // A click on the Dock icon brings the hidden window back.
    DesktopShell.shared.showHiddenWindow()
    return true
  }

  override func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool {
    return true
  }

  override func application(_ application: NSApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
    PushApple.shared.didRegister(deviceToken: deviceToken)
  }

  override func application(_ application: NSApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
    PushApple.shared.didFailToRegister()
  }

  override func application(_ application: NSApplication, open urls: [URL]) {
    DesktopShell.shared.showHiddenWindow()
    for url in urls {
      DeepLinkChannel.shared.receive(url.absoluteString)
    }
  }
}

/// Forwards deep links to Dart over the method channel `bothy/deep_links`.
///
/// A link that arrives before the Flutter engine runs (the app was started by the link) waits
/// in `pending` until Dart asks for it with `takePending`; later links go out at once with
/// `open`. Only the Dart side parses the link (`lib/app/deep_links.dart`).
final class DeepLinkChannel {
  /// The one instance of the app.
  static let shared = DeepLinkChannel()

  private var channel: FlutterMethodChannel?
  private var pending: [String] = []

  /// Connects the channel to the engine of the main window.
  func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/deep_links", binaryMessenger: messenger)
    channel.setMethodCallHandler { [weak self] call, result in
      guard call.method == "takePending" else {
        result(FlutterMethodNotImplemented)
        return
      }
      let links = self?.pending ?? []
      self?.pending.removeAll()
      result(links)
    }
    self.channel = channel
  }

  /// Hands a link to Dart, or keeps it until Dart asks.
  func receive(_ link: String) {
    guard let channel = channel else {
      pending.append(link)
      return
    }
    channel.invokeMethod("open", arguments: link)
  }
}

/// "Start at login" over the method channel `bothy/start_at_login` (docs/spec/
/// 15-client-architecture.md 10.3, docs/DECISIONS.md D-M4-30-4): the login item of the app
/// (`SMAppService.mainApp`, macOS 13 and later, the deployment target of the app). The system
/// keeps the value.
///
/// `isHidden` and `setHidden` keep in the user defaults whether that start shows no window
/// (docs/decisions.d/CA-25.md D-CA-25-12).
enum LoginItemChannel {
  private static let hiddenKey = "StartHidden"

  /// Whether the system started the app at the login and the person wants no window then. Only
  /// while the app launches: the reason is in the Apple event of the launch.
  static var launchesHidden: Bool {
    guard UserDefaults.standard.bool(forKey: hiddenKey),
      let event = NSAppleEventManager.shared().currentAppleEvent,
      event.eventID == AEEventID(kAEOpenApplication)
    else { return false }
    return event.paramDescriptor(forKeyword: AEKeyword(keyAEPropData))?.enumCodeValue
      == OSType(keyAELaunchedAsLogInItem)
  }

  /// Connects the channel to the engine of the main window.
  static func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/start_at_login", binaryMessenger: messenger)
    channel.setMethodCallHandler { call, result in
      switch call.method {
      case "isSupported":
        result(true)
      case "isEnabled":
        result(SMAppService.mainApp.status == .enabled)
      case "setEnabled":
        do {
          if (call.arguments as? Bool) == true {
            try SMAppService.mainApp.register()
          } else {
            try SMAppService.mainApp.unregister()
            UserDefaults.standard.removeObject(forKey: hiddenKey)
          }
          result(nil)
        } catch {
          result(FlutterError(code: "login_item", message: nil, details: nil))
        }
      case "isHidden":
        result(UserDefaults.standard.bool(forKey: hiddenKey))
      case "setHidden":
        UserDefaults.standard.set((call.arguments as? Bool) == true, forKey: hiddenKey)
        result(nil)
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }
}

/// The old items of the login keychain over the method channel `bothy/legacy_keychain`
/// (`MethodChannelLegacyKeychain` in lib/platform/secure_store.dart,
/// docs/decisions.d/FIX-macos-legacy-keychain-prompt.md): `read` answers `status` and `value`,
/// `delete` the status; both run on `LegacyKeychain.queue` and never show a dialog.
enum LegacyKeychainChannel {
  /// Connects the channel to the engine of the main window.
  static func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/legacy_keychain", binaryMessenger: messenger)
    channel.setMethodCallHandler { call, result in
      guard let args = call.arguments as? [String: Any],
        let service = args["service"] as? String, let account = args["account"] as? String
      else {
        result(FlutterError(code: "legacy_keychain", message: "service and account expected", details: nil))
        return
      }
      switch call.method {
      case "read":
        LegacyKeychain.queue.async {
          let (status, value) = LegacyKeychain.read(service: service, account: account)
          DispatchQueue.main.async {
            result(["status": Int(status), "value": value as Any])
          }
        }
      case "delete":
        LegacyKeychain.queue.async {
          let status = LegacyKeychain.delete(service: service, account: account)
          DispatchQueue.main.async { result(Int(status)) }
        }
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }
}

/// The clipboard of the block copies over the method channel `bothy/clipboard` (docs/spec/
/// 01-product.md 6.12 item 4, brief M4-48; `PlatformRichClipboard` in
/// lib/app/rich_clipboard.dart): `write` puts the plain text and the HTML form of a quote on the
/// general pasteboard in one change, so a rich editor pastes the formatting and every other app
/// the text. `readHtml` returns the HTML form on the pasteboard, for the platform test.
enum RichClipboardChannel {
  /// Connects the channel to the engine of the main window.
  static func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/clipboard", binaryMessenger: messenger)
    channel.setMethodCallHandler { call, result in
      switch call.method {
      case "write":
        guard let args = call.arguments as? [String: Any],
          let text = args["text"] as? String, let html = args["html"] as? String
        else {
          result(FlutterError(code: "clipboard", message: "text and html expected", details: nil))
          return
        }
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.declareTypes([.html, .string], owner: nil)
        let stored = pasteboard.setString(html, forType: .html)
          && pasteboard.setString(text, forType: .string)
        result(stored ? nil : FlutterError(code: "clipboard", message: nil, details: nil))
      case "readHtml":
        result(NSPasteboard.general.string(forType: .html))
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }
}

/// The window and its menu bar icon for Dart (brief M4-30, brief CU-07; docs/spec/
/// 15-client-architecture.md 10.3), as `desktop_shell.h` of the Windows runner (V3-APP-BUILD
/// replaced the packages window_manager and tray_manager with it):
///
/// - `bothy/desktop_window`: `start` with `preventClose` (a close then only reports `close`),
///   `hide`, `show` (brings the app and its window to the front) and `destroy` (ends the app);
///   the runner calls `event` with `close`, `focus`, `blur`, `minimize`, `restore`, `show` or
///   `hide`.
/// - `bothy/tray`: `show` with `tooltip` and `items` (maps with `key` and `label`, or
///   `separator`) puts the app icon into the menu bar or changes its menu, `popUpMenu` opens the
///   menu under the icon, `destroy` removes the icon; the runner calls `iconClick`,
///   `iconRightClick` and `itemClick` with the key of the chosen entry.
final class DesktopShell: NSObject, NSWindowDelegate {
  /// The one instance of the app.
  static let shared = DesktopShell()

  private weak var window: NSWindow?
  private var windowChannel: FlutterMethodChannel?
  private var trayChannel: FlutterMethodChannel?
  private var observers: [NSObjectProtocol] = []
  private var preventClose = false
  private var startedHidden = false
  private var activity: NSObjectProtocol?
  private var statusItem: NSStatusItem?
  private var menu = NSMenu()

  /// Whether the app runs on without a visible window: a close hides it
  /// (docs/decisions.d/CA-25.md D-CA-25-2), or it started hidden and was not shown yet.
  var staysWithoutWindow: Bool { preventClose || startedHidden }

  /// The button of the menu bar item, the place of the panel (`TrayPanel`).
  var statusButton: NSStatusBarButton? { statusItem?.button }

  /// Connects both channels to the engine of [window], the main window.
  func attach(messenger: FlutterBinaryMessenger, window: NSWindow) {
    self.window = window
    window.delegate = self
    let events: [(NSNotification.Name, String)] = [
      (NSWindow.didBecomeKeyNotification, "focus"),
      (NSWindow.didResignKeyNotification, "blur"),
      (NSWindow.didMiniaturizeNotification, "minimize"),
      (NSWindow.didDeminiaturizeNotification, "restore"),
    ]
    for (name, event) in events {
      observers.append(
        NotificationCenter.default.addObserver(
          forName: name, object: window, queue: .main
        ) { [weak self] _ in
          self?.windowEvent(event)
        })
    }
    // The window is on screen for an instant before this: the engine starts with its view.
    observers.append(
      NotificationCenter.default.addObserver(
        forName: NSApplication.didFinishLaunchingNotification, object: nil, queue: nil
      ) { [weak self] _ in
        guard LoginItemChannel.launchesHidden else { return }
        self?.startedHidden = true
        self?.window?.orderOut(nil)
      })
    let windowChannel = FlutterMethodChannel(
      name: "bothy/desktop_window", binaryMessenger: messenger)
    windowChannel.setMethodCallHandler { [weak self] call, result in
      self?.handleWindow(call, result)
    }
    self.windowChannel = windowChannel
    let trayChannel = FlutterMethodChannel(name: "bothy/tray", binaryMessenger: messenger)
    trayChannel.setMethodCallHandler { [weak self] call, result in
      self?.handleTray(call, result)
    }
    self.trayChannel = trayChannel
  }

  private func handleWindow(_ call: FlutterMethodCall, _ result: @escaping FlutterResult) {
    switch call.method {
    case "start":
      preventClose = (call.arguments as? [String: Any])?["preventClose"] as? Bool ?? false
      // Without a visible window the system would slow the timers down (App Nap), and the
      // percentages in the menu bar would stand still.
      if let running = activity { ProcessInfo.processInfo.endActivity(running) }
      activity =
        preventClose
        ? ProcessInfo.processInfo.beginActivity(
          options: .userInitiatedAllowingIdleSystemSleep, reason: "Accounts in the menu bar") : nil
      result(!startedHidden)
    case "hide":
      window?.orderOut(nil)
      windowEvent("hide")
      result(nil)
    case "show":
      showWindow()
      result(nil)
    case "destroy":
      result(nil)
      DispatchQueue.main.async { NSApp.terminate(nil) }
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  /// Shows the window when it is hidden or minimized.
  func showHiddenWindow() {
    if window?.isVisible == false { showWindow() }
  }

  /// Shows the window and brings it to the front.
  func showWindow() {
    startedHidden = false
    if window?.isMiniaturized == true { window?.deminiaturize(nil) }
    NSApp.activate(ignoringOtherApps: true)
    window?.makeKeyAndOrderFront(nil)
    windowEvent("show")
  }

  private func handleTray(_ call: FlutterMethodCall, _ result: @escaping FlutterResult) {
    switch call.method {
    case "show":
      guard let args = call.arguments as? [String: Any],
        let tooltip = args["tooltip"] as? String, let items = args["items"] as? [[String: Any]]
      else {
        result(FlutterError(code: "tray", message: "tooltip and items expected", details: nil))
        return
      }
      let menu = NSMenu()
      for item in items {
        if let key = item["key"] as? String, let label = item["label"] as? String {
          let entry = NSMenuItem(
            title: label, action: #selector(itemClicked(_:)), keyEquivalent: "")
          entry.target = self
          entry.representedObject = key
          menu.addItem(entry)
        } else {
          menu.addItem(.separator())
        }
      }
      self.menu = menu
      let item = statusItem ?? NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
      if let button = item.button {
        if statusItem == nil {
          button.target = self
          button.action = #selector(iconClicked(_:))
          button.sendAction(on: [.leftMouseUp, .rightMouseUp])
        }
        // The icon and the text next to it that Dart made (CA-25), else the icon of the app.
        let title = args["title"] as? String
        let drawn = (args["icon"] as? FlutterStandardTypedData).flatMap { NSImage(data: $0.data) }
        let image = drawn ?? NSApp.applicationIconImage.copy() as? NSImage
        image?.size = NSSize(width: 18, height: 18)
        button.image = image
        button.font = NSFont.monospacedDigitSystemFont(
          ofSize: NSFont.menuBarFont(ofSize: 0).pointSize, weight: .regular)
        button.title = title ?? ""
        button.imagePosition = title == nil ? .imageOnly : .imageLeading
        button.toolTip = tooltip
        button.setAccessibilityLabel(tooltip)
        item.length = title == nil ? NSStatusItem.squareLength : NSStatusItem.variableLength
      }
      statusItem = item
      result(nil)
    case "popUpMenu":
      result(nil)
      guard let item = statusItem else { return }
      // A menu set on the item opens on the next click; this click is that one.
      item.menu = menu
      item.button?.performClick(nil)
      item.menu = nil
    case "destroy":
      if let item = statusItem { NSStatusBar.system.removeStatusItem(item) }
      statusItem = nil
      result(nil)
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  @objc private func iconClicked(_ sender: Any?) {
    let right = NSApp.currentEvent?.type == .rightMouseUp
    trayChannel?.invokeMethod(right ? "iconRightClick" : "iconClick", arguments: nil)
  }

  @objc private func itemClicked(_ sender: NSMenuItem) {
    trayChannel?.invokeMethod("itemClick", arguments: sender.representedObject as? String)
  }

  private func windowEvent(_ name: String) {
    windowChannel?.invokeMethod("event", arguments: name)
  }

  func windowShouldClose(_ sender: NSWindow) -> Bool {
    guard preventClose else { return true }
    windowEvent("close")
    return false
  }
}

/// The panel under the menu bar item (docs/decisions.d/CA-25.md D-CA-25-3): a popover with a
/// second Flutter engine that runs `trayPanelMain`.
///
/// It only passes strings on over the channel `bothy/tray_panel` of both engines. The main app
/// calls `open` and `update` with the view, `close` and `destroy`, and gets `action` with what
/// the person pressed and `closed`. The panel asks once for the view with `ready`, gets every
/// later one as `view`, and calls `action`, `height` and `close`.
final class TrayPanel: NSObject, NSPopoverDelegate {
  /// The one panel of the app.
  static let shared = TrayPanel()

  private static let width = 460.0
  private var mainChannel: FlutterMethodChannel?
  private var panelChannel: FlutterMethodChannel?
  private var engine: FlutterEngine?
  private var popover: NSPopover?
  private var view: String?
  private var closedAt = Date.distantPast

  /// Connects the channel to the engine of the main window.
  func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/tray_panel", binaryMessenger: messenger)
    channel.setMethodCallHandler { [weak self] call, result in
      switch call.method {
      case "open":
        self?.view = call.arguments as? String
        self?.open()
      case "update":
        self?.view = call.arguments as? String
        self?.panelChannel?.invokeMethod("view", arguments: call.arguments)
      case "close":
        self?.popover?.performClose(nil)
      case "destroy":
        self?.destroy()
      default:
        result(FlutterMethodNotImplemented)
        return
      }
      result(nil)
    }
    mainChannel = channel
  }

  private func open() {
    if let shown = popover, shown.isShown {
      shown.performClose(nil)
      return
    }
    // The click on the item that closed the panel does not open it again.
    guard Date().timeIntervalSince(closedAt) > 0.3,
      let button = DesktopShell.shared.statusButton
    else { return }
    let popover = self.popover ?? create()
    panelChannel?.invokeMethod("view", arguments: view)
    popover.show(relativeTo: button.bounds, of: button, preferredEdge: .minY)
    popover.contentViewController?.view.window?.makeKey()
  }

  private func create() -> NSPopover {
    // A new engine makes itself the one that is asked before the app ends. That stays the main
    // one, which sends its last metrics then. The property is private to Flutter: when a version
    // has it no more, only these metrics are lost (docs/quality/toolchain.md, Updates).
    let name = "terminationHandler"
    let known = { (object: NSObject) in
      object.responds(to: NSSelectorFromString(name))
        && object.responds(to: NSSelectorFromString("setTerminationHandler:"))
    }
    let delegate = (NSApp.delegate as? NSObject).flatMap { known($0) ? $0 : nil }
    let handler = delegate?.value(forKey: name)
    let engine = FlutterEngine(name: "tray_panel", project: nil, allowHeadlessExecution: true)
    delegate?.setValue(handler, forKey: name)
    let channel = FlutterMethodChannel(
      name: "bothy/tray_panel", binaryMessenger: engine.binaryMessenger)
    channel.setMethodCallHandler { [weak self] call, result in
      switch call.method {
      case "ready":
        result(self?.view)
        return
      case "action":
        self?.mainChannel?.invokeMethod("action", arguments: call.arguments)
      case "height":
        if let height = call.arguments as? Double {
          self?.popover?.contentSize = NSSize(width: TrayPanel.width, height: height)
        }
      case "close":
        self?.popover?.performClose(nil)
      default:
        result(FlutterMethodNotImplemented)
        return
      }
      result(nil)
    }
    engine.run(withEntrypoint: "trayPanelMain")
    let popover = NSPopover()
    popover.behavior = .transient
    popover.delegate = self
    popover.contentViewController = FlutterViewController(engine: engine, nibName: nil, bundle: nil)
    popover.contentSize = NSSize(width: TrayPanel.width, height: 320)
    self.engine = engine
    self.panelChannel = channel
    self.popover = popover
    return popover
  }

  private func destroy() {
    popover?.close()
    popover = nil
    panelChannel?.setMethodCallHandler(nil)
    panelChannel = nil
    engine?.shutDownEngine()
    engine = nil
    view = nil
  }

  func popoverWillClose(_ notification: Notification) {
    // Not in `popoverDidClose`, which comes only after the animation.
    closedAt = Date()
  }

  func popoverDidClose(_ notification: Notification) {
    mainChannel?.invokeMethod("closed", arguments: nil)
  }
}

/// Automatic updates of the Developer ID edition with Sparkle 2 (docs/spec/18-release.md 8,
/// docs/decisions.d/M7-12.md D-M7-12-3).
///
/// The release build (tools/distribution/apple.py) embeds Sparkle.framework and writes the feed,
/// the public EdDSA key and the installer service into `Info.plist`; any other build has none of
/// them, and the updater stays off. Sparkle is loaded at run time, so the project links no Sparkle
/// and debug and test builds need none. The installation follows the default (stable) channel and
/// the channels of the user default `UpdateChannels` (an array of names, for example `beta`).
final class AppUpdater: NSObject {
  /// The one instance; it is also the updater's delegate, which Sparkle holds weakly.
  static let shared = AppUpdater()

  private var controller: NSObject?

  /// Starts Sparkle's standard updater once, when the build carries Sparkle and a feed.
  func start() {
    guard controller == nil,
      Bundle.main.object(forInfoDictionaryKey: "SUFeedURL") != nil,
      let frameworks = Bundle.main.privateFrameworksPath,
      let sparkle = Bundle(path: "\(frameworks)/Sparkle.framework"), sparkle.load(),
      let type = NSClassFromString("SPUStandardUpdaterController") as? NSObject.Type
    else { return }
    let initializer = NSSelectorFromString("initWithUpdaterDelegate:userDriverDelegate:")
    // `alloc` hands over one reference that `init` consumes; `init` returns one that we keep.
    guard
      let allocated = type.perform(NSSelectorFromString("alloc"))?.takeUnretainedValue()
        as? NSObject,
      allocated.responds(to: initializer)
    else { return }
    controller = allocated.perform(initializer, with: self, with: nil)?.takeRetainedValue()
      as? NSObject
  }

  /// The method channel `bothy/updater` (brief M7-13): `checkForUpdates` starts Sparkle's own
  /// update check with its window, the update path of the app when the instance requires a
  /// newer version, and answers true; false when the build carries no Sparkle, so the app opens
  /// the download address of its build configuration instead.
  func attach(messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "bothy/updater", binaryMessenger: messenger)
    channel.setMethodCallHandler { [weak self] call, result in
      switch call.method {
      case "checkForUpdates":
        let check = NSSelectorFromString("checkForUpdates:")
        guard let controller = self?.controller, controller.responds(to: check) else {
          result(false)
          return
        }
        controller.perform(check, with: nil)
        result(true)
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }

  /// `SPUUpdaterDelegate`: the channels besides the default one this installation follows.
  @objc(allowedChannelsForUpdater:)
  func allowedChannels(forUpdater updater: NSObject) -> Set<String> {
    Set(UserDefaults.standard.stringArray(forKey: "UpdateChannels") ?? [])
  }
}
