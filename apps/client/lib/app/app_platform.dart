// SPDX-License-Identifier: Apache-2.0

/// The platform a build of the app runs on (client-shell-18).
library;

/// The platform of this build. [name] is its `DevicePlatform` value of the REST API (`macos`,
/// `windows`, `ios`, `android`), which the registration and the app metrics send.
///
/// Example: `AppPlatform.ios.isPhone` is true.
enum AppPlatform {
  /// A Mac.
  macos,

  /// A Windows PC.
  windows,

  /// An iPhone or iPad.
  ios,

  /// An Android phone.
  android;

  /// Whether this is a phone platform (iOS or Android).
  bool get isPhone => this == ios || this == android;
}
