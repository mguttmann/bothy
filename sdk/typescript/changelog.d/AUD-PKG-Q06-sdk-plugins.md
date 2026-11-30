### Added

- The outbox fails a pending entry with `outbox_expired` once it is older than `maxAgeMs`
  (`AdapterConfig.outboxMaxAgeMs`, default 24 hours), calls `onFailed` and goes on with the
  thread's next entry, so an entry refused with 401, 403, 429 or 5xx no longer holds its thread
  back for ever. `Outbox.discard` removes an entry. An own deliverer resends pending entries
  without waiting for `ready` (5 s, doubling up to 300 s).
- `AgentHandler.runtimeStatus` can report the heartbeat as `degraded` with reasons, as in the
  Python SDK. The adapter records its own commands in `stateDir/commands.json`, so a command
  left in a channel it no longer serves is removed after a restart too.

### Changed

- The file outbox store writes through the same hardened path as the inbox: it opens without
  following symbolic links, deletes the temporary files a crash left and requires its directory
  (the adapter's `stateDir`) to have mode `0700`. Upgrade: an existing `stateDir` that is open to
  group or others is refused at start; set it to `0700` (`chmod 700 <stateDir>`).
- `sendMessage` and `call` of the outbox no longer reject once the entry is stored; an unknown
  error of the delivery leaves the entry pending, and an error thrown by `onFailed` is logged.
  An outbox file of an older version gets its creation times stored at the first read.
- The JWKS cache reads `Cache-Control: max-age` only as whole seconds, as the webhook cache does;
  a fraction falls back to `agent.jwks_max_age`.
- Development tool pins equal those of the other Node components (`@types/node` 24.19.2,
  `prettier` 3.9.10).

- `make generate-check` generates into a temporary directory and no longer rewrites the
  checked-in generated types.

### Removed

- The unreachable routing of gateway `run.update` errors in the adapter (its patchers send over
  REST; `RunPatcher.useGateway` stays for callers that send over the gateway).

### Security

- The acceptance of GHSA-g3hv-75wg-m249 (minimatch in development tools) is renewed until
  2027-02-28 after a re-check: the callers still require a minimatch below 11.
