// swift-tools-version:6.2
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
// Every target builds in the Swift 6 language mode (AUD-PKG-Q09/13, plan row V3-86): a data race
// the compiler can see is an error. The compiler is the one of the pinned Xcode of every macOS CI
// job (docs/quality/toolchain.md, "Supported runtimes and minimum platforms"). Every other warning
// is an error too, except the use of a deprecated API, as in the app's Xcode projects
// (`warningsAsErrors`, docs/decisions.d/V3-CI-MANIFESTS.md, V3-CI-MANIFESTS/7 and /17).

import PackageDescription

// A warning fails the build, a deprecation stays a warning (SE-0480, Swift 6.2).
let warningsAsErrors: [SwiftSetting] = [
    .treatAllWarnings(as: .error),
    .treatWarning("DeprecatedDeclaration", as: .warning),
]

let package = Package(
    name: "ClientKit",
    platforms: [.iOS(.v15), .macOS(.v13)],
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
            swiftSettings: warningsAsErrors
        ),
        .target(
            name: "ClientKitShare",
            dependencies: ["ClientKit"],
            swiftSettings: warningsAsErrors
        ),
        .testTarget(
            name: "ClientKitTests",
            dependencies: ["ClientKit"],
            exclude: ["Fixtures"],
            swiftSettings: warningsAsErrors
        ),
        // Loads one shared file through ClientKitShare in a process of its own and prints its
        // memory figures, so the memory tests measure nothing but that load.
        .executableTarget(
            name: "ShareMemoryProbe",
            dependencies: ["ClientKitShare"],
            path: "Tests/ShareMemoryProbe",
            swiftSettings: warningsAsErrors
        ),
        .testTarget(
            name: "ClientKitShareTests",
            dependencies: ["ClientKitShare", "ClientKit", "ShareMemoryProbe"],
            swiftSettings: warningsAsErrors
        ),
    ],
    swiftLanguageModes: [.v6]
)
