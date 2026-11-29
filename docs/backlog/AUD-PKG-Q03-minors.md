# Minors of AUD-PKG-Q03 (client media and compose)

Collected, not fixed on their own; the next run in `apps/client/ios/ClientKit` (share sender)
reads and takes them along.

- `ShareSender.send` returns `.queued` when the inbox entry was written but cannot be read back
  (`ShareSender.swift`, `queue` returns nil); no Swift test covers that path. Reproducing it
  needs a seam in `ShareInbox.read`, which reads `manifest.json` with `Data(contentsOf:)` and not
  through the injectable `FileManager`.
