// SPDX-License-Identifier: Apache-2.0

import AuthenticationServices
import Flutter
import GameController
import UIKit

/// The runner's own plugin (brief M5-02 Design notes 3 and 6): the Pigeon host API
/// `IosPlatformApi` and the deep links of the URL scheme of the build branding
/// (`BRANDING_URL_SCHEME`, docs/spec/15-client-architecture.md 11).
///
/// Links arrive through the scene life cycle: at the start in the connection options, later in
/// `scene(_:openURLContexts:)`. They go to Dart over the channel of `DeepLinkChannel`; only the
/// Dart side parses them (`lib/app/deep_links.dart`).
final class IosPlatformPlugin: NSObject, FlutterPlugin, FlutterSceneLifeCycleDelegate {
  private let api = IosPlatformApiImpl()

  /// Connects the host API and the deep link channel to the engine of [registrar].
  static func register(with registrar: FlutterPluginRegistrar) {
    let plugin = IosPlatformPlugin()
    IosPlatformApiSetup.setUp(binaryMessenger: registrar.messenger(), api: plugin.api)
    DeepLinkChannel.shared.attach(messenger: registrar.messenger())
    TerminalScreenEvents.shared.attach(messenger: registrar.messenger())
    registrar.addSceneDelegate(plugin)
  }

  /// Hands the links that started the app to Dart; returns `false`, so Flutter still sets up
  /// the scene.
  func scene(
    _ scene: UIScene,
    willConnectTo session: UISceneSession,
    options connectionOptions: UIScene.ConnectionOptions?
  ) -> Bool {
    for context in connectionOptions?.urlContexts ?? [] {
      DeepLinkChannel.shared.receive(context.url.absoluteString)
    }
    return false
  }

  /// Hands the links that arrive while the app runs to Dart.
  func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) -> Bool {
    for context in URLContexts {
      DeepLinkChannel.shared.receive(context.url.absoluteString)
    }
    return !URLContexts.isEmpty
  }
}

/// Tells the app when the screen capture starts or ends and when a physical keyboard connects or
/// disconnects (brief M5-12 Design notes 2 and 4): the terminal hides its content while the
/// screen is captured, and its extra keys bar while a keyboard is connected. iOS cannot block a
/// screenshot; the residual risk is recorded in docs/decisions.d/M5-12.md (D-M5-12-3).
final class TerminalScreenEvents {
  /// The one instance of the app.
  static let shared = TerminalScreenEvents()

  private var events: IosScreenEvents?
  private var observers: [NSObjectProtocol] = []

  /// Connects the events to the engine and starts observing.
  func attach(messenger: FlutterBinaryMessenger) {
    events = IosScreenEvents(binaryMessenger: messenger)
    guard observers.isEmpty else { return }
    let center = NotificationCenter.default
    observers.append(
      center.addObserver(
        forName: UIScreen.capturedDidChangeNotification, object: nil, queue: .main
      ) { [weak self] _ in
        self?.send { try await $0.captureChanged(captured: UIScreen.main.isCaptured) }
      })
    for name in [Notification.Name.GCKeyboardDidConnect, .GCKeyboardDidDisconnect] {
      observers.append(
        center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
          self?.send {
            try await $0.hardwareKeyboardChanged(connected: GCKeyboard.coalesced != nil)
          }
        })
    }
  }

  private func send(_ call: @escaping @MainActor (IosScreenEvents) async throws -> Void) {
    guard let events = events else { return }
    Task { @MainActor in
      // No listening app: the app asks the state again when the terminal opens.
      try? await call(events)
    }
  }
}

/// Forwards deep links to Dart over the method channel `bothy/deep_links`, like the macOS
/// runner: a link that arrives before Dart listens waits in `pending` until Dart asks with
/// `takePending`; later links go out at once with `open`.
final class DeepLinkChannel {
  /// The one instance of the app.
  static let shared = DeepLinkChannel()

  private var channel: FlutterMethodChannel?
  private var pending: [String] = []

