### Added

- New configuration keys `database.max_conn_lifetime`, `database.max_conn_idle_time` and
  `database.health_check_period` for the connection pool; their defaults are the former fixed
  values.
- In TLS mode the server exposes the expiry of its certificate as
  `bothy.tls.certificate.expiry.timestamp`, logs a warning 14 days before the expiry, and the
  alert `BothyTLSCertificateExpiring` fires at the same distance.

### Changed

- `bothy config check` fails when the stop step budgets of the configured role add up to more
  than `shutdown.total_timeout`, which `bothy serve` refuses at start.
- All periodic jobs also run once when a worker becomes leader, so a kind is no longer starved
  while workers restart more often than its interval.
- A panic in a background loop of the server (sweepers, flush loops, scan health) ends the
  process through the stop plan with exit code 1.
- The start component that was named `files` is named `search`; files start in the step `chat`.

### Fixed

- Jobs of self-bounded kinds (`files.scan`, `files.extract_text`, `files.transcribe`,
  `status.probe`, `retention.<class>`) are rescued when a worker dies during an attempt; their
  River timeout is their own bound plus one hour instead of none.
- A rotated database password takes effect at once instead of after `secrets.cache_ttl`.
- A pool connection whose operation ended after its context was cancelled is closed instead of
  handed to the next caller, which failed at once with an i/o timeout.
- The gauge `bothy.job.queue` no longer blocks a metric collection on the database; a failed
  count logs `job queue count failed`.
- Validation errors give the right pointer for member names that contain an apostrophe.
