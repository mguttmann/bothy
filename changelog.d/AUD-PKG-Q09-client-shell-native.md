### Added

- The app keeps a small local diagnostic log of errors on the device, without message texts,
  names or addresses; Settings > About > "Copy diagnostics" copies it for support.
- Notification settings show whether notifications are allowed, whether this device is registered
  for push and the last push error code.
- The notification and share extensions of iOS and macOS and the Android push service write the
  reason of every placeholder notification to the system log (Console, logcat), without content.
- Desktop: the audit log in the administration can be exported as NDJSON and as CSV through the
  save dialog.
- The license page of the app lists Sparkle (macOS), SQLite3MultipleCiphers, the bundled fonts and
  the Phosphor icons.
- The iOS app and its extensions carry the privacy manifests App Store Connect requires.

### Changed

- Desktop: moving between channels, threads and views no longer rebuilds the window content, so
  focus and scroll positions stay.
- macOS builds without Sparkle open the publisher's download page (`apple.download_page` in the
  distribution file, now required); the first Windows release also publishes
  `stable.appinstaller`, so the update link works before the first promotion.

### Fixed

- Push previews also show content for "wake ended" notifications on iOS and Android.
- A second passkey request on iOS no longer leaves the first one waiting.
