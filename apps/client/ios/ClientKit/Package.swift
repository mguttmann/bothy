// swift-tools-version:6.0
// SPDX-License-Identifier: Apache-2.0
//
// ClientKit: what the native extensions of the app share (docs/adr/0056, brief M5-04 Design
// note 1): the shared keychain items of the push registration, the small App Group state, DPoP
// proofs signed with the `dpop` device key of DeviceKeyCore, the preview fetch and the
// Notification Service Extension's logic. Foundation, Security, CryptoKit and UserNotifications
// only, never Flutter: the iOS and macOS runners and their Notification Service Extensions link
// it, and the Share Extension of M5-06 extends it.
//
// ClientKitShare: the Share Extension's sheet and item loading (brief M5-06 Design notes 1 and
// 2): SwiftUI, ImageIO, UniformTypeIdentifiers and UIKit on iOS or AppKit on macOS, over
// ClientKit. Only the Share Extensions link it, so the runners and the Notification Service
// Extensions stay free of SwiftUI.
//
// The library targets build with complete strict concurrency checking (finding client-native-13):
// their types are Sendable where they cross tasks, and a data race the compiler can see is a
// warning. They stay in the Swift 5 language mode because the Swift 6.0 compiler of Xcode 16 (the
// CI images) and later compilers judge the same code differently in the Swift 6 mode; the Swift 6
// mode follows the pinned Xcode of plan row V3-86.

import PackageDescription

let package = Package(
    name: "ClientKit",
    platforms: [.iOS(.v15), .macOS(.v12)],
    products: [
        .library(name: "ClientKit", targets: ["ClientKit"]),
        .library(name: "ClientKitShare", targets: ["ClientKitShare"]),
    ],
    dependencies: [
        .package(name: "DeviceKeyCore", path: "../../../../packages/device_key/darwin/device_key/DeviceKeyCore"),
    ],
    targets: [
        .target(
            name: "ClientKit",
            dependencies: [.product(name: "DeviceKeyCore", package: "DeviceKeyCore")],
            swiftSettings: [.enableExperimentalFeature("StrictConcurrency")]
        ),
        .target(
            name: "ClientKitShare",
            dependencies: ["ClientKit"],
            swiftSettings: [.enableExperimentalFeature("StrictConcurrency")]
        ),
        .testTarget(
            name: "ClientKitTests",
            dependencies: ["ClientKit"],
            exclude: ["Fixtures"],
            swiftSettings: [.swiftLanguageMode(.v5)]
        ),
        // Loads one shared file through ClientKitShare in a process of its own and prints its
        // memory figures, so the memory tests measure nothing but that load.
        .executableTarget(
            name: "ShareMemoryProbe",
            dependencies: ["ClientKitShare"],
            path: "Tests/ShareMemoryProbe",
            swiftSettings: [.swiftLanguageMode(.v5)]
        ),
        .testTarget(
            name: "ClientKitShareTests",
            dependencies: ["ClientKitShare", "ClientKit", "ShareMemoryProbe"],
            swiftSettings: [.swiftLanguageMode(.v5)]
        ),
    ],
    swiftLanguageModes: [.v5]
)
