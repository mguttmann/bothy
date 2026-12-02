### Changed

- The Apple builds of the app use Xcode 26.3 with the iOS 26.2 and macOS 26.2 SDKs, the same
  Xcode in every CI job and in the release; App Store Connect takes only builds of Xcode 26 or
  later. The minimum systems stay iOS 15.0 and macOS 12.0: CI now runs the phone tests on an
  iOS 15.0 simulator and checks every binary of the iOS and macOS builds against them.
