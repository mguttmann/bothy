### Added

- New gauge `bothy.event.partition.headroom` (free sequence numbers of `event_log` up to the last
  partition, in partitions) and the page alert `BothyEventLogHeadroomLow` when less than one
  partition is left.
- New import tool keys `import.attachment_timeout` (default `10m`) for one attachment download and
  `import.max_response_bytes` (default 1 MiB) for the answers of Discord and the server;
  `import.http_timeout` no longer limits downloads.

### Changed

- The "Virus scan" status component turns degraded when the clamd signatures are older than the
  new `file.scan.signatures_max_age` (default `72h`); files are still scanned.
- The generated time zone list of `users.time_zone` carries its tzdata release; a test fails when
  a Go toolchain with other tzdata needs a regeneration and a changelog line.
- The import tool reads the posted items of a source once per command, in pages of up to 1000.
- The agents conformance suite checks AG-01 with an imported message in a free-response channel;
  no part of the suite is deferred any more.

### Fixed

- The bothy-postgres image carries the license texts of pgBackRest, libssh2 and restic below
  `/usr/share/doc`.
- The pgBackRest TLS server in the postgres container starts again on its own after it ends, and
  the postgres healthcheck also pings it.
- A cursor written by another version of the import tool ends the run with exit 2 instead of
  being replaced silently.
- The import tool forgets its reply memory at the start of each channel, so memory no longer grows
  with the whole import.
