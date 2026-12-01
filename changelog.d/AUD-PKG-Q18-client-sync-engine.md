### Changed

- The sync engine bounds the events it holds during catch-up and resync and starts again from
  the stored position when a bound is exceeded (`client.sync.max_page_events`,
  `client.sync.max_held_frames`).
- The Dart API client no longer offers `fetchEvents` and `EventsPageDecoder.decode`; events are
  decoded with `EventsPageDecoder.decodeEnvelope`.
- The fake server of the client tests writes person, agent, presence, device and instance
  events at its write paths, runs its faults on the world clock or on events, and checks
  request parameters, problem codes per status and the terminal stream frames against the API
  documents.
- The fake server of the client tests is its own workspace package `fake_server`, used only as
  a dev dependency, so `crypto`, `pointycastle` and `yaml` are no longer runtime dependencies of
  `sync_engine`.

### Fixed

- Reads the app makes after applying a sync page (new access, shortened events, instance and
  snapshot details) are stored with the page and retried on the next connection, also after a
  restart, so no gap stays behind.
- A sync page that fails no longer leaves stale removal or deletion marks in memory.
- A read position or draft that the server asks to retry no longer holds back messages sent
  after it in the same chat or forum.
