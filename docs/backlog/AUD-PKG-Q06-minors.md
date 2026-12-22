# Minors of AUD-PKG-Q06 (SDKs and reference plugins)

Collected, not fixed on their own; the next run in `sdk/` or `plugins/` reads and takes them
along.

## Major updates of the Node development tools (#754)

None of them ships; the pins of the Node components stay equal (`tools/ci/tests/test_node_tool_pins.py`).
Versions as the npm registry listed them on 2026-11-30.

| Package | Pinned | Latest | Where |
|---|---|---|---|
| typescript | 5.9.3 | 7.0.2 | sdk/typescript, plugins/github-app, plugins/grafana-bothy-live |
| eslint | 9.39.5 | 10.16.0 | sdk/typescript, plugins/github-app, plugins/grafana-bothy-live |
| @mermaid-js/mermaid-cli | 11.17.0 | 12.2.0 | tools/node |
| eslint-plugin-jsdoc | 52.0.4 | 65.6.1 | plugins/grafana-bothy-live |
| webpack-cli | 6.0.1 | 7.3.1 | plugins/grafana-bothy-live |

- eslint 10 and `@typescript-eslint/typescript-estree` 8.74 use minimatch 11, which fixes
  GHSA-g3hv-75wg-m249; the acceptance of that advisory runs until 2027-02-28.
- `typescript-eslint` stays 8.56.0 in sdk/typescript and plugins/github-app against 8.71.2 in
  plugins/grafana-bothy-live (`KNOWN_DRIFT` of the pin test): 8.71.2 pulls minimatch 10.2.6
  under BlueOak-1.0.0, which ruling M2-23/11 does not accept for these two packages while
  D-M7-25-5 accepts it for the Grafana plugin. Align once one license ruling covers all three.
- `intersection-observer` (marked deprecated) stays in plugins/grafana-bothy-live: the generated
  scaffold file `.config/jest-setup.js` of `@grafana/create-plugin` imports it, and `.config/`
  stays as generated.

## Doctest and examples (#729)

- The doctest run of `plugins/claude-code-runner` is not wired yet (package Q19 owns the
  plugin; the Hermes adapter's runs since AUD-PKG-Q20).
- Go: the `// Example:` blocks of hand-written Go have no `Example` functions; new examples at
  ports are written as `Example` functions.

## TypeScript SDK (#1340, #1342, #1343)

- `parse` of the file outbox store stamps an old entry without `createdAtMs` with the system
  time instead of the outbox clock; the stamp is stored only at the next write.
- `sendMessage` can report an entry as pending that the deliverer already sent; nothing is sent
  twice (the same happened before with the flush on `ready`).
- A `start()` while a `stop()` is still finishing may not arm a retry of the deliverer.
- `mark` of the stores does not undo its change in memory when the write fails (as before).

## Python SDK

- The deliverer resets `_sent_since_round` after its sleep, so a successful send of a handler
  during the wait does not reset the backoff.

- The Python adapter keeps no record of its own commands, so it does not remove a command left
  in a channel it no longer serves after a restart; the TypeScript adapter does
  (`stateDir/commands.json`). Acceptance: a command recorded before a restart and no longer in a
  served channel is removed after the restart.
- The FakeServer answers are checked by status, route and idempotency against the contract,
  not by body: validating every recorded answer against its response schema needs a JSON
  Schema validator as a development dependency of `sdk/python` (#1329). Acceptance: a session
  hook in `tests/conftest.py` validates the recorded bodies and fails on an injected invalid one.

## Build and apps

- `generate-check` of both SDKs copies the whole output directory into its temporary copy,
  ignored files included, so a stray ignored file there shows as `removed:` drift (CI checkouts
  are clean).
- The readiness routes answer 500 instead of 503 when the GitHub app's `queueStats()` throws or
  the Jira app's `queue_stats()` raises something other than `StoreError`.
- The warning `store.job.set_aside` of the GitHub app does not name the file it set aside; only
  the `jobs/*.faulty` files show it.
- `drain` of the TypeScript outbox does not check, as Python does, whether an entry was
  discarded between reading and sending, so a `discard` during a flush may still send it once.

## Command reconciliation (FIX-COMMAND-RECONCILE-LIMIT)

- `reconcileCommands` (TypeScript) saves the `CommandStore` only at its end. When a server failure
  or a rate limit ends it after some registrations, their IDs are not recorded, so an agent without
  a served channel cannot remove these commands later. Saving the new IDs together with the recorded
  ones not yet handled closes it.
