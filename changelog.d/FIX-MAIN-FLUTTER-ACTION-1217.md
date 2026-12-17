### Fixed

- The Windows jobs that install Flutter (`apps (Windows)` and the Windows end-to-end and release
  jobs) failed on a cold Flutter cache: `subosito/flutter-action` v2.23.0 extracts the Flutter
  zip with `unzip`, which the `windows-2025` runner image no longer has (`unzip: command not
  found`, exit code 127). Every workflow now pins v2.24.0, which extracts zip archives with
  `tar.exe` on Windows runners without `unzip`.
