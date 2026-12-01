// SPDX-License-Identifier: Apache-2.0

import Foundation

/// The enablement in the helper's own state file (D-CU-02-4):
/// `{"v": 1, "enabled": <bool>, "generation": <int>}`, file mode `0600`, folder mode `0700`.
///
/// The file is read at start only and never watched, and its `enabled` never switches on by
/// itself: any process of the account can write it (decisions.d/FIX-CU-ENABLE-PROOF.md). The
/// helper starts off and switches on by a click, or by the host service's `enable`, which it obeys
/// only when this file says on or the administrator's grants file
/// (`/Library/Application Support/bothy-host/computer-enable.json`, writable by an administrator
/// only) names the account with that generation.
///
/// Example:
/// ```swift
/// let store = FileEnablementStore(folder: FileEnablementStore.defaultFolder())
/// var state = store.load()
/// ```
public final class FileEnablementStore: EnablementStore {
    /// The folder that holds `state.json`.
    public let folder: URL
    /// The administrator's grants file.
    public let grantsPath: String
    private var file: URL { folder.appendingPathComponent("state.json") }

    /// The path of the administrator's grants file on macOS, next to the host service's
    /// configuration file.
    public static let macOSGrantsPath = "/Library/Application Support/bothy-host/computer-enable.json"

    /// Creates a store.
    /// - Parameters:
    ///   - folder: the folder of the state file; created with mode `0700` on save.
    ///   - grantsPath: the administrator's grants file.
    public init(folder: URL, grantsPath: String = FileEnablementStore.macOSGrantsPath) {
        self.folder = folder
        self.grantsPath = grantsPath
    }

    /// Reads the administrator's request for `account` from the grants file
    /// `{"v": 1, "accounts": {<account>: {"enabled": <bool>, "generation": <int>}}}`.
    /// - Returns: the generation of a request to switch on, else nil.
    public func adminGrant(account: String) -> Int? {
        guard let data = FileManager.default.contents(atPath: grantsPath),
            let value = try? JSONValue.parse(data)
        else { return nil }
        return Self.adminGrant(in: value, account: account)
    }

    /// The generation of a request to switch on for `account` in the parsed grants file `value`.
    public static func adminGrant(in value: JSONValue, account: String) -> Int? {
        // Account names match without regard to case, as the host service matches them; of several
        // spellings the highest generation counts.
        let entry = value["accounts"]?.objectValue?
            .filter { $0.key.caseInsensitiveCompare(account) == .orderedSame }
            .map(\.value)
            .max { ($0["generation"]?.intValue ?? 0) < ($1["generation"]?.intValue ?? 0) }
        guard value["v"]?.intValue == 1,
            let entry,
            entry["enabled"]?.boolValue == true,
            let generation = entry["generation"]?.intValue, generation >= 1,
            generation <= Int64(Int.max)
        else { return nil }
        return Int(generation)
    }

    /// `~/Library/Application Support/bothy-computer-helper` of the account the helper runs as.
    public static func defaultFolder() -> URL {
        let support =
            FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support")
        return support.appendingPathComponent("bothy-computer-helper", isDirectory: true)
    }

    /// Reads the state.
    /// - Returns: the stored state, or `EnablementState.off` for a missing, unreadable or
    ///   malformed file, so a damaged file never switches anything on.
    public func load() -> EnablementState {
        guard let data = try? Data(contentsOf: file),
            let value = try? JSONValue.parse(data),
            value["v"]?.intValue == 1,
            let enabled = value["enabled"]?.boolValue,
            let generation = value["generation"]?.intValue, generation >= 0,
            generation <= Int64(Int.max)
        else { return .off }
        return EnablementState(enabled: enabled, generation: Int(generation))
    }

    /// Writes the state: a temporary file in the same folder, then a rename, so a crash leaves
    /// either the old or the new state.
    /// - Parameter state: the state to keep.
    /// - Throws: when the folder or the file cannot be written.
    public func save(_ state: EnablementState) throws {
        let manager = FileManager.default
        try manager.createDirectory(
            at: folder, withIntermediateDirectories: true,
            attributes: [.posixPermissions: 0o700])
        // An existing folder keeps its mode on createDirectory; narrow it again.
        try manager.setAttributes([.posixPermissions: 0o700], ofItemAtPath: folder.path)
        let value: JSONValue = [
            "v": 1, "enabled": .bool(state.enabled), "generation": .int(Int64(state.generation)),
        ]
        let data = try value.serialized()
        let temporary = folder.appendingPathComponent(".state-\(UUID().uuidString).tmp")
        guard
            manager.createFile(
                atPath: temporary.path, contents: data, attributes: [.posixPermissions: 0o600])
        else {
            throw CocoaError(.fileWriteUnknown)
        }
        do {
            if rename(temporary.path, file.path) != 0 {
                throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
            }
        } catch {
            try? manager.removeItem(at: temporary)
            throw error
        }
    }
}