  /// Connects the channel to the engine.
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

/// The key window of the app, the anchor of the system sheets.
private func keyWindow() -> UIWindow {
  let windows = UIApplication.shared.connectedScenes
    .compactMap { $0 as? UIWindowScene }
    .flatMap { $0.windows }
  return windows.first { $0.isKeyWindow } ?? windows.first ?? UIWindow()
}

/// An error for Dart with a stable code and no local details.
private func failure(_ code: String) -> PigeonError {
  PigeonError(code: code, message: nil, details: nil)
}

/// The host side of `IosPlatformApi`: every system call runs on the main queue, every error
/// leaves as a `PigeonError` with the code `cancelled`, `unavailable` or `failed`.
final class IosPlatformApiImpl: NSObject, IosPlatformApi,
  ASWebAuthenticationPresentationContextProviding
{
  private var webSession: ASWebAuthenticationSession?
  private var ceremony: PasskeyCeremony?

  // MARK: Login in the system browser (15 8, 08 14.1)

  /// One `ASWebAuthenticationSession` without an ephemeral browser session, so the identity
  /// provider's session can be reused (RFC 8252); never a web view.
  func authenticate(url: String, callbackScheme: String) async throws -> String {
    guard let target = URL(string: url) else { throw failure("failed") }
    return try await withCheckedThrowingContinuation { continuation in
      // The start holds `self` until the session is set; the callback must not keep it alive.
      DispatchQueue.main.async { [self] in
        let session = ASWebAuthenticationSession(
          url: target,
          callbackURLScheme: callbackScheme
        ) { [weak self] callback, error in
          self?.webSession = nil
          if let callback = callback {
            continuation.resume(returning: callback.absoluteString)
            return
          }
          let cancelled =
            (error as? ASWebAuthenticationSessionError)?.code == .canceledLogin
          continuation.resume(throwing: failure(cancelled ? "cancelled" : "failed"))
        }
        session.presentationContextProvider = self
        session.prefersEphemeralWebBrowserSession = false
        self.webSession = session
        if !session.start() {
          self.webSession = nil
          continuation.resume(throwing: failure("unavailable"))
        }
      }
    }
  }

  /// The key window presents the login sheet.
  func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
    keyWindow()
  }

  // MARK: Passkeys (08 2.5; only with an associated domain, 15 8)

  /// A passkey assertion for the request options of the server (the relying party ID, the
  /// challenge, the allowed credentials and the user verification).
  func passkeyAssertion(requestOptionsJson: String) async throws -> String {
    let options = try json(requestOptionsJson)
    guard let rpId = options["rpId"] as? String,
      let challenge = base64url(options["challenge"])
    else { throw failure("failed") }
    let allowed = (options["allowCredentials"] as? [[String: Any]] ?? [])
      .compactMap { base64url($0["id"]) }
    let verification = options["userVerification"] as? String
    return try await withCheckedThrowingContinuation { continuation in
      DispatchQueue.main.async {
        let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(
          relyingPartyIdentifier: rpId)
        let request = provider.createCredentialAssertionRequest(challenge: challenge)
        request.allowedCredentials = allowed.map {
          ASAuthorizationPlatformPublicKeyCredentialDescriptor(credentialID: $0)
        }
        if let verification = verification {
          request.userVerificationPreference =
            ASAuthorizationPublicKeyCredentialUserVerificationPreference(rawValue: verification)
        }
        self.run(request, continuation)
      }
    }
  }

  /// A passkey registration for the creation options of the server (the relying party, the
  /// user, the challenge and the user verification).
  func passkeyRegistration(creationOptionsJson: String) async throws -> String {
    let options = try json(creationOptionsJson)
    guard let rp = options["rp"] as? [String: Any], let rpId = rp["id"] as? String,
      let user = options["user"] as? [String: Any], let userId = base64url(user["id"]),
      let name = user["name"] as? String,
      let challenge = base64url(options["challenge"])
    else { throw failure("failed") }
    let selection = options["authenticatorSelection"] as? [String: Any]
    let verification = selection?["userVerification"] as? String
    return try await withCheckedThrowingContinuation { continuation in
      DispatchQueue.main.async {
        let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(
          relyingPartyIdentifier: rpId)
        let request = provider.createCredentialRegistrationRequest(
          challenge: challenge, name: name, userID: userId)
        if let verification = verification {
          request.userVerificationPreference =
            ASAuthorizationPublicKeyCredentialUserVerificationPreference(rawValue: verification)
        }
        self.run(request, continuation)
      }
    }
  }

