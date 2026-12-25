### Fixed

- iOS and macOS: the notification extension writes the reason of a placeholder notification to the
  system log before it hands the notification over, so the line is not lost when the system
  suspends the extension right after.
