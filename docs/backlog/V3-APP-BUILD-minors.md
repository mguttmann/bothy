# Minors of V3-APP-BUILD (build branding, build state, desktop shell)

Collected, not fixed on their own; the next run in `apps/client` or `tools/ci` reads and takes them
along.

- `quality/discontinued-allowed.txt` allows a package by name, not by version: an allowed `eslint`
  stays silent for a later deprecated version too. A version column (or a range) would make an
  entry expire with the version it was written for.
- The runners' channels `bothy/desktop_window` and `bothy/tray` have no platform test of their own:
  the message mapping of the Windows runner (`desktop_events.h`, host test) and the Dart adapters
  (mocked channels) are tested, the round trip through the real runner (start, close to the tray,
  `popUpMenu`, `itemClick`, `destroy`) is not. A desktop integration test that drives the window
  through the channel on macOS and Windows would close the gap.
- The guard in `apps/client/test/tool/branding_defines_test.dart` only checks that a reader of a
  native branding file names `build/branding` somewhere; whether each read takes the generated
  file is the business of the reader's own test (as `tools/distribution/tests/test_ios.py`).