  private func run(
    _ request: ASAuthorizationRequest,
    _ continuation: CheckedContinuation<String, Error>
  ) {
    // A new request ends a running ceremony with `cancelled` first; replaced, its continuation
    // would never resume (finding client-native-13).
    ceremony?.cancel()
    let controller = ASAuthorizationController(authorizationRequests: [request])
    let ceremony = PasskeyCeremony(controller: controller) { [weak self] ended, result in
      if self?.ceremony === ended { self?.ceremony = nil }
      continuation.resume(with: result)
    }
    self.ceremony = ceremony
    controller.delegate = ceremony
    controller.presentationContextProvider = ceremony
    controller.performRequests()
  }

  // MARK: File protection (15 6.3)

  /// Sets `NSFileProtectionComplete` on every existing path.
  func protectFiles(paths: [String]) throws {
    let files = FileManager.default
    for path in paths where files.fileExists(atPath: path) {
      do {
        try files.setAttributes([.protectionKey: FileProtectionType.complete], ofItemAtPath: path)
      } catch {
        throw failure("failed")
      }
    }
  }

  // MARK: Time since boot (M5-08)

  /// Milliseconds of Darwin's `CLOCK_MONOTONIC`, which counts sleep and cannot be set: the app
  /// lock counts the time a sleeping device spends with it (D-M5-08-8).
  func sinceBootMillis() throws -> Int64 {
    Int64(clock_gettime_nsec_np(CLOCK_MONOTONIC) / 1_000_000)
  }

  // MARK: Background tasks (docs/decisions.d/FIX-ios-refresh-suspend.md)

  /// The tasks begun and not yet ended; touched only on the main queue (the Pigeon handlers and
  /// the expiration handler of UIKit run there).
  private var backgroundTasks: Set<UIBackgroundTaskIdentifier> = []

  /// Begins a background task. When the background time runs out the system calls the
  /// expiration of every task, and each ends all tasks still open, so an app whose work outlives
  /// the time is suspended instead of terminated.
  func beginBackgroundTask(name: String) throws -> Int64 {
    let id = UIApplication.shared.beginBackgroundTask(withName: name) { [weak self] in
      self?.endAllBackgroundTasks()
    }
    if id != .invalid { backgroundTasks.insert(id) }
    return Int64(id.rawValue)
  }

  /// Ends a background task; an ended or unknown one is no error.
  func endBackgroundTask(id: Int64) throws {
    let task = UIBackgroundTaskIdentifier(rawValue: Int(id))
    guard backgroundTasks.remove(task) != nil else { return }
    UIApplication.shared.endBackgroundTask(task)
  }

  private func endAllBackgroundTasks() {
    let open = backgroundTasks
    backgroundTasks.removeAll()
    for task in open {
      UIApplication.shared.endBackgroundTask(task)
    }
  }

  // MARK: Files for other apps (docs/decisions.d/FIX-PHONE-SAVE-AS.md)

  private var fileDialog: FileDialog?
  private weak var lastFileDialog: UIViewController?

  /// Stores a copy of the file at a path where the person chooses.
  func saveFile(path: String) async throws {
    try await runFileDialog { dialog, _ in dialog.exporter(of: URL(fileURLWithPath: path)) }
  }

  /// Shows the share sheet for the file at a path.
  func shareFile(path: String) async throws {
    try await runFileDialog { dialog, presenter in
      dialog.shareSheet(for: URL(fileURLWithPath: path), over: presenter)
    }
  }

