### Fixed

- The adapter no longer waits for ever for Hermes' startup restore or for a turn Hermes lost (new
  settings `hermes_adapter.ready_timeout` and `hermes_adapter.turn_check_interval`), and Hermes
  shows the platform connected only once the server connection is ready (until then
  `retrying`, logged as `connected (degraded)`).
- Files, cards, drafts and status lines that Hermes sends without a thread no longer land in the
  run of another thread of the channel.
- The adapter bounds what it keeps: recent threads only, a run's context only until its first
  turn, and Hermes sessions and resolved callbacks in `hermes.sqlite3` only for a fixed
  retention.
- The billing mode is determined off the gateway's event loop with a deadline (new setting
  `hermes_adapter.mode_check_timeout`); the heartbeat no longer runs Hermes' credential
  resolution. The README names that `check` may renew a Claude Code login.
- `install` no longer leaves a half-installed plugin: it builds the plugin directory beside the
  old one, switches it in at once and writes `config.yaml` last; when that write or its
  read-back fails, the old plugin directory comes back (`config.yaml` keeps what was written),
  and the command prints a short `failed:` line instead of a traceback.
- `check` now also lists, one line each, what would make the adapter fail to connect (a bad
  setting, the token file, the DPoP key, an `http` URL, a package version outside the SDK's
  range, `thread_sessions_per_user` on) and exits with 1; `install` refuses an `http` server URL
  off the loopback host.
- A new setting `hermes_adapter.inbound_file_max_bytes` (default 100 MiB) caps every attachment,
  voice messages included, before it is downloaded; a larger file reaches the agent as a note
  instead of being loaded into the gateway's memory.

### Changed

- The adapter checks the Hermes internals it relies on at connect and reports `degraded` with
  `runtime_version_untested` when one is missing.

### Removed

- Dead code: the never-read stored open cards, an unused protocol and several unused fields and
  parameters; no behaviour changes.
