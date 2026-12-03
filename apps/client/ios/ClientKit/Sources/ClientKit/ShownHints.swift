// SPDX-License-Identifier: Apache-2.0

import Foundation

/// The `nid`s of the gateway hints the app showed while it ran (an in-app banner or a local
/// notification), newest last, at most `limit` (docs/spec/13-push-notifications.md 4.7). A hint of
/// an urgent kind that no client acknowledged in time comes again as a push with the same `nid`;
/// when the app had shown it (the acknowledgement was lost), `NotificationCenterRouter` does not
/// present that push while the app is in front. Memory only: a new process has shown nothing.
public final class ShownHints: @unchecked Sendable {
    /// The store of the app process; the runner records into it.
    public static let shared = ShownHints()

    /// The number of `nid`s kept; the oldest goes first.
    public static let limit = 64

    private let lock = NSLock()
    private var nids: [String] = []

    /// Creates an empty store (tests; the app uses `shared`).
    public init() {}

    /// Records that the app showed the hint `nid`; an empty `nid` is ignored.
    public func record(_ nid: String) {
        guard !nid.isEmpty else { return }
        lock.lock()
        defer { lock.unlock() }
        guard !nids.contains(nid) else { return }
        if nids.count == Self.limit { nids.removeFirst() }
        nids.append(nid)
    }

    /// Whether the app showed the hint `nid`.
    public func contains(_ nid: String) -> Bool {
        lock.lock()
        defer { lock.unlock() }
        return nids.contains(nid)
    }
}