  /// Presents what [make] builds above the shown view controller and waits for its end; a second
  /// dialog while one is open ends with `cancelled`. UIKit refuses to present above a view
  /// controller that is being dismissed, so a running dismissal ends first, also the one of the
  /// dialog before, which may still be about to start.
  private func runFileDialog(
    _ make: @escaping @MainActor (FileDialog, UIViewController) -> UIViewController
  ) async throws {
    try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
      Task { @MainActor [self] in
        guard fileDialog == nil else {
          continuation.resume(throwing: failure("cancelled"))
          return
        }
        // From here on only the dialog resumes the continuation, exactly once.
        let dialog = FileDialog { [weak self] result in
          self?.fileDialog = nil
          continuation.resume(with: result)
        }
        fileDialog = dialog
        guard var presenter = keyWindow().rootViewController else {
          dialog.finish(.failure(failure("unavailable")))
          return
        }
        var waits = 0
        while let shown = presenter.presentedViewController {
          if !shown.isBeingDismissed && shown !== lastFileDialog {
            presenter = shown
          } else if waits < 60 {
            waits += 1
            try? await Task.sleep(nanoseconds: 50_000_000)
          } else {
            break
          }
        }
        let controller = make(dialog, presenter)
        lastFileDialog = controller
        presenter.present(controller, animated: true)
        if controller.presentingViewController == nil {
          dialog.finish(.failure(failure("failed")))
        }
      }
    }
  }

  // MARK: Terminal (brief M5-12 Design notes 2 and 4)

  /// Whether the screen is recorded, mirrored or shown on another display now.
  func screenCaptured() throws -> Bool {
    UIScreen.main.isCaptured
  }

  /// Whether a physical keyboard is connected.
  func hardwareKeyboardConnected() throws -> Bool {
    GCKeyboard.coalesced != nil
  }

  // MARK: Device name (08 5.1)

  /// `UIDevice.name` with the hardware model identifier (`utsname.machine`), so the device
  /// list tells the kinds of devices apart; the identifier is left out when it is empty or
  /// already part of the name.
  func deviceName() throws -> String {
    var system = utsname()
    uname(&system)
    let machine = withUnsafeBytes(of: &system.machine) { raw in
      // swiftlint:disable:next optional_data_string_conversion - uname names the machine in ASCII
      String(decoding: raw.prefix { $0 != 0 }, as: UTF8.self)
    }
    let name = UIDevice.current.name
    return machine.isEmpty || name.contains(machine) ? name : "\(name) (\(machine))"
  }

  /// The protection class of a path, or nil when it is missing.
  func fileProtection(path: String) throws -> String? {
    let files = FileManager.default
    guard files.fileExists(atPath: path) else { return nil }
    guard let attributes = try? files.attributesOfItem(atPath: path) else {
      throw failure("failed")
    }
    switch attributes[.protectionKey] as? FileProtectionType {
    case .complete?: return "complete"
    case .completeUnlessOpen?: return "completeUnlessOpen"
    case .completeUntilFirstUserAuthentication?: return "completeUntilFirstUserAuthentication"
    default: return "none"
    }
  }
}

/// One passkey ceremony of `ASAuthorizationController`: turns the platform credential into the
/// `PublicKeyCredential` JSON of WebAuthn Level 3 with base64url fields. It ends exactly once,
/// with the controller's answer or with `cancel()`; everything runs on the main queue.
private final class PasskeyCeremony: NSObject, ASAuthorizationControllerDelegate,
  ASAuthorizationControllerPresentationContextProviding
{
  private let controller: ASAuthorizationController
  private let done: (PasskeyCeremony, Result<String, Error>) -> Void
  private var ended = false

  init(
    controller: ASAuthorizationController,
    done: @escaping (PasskeyCeremony, Result<String, Error>) -> Void
  ) {
    self.controller = controller
    self.done = done
  }

  /// Ends the ceremony with `cancelled` and closes the system sheet where the system can.
  func cancel() {
    finish(.failure(failure("cancelled")))
    if #available(iOS 16.0, *) { controller.cancel() }
  }

  private func finish(_ result: Result<String, Error>) {
    guard !ended else { return }
    ended = true
    done(self, result)
  }

  func presentationAnchor(for controller: ASAuthorizationController) -> ASPresentationAnchor {
    keyWindow()
  }

  func authorizationController(
    controller: ASAuthorizationController,
    didCompleteWithAuthorization authorization: ASAuthorization
  ) {
    var credential: [String: Any]?
    if let assertion = authorization.credential
      as? ASAuthorizationPlatformPublicKeyCredentialAssertion
    {
      credential = publicKeyCredential(
        id: assertion.credentialID,
        response: [
          "clientDataJSON": encode(assertion.rawClientDataJSON),
          "authenticatorData": encode(assertion.rawAuthenticatorData),
          "signature": encode(assertion.signature),
          "userHandle": encode(assertion.userID),
        ])
    } else if let registration = authorization.credential
      as? ASAuthorizationPlatformPublicKeyCredentialRegistration,
      let attestation = registration.rawAttestationObject
    {
      credential = publicKeyCredential(
        id: registration.credentialID,
        response: [
          "clientDataJSON": encode(registration.rawClientDataJSON),
          "attestationObject": encode(attestation),
          "transports": ["internal"],
        ])
    }
    guard let credential = credential,
      let data = try? JSONSerialization.data(withJSONObject: credential),
      let text = String(data: data, encoding: .utf8)
    else {
      finish(.failure(failure("failed")))
      return
    }
    finish(.success(text))
  }

  func authorizationController(
    controller: ASAuthorizationController, didCompleteWithError error: Error
  ) {
    let cancelled = (error as? ASAuthorizationError)?.code == .canceled
    finish(.failure(failure(cancelled ? "cancelled" : "failed")))
  }

  private func publicKeyCredential(id: Data, response: [String: Any]) -> [String: Any] {
    [
      "id": encode(id),
      "rawId": encode(id),
      "type": "public-key",
      "authenticatorAttachment": "platform",
      "response": response,
      "clientExtensionResults": [String: Any](),
    ]
  }
}

