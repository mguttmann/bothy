// swift-tools-version:6.2
// SPDX-License-Identifier: Apache-2.0
//
// DeviceKeyCore: the device keys of docs/spec/08-identity.md 6.1 for iOS and macOS. The Flutter
// plugin `device_key` (the package one folder up) and the app extensions of M5 depend on this
// package, so the plugin and the extensions sign with one implementation (15 9).
//
// A warning fails the build, a deprecation stays a warning (SE-0480, Swift 6.2), as in the app's
// Xcode projects (docs/decisions.d/V3-CI-MANIFESTS.md, V3-CI-MANIFESTS/7 and /17). The language
// mode stays Swift 5, the mode of tools version 5.9 before.

import PackageDescription

let warningsAsErrors: [SwiftSetting] = [
    .treatAllWarnings(as: .error),
    .treatWarning("DeprecatedDeclaration", as: .warning),
]

let package = Package(
    name: "DeviceKeyCore",
    platforms: [.iOS(.v15), .macOS(.v13)],
    products: [
        .library(name: "DeviceKeyCore", targets: ["DeviceKeyCore"]),
    ],
    targets: [
        .target(name: "DeviceKeyCore", swiftSettings: warningsAsErrors),
        .testTarget(
            name: "DeviceKeyCoreTests",
            dependencies: ["DeviceKeyCore"],
            swiftSettings: warningsAsErrors
        ),
    ],
    swiftLanguageModes: [.v5]
)
