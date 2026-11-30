### Added

- The outbox resends pending entries by itself, also for adapters on `PollingSource` (5 s,
  doubling up to 300 s, independent of `ready`), fails an entry older than
  `AdapterConfig.outbox_max_age` (default 24 hours) with `outbox_expired` and goes on with the
  thread's next entry, and offers `Outbox.discard`. An outbox store of an older version gets its
  creation times stamped at the upgrade.
- The fake gateway of the testing kit closes with 4003 after `sync.identify_timeout` without
  `identify` and with 4009 after `sync.heartbeat_miss_limit` missed heartbeats, as the server
  does.
- The Python SDK reference and the agent guide explain how to trust a private CA
  (`SSL_CERT_FILE`) and that only the gateway honours the proxy variables.

### Changed

- `send_message` and `call` of the outbox never raise once the entry is stored, and an error
  raised by `on_failed` is logged. The guide example keeps the run open while its answer is
  pending.
- Waits a server sets (`Retry-After`, `retry_after` of a gateway close 4008) are capped at five
  minutes; a gateway that sends no `hello` within 10 s is closed and reconnected; stopping the
  adapter ends a reconnect backoff at once and waits at most 10 s for a handler task that
  ignores its cancellation.
- `make generate-check` generates into a temporary directory and no longer rewrites the
  checked-in core; `make generate` refuses a specification that contains an en or em dash.

### Fixed

- The FakeServer replays `updateMessage` by its `Idempotency-Key` and no longer treats
  `updateCommand` and `removeCommand` as idempotent writes; a test holds its routes and this
  list equal to the contract, and every answer status of the test run to the specification.
- A cancelled `PollingSource` wait and the cancelled `guarded_autocomplete` and
  `guarded_search_assist` helpers no longer leave their tasks behind.
- The `FakeClock` example in its docstring no longer hangs; every docstring example of the SDK
  runs as a test.
