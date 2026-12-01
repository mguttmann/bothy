// SPDX-License-Identifier: Apache-2.0

import Foundation
import os

/// The fixed categories of the native diagnostic lines (docs/spec/15-client-architecture.md
/// 16.1; issue client-native-4).
public enum DiagnosticCategory: String, Sendable {
    /// The Notification Service Extension and the push glue of the runner.
    case push
    /// The Share Extension.
    case share
    /// A keychain call of the push or share glue.
    case keychain
}

/// Receives one content-free line per failure: a fixed class with an `OSStatus`, an HTTP status
/// or the step, never a token, an address, an ID or a text.
public protocol DiagnosticSink: Sendable {
    /// Records `event` under `category`.
    ///
    /// - Parameters:
    ///   - category: the fixed category.
    ///   - event: the content-free class of the failure.
    func record(_ category: DiagnosticCategory, _ event: String)
}

/// `DiagnosticSink` over `os.Logger` with the bundle identifier as the subsystem: the lines show
/// in Console.app and in a sysdiagnose of the device. The events carry no content, so they are
/// logged as public.
public struct SystemDiagnostics: DiagnosticSink {
    private let subsystem: String

    /// Creates the sink.
    ///
    /// - Parameter subsystem: the `os.Logger` subsystem; the main bundle's identifier by default.
    public init(subsystem: String = Bundle.main.bundleIdentifier ?? "ClientKit") {
        self.subsystem = subsystem
    }

    /// See `DiagnosticSink.record(_:_:)`.
    public func record(_ category: DiagnosticCategory, _ event: String) {
        Logger(subsystem: subsystem, category: category.rawValue).error("\(event, privacy: .public)")
    }
}

/// The class of `error` without content: the `ShareError` case, the `URLError` code, the
/// keychain `OSStatus` or the type name.
///
/// - Parameter error: any error.
/// - Returns: for example `keychain status -34018`, `network -1009` or `session revoked`.
public func diagnosticClass(of error: Error) -> String {
    switch error {
    case ShareError.noSession: return "no session"
    case ShareError.sessionRevoked: return "session revoked"
    case ShareError.transient: return "transient"
    case let ShareError.refused(status, _): return "refused \(status)"
    case let error as URLError: return "network \(error.code.rawValue)"
    case let error as SecretStoreError: return "keychain status \(error.status)"
    default: return String(describing: type(of: error))
    }
}

/// Why a preview fetch failed (`PreviewResult.failed`), without content.
public enum PreviewFailure: Equatable, Sendable, CustomStringConvertible {
    /// The stored server address is not `https` with a host.
    case insecureAddress
    /// The DPoP proof could not be signed.
    case proof
    /// The exchange threw: the `URLError` code, or 0 for another error.
    case network(Int)
    /// An HTTP status other than `200`, `404` or a first nonce challenge.
    case status(Int)
    /// A `200` whose body is not a preview.
    case decode
    /// A second nonce challenge, or one without a new nonce.
    case nonce

    /// The content-free class, for example `status 401` or `network -1009`.
    public var description: String {
        switch self {
        case .insecureAddress: return "insecure address"
        case .proof: return "proof"
        case let .network(code): return "network \(code)"
        case let .status(code): return "status \(code)"
        case .decode: return "decode"
        case .nonce: return "nonce"
        }
    }
}

/// Why the Notification Service Extension kept the placeholder, without content.
public enum PlaceholderReason: Equatable, Sendable, CustomStringConvertible {
    /// The push names no message.
    case noMessage
    /// The build has no App Group.
    case noAppGroup
    /// `notify.preview_mode` is `none` or not written yet.
    case previewOff
    /// `client.push.fetch_timeout` is not written yet.
    case noFetchTimeout
    /// The shared keychain refused the read, with its `OSStatus`.
    case keychain(OSStatus)
    /// The build has no shared keychain group, or no registration is stored for the instance.
    case noCredentials
    /// The `dpop` device key of the instance cannot be opened.
    case noDeviceKey
    /// The fetch failed.
    case fetch(PreviewFailure)
    /// `client.push.fetch_timeout` or the time of the extension ran out.
    case timeout

    /// The content-free line, for example `placeholder: keychain status -34018`.
    public var description: String {
        switch self {
        case .noMessage: return "placeholder: no message"
        case .noAppGroup: return "placeholder: no app group"
        case .previewOff: return "placeholder: preview off"
        case .noFetchTimeout: return "placeholder: no fetch timeout"
        case let .keychain(status): return "placeholder: keychain status \(status)"
        case .noCredentials: return "placeholder: no credentials"
        case .noDeviceKey: return "placeholder: no device key"
        case let .fetch(failure): return "placeholder: fetch \(failure)"
        case .timeout: return "placeholder: timeout"
        }
    }
}
