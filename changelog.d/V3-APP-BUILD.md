### Added

- The desktop and phone apps carry the commit they were built from: About shows it, the device
  entry names the version with it (`0.4.0+0123456789ab`), and every API request sends the
  `User-Agent` `<app>/<version> (<platform>)` of the API specification (V3-88, issue #1685).
- The daily advisory workflow also fails for a lock entry that pub.dev marks discontinued or npm
  deprecated (`make discontinued`); `quality/discontinued-allowed.txt` names the ones that stay,
  each with its reason (V3-85, issue #752).

### Changed

- `tool/branding_defines.dart` writes the native build branding into `build/branding/`; the
  tracked native files keep the neutral defaults, so a build with the branding of an instance
  leaves the working tree clean (V3-87, issue #1272).
- The Windows and macOS apps drive their window and their notification area or menu bar icon
  over the runner's own channels; the packages `tray_manager` and `window_manager` and the
  discontinued packages they pulled in are gone (V3-85, issue #752).