/// One save dialog or share sheet for a file. It ends exactly once: UIKit may report a choice
/// and the dismissal, or several activities of one sheet.
@MainActor
private final class FileDialog: NSObject, UIDocumentPickerDelegate,
  UIAdaptivePresentationControllerDelegate
{
  private let done: (Result<Void, Error>) -> Void
  private var ended = false

  init(done: @escaping (Result<Void, Error>) -> Void) {
    self.done = done
  }

  func finish(_ result: Result<Void, Error>) {
    guard !ended else { return }
    ended = true
    done(result)
  }

  /// The system's dialog that stores a copy of [file] under its name.
  func exporter(of file: URL) -> UIViewController {
    let picker = UIDocumentPickerViewController(forExporting: [file], asCopy: true)
    picker.delegate = self
    picker.presentationController?.delegate = self
    return picker
  }

  /// The share sheet for [file]; on an iPad a popover in the middle of [presenter], which needs
  /// an anchor.
  func shareSheet(for file: URL, over presenter: UIViewController) -> UIViewController {
    let sheet = UIActivityViewController(activityItems: [file], applicationActivities: nil)
    if let popover = sheet.popoverPresentationController {
      popover.sourceView = presenter.view
      popover.sourceRect = CGRect(
        x: presenter.view.bounds.midX, y: presenter.view.bounds.midY, width: 0, height: 0)
      popover.permittedArrowDirections = []
    }
    sheet.completionWithItemsHandler = { [weak self, weak sheet] _, completed, _, error in
      // The app deletes the file now, so a sheet that stays after a cancelled activity goes too.
      sheet?.presentingViewController?.dismiss(animated: true)
      let failed = !completed && error != nil && (error as? CocoaError)?.code != .userCancelled
      self?.finish(failed ? .failure(failure("failed")) : .success(()))
    }
    return sheet
  }

  func documentPicker(
    _ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]
  ) {
    finish(.success(()))
  }

  func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
    finish(.failure(failure("cancelled")))
  }

  /// The person swiped the save dialog away.
  func presentationControllerDidDismiss(_ presentationController: UIPresentationController) {
    finish(.failure(failure("cancelled")))
  }
}

/// The JSON object of [text], or a `failed` error.
private func json(_ text: String) throws -> [String: Any] {
  guard let data = text.data(using: .utf8),
    let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
  else { throw failure("failed") }
  return object
}

/// The bytes of a base64url string without padding (WebAuthn's JSON form), or nil.
private func base64url(_ value: Any?) -> Data? {
  guard var text = value as? String else { return nil }
  text = text.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
  while text.count % 4 != 0 { text += "=" }
  return Data(base64Encoded: text)
}

/// [data] as base64url without padding.
private func encode(_ data: Data) -> String {
  data.base64EncodedString()
    .replacingOccurrences(of: "+", with: "-")
    .replacingOccurrences(of: "/", with: "_")
    .replacingOccurrences(of: "=", with: "")
}
