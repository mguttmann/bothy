### Added

- The image viewer on the phone has "Share", the share sheet of the system with "Save Image" and
  "Save to Files" on iOS. On the desktop it has "Open in another app".
- The export of your own data can be downloaded on the phone.

### Changed

- "Open" on an image shows the image viewer of the app, on the phone and on the desktop.

### Fixed

- "Save as" works on iOS and Android, for attachments and for the exports. It always failed there
  with `save_failed`.
- "Open" on the phone no longer hands a file to an app the system picks: the share sheet lets the
  person choose.
- An unexpected error while saving or opening a file is named in the diagnostic log.
