// swift-tools-version:6.2
// SPDX-License-Identifier: Apache-2.0
//
// DeviceKeyCore: the device keys of docs/spec/08-identity.md 6.1 for iOS and macOS. The Flutter
// plugin `device_key` (the package one folder up) and the app extensions of M5 depend on this
// package, so the plugin and the extensions sign with one implementation (15 9).
//
// A warning fails the package's own test runs (`../../run_core_tests.sh`, `../../run_ios_sim_tests.sh`
// pass the flags), not this manifest: Xcode 26.3 passes `-suppress-warnings` to every Swift
// package of the app build and refuses the flags of `treatAllWarnings` next to it
// (docs/decisions.d/V3-CI-MANIFESTS.md, V3-CI-MANIFESTS/17). The language mode stays Swift 5, the
// mode of tools version 5.9 before.

import PackageDescription

let package = Package(
    name: "DeviceKeyCore",
    platforms: [.iOS(.v15), .macOS(.v13)],
    products: [
        .library(name: "DeviceKeyCore", targets: ["DeviceKeyCore"]),
    ],
    targets: [
        .target(name: "DeviceKeyCore"),
        .testTarget(
            name: "DeviceKeyCoreTests",
            dependencies: ["DeviceKeyCore"]
        ),
    ],
    swiftLanguageModes: [.v5]
)
